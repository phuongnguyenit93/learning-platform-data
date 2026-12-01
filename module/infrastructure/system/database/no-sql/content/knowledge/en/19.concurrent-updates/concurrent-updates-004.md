# Compare-and-Set, Existence Conditions, and Conditional Updates

When multiple requests concurrently update a NoSQL record, individual write commands may succeed according to the database's guarantees yet still yield the wrong business result. One customer buys the last unit in stock at the exact moment another customer buys it; two staff members approve the same ticket; two editing sessions overwrite a profile; or two workers both claim an unprocessed job.

The common thread: the application **reads a state, decides an action, and writes at a later moment**. If the state changes between those two steps, the original decision may no longer be valid.

**Compare-and-set (CAS)** and **conditional writes** protect these scenarios by turning the condition and the update into **a single operation with atomic guarantees within the scope supported by the NoSQL system**.

> Only write when the current value/version/state still satisfies the condition; if not, do not apply the change and report a condition failure.

This lesson belongs to the **Concurrent Updates** chapter of the **NoSQL Database** topic. Primary examples use MongoDB, while also covering DynamoDB, Cassandra Lightweight Transactions, Redis, and Java/Spring implementations. Correctness must always be evaluated against the actual product's documentation, version, consistency level, and topology.

## 1. Race Condition: Reading Then Writing Is Not Enough

Inventory document:

~~~javascript
{
  _id: "shop-17#sku-A",
  available: 1
}
~~~

Two requests concurrently order one item:

~~~text
Request A: READ available=1
Request B: READ available=1
Request A: IF available>=1, WRITE available=0
Request B: IF available>=1, WRITE available=0
Request A: returns BOOKED
Request B: returns BOOKED
~~~

The database ends up storing `available=0`, yet the system confirmed two transactions for one item. The bug is not in the subtraction; it is in **the gap between check and act**.

### Check-Then-Act Needs an Atomic Decision Point

Instead of:

~~~text
read available
if available >= requested:
    write available - requested
~~~

express it as:

~~~text
ATOMically at source:
    IF available >= requested
    THEN available -= requested
    ELSE conditionFailed
~~~

The engine must evaluate the condition against sufficiently fresh state per write semantics and apply the update in the same atomic unit. A separate read, even strongly consistent, does not lock the state until the subsequent write command.

## 2. What Is Compare-and-Set?

CAS has three core pieces:

1. **Expected:** the value or version the caller observed and expects to be unchanged.
2. **Current:** the current value at the state authority.
3. **New state:** the update is applied only if expected matches current.

Pseudocode:

~~~text
compareAndSet(key, expectedVersion, change):
    atomically:
        if state[key].version != expectedVersion:
            return CONFLICT

        apply(state[key], change)
        state[key].version += 1
        return SUCCESS
~~~

Formal expression for a single value:

\[
\operatorname{CAS}(x,e,n)=
\begin{cases}
x\leftarrow n,\ \mathrm{true} & \text{when }x=e\\
x\text{ unchanged},\ \mathrm{false} & \text{when }x\ne e
\end{cases}
\]

In NoSQL, CAS goes by different names: MongoDB `updateOne` with a version filter, DynamoDB `ConditionExpression`, Cassandra `IF` in Lightweight Transactions, Redis `WATCH`/`MULTI`/`EXEC` or Lua scripts.

**More important than API naming is the atomic scope**: a single document, a single item, a single row, a single partition, or a transaction across multiple resources.

## 3. Easily Confused Terms

| Term | What question does it answer? |
|---|---|
| Atomic update | Does one update avoid half-execution within its supported scope? |
| Conditional update | Write only when a predicate holds? |
| Compare-and-set | Does the expected value/version still equal the current one? |
| Optimistic concurrency control | Can conflicts be detected at write time without holding long read locks? |
| Unique constraint | Can two records share the same business key? |
| Insert-if-absent | Can a key be claimed only if it does not yet exist? |
| Upsert | If found then update, otherwise insert? |
| Idempotency | Does retrying the same intent avoid producing duplicate effects? |
| Transaction | Does a group of changes commit/abort together within supported scope? |
| Consistency | How do clients/replicas observe ordering and freshness? |

An application may need several mechanisms at once. For instance, an Order is created uniquely via a unique key, stock is deducted via a conditional update, retried requests are recognized via an idempotency key, and related documents are written via transactions or workflows.

## 4. Lost Update: One Person's Change Gets Overwritten

Initial state:

~~~javascript
{
  _id: "product-101",
  name: "Keyboard",
  description: "First version",
  version: NumberLong("7")
}
~~~

Two users open the form:

~~~text
A reads version=7, edits name
B reads version=7, edits description
A saves full document from snapshot version 7
B saves full document from snapshot version 7
~~~

If B writes the old document with one new field, the `name` A just updated can be overwritten back. This is a **lost update**.

### How to Use Version

Each user must specify `expectedVersion=7` when writing. If A is accepted, version becomes 8. B still expects 7, so B's write does not apply; B must load the new version and decide how to merge.

CAS **detects the conflict**; it does not automatically know whether to keep A's or B's intent. Sometimes changes to independent fields can be merged automatically, but that must be explicitly defined in the domain.

## 5. MongoDB: CAS with ID and Version Filter

Suppose Product:

~~~javascript
db.products.insertOne({
  _id: "product-101",
  tenantId: "shop-17",
  name: "Keyboard",
  version: NumberLong("7"),
  updatedAt: ISODate("2026-11-14T08:00:00Z")
});
~~~

The client read version 7 and wants to rename it:

~~~javascript
const result = db.products.updateOne(
  {
    _id: "product-101",
    tenantId: "shop-17",
    version: NumberLong("7")
  },
  {
    $set: {
      name: "Mechanical keyboard"
    },
    $inc: {
      version: NumberLong("1")
    },
    $currentDate: {
      updatedAt: true
    }
  }
);

