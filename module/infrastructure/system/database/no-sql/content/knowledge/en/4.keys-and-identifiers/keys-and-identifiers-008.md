# Handling Collisions, Uniqueness Checks, and Check-Then-Write Risks

## 1. Why must keys and identifiers be protected at write time?

In NoSQL databases, **keys** locate and access records; **identifiers** tell the system and business whether two pieces of data represent the same object. Even a minor flaw in key generation, identifier normalization, or concurrent writes can cause serious damage: creating two accounts with the same username, overwriting someone else's data, processing an order twice, or double-allocating the last unit of a scarce resource.

Consider a ticketing app. Only one seat remains. Two customers both see the status "available" and submit booking requests. If the code executes "check seat available → create booking," both requests can pass the check before either writes. The result can be **double-selling the seat**.

This problem is not unique to NoSQL. However, NoSQL engines vary sharply in primary keys, conditional writes, transactions, unique indexes, and consistency levels, so **you must design the right enforcement mechanism at the chosen storage layer**.

This lesson focuses on three capabilities:

1. **Identifying and handling collisions:** Distinguishing key collisions, duplicate business identifiers, and hash collisions.
2. **Enforcing uniqueness properly:** Defining uniqueness scope and applying constraints or atomic writes.
3. **Avoiding "check-then-write" risks:** Understanding concurrency races and using conditional operations, transactions, or appropriate coordination mechanisms.

One overarching rule: **the result of an earlier read cannot guarantee the validity of a subsequent write** whenever other actors are also allowed to write.

## 2. Distinguishing key types and uniqueness

### 2.1. Physical keys, business identifiers, and access keys

Common concepts:

| Concept | Meaning | Example | Risk to manage |
|---|---|---|---|
| Primary key / document ID | Identifies a record within a storage scope | orderId, document _id | Duplicate writes or overwrites using the same key |
| Business identifier | Value representing uniqueness per organizational rules | Login email, tax ID, external transaction code | Two records with different primary keys sharing one business identifier |
| Partition key | Determines how data is distributed or accessed | tenantId, accountId | Load skew on one partition; does not automatically enforce all uniqueness rules |
| Composite key | Multiple components jointly identifying a record | tenantId + username | Username may repeat in another tenant if scope permits |
| Idempotency key | Identifies the same **operation intent** across retries | requestId or idempotencyKey | Duplicate order creation or double payment on retry |
| Hash value | Fingerprint computed from input data | hash(content), hash(email) | Two distinct inputs can produce the exact same hash |

**A unique primary key does not mean every other field is unique.** Two documents can have different document IDs yet share the same `normalizedUsername`. Conversely, the same username may be valid across multiple tenants if uniqueness applies to `(tenantId, normalizedUsername)`.

### 2.2. Uniqueness scope must be stated explicitly

Before designing, always answer:

- Must a value be unique **system-wide**, **within a tenant**, **within a group**, or **within a time interval**?
- Is comparison sensitive to casing, whitespace, or Unicode equivalent forms?
- Are empty values or missing fields allowed to appear multiple times?
- Does the rule apply only to **active** records or also soft-deleted records?
- On rename, can the old identifier be reissued immediately or must it be held for a cooldown period?
- Is data written in **one region** or across multiple active regions concurrently?

An example rule far clearer than "Usernames cannot repeat" is:

> Within the same tenant, two active accounts must not share the same `normalizedUsername`. Usernames are compared under the agreed normalization policy, and create or rename operations must be checked at write time.

This rule can be expressed as a unique key **(tenantId, normalizedUsername)** over qualifying records. If business requires holding a deleted account's username for a period, add a reservation state or dedicated rule.

### 2.3. Identifier normalization is part of uniqueness

Suppose users enter:

~~~text
" Alice "
"alice"
"ALICE"
~~~

If business rules treat all three as the same username, the system should store:

~~~json
{
  "displayUsername": "Alice",
  "normalizedUsername": "alice"
}
~~~

**displayUsername** serves the UI; **normalizedUsername** serves uniqueness comparison. You may need Unicode normalization, trimming excess whitespace, or case folding per product policy.

Do not apply arbitrary normalization rules uniformly across all identifier types. For example, case sensitivity in email local-parts and treatment of dots or plus signs depend on address standards and mail providers. Merging emails using one provider's quirks can wrongly equate two legitimate addresses. Normalization policies must be explicitly designed and agreed upon with the business.

## 3. What is a collision? Three distinct scenarios

The word "collision" is used for several different problems. Failing to separate them leads to picking the wrong fix.

### 3.1. Key collision from ID generators or data ingestion

Two operations attempt to create two distinct entities with the same ID:

~~~text
Request A: create orderId = ORD-1008 for customer X
Request B: create orderId = ORD-1008 for customer Y
~~~

If the database provides an **insert-if-absent** operation, one request succeeds and the other is rejected. If the app uses **unconditional upsert or overwrite**, the later request may replace the earlier request's payload depending on engine semantics.

Therefore, for "create new" semantics, distinguish:

- **Insert/create with existence check:** Allows only new records.
- **Upsert:** Creates if absent, updates if present; unsuitable for every "create new" operation.
- **Conditional update:** Updates only if the record and state/version satisfy a predicate.
- **Unconditional replace:** Can overwrite existing data if the key already exists.

Never resolve business-key collisions by **silently mutating or appending suffixes to business codes** without a product rule, as that alters identifier meaning or breaks external links.

### 3.2. Hash collisions

A hash function maps input data into a finite value space:

~~~text
hash("input-A") -> 8432
hash("input-B") -> 8432
~~~

Two distinct inputs yielding the same output is a **hash collision**. Mathematically, it cannot be eliminated entirely whenever the input space exceeds the hash output space.

Distinguish:

1. **Bucket collisions in hash tables:** Multiple keys map to the same bucket. The data structure resolves this by comparing full keys and chaining or probing.
2. **Collisions when using a hash as an identifier:** If you keep only a truncated hash and treat it as an absolute ID, two distinct objects can merge by mistake.
3. **Intentional identical content:** Two records with identical payloads produce the same hash; this is not a collision between different payloads. In content-addressable storage, this signals deduplication, though verification policies still apply.

For example, an image service using a 32-bit hash as a unique ID risks two distinct images colliding and overwriting one another. Mitigate this by using a sufficiently large hash space, **comparing payloads or trusted fingerprints when proving identical content**, and handling already-existing keys instead of assuming "same hash = same object."

A well-distributed hash reduces bucket skew, yet **is not a business-level uniqueness constraint**. Conversely, cryptographic hashing does not solve two concurrent requests intentionally claiming the same username.

### 3.3. Duplicate business identifiers despite different technical IDs

~~~json
{"_id":"user-17","tenantId":"T1","normalizedUsername":"alice"}
{"_id":"user-93","tenantId":"T1","normalizedUsername":"alice"}
~~~

These two documents have distinct primary keys, so they satisfy a constraint on `_id`. Yet they **violate unique usernames within tenant T1**. Generating UUIDs for `_id` does nothing to prevent this bug.

You must enforce the constraint on the actual **business key** or execute an atomic write where **competing requests contend on the same key address**.

## 4. Collision probability in random ID generation

The larger the ID space and the more uniform the distribution, the lower the probability that two independent random generations yield the same ID. Still, "negligible probability" is not "mathematically impossible."

With **M** possible ID values and **n** independent uniform draws, the probability of at least one duplicate pair is approximated by the birthday-problem formula:

\[
P(\text{collision}) \approx 1 - \exp\left(-\frac{n(n-1)}{2M}\right).
\]

When \(\frac{n(n-1)}{2M}\) is very small, this further approximates to:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2M}.
\]

A standards-compliant random UUID version 4 has **122 random bits**, or roughly \(2^{122}\) possible values—an enormous space for most applications. Even so, systems still need write-time protection to handle collisions caused by buggy generators, data imports, misconfigurations, or rare events.

Not all ID types rely purely on randomness:

| ID generation method | Advantages | Risks or caveats |
|---|---|---|
| Random UUIDv4 | No central allocator required | Relies on entropy source; tiny non-zero collision probability |
| Time-prefixed UUID (e.g., UUIDv7) | Aids near-chronological sorting in many cases | Does not guarantee strict global order or uniqueness if generator has bugs |
| Centralized sequential counter | Easy to understand, single allocation point | Depends on allocator; can become a bottleneck |
| Timestamp + node ID + sequence ID | Distributed generation, roughly ordered | Duplicate node IDs, clock rollbacks, or sequence overflows can cause errors |
| Natural business key | Easy business lookup | Values can change, be reused, or follow complex comparison rules |
| Content hash | Useful for content equivalence or deduplication | Not absolute proof of identical content; must handle collisions |

Practical designs combine a **low-collision-probability ID generator** with **insert operations that reject duplicate keys**. The generator minimizes conflict frequency; the storage constraint protects correctness when a duplicate occurs.

## 5. How should uniqueness be checked?

Multiple mechanisms exist, yet actual guarantees depend directly on the **constraint scope** and **consistency model** of your NoSQL database.

### 5.1. Unique constraints or indexes

Some engines let you declare uniqueness across one or more fields. When a write violates it, the database rejects the write instead of leaving the app to discover it afterward.

Conceptual expression:

~~~text
UNIQUE (tenantId, normalizedUsername)
~~~

This states that for the same `tenantId`, two records cannot share the same `normalizedUsername` within the constraint's scope.

With **MongoDB**, creating a unique compound index:

~~~javascript
db.users.createIndex(
  { tenantId: 1, normalizedUsername: 1 },
  { unique: true, name: "uq_tenant_username" }
);
~~~

When two actors concurrently insert the same pair, the **unique index** enforces the rule within supported deployment scopes. One insert receives a duplicate-key error (typically error code `11000`); the application catches it and returns a meaningful response.

Example:

~~~javascript
try {
  await db.collection("users").insertOne({
    _id: "user-100",
    tenantId: "T1",
    normalizedUsername: "alice",
    displayUsername: "Alice"
  });
} catch (err) {
  if (err.code === 11000) {
    // Response: username is already in use in this tenant.
  } else {
    throw err;
  }
}
~~~

In production apps, `_id` must be freshly generated per request; on a duplicate-key error, inspect **which field or index collided** before returning a message, since the error could come from another key such as `_id`.

**Important nuances with unique indexes:**

- Creating a unique index **fails** if existing records already violate it; clean up existing data first.
- Missing fields or `null` values may behave unexpectedly depending on database and index type; define an explicit optional-field policy.
- String comparison depends on collation and normalization; a unique index does not automatically know `"ALICE"` equals `"alice"` in your business domain.
- In sharded data, enforcing uniqueness on fields excluding the shard key faces engine and topology constraints. Never assume a per-shard unique index implies cluster-wide uniqueness.
- If uniqueness applies only to a subset (such as active users), evaluate **partial unique indexes** where supported, and specify the exact filter condition.

Illustrative MongoDB **example of a narrower option**, enforcing uniqueness only when `normalizedUsername` is a string:

~~~javascript
db.users.createIndex(
  { tenantId: 1, normalizedUsername: 1 },
  {
    unique: true,
    partialFilterExpression: {
      normalizedUsername: { $type: "string" }
    }
  }
);
~~~

A partial index is not an automatic drop-in replacement for a standard unique index. It constrains **only documents matching the filter**, so verify alignment with business rules before using it.

### 5.2. Conditional writes (conditional write / compare-and-set)

Some NoSQL stores enforce uniqueness via "**create record only if key does not exist**," where condition evaluation and write occur as **one atomic operation within the supported scope**.

Conceptual example:

~~~text
CREATE key = "username#T1#alice"
ONLY IF key DOES NOT EXIST
~~~

If two requests try to write that exact key concurrently, one wins and the other fails with a condition-failed error. This guarantee differs fundamentally from calling `GET` and deciding to `PUT` in the application.

With **Amazon DynamoDB**, a simple example using `PutItem` and a condition on the partition key:

~~~javascript
// Example using AWS SDK for JavaScript v3
import { DynamoDBClient, PutItemCommand } from "@aws-sdk/client-dynamodb";

const client = new DynamoDBClient({});

await client.send(new PutItemCommand({
  TableName: "UniqueUsernameReservations",
  Item: {
    pk: { S: "USERNAME#T1#alice" },
    userId: { S: "user-100" }
  },
  ConditionExpression: "attribute_not_exists(pk)"
}));
~~~

Here, **pk** is the table's single primary key. The condition verifies that **an item at that exact target key address** does not exist. If the condition fails, DynamoDB returns a conditional-check failure error; the application handles it as a normal conflict.

If a table uses both **partition key and sort key**, default uniqueness applies to the **entire primary key**, not just the partition key. Username uniqueness must be modeled so competing requests target **one dedicated reservation item**, or coordinated via transactions.

With **Apache Cassandra**, a conditional insert reads:

~~~sql
INSERT INTO usernames_by_key (username_key, user_id)
VALUES ('T1#alice', 100)
IF NOT EXISTS;
~~~

This syntax uses a **lightweight transaction (LWT)** for conditional writes on the modeled key, subject to Cassandra's consistency capabilities and configuration. It costs significantly more than normal writes, so weigh it on high-throughput paths. Never assume `IF NOT EXISTS` automatically enforces uniqueness on a **non-key field** across all partitions.

### 5.3. Transactions when a rule spans multiple items

Suppose the app stores:

- **A username reservation item:** Key `USERNAME#T1#alice`.
- **A user profile:** Key `USER#user-100`.

If reserving the username succeeds while creating the profile fails, a username ends up locked without a valid account. If creating the profile succeeds first and reserving fails, a profile exists without a valid business identifier.

When business rules require **both to succeed or neither to apply**, use a **multi-item transaction** if supported by the engine, embedding the "username does not exist yet" condition directly in the transaction.

Pseudo-code example:

~~~text
transaction:
  put usernameReservation(
    key = "USERNAME#T1#alice",
    owner = "user-100"
  )
    IF_NOT_EXISTS

  put userProfile(
    key = "USER#user-100",
    username = "alice"
  )
    IF_NOT_EXISTS

commit atomically
~~~

Transactions preserve cross-record invariants where the database guarantees matching atomicity. Verify transaction limits, item caps, cross-region consistency, throughput, and error behaviors for your engine.

If the store lacks suitable transactions, either remodel storage so the invariant lives under **a single key**, or design a stateful compensation/reconciliation workflow. Two independent writes never become atomic merely by sitting next to each other in one function.

## 6. The "check-then-write" risk (check-then-write / TOCTOU)

### 6.1. Bugs arising from the gap between two steps

**Time-of-check to time-of-use (TOCTOU)** occurs when a condition holds true at check time yet ceases to hold by the time the action executes.

Suppose username "alice" does not exist yet:

| Time | Request A | Request B |
|---|---|---|
| t1 | Read: username "alice" does not exist | |
| t2 | | Read: username "alice" does not exist |
| t3 | Create user-100 / username "alice" | |
| t4 | | Create user-200 / username "alice" |
| Result | Both saw "does not exist" | Risk of two users sharing one name |

Buggy code pattern:

~~~javascript
async function registerUser(username) {
  const normalized = normalizeUsername(username);

  const existing = await users.findOne({
    normalizedUsername: normalized
  });

  if (existing) {
    throw new Error("Username already exists");
  }

  // Between findOne and insertOne, another request may have inserted the username.
  return users.insertOne({
    userId: makeUserId(),
    normalizedUsername: normalized
  });
}
~~~

Even if the read uses strong consistency, two requests can still both read **before either writes**. Strong reads reflect the latest committed state per engine guarantees; **they do not lock the future** or prevent another actor from writing right after the read.

### 6.2. Sequence diagram of two racing threads

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Find username "alice"
    DB-->>A: Does not exist
    B->>DB: Find username "alice"
    DB-->>B: Does not exist
    A->>DB: Insert user A, username "alice"
    DB-->>A: Success
    B->>DB: Insert user B, username "alice"
    DB-->>B: Success if no uniqueness guard exists
~~~

The diagram shows the bug when both inserts lack a constraint. With a unique index or an atomic conditional write on the right key, one write is rejected and the invariant holds.

### 6.3. Why application-layer checks are insufficient

The following techniques **provide zero uniqueness guarantees** under multiple processes:

- Hiding the submit button after a user clicks.
- Disabling the form in the browser.
- Pre-checking via a username-validation API.
- Reading multiple times to make sure the username is "still free."
- Using an in-memory mutex on **one instance** when multiple instances or workers exist.
- Checking a cache for "does not exist."
- Sleeping briefly before writing.

These may improve UX or cut unnecessary traffic, yet **correctness must rest on concurrency control spanning the full relevant write scope**.

### 6.4. Correct fix pattern: attempt write and handle conflict

With a unique index on `(tenantId, normalizedUsername)`:

~~~javascript
async function registerUser(db, tenantId, username) {
  const normalizedUsername = normalizeUsername(username);

  try {
    const result = await db.collection("users").insertOne({
      tenantId,
      normalizedUsername,
      displayUsername: username,
      createdAt: new Date()
    });

    return { userId: result.insertedId, created: true };
  } catch (error) {
    if (error.code === 11000) {
      // With multiple unique indexes, inspect which constraint collided before
      // mapping it to a "username already taken" message.
      throw new UsernameAlreadyTakenError();
    }
    throw error;
  }
}
~~~

Here, username uniqueness is protected by the **database index**. Showing "Username available" before submission is only a **best-effort preview**, never a guarantee for the later insert.

For stores without suitable unique indexes, route the business identifier to a **conditional-write key** or use the engine's transaction mechanism.

## 7. Related concurrency issues distinct from duplicate creation

### 7.1. Lost update: two requests modifying the same record

Current inventory is 5. Both actors read 5:

~~~text
A reads 5, sells 1 -> intends to write 4
B reads 5, sells 1 -> intends to write 4
After both writes, quantity is 4 instead of 3.
~~~

This is a **lost update**, not duplicate ID creation. Where supported, use atomic decrement operations or conditional updates on version/quantity.

Conceptual example:

~~~text
UPDATE stock
SET available = available - 1
ONLY IF available >= 1
~~~

Checking and updating must execute within **a single atomic operation at the proper scope**. Exact syntax varies by engine. If orders and inventory span separate records or services, coordinate both outcomes or design business recovery.

### 7.2. Optimistic concurrency: version comparison

Each record carries a **version** field:

~~~json
{
  "orderId": "ORD-1008",
  "status": "PENDING",
  "version": 7
}
~~~

The update request sends the version it read, writing only if version is still 7 while incrementing to 8:

~~~text
UPDATE order SET status = "PAID", version = 8
WHERE orderId = "ORD-1008" AND version = 7
~~~

If another request already bumped the version to 8, the conditional update fails and the app reloads current state to decide whether to retry or report conflict.

**Compare-and-set (CAS)** prevents blindly overwriting newer state; it differs from unique username constraints. The shared principle in both is **checking the condition inside the write operation itself**.

### 7.3. Write skew and invariants spanning multiple records

Suppose a policy states "every shift must have at least one employee on duty." Both A and B check and see the other is on duty; both A and B mark themselves off duty. Each updates **only their own record**, so per-record CAS succeeds on both—leaving the shift unstaffed.

This is a conflict over a **multi-record invariant**. Solving it requires transactions with appropriate isolation levels, or remodeling the invariant so it can be checked atomically at one coordination point. **Single-record atomicity does not protect multi-record rules.**

## 8. Designing unique keys in distributed NoSQL

### 8.1. "Unique" within what scope?

Each database offers different atomicity and consistency boundaries:

| Scope | Example | Question to ask |
|---|---|---|
| Single document/item | Create item if key is absent | Is conditional create atomic? |
| Single partition | Writes sharing one partition key | Are conditions coordinated at that partition? |
| Multiple items in one store | Create user profile and username reservation | Are multi-item transactions supported? |
| Multiple partitions/shards | Tenant-wide unique username | Does the constraint span every shard? |
| Multiple active regions | Same username registered in two regions | Does the system coordinate synchronously across regions? |
| Multiple services | Create user in Identity and Profile | Who owns the invariant, and how are rollbacks/reconciliation handled? |

**Never jump from "the database supports transactions" to "all multi-region writes are globally serializable."** Verify transaction boundaries, replication, conflict resolution, and latency for your actual technology.

### 8.2. Reservation key pattern for unique usernames

If a store supports conditional puts by key without arbitrary unique indexes, turn uniqueness into a dedicated key:

~~~text
PK = USERNAME#<tenantId>#<normalizedUsername>
value = { ownerUserId: <userId>, status: "RESERVED" }
~~~

Example:

~~~text
USERNAME#T1#alice -> ownerUserId = U100
USERNAME#T2#alice -> ownerUserId = U777
~~~

Both tenants can use the same username because their keys differ. Yet two requests in T1 for "alice" contend on **the exact same key**.

This pattern protects usernames only if **reservation creation is atomic and every write path goes through it**. If another service can insert profiles directly without claiming a reservation, the invariant breaks.

If reservations and user profiles live separately, coordinate atomicity via transactions or stateful workflows (e.g., `RESERVED → ACTIVE` with expiration, failure handling, and reconciliation). Never assume two separate writes always succeed together.

### 8.3. Multi-region and eventual consistency

Suppose Region A and Region B accept writes independently with asynchronous replication:

~~~text
Region A: does not see username "alice" -> creates user A
Region B: does not see username "alice" -> creates user B
After sync: business conflict surfaces.
~~~

If conditional uniqueness runs **only locally per region** without global coordination, both regions can accept the same identifier before replication completes. Some engines offer stronger multi-region options; others use last-writer-wins conflict resolution, risking silent overwrites.

Potential design approaches:

- **One home region for globally unique identifiers:** Route all allocations through one place, trading off latency and availability.
- **Dedicated allocation/registry service with consensus:** Stronger guarantees at the cost of an extra coordination component.
- **Partition the identifier space:** e.g., usernames unique per tenant, with each tenant assigned a single authoritative write owner.
- **Accept conflicts with reconciliation workflows:** Only viable when the business can tolerate concurrent creations; usually unsuitable for strict no-duplicate rules.

This is a product and architectural decision shaped by availability, latency, consistency, and conflict tolerance.

## 9. Idempotency: handling retried requests without extra side effects

Not every "duplicate" comes from two people picking the same username. In distributed systems, **the exact same valid request** may arrive multiple times due to dropped connections, timeouts, automatic retries, or redelivered events.

### 9.1. A timeout does not mean the operation failed

~~~text
Client -> Server: Create order
Server -> Database: Created ORD-1008 successfully
Server -> Client: Response lost on the network
Client: Times out, unsure whether creation succeeded
Client -> Server: Resends request
~~~

If the server creates a new order on retry, the customer may be double-charged or shipped twice. You need a caller-supplied **idempotency key** or a mechanism to recognize already-processed requests.

### 9.2. Operation identity vs. record identity

Distinguish:

- **orderId:** Identity of the created order.
- **idempotencyKey:** Identity of the retried *order-creation intent*.
- **request fingerprint:** Digest of critical request fields to catch the same `idempotencyKey` sent with a different payload.

Example interface:

~~~http
POST /orders
Idempotency-Key: req-9f8c
Content-Type: application/json

{"customerId":"C17","items":[{"sku":"P10","quantity":1}]}
~~~

The server can store a record:

~~~json
{
  "idempotencyKey": "req-9f8c",
  "customerId": "C17",
  "requestFingerprint": "hash-canonical-request",
  "status": "COMPLETED",
  "resultOrderId": "ORD-1008"
}
~~~

**Desired handling:**

1. The first request claims ownership of the key via an atomic write.
2. Subsequent requests with the same key and equivalent payload receive the stored result or an in-progress status per policy.
3. If the same key arrives with a different payload, return a conflict error instead of silently running a different action.
4. Provide recovery when a key is claimed but downstream execution fails midway.
5. Define retention TTL for idempotency keys based on business needs, with an explicit policy for late retries after expiration.

In a transactional store, write the idempotency record and create the order in the same transaction. If the action calls an external service like a payment gateway, a database transaction **does not automatically wrap** that network call. You need gateway-side idempotency, state tracking, outbox/inbox patterns, or reconciliation workflows.

### 9.3. Why "reading the idempotency key first" still fails

Broken pattern:

~~~text
IF idempotencyKey not found:
  chargeCard()
  save(idempotencyKey)
~~~

Two workers can both see the key missing and both call `chargeCard()`. You must **atomically claim the key before executing the action** and coordinate operation state. This is the exact same check-then-write bug in another disguise.