printjson({
  matchedCount: result.matchedCount,
  modifiedCount: result.modifiedCount
});
~~~

MongoDB provides **single-document** atomicity for supported updates. The `version=7` filter is evaluated during the update operation; if another request already incremented version, the stale request no longer matches.

### Interpreting the Result

- `matchedCount=1`: one document satisfied the condition.
- `matchedCount=0`: no document matched ID + tenant + expected version.
- `modifiedCount` indicates how many documents actually changed under command semantics; never blindly substitute it for `matchedCount` when detecting preconditions.

If an update only `$set`s a field to the value it already holds, it can match without any observed value change. In the pattern above, `$inc` on version ensures a matched update increments version by design.

### No Match Does Not Mean Nonexistent

`matchedCount=0` can happen because:

1. The document does not exist.
2. It was deleted.
3. Version changed.
4. Business state no longer satisfies another condition.
5. `tenantId` does not match or the caller lacks authorization.

The API layer may re-read **within authorized scope** to decide whether to return 404, 409, or 412. Keep in mind that the follow-up read is a new observation, not proof that the underlying cause hasn't changed further.

## 6. Optimistic Concurrency and Monotonic Versions

A common flow:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant DB as NoSQL

    A->>DB: Read product
    DB-->>A: version=7
    B->>DB: Read product
    DB-->>B: version=7
    A->>DB: Update WHERE version=7
    DB-->>A: matched=1, new version=8
    B->>DB: Update WHERE version=7
    DB-->>B: matched=0, conflict
    B->>DB: Reload current state
    DB-->>B: version=8
~~~

Optimistic means not holding a long lock from when a user opens a page until they click save. Instead, the server checks at write time.

A good version field should:

- Be initialized upon entity creation.
- Increment on every state change the contract aims to guard.
- Never allow clients to pick the new version themselves.
- Align BSON and Java types (`long`/`Long` when chosen).
- Never accidentally reset during imports, migrations, or upserts.
- Follow a policy for delete-and-recreate with the same ID.
- Never be mixed up with `schemaVersion`.

If any code path updates the document and forgets to increment version, CAS can miss stale data.

## 7. Why Using Only `updatedAt` Is Risky

Another CAS approach uses the timestamp from the previous read:

~~~javascript
{
  _id: "product-101",
  updatedAt: ISODate("2026-11-14T08:00:00Z")
}
~~~

However, timestamps can:

- Collide due to clock resolution.
- Be skewed across different machine clocks.
- Be left unchanged by some writer.
- Be preserved unchanged during data imports.
- Reflect business time rather than update ordering.
- Be supplied by untrusted clients.

A monotonically increasing version counter is usually far easier to verify. `updatedAt` remains useful for auditing and display, but is not a reliable concurrency token on its own.

## 8. CAS by Business State

An Order has status `PENDING`. It may only be confirmed while still in that status:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-101",
    tenantId: "shop-17",
    status: "PENDING"
  },
  {
    $set: {
      status: "CONFIRMED"
    },
    $currentDate: {
      confirmedAt: true
    }
  }
);
~~~

The `status=PENDING` condition expresses a **valid state transition**. It differs from version CAS: if status changed and later returned to PENDING, a value-only condition could still match.

Both can be combined:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-101",
    tenantId: "shop-17",
    status: "PENDING",
    version: NumberLong("4")
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: NumberLong("1") },
    $currentDate: { updatedAt: true }
  }
);
~~~

Status guards the domain condition; version guards the snapshot the client relied on.

## 9. The ABA Problem

Suppose:

~~~text
t0: status=PENDING, version=10
t1: status=PROCESSING, version=11
t2: status=PENDING, version=12
t3: Stale client holds state from t0
~~~

At t3, checking `status=PENDING` still passes. Yet the state went through another cycle. This is the **ABA problem**: A → B → A causes comparing only value A to miss intermediate history.

Adding filter `version=10` will not match because the version is now 12.

If a document is deleted and recreated with the same ID and its version resets, you need a generation/epoch or a no-ID-reuse policy, because a freshly created low version can make a stale operation appear valid in certain scenarios.

## 10. Existence Conditions and Insert-if-Absent

A common scenario: two requests both try to register username `NOVA` under tenant `shop-17`.

Dangerous pattern:

~~~javascript
const found = db.users.findOne({
  tenantId: "shop-17",
  usernameKey: "NOVA"
});

if (!found) {
  db.users.insertOne({
    _id: "user-101",
    tenantId: "shop-17",
    usernameKey: "NOVA"
  });
}
~~~

Both requests can receive `found=null` before either inserts.

### The Right Guardrail: Scoped Unique Constraint

~~~javascript
db.users.createIndex(
  {
    tenantId: 1,
    usernameKey: 1
  },
  {
    unique: true,
    name: "uq_users_tenant_username"
  }
);
~~~

A unique index prevents two documents from sharing the unique key within the index's enforcement scope. One request succeeds; the other receives a duplicate-key error that must be mapped to a business conflict.

**Pre-checks only help UX; they do not replace unique constraints**. In MongoDB sharded collections, creating/enforcing unique indexes is also constrained by the shard key and topology; always verify the actual configuration.

## 11. MongoDB: Creating a Claim Using a Unique `_id`

To claim a request ID:

~~~javascript
db.idempotencyRequests.insertOne({
  _id: "tenant-a#checkout-9001",
  state: "PROCESSING",
  payloadHash: "sha256-of-canonical-request",
  createdAt: ISODate("2026-11-14T09:00:00Z")
});
~~~

Another insert with the same `_id` hits a unique-key conflict under the document ID constraint. This is a useful primitive for **claim-if-absent**.

However, it does not by itself guarantee the entire checkout executes once. You must answer:

- If a request repeats with the same key, is the payload identical?
- How long is the claim held?
- What if the worker crashes after claiming but before creating the Order?
- What if the Order is created but the worker crashes before marking COMPLETED?
- Can retries safely take over an expired claim lease?
- Are the claim record and Order written atomically or via a compensating workflow?

A unique `_id` only protects claiming the item; **side-effect idempotency** still needs explicit design.

## 12. MongoDB: Upsert and `$setOnInsert`

Upsert means "update if present, insert if not found."

~~~javascript
db.settings.updateOne(
  {
    _id: "tenant-a#uiTheme"
  },
  {
    $setOnInsert: {
      tenantId: "tenant-a",
      theme: "LIGHT",
      createdAt: ISODate("2026-11-14T09:00:00Z")
    }
  },
  {
    upsert: true
  }
);
~~~

`$setOnInsert` applies only when the upsert creates a new document; it does not overwrite the theme of an existing document.

If the filter lacks a suitable unique constraint, concurrent upserts can create duplicate documents. Design **unique keys** to match the access pattern.

### Why CAS Should Not Blindly Enable Upsert

Document `_id="product-101", version=8` exists, yet the client calls:

~~~javascript
db.products.updateOne(
  {
    _id: "product-101",
    version: NumberLong("7")
  },
  {
    $set: { name: "Old name" }
  },
  {
    upsert: true
  }
);
~~~

The filter fails to match because version is 8. Upsert attempts to insert a new document with the same `_id` and throws a duplicate-key error. That differs from a normal CAS update returning `matchedCount=0`.

When the goal is "update document if version matches", use update **without upsert**. When the goal is "create if absent", use insert-if-absent/unique keys under a separate contract.

## 13. Missing, Null, and Existence Predicates

In MongoDB:

~~~javascript
{ _id: "a" }

{ _id: "b", ownerId: null }

{ _id: "c", ownerId: "user-1" }
~~~

These conditions behave differently:

~~~javascript
// Field does not exist
db.resources.find({
  ownerId: { $exists: false }
});

// Field exists, including null values
db.resources.find({
  ownerId: { $exists: true }
});

// Equality with null matches both null and missing fields
db.resources.find({
  ownerId: null
});

// Only BSON type null
db.resources.find({
  ownerId: { $type: "null" }
});
~~~

If a business rule states "claim only when ownerId does not exist", explicitly decide **whether null counts as having no owner**.

### Claiming a Field When It Is Missing

~~~javascript
db.resources.updateOne(
  {
    _id: "resource-101",
    ownerId: { $exists: false }
  },
  {
    $set: { ownerId: "user-1" }
  }
);
~~~

Two requests racing on the same document cannot both add the field when the condition is checked inside the atomic update.

However, two different documents both missing ownerId can both be updated. If the rule is "one username/resource has only one owner system-wide", you need a unique index or a **claim record** keyed uniquely on that resource.

## 14. Business States Should Have a State Machine

Order example:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED
    PENDING --> CANCELLED
    CONFIRMED --> FULFILLED
    CONFIRMED --> CANCELLED
    FULFILLED --> [*]
    CANCELLED --> [*]
~~~

Transitions in this diagram are example policies, not a universal workflow for every system.

A state-transition command should specify:

- Allowed from-states.
- Target to-state.
- Whether the caller has permission.
- Additional preconditions: payment, expiration, owner, version.
- Timestamp/audit recording.
- Retry behavior for stale or duplicate requests.
- Whether side effects exist.

If a precondition lives in another document, a single-document conditional update **does not automatically protect cross-document invariants**.

## 15. Conditional Decrement to Prevent Overselling

With stock `available=5` and a customer ordering 3:

~~~javascript
const r = db.inventory.updateOne(
  {
    _id: "shop-17#sku-KB-RED",
    available: { $gte: 3 }
  },
  {
    $inc: { available: -3 },
    $currentDate: { updatedAt: true }
  }
);

printjson({ matchedCount: r.matchedCount });
~~~

In a single MongoDB document, the condition `available>=3` and `$inc:-3` execute in the same atomic update per engine guarantees.

If two requests both order 3:

~~~text
Initial: available=5
Request A: matches >=3 -> succeeds; available=2
Request B: matches >=3 -> fails; available=2
~~~

Do not rely on a preceding `findOne` as your safety gate; the real check must live in **the write command itself**.

### What About `$inc` Without a Condition?

~~~javascript
db.inventory.updateOne(
  { _id: "shop-17#sku-KB-RED" },
  { $inc: { available: -3 } }
);
~~~

The decrement is atomic, yet it can drive available negative without a guarding predicate. **Atomicity does not replace business invariants.**

### Is an Extra Version Field Needed?

Version helps detect complex modifications, auditing, or stock resets. But the invariant "never deduct more than available" is expressed directly via the filter on available; version-based CAS does not replace the quantity check.

## 16. Accumulating Counters and Retries

A view counter:

~~~javascript
db.metrics.updateOne(
  { _id: "page-101" },
  { $inc: { views: 1 } }
);
~~~

Multiple `$inc` operations on the same document follow MongoDB's atomic update semantics; there is no lost update from app-level read–add–write.

However, if a client times out after the DB incremented and then retries, it can increment a second time. If each event must count **exactly once per business key**, you need appropriate idempotency, an event ledger, or a transaction.

Distinguish:

- **Atomic increment:** no additions lost under concurrent updates.
- **Exactly once per business event:** each intent produces no duplicate effect on retry.
- **Durability:** which fault models a confirmed increment survives.
- **Consistency of readers:** how fresh the counts seen by readers are.

Never conflate these four properties.

## 17. Balance Example: Local Invariants and Boundaries

A wallet storing balance in minor units:

~~~javascript
db.wallets.updateOne(
  {
    _id: "wallet-101",
    tenantId: "shop-17",
    balanceMinor: { $gte: NumberLong("50000") }
  },
  {
    $inc: {
      balanceMinor: NumberLong("-50000")
    }
  }
);
~~~

The condition prevents overdrawing **a single document**. Yet building a real financial system also requires:

- Idempotency per debit command.
- Ledger/audit trails with debit/credit entries.
- Currency and rounding rules.
- Authorization and spending limits.
- Transactions if ledger entries and balance must commit together.
- External payment reconciliation.
- Handling timeouts and unknown outcomes.

Never treat a single conditional decrement as a complete payment system design.

## 18. Idempotency Differs from CAS

CAS answers: **"At write time, is the state still what I expected?"**

Idempotency answers: **"Has this intent already been processed, so resending it creates no extra effect?"**

Request example:

~~~text
Idempotency-Key: tenant-a#checkout-9001
Payload: product=KB-RED, quantity=1
~~~

A record:

~~~javascript
{
  _id: "tenant-a#checkout-9001",
  requestHash: "hash-of-canonical-payload",
  status: "COMPLETED",
  orderId: "order-101"
}
~~~

When the client retries:

1. Same key and same payload → return the stored result.
2. Same key but different payload → report conflict.
3. Key absent → one worker may claim it.
4. Key in PROCESSING → wait or return in-progress status per contract.
5. Claim lease expired → need safe takeover and verification of any already committed side effects.

A unique claim does not automatically guarantee that Order, stock, and idempotency record committed atomically if they reside in separate documents or systems.

## 19. Timeout: Unknown Whether the Write Succeeded

A request can experience:

~~~text
Client -> DB: conditional write
DB: committed
Network: response lost
Client: timeout, outcome unknown
~~~

If retrying CAS with the old expected version, the second attempt can conflict. Yet a conflict **does not prove the first attempt was the one that succeeded**; another request could have changed the version.

If retrying an unconditional atomic increment, it can add or subtract a second time.

Required design:

- Stable operation/request ID.
- Queryable result or event/ledger record.
- Command-idempotent state transitions.
- Bounded retries with backoff and jitter.
- Reconciliation when outcomes are unknown.
- Never assume "definitely not written" just because a request timed out.

**CAS guards concurrent state contention; idempotency guards retries of the same intent.**

## 20. Conditional Delete

If deleting a draft only when verified by the user at version 8:

~~~javascript
db.drafts.deleteOne({
  _id: "draft-101",
  tenantId: "shop-17",
  version: NumberLong("8")
});
~~~

If `deletedCount=0`, it may have been deleted, changed version, or belonged to another tenant. You do not have to return a single generic error for every cause.

A conditional delete still faces the risk of **recreation with the same ID** if the system allows ID reuse. With event consumers and tombstones, versions/generations prevent a stale update from resurrecting a deleted resource.

## 21. TTL, Claim Leases, and Ownership

Example of a job claimed by a worker:

~~~javascript
{
  _id: "job-101",
  state: "RUNNING",
  ownerId: "worker-A",
  ownerEpoch: NumberLong("3"),
  leaseUntil: ISODate("2026-11-14T09:30:00Z")
}
~~~

If another worker needs to take over after lease expiration, the condition must verify owner/generation, current state, and time per the source's policy—never read the lease and write unconditionally.

Distinguish:

- **Lease:** duration a worker holds processing rights.
- **Idempotency window:** duration retries of the same request are recognized.
- **TTL cleanup:** physical removal of expired records.
- **Tombstone retention:** keeping markers to block stale events.
- **Backup retention:** historical recovery capability.

MongoDB TTL runs in a background thread; it does not guarantee a document disappears at the exact expiration timestamp. Business decision paths must still evaluate deadlines explicitly.

## 22. Mapping Results from Conditional Writes

| Outcome | Possible Cause | Handling |
|---|---|---|
| `matchedCount=1` | Write condition matched | Return applied result |
| `matchedCount=0` | Wrong version, status, tenant, or missing | Re-read in scope and classify |
| Duplicate key | Business key or ID already claimed | 409 or idempotent result per contract |
| Condition failed | Predicate no longer true | Conflict or domain outcome like SOLD_OUT |
| Timeout | Unknown whether committed | Look up operation ID / reconcile before retrying |
| Throttling | High load / temporary lack of capacity | Bounded retry with backoff |
| Validation error | Invalid data or condition type | 400/422 per API contract |
| Unauthorized | Caller lacks permission | 403 or existence-hiding policy |

**HTTP 409 Conflict** typically suits business/version conflicts; **412 Precondition Failed** suits APIs using `If-Match` per HTTP standards. Document the choice explicitly.

Never use `modifiedCount=0` to automatically infer "version conflict"; a valid update can match without changing any value when version is not incremented.

## 23. ETag and `If-Match`: CAS in HTTP APIs

A server returns:

~~~http
GET /products/product-101
ETag: "v7"
~~~

Client sends update:

~~~http
PATCH /products/product-101
If-Match: "v7"
Content-Type: application/json

{"name":"Mechanical keyboard"}
~~~

The server must translate the ETag into a state-bound precondition and perform CAS **in the database write command**, not via a read-check followed by a separate write.

On mismatch, return 412 per the HTTP contract. An ETag can be a hash or opaque token instead of a simple version number, provided semantics and matching rules are clearly defined.

Note when multiple API representations of one resource have distinct versions: define which representation the ETag binds to so stale updates are never accepted.

## 24. Java/Spring Data MongoDB: Conditional Update

A Java service using `MongoTemplate`:

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

public final class ProductUpdater {
    private final MongoTemplate mongoTemplate;