### 9.4. "At-least-once" delivery and "effectively-once" outcomes

An **at-least-once** event bus can deliver the same event multiple times. Consumers should use a **stable `eventId`**, deduplication, and conditional writes or transactions to prevent reapplying business side effects.

**Exactly-once delivery** (where advertised by a platform within specific boundaries) does not automatically ensure every external side effect runs once. Transaction boundaries, store scopes, and external network calls still require explicit handling.

## 10. Collisions from updating or reusing identifiers

### 10.1. Changing a username

Changing from "alice" to "alice2026" is **modifying a business key**, not merely editing a `displayName`:

1. Ensure the new `normalizedUsername` is not held by someone else.
2. Transfer username ownership atomically or via a stateful workflow.
3. Release or retain the old username per policy.
4. Handle active login sessions, public URLs, and downstream search/caches.

Retaining the old username for redirects or impersonation prevention is still a form of reservation. Releasing it immediately allows someone else to claim it while stale requests still reference the old name.

### 10.2. Soft delete and "unique among active records"

Suppose user A is soft-deleted:

~~~json
{"tenantId":"T1","normalizedUsername":"alice","deletedAt":"2026-11-01T10:00:00Z"}
~~~

If user B should be allowed to register "alice" later, a unique index covering **all** records will block it. You must decide:

- Keep uniqueness across all records so usernames are never reused.
- Enforce uniqueness only on active accounts via a **partial index** or matching reservation logic.
- Move the old username to a history/retired-identifier record under an explicit workflow.

Allowing email/username reuse affects auditing and account recovery flows. Reuse policy is therefore a business requirement, not just a technical optimization.

### 10.3. Importing legacy data and merging records

Importing 1,000,000 legacy accounts can uncover:

- Two users sharing a username because no prior unique constraint existed.
- Unnormalized letter casing.
- The same person appearing across multiple sources under different IDs.
- Reused source IDs, or composite keys omitting `tenantId`.

Never auto-merge records solely because two rows share a name or hash. Define matching rules, source precedence, audit history, and manual escalation for ambiguous cases.

During migration, maintain a mapping table:

| Source | Source ID | Canonical ID | Status |
|---|---|---|---|
| CRM | 41 | U100 | Reconciled |
| OldApp | A-77 | U100 | Verified same person |
| OldApp | A-78 | Undetermined | Needs conflict resolution |

Enable unique indexes or switch new writes onto the unified policy only after existing data satisfies the constraints.

## 11. Design examples by NoSQL database

The examples below illustrate **principles**. Exact syntax and capabilities depend on version, deployment mode, and configuration.

### 11.1. MongoDB: unique index instead of check-then-insert

A multi-tenant system allowing the same username across different tenants, but not within the same tenant:

~~~javascript
db.users.createIndex(
  { tenantId: 1, normalizedUsername: 1 },
  { unique: true }
);
~~~

The app may pre-check availability for early UI feedback, yet **the authoritative decision** rests on the insert/update outcome. If preserving an invariant requires touching multiple collections, evaluate transactions supported by your deployment.

In sharded clusters, carefully check **which unique indexes are permitted and what guarantees apply** under your shard key configuration. Never treat an unsharded test index as proof of global guarantees in a sharded topology.

### 11.2. DynamoDB: conditional put and sentinel items

If the table's primary key is `pk` and you want to protect usernames, use a reservation item:

~~~text
pk = USERNAME#T1#alice
ownerId = U100
~~~

`PutItem` with **`attribute_not_exists(pk)`** performs conditional creation. All requests competing for the same username must target the exact same `pk`. If you also need to write `USER#U100`, evaluate **`TransactWriteItems`** to protect invariants across related items within DynamoDB's supported limits.

Storing username in a non-key attribute across `USER#...` items and checking via `Query` before writing is insufficient to prevent duplicates under concurrency.

### 11.3. Cassandra: unique-key design and lightweight transactions

Cassandra organizes data by partition keys and clustering keys. Enforcing uniqueness on a **system-wide username** typically requires a table keyed directly by username:

~~~sql
CREATE TABLE username_registry (
    username_key text PRIMARY KEY,
    user_id uuid
);
~~~

Operation:

~~~sql
INSERT INTO username_registry (username_key, user_id)
VALUES ('T1#alice', 00000000-0000-0000-0000-000000000100)
IF NOT EXISTS;
~~~

If the statement returns `applied = false`, the username is already claimed. Clients must check the `applied` result. If user profiles live in another table, handle partial failures where one step succeeds and the other fails. Do not mistake a single-partition LWT for a multi-table, multi-partition transaction.

### 11.4. Redis: `SET NX` and scope boundaries

In Redis, the command:

~~~text
SET username:T1:alice U100 NX
~~~

sets the value only if the key does not exist when the command executes. It is atomic for that key on the executing instance. However, if user profiles live in another database, **`SET NX` and writing the profile** do not form a combined transaction.

If you attach a **TTL** to a reservation, the key can expire and be claimed again. That suits "holding a name briefly during signup," but fails long-term uniqueness if TTL expires while the account still exists. Also evaluate Redis persistence and failover under your configuration; never treat an ephemeral cache as the authoritative source of identity.

## 12. Safe registration flow from a business perspective

A username registration API can be structured as:

~~~mermaid
flowchart TD
    A["Receive account creation request"] --> B["Normalize and validate username format"]
    B --> C["Generate account ID and idempotency key if needed"]
    C --> D["Attempt atomic write with uniqueness constraint"]
    D --> E{"Write succeeded?"}
    E -->|Yes| F["Return ID and account creation result"]
    E -->|Duplicate identifier| G["Return appropriate conflict error"]
    E -->|Transient error| H["Handle safe retry and reconcile outcome"]
~~~

For UX, the API can still offer a "is username available?" check for live hints. At the final write path, **never skip the atomic guard**, even if the user was just told the name was available.

A reliable flow must also clarify:

- Can account creation requests be retried with the same idempotency key?
- If the client times out after the server commits, how is the original account returned?
- If a constraint fails on `_id` vs. `username`, how are responses distinguished?
- Is a transaction required between reservation and profile?
- Should transient errors retry with backoff, and can retries introduce side effects?
- Across multiple active regions, which mechanism truly governs global identifier uniqueness?

## 13. Handling conflicts and retries

### 13.1. Conflicts are predictable business outcomes

When two people register the same username, one must fail when duplicates are forbidden. Treat that failure as an **expected business conflict**, not always a system crash.

Example classification:

| Scenario | Application handling |
|---|---|
| Username already claimed | Inform user it is taken, suggest alternatives; return an appropriate conflict status |
| Random technical ID collided | Do not overwrite; regenerate a fresh ID and retry within explicit bounds |
| Conditional write failed due to version mismatch | Reload current state, decide whether to retry the update or report conflict |
| Client timed out, write outcome unknown | Use idempotency key or query by stable ID to verify state |
| Data store returned transient error | Retry with bounded backoff, separating retryable from non-retryable errors |
| Duplicate already-processed event | Do not reapply side effects; return/acknowledge processed state |

Never infinitely retry a unique violation caused by a username genuinely belonging to someone else. Nor should retries arbitrarily swap in a new ID when the intent is **replaying an operation that may have already succeeded**—that creates duplicates.

### 13.2. Unknown write outcome

In distributed systems, a timeout can occur:

1. Before the request reaches the database.
2. While the database is processing it.
3. After the database commits, before the response reaches the client.

Consequently, **a timeout never proves "not written."** For operations with significant side effects, make outcomes queryable via a stable ID or idempotency key.

A well-designed API returns the original result when a client retries the same operation, or an "in-progress" status so the client can poll—never creating another object on every click/retry.

### 13.3. Avoid leaking sensitive info in uniqueness errors

A signup API can inadvertently reveal whether a specific email is already registered. Craft conflict responses carefully with respect to security policy, account enumeration risk, and UX. Never return raw database errors exposing internal structure, index names, or unnecessary identifiers.

## 14. Reasoning framework for picking a solution

When handed a requirement like "prevent duplicates," walk through these steps:

**Step 1 – Define the invariant.** What must be unique? Order ID, username per tenant, external payment reference, or a seat in a screening?

**Step 2 – Identify sources of contention.** How many instances, workers, regions, and writers exist? Can anything write directly bypassing the main app?

**Step 3 – Put the condition at the write point.** Use a unique index, conditional put, CAS, or appropriately scoped transaction. If no suitable atomic primitive exists, remodel keys or data layout.

**Step 4 – Handle multi-record invariants.** If creating an account requires both profile creation and username reservation to succeed together, use transactions or a stateful compensation/reconciliation workflow.

**Step 5 – Protect retries.** Requests can repeat after timeouts; use idempotency keys to distinguish replaying one intent from creating a new intent.

**Step 6 – Handle conflicts meaningfully.** Report name conflicts when names are taken, reload on version mismatch, and retry only transient errors.

**Step 7 – Verify distributed scope.** Does uniqueness truly hold across all shards, regions, and write paths required by the business?

## 15. Practice exercises

### Exercise 1. Spot the race condition in account signup

Given pseudo-code:

~~~text
if not exists(username):
    userId = generateRandomId()
    insertUser(userId, username)
    return success
else:
    return duplicate
~~~

Suppose two concurrent requests register `"minh"` in the same tenant.

1. Describe an execution schedule where both return success.
2. Why don't distinct random `userId`s prevent duplicate usernames?
3. Propose protection using a unique compound index or an atomic reservation key.
4. When a duplicate error occurs, how should the application respond?

**Hint:** Both requests evaluate `exists` before either calls `insertUser`. Move the `(tenantId, normalizedUsername)` constraint into an atomic write-time enforcement mechanism. With a unique index, one write succeeds and the other is rejected.

### Exercise 2. Distinguish collision from retry

An order API encounters:

~~~text
Client sends requestId = X, server creates ORD-21 then response is lost.
Client resends requestId = X.
~~~

Questions:

1. Is this necessarily a random ID collision?
2. If the server generates a brand-new `orderId` on the second request, what goes wrong?
3. Propose a schema for the idempotency record and rules when payload changes while `requestId` stays the same.

**Hint:** This is the same intent being replayed. Store a record keyed by `requestId` containing request fingerprint, status, and resulting `orderId`; claiming `requestId` must be atomic.

### Exercise 3. Last seat in a screening

Screening S1 has seat A10. Two users select this seat simultaneously.

1. Design a unique key preventing double-booking: e.g., `SHOW#S1#SEAT#A10`.
2. Write pseudo-code for an atomic conditional reservation on that key.
3. If an external payment step is involved, how should unpaid holds, expirations, and late payment confirmations be handled?

**Hint:**

~~~text
CONDITIONAL_PUT(
  key = "SHOW#S1#SEAT#A10",
  state = "HELD",
  owner = requestId,
  expiresAt = holdDeadline,
  condition = "seat is available according to validated state"
)
~~~

This is a conceptual model, not universal syntax across every NoSQL database. If an expired hold key already exists, perform a conditional write checking **current state** to safely transfer ownership; never do `GET` followed by unconditional `DELETE`/`PUT`.

For external payments, tie payment outcomes to the exact reservation attempt using idempotency and refund/reconciliation rules for late arrivals. **Auto-deleting a key via TTL** alone does not cleanly solve in-flight payments.

### Exercise 4. Hash collisions

A team stores documents keyed by the first 6 hex characters of the content's SHA-256 hash:

~~~text
docKey = sha256(content).substring(0, 6)
~~~

1. How many possible values are in this key space?
2. How does collision risk grow as document count increases?
3. Why must you compare content or use a stronger mechanism when the key already exists?

**Hint:** Six hex characters represent \(16^6 = 2^{24}\) values. That space is far too small to treat collisions as impossible in a large store. When two distinct payloads share a truncated key, detect the conflict and resolve it instead of treating them as identical documents.

### Exercise 5. Redesigning keys for multi-tenancy

An app stored every user under key `username` with an insert-if-absent condition. After adopting SaaS, tenants T1 and T2 both want a user named `"admin"`.

1. How must the uniqueness rule change?
2. How should physical keys change if each tenant can use identical usernames?
3. Which query paths must be updated to prevent cross-tenant data leaks?

**Hint:** The invariant is uniqueness by `(tenantId, normalizedUsername)`. Include `tenantId` in keys or constraint definitions, and ensure every read, update, and authorization check binds to the verified tenant.

## 16. Mistakes to avoid

| Mistake | Consequence | Remedy |
|---|---|---|
| Using UUIDs and assuming usernames are automatically unique | Two distinct user IDs share the same username | Enforce a constraint on the business identifier too |
| Checking existence then inserting | Two concurrent requests pass the check together | Unique index or atomic conditional insert |
| Unconditional upsert for "create new" operations | Existing records get overwritten | Use insert-if-absent or purpose-built conditions |
| Checking uniqueness only in frontend or cache | Concurrent writes bypass the check | Enforce invariants at the authoritative write point |
| Using a short hash as an absolute ID | Distinct payloads merge together | Use adequate key space, collision checks, and resolution rules |
| Forgetting tenant scope | Rejects valid usernames or leaks data | Include `tenantId` in keys and queries |
| Treating strong reads as exclusive locks | Race condition remains between read and write | Put the condition inside the write operation itself |
| Using a TTL-backed Redis key to permanently reserve usernames | Name can be reclaimed upon expiration | Durable reservation policy and authoritative source of truth |
| Using single-item CAS to guard multi-item rules | Write skew or inconsistent state | Transactions, coordination point, or invariant redesign |
| Retrying every duplicate error with a new ID | Creates duplicate business records, hard to reconcile | Separate genuine conflicts from retried intents |
| Relying on local uniqueness to promise multi-region uniqueness | Conflicts surface post-replication | Verify global guarantees and choose an allocation point |
| Deleting a reservation on client disconnect without checking finished transactions | Reassigns identifier, loses state | Idempotency, lifecycle states, and reconciliation |

## 17. Conclusion

In NoSQL key and identifier design, **preventing duplicates** sits at the intersection of **business semantics**, **key scope**, **atomic write primitives**, and **distributed concurrency**.

- **ID/hash collisions** must be caught via duplicate-rejecting creation paths and resolution logic; never assume collisions are impossible.
- **Business uniqueness** must be specified precisely in terms of scope, normalization, status, and reuse rules.
- **Check-then-write** contains race conditions; reading "does not exist" does not guard the future. Use unique constraints, conditional creates, or transactions at the exact scope.
- **Multi-record and multi-region workflows** require verifying real guarantee boundaries, often needing a coordination point or stateful workflow.
- **Retries and redelivered events** must be handled with idempotency keys, durable outcome records, and unknown-outcome handling.

Only when every writer obeys the same write-time enforcement mechanism can the system reliably guarantee that "one identifier belongs to at most one owner" within the intended business scope.