    public ProductUpdater(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    public boolean rename(
            String authenticatedTenantId,
            String productId,
            long expectedVersion,
            String newName) {

        Query query = new Query(
            Criteria.where("_id").is(productId)
                .and("tenantId").is(authenticatedTenantId)
                .and("version").is(expectedVersion)
        );

        Update update = new Update()
            .set("name", newName)
            .inc("version", 1)
            .currentDate("updatedAt");

        UpdateResult result = mongoTemplate.updateFirst(
            query,
            update,
            ProductDocument.class
        );

        return result.getMatchedCount() == 1;
    }
}
~~~

This snippet omits `ProductDocument`, validation, controller, and full error mapping. Production code must align BSON version types with Java types and ensure all code paths increment version.

### `@Version` Is a Tool, Not Magic

Spring Data MongoDB provides `@Version`-based optimistic locking on supported operations. It can automate version checks when saving entities.

However, you must understand:

- Which operations actually enforce optimistic locking.
- Whether bulk updates, direct updates, or custom pipelines use version automatically.
- Whether migrations and import jobs increment version.
- Which write concern confirms success/failure.
- Whether all writer services follow the same policy.

Never just add an annotation and assume all writes are protected.

## 25. DynamoDB: Insert-if-Absent with `ConditionExpression`

DynamoDB supports conditional writes in PutItem/UpdateItem/DeleteItem. For a table with a simple primary key `PK`:

~~~text
PutItem:
  Item:
    PK = "TENANT#shop-17#REQUEST#8001"
    state = "PROCESSING"

  ConditionExpression:
    attribute_not_exists(PK)
~~~

If an item with this key already exists, the operation is not applied and typically fails with `ConditionalCheckFailedException`.

For tables with both PK and SK, item existence is determined by the **full primary key**. Do not confuse "the partition has another item" with "an item with the same PK+SK already exists."

### Conditional Update with Version

Item:

~~~json
{
  "PK": "TENANT#shop-17",
  "SK": "PRODUCT#product-101",
  "name": "Keyboard",
  "version": 7
}
~~~

Illustrative UpdateItem expression:

~~~text
Key:
  PK = "TENANT#shop-17"
  SK = "PRODUCT#product-101"

UpdateExpression:
  SET #name = :newName, #ver = #ver + :one

ConditionExpression:
  #ver = :expectedVersion

ExpressionAttributeNames:
  #name = "name"
  #ver = "version"

Values:
  :newName = "Mechanical keyboard"
  :one = 1
  :expectedVersion = 7
~~~

The condition is evaluated inside the write operation per DynamoDB semantics. If version does not match, the update is not applied.

### Avoid Accidentally Creating an Item When Updating

With UpdateItem, if the key does not exist, certain expressions can create a new item under API semantics unless an existence condition is present. If business rules require **updating only an existing record**, add preconditions like `attribute_exists(PK)` (along with required key/field checks) rather than relying on the English word "Update".

## 26. DynamoDB: Deducting Stock Only When Sufficient

Conceptual command:

~~~text
Key:
  PK = "TENANT#shop-17"
  SK = "STOCK#KB-RED"

UpdateExpression:
  SET available = available - :qty

ConditionExpression:
  attribute_exists(PK) AND available >= :qty

Values:
  :qty = 3
~~~

The predicate `available >= :qty` must be inside the update command; never rely on a prior GetItem as the primary concurrency barrier.

An eventually consistent GetItem may read stale state in some modes, whereas the write condition enforces its own guarantees at the source. Distinguish read consistency from conditional write semantics.

### Global Tables

When using Global Tables or multi-region writes, never infer that a successful CAS in region A provides a global serializable invariant against concurrent updates in region B. You must inspect replication, conflict resolution, and transaction constraints for the mode/version in use.

## 27. DynamoDB Transactions When Invariants Span Multiple Items

If a checkout must:

1. Claim an idempotency key.
2. Deduct stock if sufficient.
3. Create an Order if the ID does not yet exist.

A conditional update on stock **does not automatically make two other items commit together**.

DynamoDB provides `TransactWriteItems` within service limits to group changes into a transaction. A design might specify:

~~~text
Update stock IF available >= qty
Put order IF attribute_not_exists(PK)
Put requestClaim IF attribute_not_exists(PK)
~~~

Verify transaction limits, schemas, regions, retries/throttling, keys, and actual consistency. External payment APIs do **not** participate in DynamoDB transactions directly; you still need outbox/saga and idempotency.

## 28. Cassandra: Lightweight Transactions (LWT)

Cassandra supports conditional writes via **Lightweight Transactions**, using an `IF` clause backed by a consensus protocol per Cassandra's design.

### Insert If Row Does Not Exist

~~~sql
CREATE TABLE user_names (
    tenant_id text,
    username_key text,
    user_id text,
    PRIMARY KEY ((tenant_id), username_key)
);
~~~

~~~sql
INSERT INTO user_names (
    tenant_id, username_key, user_id
)
VALUES (
    'shop-17', 'NOVA', 'user-101'
)
IF NOT EXISTS;
~~~

The LWT result reports whether the condition applied via a field like `[applied]`, along with metadata/values per the driver API.

### Version-Based CAS

~~~sql
CREATE TABLE product_state (
    tenant_id text,
    product_id text,
    name text,
    version bigint,
    PRIMARY KEY (tenant_id, product_id)
);
~~~

~~~sql
UPDATE product_state
SET name = 'Mechanical keyboard',
    version = 8
WHERE tenant_id = 'shop-17'
  AND product_id = 'product-101'
IF version = 7;
~~~

If version is no longer 7, the write is not applied. Verify exact CQL semantics and consistency/serial consistency levels in your real system.

### Trade-offs

LWT requires more coordination than standard writes, resulting in different latency, throughput, and contention characteristics. Avoid using LWT for every update just because it exists, especially on hot partitions.

Furthermore, `IF NOT EXISTS` guards existence **by the designed primary key**, not cluster-wide uniqueness of an arbitrary non-key field. Per-tenant unique usernames need a properly scoped claim key.

## 29. Redis: `WATCH`, `MULTI`, and `EXEC`

Redis supports optimistic concurrency with `WATCH`: monitor a key before starting a transaction; if the key changes before `EXEC` per Redis semantics, the transaction aborts.

Pseudocode example:

~~~text
WATCH inventory:KB-RED
available = GET inventory:KB-RED

if available < 3:
    UNWATCH
    return SOLD_OUT

MULTI
DECRBY inventory:KB-RED 3
EXEC

if EXEC aborted:
    retry with bounded backoff
else:
    return RESERVED
~~~

Important notes:

- `WATCH` and the transaction are bound to a single connection.
- Handle cases where EXEC does not commit.
- Redis persistence/failover carry their own guarantees for recently accepted writes.
- Do not use Redis CAS to promise cross-system transactions with MongoDB or external payments.
- Retrying after a timeout still risks double-deduction without idempotency.

## 30. Redis: Lua Scripts for Conditional Check and Deduction

When reading stock, checking, and deducting within the same Redis instance, a Lua script expresses it directly:

~~~lua
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local qty = tonumber(ARGV[1])

if qty == nil or qty <= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

if current < qty then
  return 0
end

redis.call("DECRBY", KEYS[1], qty)
return 1
~~~

Under Redis's script execution model, commands inside the script cannot be interleaved by other clients within the same execution context, enabling atomic check+decrement.

Still, you must:

- Keep script execution time short.
- Obey hash slot/key rules in Redis Cluster.
- Understand failover, replication, and persistence.
- Implement separate idempotency for retries.
- Enforce invariants in the **authoritative source database** if Redis is only a cache.

A Lua script in Redis does not make writes to another NoSQL database atomic.

## 31. Redis `SET NX`, Leases, and Fencing

A common lock claim:

~~~text
SET lock:resource-101 owner-token-7 NX PX 30000
~~~

- `NX`: create key only if absent.
- `PX 30000`: set 30-second TTL.
- Token identifies the lock holder.

However, a lease can expire while a worker is paused:

~~~text
t0 A acquires lock, TTL 30s
t1 A pauses due to GC/network
t2 lock expires
t3 B acquires new lock and starts writing
t4 A wakes up and keeps writing under the old lock
~~~

Both A and B can execute side effects if the write target does not check current ownership.

A solution when external resources need protection is a **monotonically increasing fencing token/epoch** validated at the write target. A direct conditional write at the source of truth can be simpler and safer than an external lock.

### Compare-and-Delete on Unlock

Worker A must not delete B's lock after A's lease expires. Lua can help:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
else
  return 0
end
~~~

The script deletes only if the token matches. Still, **compare-and-delete does not stop an expired worker from executing stale side effects**. Fencing or conditional checks at the destination remain essential when strong correctness is required.

## 32. Hot Documents and Contention

Optimistic CAS works well when conflicts are infrequent. If 10,000 requests per second update the same document:

- Many clients hold the same expected version.
- A few updates succeed while many conflict.
- Retries amplify load.
- P95/P99 latency spikes.
- The hot key/partition becomes a bottleneck.

Options to consider:

1. Use `$inc`/atomic operators when operations commute.
2. Use a single owner/queue to serialize commands per key.
3. Trim frequently updated fields out of large aggregates.
4. Partition counters if invariants allow, with an aggregation mechanism.
5. Bound retries and apply backoff with jitter.
6. Design APIs to let users resolve conflicts instead of blind retrying.
7. Measure contention per key, not only cluster-wide averages.

Sharded counters do not enforce a **global aggregate threshold** without coordination; never sacrifice invariants for throughput.

## 33. Retrying According to Business Semantics

Pseudocode:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    current = read(entityId)
    plannedChange = calculate(current, command)

    outcome = conditionalWrite(
        id=entityId,
        expectedVersion=current.version,
        change=plannedChange
    )

    if outcome == SUCCESS:
        return SUCCESS

    if outcome == CONFLICT:
        if command cannot be safely recomputed:
            return USER_CONFLICT
        backoffWithJitter()
        continue

    if outcome == UNKNOWN:
        return reconcileByOperationId()

return TOO_MUCH_CONTENTION
~~~

Not every conflict should auto-retry:

- **Renaming a Product:** another client edited it; let the user decide how to merge.
- **Deducting stock:** if out of stock, retrying endlessly creates no new inventory.
- **Confirming an Order:** if the Order is already CANCELLED, do not force the transition.
- **Atomic counter:** retries can work, but timeout idempotency must be guarded.
- **Acquiring a lease:** bound retries and track token/generation.

**Retrying until something succeeds is not the same as fulfilling the original request correctly.**

## 34. CAS at the Source, Yet Events/Projections Can Still Be Stale

The source Order document transitions:

~~~text
v10 PENDING
v11 CONFIRMED
v12 FULFILLED
~~~

If a search projection receives events in order:

~~~text
v12 then v11
~~~

and performs an unconditional upsert, the projection can regress to `CONFIRMED`.

Consumers should use **versioned conditional apply**:

~~~text
apply incoming event only if
incoming.sourceVersion > indexed.sourceVersion
~~~

Comparison and write must be atomic at the projection store; reading version first and writing later still races.

When deletes occur, you may need a **versioned tombstone** so stale update events do not recreate deleted documents.

CAS at the source protects the source; **it does not automatically protect asynchronous replicas**.

## 35. Single-Document CAS Does Not Protect Cross-Document Invariants

Suppose the rule: **at least one doctor on call**.

~~~javascript
{ _id: "doctor-A", onCall: true }
{ _id: "doctor-B", onCall: true }
~~~

Two independent business transactions:

~~~text
T1 reads that B is on call -> sets A off call
T2 reads that A is on call -> sets B off call

T1 CAS doctor-A onCall=false
T2 CAS doctor-B onCall=false
~~~

CAS on two separate documents can both succeed, leaving nobody on call. This is an example of **write skew / cross-document invariant failure**.

Possible solutions:

- Put all state needed to enforce the invariant into **one atomic aggregate**.
- Use transactions with suitable isolation/validation creating a real conflict point.
- Use a coordination record/claim updated conditionally.
- Designate a single owner deciding schedule changes.

Never assume any transaction automatically prevents all write skew; isolation levels and conflict detection vary by system.

## 36. Transactions Complement, Not Replace, CAS

A checkout may need to:

1. Claim request ID.
2. Conditionally deduct stock.
3. Create Order if absent.
4. Write an outbox event.

If these changes sit inside a database-supported transaction scope, they can commit or abort together. Still, you need:

- Conditional predicates matching business rules.
- Properly scoped unique keys.
- Idempotency when transaction outcomes are unknown.
- Retries for transaction conflicts.
- Auditing and monitoring.
- Workflows/sagas for side effects in external systems.

In particular, external payment APIs do **not** sit inside standard database transactions. Use outbox, idempotent commands, sagas, or reconciliation as needed—never assume a DB transaction covers the outside world.

## 37. Authorization and Tenant Isolation

A concurrency-safe CAS update can still be **security-unsafe** if clients can supply another tenant's ID.

MongoDB example:

~~~javascript
db.products.updateOne(
  {
    _id: "product-101",
    tenantId: authenticatedTenantId,
    version: expectedVersion
  },
  {
    $set: { name: newName },
    $inc: { version: NumberLong("1") }
  }
);
~~~

`authenticatedTenantId` must come from authenticated/authorized context, never directly from client input.

Beyond the tenant filter, the API must verify the caller/role's permission for the operation. Hard-to-guess IDs do not replace authorization.

On cross-tenant failures, responses must also follow policies that avoid leaking resource existence.

## 38. Conditional Updates and Stale Cache Data

Suppose authoritative inventory lives in MongoDB and Redis is only a cache:

~~~text
Redis.available -> 5 (stale)
MongoDB.available -> 2
~~~

If the app checks Redis to allow an order of 3 and then decrements MongoDB unconditionally, stock can go negative.

A better model:

~~~text
Client
   |
   v
Inventory source:
   UPDATE stock IF available >= 3
   |
   +-- SUCCESS -> commit / event
   |
   +-- FAILURE -> SOLD_OUT
                     |
                     v
             Cache/search update later
~~~

Caches accelerate reads, but **invariants must be decided at the authoritative data store**, or an owner explicitly designated by contract.

## 39. Essential Concurrency Tests

| Scenario | Expectation |
|---|---|
| Two clients with same expected version | At most one CAS with that version succeeds |
| Two inserts with same unique business key | No two valid documents share the key |
| Two requests buying 3 when stock is 5 | At most one reservation succeeds |
| Two PENDING → CONFIRMED transitions | No two effective transitions |
| Owner field missing vs null | Existence condition matches exact semantics |
| State A→B→A | Version CAS rejects stale snapshot A |
| Timeout after commit + retry | Side effect is not duplicated |
| Event v12 before v11 | Projection version does not regress |
| Delete v14, late update v13 | Document is not resurrected |
| Two-document invariant | Transaction/coordination genuinely protects it |
| High contention | Retries remain bounded |
| Cross-tenant ID | Other tenant's resource is untouched |

### Conceptual Inventory Test

Initial state:

~~~javascript
db.inventory.insertOne({
  _id: "stock-A",
  available: 5
});
~~~

Multiple workers run concurrently:

~~~javascript
db.inventory.updateOne(
  {
    _id: "stock-A",
    available: { $gte: 3 }
  },
  {
    $inc: { available: -3 }
  }
);
~~~

Expectation: one worker succeeds, subsequent workers fail to match; final stock is 2. The test must assert **each update's actual response**, not just final state, because an app might erroneously report success.

Never run write-generating concurrency tests against production collections.

## 40. Monitoring Contention and Conditional Failures

Suggested metrics:

- CAS conflict rate by resource/endpoint.
- Duplicate-key errors from creation races.
- ConditionalCheckFailed counts.
- Transitions rejected due to invalid source state.
- Retry counts and backoff durations.
- Unknown-outcome/timeouts.
- P95/P99 latency of conditional writes.
- Hot keys/partitions.
- Negative stock violations (expected 0).
- Business key duplicates (expected 0).
- Version drift between source and read models.
- Frequency of users needing to reload forms.

Conflicts are not always system bugs. A CAS conflict is the **right outcome** when preventing stale updates. Optimize when contention is excessive or UX suffers, rather than eliminating conflicts via unconditional overwrites.

## 41. Common Pitfalls

**"Each read/write is atomic, so read-check-write is atomic."** Multi-step sequences still race.

**"Adding a version field is enough."** You must enforce expected version in the write condition, and every writer updating state must increment version.

**"No match means not found."** It could be wrong version, changed status, or invalid tenant.

**"`modifiedCount=0` always means conflict."** It can match without changing values.

**"`upsert:true` works well for CAS."** It may attempt an insert when expected version mismatches, causing a duplicate-key error.

**"A pre-check `findOne` prevents duplicate creation."** Two requests can both read "not found".

**"MongoDB `field:null` only matches fields explicitly set to null."** Null equality can also match missing fields.

**"Atomic increments make retries safe automatically."** Post-commit timeouts can cause retries to double-apply.

**"A is currently still A so nothing changed."** ABA can happen; version/generation detects it.

**"Single-document conditional updates protect all documents."** Cross-document invariants need transactions, coordination, or aggregate redesign.

**"Cassandra LWT costs the same as regular writes."** LWT adds coordination and contention overhead.

**"A conditional write in one DynamoDB region protects all global regions concurrently."** Multi-region semantics must be verified.

**"A Redis lock TTL guarantees an expired worker stops writing."** Stale workers can resume past lease expiry; fencing/destination checks are required.

**"A successful CAS makes cache/search instantly fresh."** Projections can lag and receive out-of-order events.

**"Keep retrying CAS until it passes."** This can overwrite someone else's intent or overload the system.

## 42. Practice Exercises

### Exercise A — Lost Update

Product is at version 3; two requests read version 3 and send conditional updates concurrently.

**Question:** how many updates with expectedVersion=3 can advance the version to 4?

**Solution hint:** at most one within the appropriate atomic scope; the other conflicts.

### Exercise B — Inventory

5 left; two requests each order 3. Write an update avoiding overselling:

~~~javascript
db.inventory.updateOne(
  {
    _id: "stock-A",
    available: { $gte: 3 }
  },
  {
    $inc: { available: -3 }
  }
);
~~~

Why is `findOne` first and then `$set available=2` insufficient?

### Exercise C — Username Creation

Two requests simultaneously register `NOVA` in the same tenant. What guardrail is needed?

**Solution hint:** unique index `(tenantId, usernameKey)` or a properly scoped conditional claim; pre-checks only help UI.

### Exercise D — Null and Missing

A document has `ownerId:null`. Does filter `ownerId:{$exists:false}` match?

**Solution hint:** no, because the field exists even though its value is null.

### Exercise E — ABA

`PENDING(v4) → PROCESSING(v5) → PENDING(v6)`. A stale client holds v4. Does checking `status=PENDING` detect the history?

**Solution hint:** no; version CAS expecting 4 will fail against version 6.

### Exercise F — Upsert in the Wrong Context

Document `_id=x`, version=8; client filters `_id=x, version=7` with `upsert:true`.

**Solution hint:** it may try inserting a new document with the same ID and throw a duplicate-key error. Do not enable upsert on CAS updates meant only for existing records.

### Exercise G — Retry After Timeout

The DB successfully deducted 1 from stock, but the response was lost. The client resends an unconditional decrement of 1. Is it safe?

**Solution hint:** no, if one checkout may deduct only once. You need idempotency/operation records and reconciliation.

### Exercise H — Write Skew

Two doctors are on call; two requests update two different documents so both go off call. Is per-document CAS enough?

**Solution hint:** no; the "at least one person on call" invariant spans two documents and needs a transaction or serialization point.

### Exercise I — Redis Lease

A holds a 30s lock, pauses 40s, B acquires the lock after TTL expires. A wakes up. Why is fencing needed?

**Solution hint:** A can still write after losing the lock; the destination must reject stale tokens/epochs.

### Exercise J — DynamoDB Condition

GetItem returns an old version; the client then updates. Why is `ConditionExpression` needed on UpdateItem?

**Solution hint:** the read can be stale and race. The condition must be evaluated inside the atomic write.

### Exercise K — Cassandra LWT

Two requests both run `INSERT ... IF NOT EXISTS` on a username claim. How does this differ from find-before-insert?

**Solution hint:** condition and insert are coordinated via LWT on the key, eliminating the client-side read-check-write window.

### Exercise L — Out-of-Order Projection

The search index receives event v12 before v11. Does CAS at the source stop the projection from reverting to v11?

**Solution hint:** no; the indexer needs conditional apply by sourceVersion at the target store.

## 43. CAS / Conditional Write Design Checklist

Before shipping an API to production, answer:

1. **What is the invariant?** Non-negative, unique key, state transition, single owner?
2. **Where is the source of truth?** Which document/item/partition decides?
3. **What is the engine's atomic scope?** Single document, single item, single partition, or transaction?
4. **Which conditions can be verified at write time?** Status, version, available, existence?
5. **How are mismatches handled?** Conflict, SOLD_OUT, NotFound, or retry?
6. **What if a timeout occurs after commit?** Idempotency/operation ID and reconciliation?
7. **What if state cycles A→B→A?** Version/generation?
8. **What if a document is deleted and recreated?** Keys/generations/tombstones?
9. **What if multiple documents are involved?** Transactions, ownership, or coordination?
10. **What if multiple regions/shards are involved?** Are constraints scoped appropriately?
11. **What if caches/search are stale?** Is the check enforced at the source?
12. **What if a client guesses another tenant's ID?** Authorization and tenant scoping?
13. **What if contention is high?** Bounded retries, backoff, queues?
14. **What if events arrive out of order?** Conditional apply by sourceVersion?
15. **Are interleaving tests and metrics in place?** Measuring conflicts and invariant violations?

An update contract might read:

~~~yaml
operation: ReserveInventory
owner: InventoryService
source:
  collection: inventory
  key: "tenantId + skuKey"
precondition:
  field: available
  operator: greaterOrEqual
  value: requestedQuantity
mutation:
  available: "decrement by requestedQuantity"
atomicScope: singleInventoryDocument
outcomes:
  success: reserved
  conditionFailed: insufficientStock
idempotency:
  key: "tenantId + checkoutRequestId"
  outcomeStorage: required
security:
  tenantScope: authenticatedContext
  authorization: required
concurrency:
  strategy: atomicConditionalUpdate
  retry: boundedWithBackoff
multiDocument:
  orderCreation: "transaction or workflow"
  audit: "outbox or reconciled ledger"
monitoring:
  - conditionalConflicts
  - unknownWriteOutcomes
  - negativeStockViolations
~~~

This is a **contract template**, not YAML automatically executed by MongoDB/DynamoDB/Cassandra. Guarantees must be realized with real commands and configuration.

## 44. Conclusion

**Compare-and-set** checks an expected version/value against current state before writing. **Existence conditions** allow claiming a key only when unallocated. **Conditional updates** guard local invariants such as non-negative inventory, single-assignment ownership, or transitioning an Order only from `PENDING` to `CONFIRMED`.

The shared principle is that **the condition and the update must live in the same atomic operation within the scope supported by the data source**. A separate read followed by an unconditional write never removes races, even when each individual command is valid.

However, CAS does not solve every problem by itself. It does not replace unique constraints across multiple documents, retry idempotency, transactions for cross-resource invariants, or versioned synchronization for asynchronous projections.

> **Put conditions inside write operations; use unique constraints to stop duplicate allocations; use versions to catch stale state; use idempotency for retries; use transactions/workflows when invariants span multiple resources.**

Applied together, these five principles allow NoSQL systems to prevent lost updates, overselling, duplicate creation, and stale overwrites while retaining the performance of conditional updates.
