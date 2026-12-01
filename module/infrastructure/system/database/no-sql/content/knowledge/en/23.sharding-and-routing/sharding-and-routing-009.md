# Uniqueness Constraints and Transactions Across Multiple Shards in NoSQL

## 1. The Problem: Two Shards Both Check “Does Not Exist Yet”

An application lets each organization (*tenant*) register accounts by email. Business requirement:

> Within the same tenant, a normalized email address can belong to at most one active account.

The system stores user documents across multiple *shards* by `userId`:

```text
                            Application
                                 |
                           Shard router
                      +----------+----------+
                      |                     |
                      v                     v
                 Shard S1                Shard S2
                userId range A         userId range B

Request A: tenant=T1, email=an@example.test, userId=U101
Request B: tenant=T1, email=an@example.test, userId=U902
```

Two requests run concurrently:

```text
Request A                                  Request B
---------                                  ---------
Query all users by email -> none
                                           Query by email -> none
Insert U101 on S1 -> OK
                                           Insert U902 on S2 -> OK
```

Each shard performed its `insert` atomically. Yet the two shards now hold **two accounts with the same email**. The flaw is not in the individual insert, but in the fact that **the scope of the uniqueness constraint does not match the coordination scope of the operations**.

A similar problem appears with:

- Globally unique usernames across the entire system.
- Unique invoice numbers within a business unit.
- A seat sold to at most one order.
- A coupon code usable only once.
- Money transfers between accounts residing on two shards.
- Order status transitions paired with updating an ownership guard record on another shard.
- Transactions updating multiple documents that must commit all-or-nothing.

In the **Sharding and Routing** chapter, the central focus is identifying **who holds authority to decide whether a value exists or a transaction committed**, which shards hold related data, and which mechanisms uphold guarantees under **concurrent requests, timeouts, migrations, and failovers**.

## 2. Uniqueness Is a Scope-Wide Invariant, Not Just a Query

Suppose each account \(u\) has:

- `tenantId`: owning organization.
- `userId`: account identifier.
- `emailKey`: email key normalized per product policy.
- `state`: account state.

The invariant to preserve is:

\[
\forall u_1,u_2,\quad
\bigl(u_1.tenantId=u_2.tenantId
\land u_1.emailKey=u_2.emailKey
\land active(u_1)\land active(u_2)\bigr)
\Rightarrow u_1.userId=u_2.userId
\]

That is, **two distinct accounts must never simultaneously own the same active `emailKey` within the same tenant**.

### Uniqueness Scope Must Be Stated Explicitly

| Requirement | Logical Key That Must Be Unique |
|---|---|
| Username across the entire product | `usernameKey` |
| Email within each tenant | `(tenantId, emailKey)` |
| Order number within one store | `(storeId, orderNumber)` |
| Seat in a screening/event | `(showId, seatId)` for active holds/bookings |
| Single-use coupon per user | `(campaignId, userId)` or appropriate business key |
| Payment request idempotency | `(merchantId, requestId)` |

Never assume every constraint is **global**. If the product allows the same email across two tenants, making `emailKey` alone unique **rejects valid registrations**. Conversely, if usernames must be system-wide unique yet are checked only per shard, invalid duplicates slip through.

### “Unique While `ACTIVE`” Is Harder Than “Forever Unique”

If email uniqueness applies only to `ACTIVE` accounts, define:

- Does a `SUSPENDED` account still hold the email?
- How soon after `DELETED` can the email be re-registered?
- Does an unverified email reserve the address?
- When changing emails, when is ownership of the old email released?
- While a change is uncommitted or `PENDING`, is the email locked?

This is an **ownership state machine**, unsolvable by `SELECT ... LIMIT 1` alone.

## 3. Why Does the Shard Key Govern Uniqueness Enforcement?

A sharded system typically uses a routing function:

\[
shard = f(shardKey)
\]

Example:

```text
users shard key = userId

U101 -> S1
U902 -> S2
```

If the uniqueness constraint is `(tenantId, emailKey)`, two records sharing the same unique key **do not necessarily route to the same shard**.

### Ideal Condition for Local Uniqueness Checks

If every record sharing the **same unique key** routes to the **same authoritative storage unit**:

\[
sameUniqueKey(a,b)\Rightarrow sameOwner(a,b)
\]

then a unique index or conditional write on that owner rejects races with **a single local atomic operation**.

This does not require data to remain on one physical node forever. Shards can transfer owners during resharding, provided routing and ownership-transfer protocols guarantee **two owners never simultaneously accept the same key**.

### Why Adding a Unique Index per Shard Is Not Enough

```text
Shard S1: unique(emailKey)
  an@example.test -> U101

Shard S2: unique(emailKey)
  an@example.test -> U902
```

Neither index has duplicates **within its own shard**, yet the global invariant is broken. A sharded system needs one of:

1. Routing identical unique keys to the same shard/owner.
2. Using a **registry/guard** whose unique key is atomically protected.
3. Using a **global unique index/service** with strong guarantees and routing support.
4. Using distributed transactions or coordination strong enough to bind unique-key claims with source creation.

**Scanning all shards does not replace these mechanisms**, because another request can insert right after your scan finishes.

## 4. Common Mistake: Check-Then-Insert

A naive handler:

```javascript
// Race-prone pseudocode; never use as proof of uniqueness.
const existing = await users.findOne({
  tenantId,
  emailKey
});

if (existing) {
  throw new Error("EMAIL_EXISTS");
}

await users.insertOne({
  userId,
  tenantId,
  emailKey
});
```

Two concurrent requests can both read “does not exist”, then both insert.

```text
Time           Request A                     Request B
----           ---------                     ---------
T0             exists(email)=false
T1                                           exists(email)=false
T2             insert U101 -> OK
T3                                           insert U902 -> OK
T4             Same email has two owners
```

### Why Are “Strong Reads” Still Insufficient?

Even if `findOne` reads the latest committed value at read time, **checking then writing** remains **two separate operations**. After the read, another request can insert first.

A strong read does not turn:

```text
READ no owner
...
WRITE new owner
```

into an atomic compare-and-set.

To uphold the invariant, you need a **conditional insert, unique constraint, or properly scoped transaction/serializable coordination**. Reading repeatedly before inserting shrinks the race window in some workloads—it **never eliminates the race**.

### Why Is Application-Memory Locking Insufficient?

`synchronized` in the JVM serializes threads within **one process** only. With multiple application instances:

```text
App instance A: synchronized(email) -> locks only A's RAM
App instance B: synchronized(email) -> locks only B's RAM
```

Both can still write duplicates. Distributed locks help coordinate, yet if a lock expires, a process pauses, or the network drops, **without fencing/conditional writes at the source**, the old owner can still overwrite after the new owner starts.

## 5. Four Core Design Approaches

| Approach | How Invariant Is Enforced | Strengths | Trade-Offs |
|---|---|---|---|
| **A. Colocate by unique key** | Records competing on uniqueness route to the same shard | Cheap and simple when models fit | Shard key may create hot shards or hurt other queries |
| **B. Unique registry/guard** | Separate key represents ownership via conditional create | Fits when source docs shard by another ID | Must keep registry and source consistent |
| **C. Cross-shard transaction** | Commit multiple shards as one transaction where supported | Atomicity across related writes | Coordination, latency, locks/conflicts, complex failover |
| **D. Workflow/escrow/pre-allocation** | Partition quotas or maintain valid state machines | Fits flows unable to use distributed ACID | Eventual steps, compensations, explicit `PENDING` states |

No single approach fits every workload. For unique usernames, a registry can be simpler than multi-shard transactions. For transferring funds between accounts, a username guard won't suffice: you need financial **atomicity/isolation and ledgers**.

## 6. Approach A: Colocate Constrained Data on the Same Shard

Suppose tenants are moderate in size and emails must be unique **within each tenant**:

```text
Shard key = tenantId
Unique key = (tenantId, emailKey)

Tenant T1 users -> same logical partition/owner
  (T1, an@example.test) -> U101
  (T1, binh@example.test) -> U102

Tenant T2 users -> different partition
  (T2, an@example.test) -> U901   (valid)
```

In systems supporting unique indexes aligned with the shard key (such as MongoDB within supported scopes), uniqueness can be enforced at `tenantId`'s owner.

### Pros

- Related records can be checked/updated within the same routing scope.
- Less scatter-gather for per-tenant queries.
- Often avoids needing a cross-shard coordinator.
- Clearer boundaries for recovery, quotas, and ownership.

### Costs

- A giant tenant can create a **hot shard**, since all its operations hit one slice.
- Poor load balance when tenant sizes vary wildly.
- Lookups by `userId` may need secondary routing or key lookups.
- If the shard key later adds `userId` to scale large tenants, email uniqueness can no longer rely on per-shard local uniqueness.

**Picking a shard key for a strict constraint can clash with load-balancing goals.** Resolve this trade-off before data scales up.

### Check “Colocation” Against Real APIs

Never assume sharing a prefix in an application key colocates onto one physical shard in every engine. With hash partitioning or compound shard keys, verify the engine's **full shard key, partitioning rules, and unique-index constraints**.

## 7. Approach B: Unique Registry / Guard Item on the Protected Key

When user documents must shard by `userId`, create an auxiliary table or collection acting as an **email ownership registry**.

```text
                       Register email
                           |
                           v
              +----------------------------+
              | Unique registry            |
              | key=(tenantId,emailKey)    |
              | ownerUserId=U101           |
              +-------------+--------------+
                            |
                after successful claim
                            |
                            v
                   +----------------+
                   | Users by ID    |
                   | userId=U101    |
                   +----------------+
```

A registry entry:

```json
{
  "_id": "email:T1:an@example.test",
  "tenantId": "T1",
  "emailKey": "an@example.test",
  "ownerUserId": "U101",
  "requestId": "signup-R101",
  "state": "RESERVED",
  "generation": 1
}
```

**Correctness condition:** for each `(tenantId, emailKey)`, at most **one claim creation succeeds**; it must be guarded where every competing request hits the same owner or uses a scope-wide conditional insert.

### A Registry Need Not Sit on a Single Node

The unique registry can shard **by the unique key itself**:

\[
registryShard = hash(tenantId,emailKey)
\]

All requests contesting the same email still reach the **same registry shard**, while different emails spread out. This is a major advantage over a single-node global guard table.

### Winning a Claim Does Not Mean the User Document Exists Yet

Without a shared transaction:

```text
1. Acquire unique claim  -> OK
2. Create user document  -> CRASH
```

Now the email is **reserved**, yet the user document does not exist. This intermediate state must be handled.

Two paths:

- If the engine supports transactions spanning both records, **write guard and user in one transaction**.
- Otherwise, model a **`RESERVED → ACTIVE` workflow** with retries and reconciliation; never claim both appear atomically.

A durable registry prevents **dual owners**, yet does not automatically prevent **orphaned claims**. Full sync requires recovery logic.

## 8. Non-Transactional Registry: State Machine and Idempotency

A hypothetical business protocol:

```text
             Conditional Create Guard
             UNIQUE(T1, emailKey)
                       |
               +-------+-------+
               |               |
          CLAIM WON        CLAIM EXISTS
               |               |
               v               v
          state=RESERVED    SAME requestId?
               |               |
               v            Yes: resume
      Create user with ID       No: conflict
      and stable requestId
               |
               v
      Mark guard ACTIVE if
      owner/request/generation matches
               |
               v
            SUCCESS
```

### Define Exact States Returned by the API

| Guard State | Meaning | What Can the API Do? |
|---|---|---|
| Absent | Email unclaimed | Attempt conditional claim |
| `RESERVED` | A request has started claiming | Retry if same request; others get conflict/pending |
| `ACTIVE` | Confirmed user exists | Return valid owner or conflict |
| `RELEASING` | Email change/deletion in progress | Block new claims until safe |
| `TOMBSTONE` | Deletion/owner-change history | Guard against replays/old owners |

Not every system needs these exact five states; this illustrates the pattern. State transitions must be protected by **conditional updates on owner/`requestId`/generation**.

### Crashes at Different Steps

| Crash Point | Possible Remaining State | Recovery Path |
|---|---|---|
| Before claim | No guard | Retry acquire |
| After claim, before user insert | Guard `RESERVED` | Retry user creation with stable ID |
| After user insert, before `ACTIVE` | Guard `RESERVED` + user exists | Verify owner/request, then mark `ACTIVE` |
| After `ACTIVE`, before response | Both exist | Retry returns same result by `requestId` |
| During email change/delete | Old/new guards and source out of sync | Reconciliation + conditional state transition |

**Never delete a guard blindly on timeout.** User creation may have succeeded before the ACK dropped; deleting the claim lets someone else take the same email while the first user still exists.

### Leases Alone Are Not Permanent Locks

If using an expiration on `RESERVED` to avoid permanent locks, address:

```text
Request A claims email, worker pauses
Lease expires
Request B claims same email, succeeds
Worker A wakes up, continues creating user
```

You need **fencing tokens/generations** where the user store rejects stale Request A, or an atomic transaction. **A TTL auto-deleting guards does not guarantee uniqueness.**

## 9. Approach C: Distributed Transactions Across Shards

A transaction may need to mutate data on two shards:

```text
Transaction T: Transfer 100 units

Shard S1                        Shard S2
--------                        --------
Account A = A - 100             Account B = B + 100
```

Running sequentially:

```text
1. Debit A on S1 -> COMMIT
2. Crash
3. Credit B on S2 -> never ran
```

breaks the conservation invariant. This is **cross-shard atomicity**, beyond uniqueness alone.

### Atomicity Must Be a Concrete Guarantee

For a transaction \(T\) consisting of mutations \(w_1,w_2,\ldots,w_n\), the goal is typically:

\[
commit(T)\Rightarrow \bigwedge_{i=1}^n visibleCommitted(w_i)
\]

and:

\[
abort(T)\Rightarrow \neg visibleCommitted(w_i)\quad\text{for all }i
\]

These express conceptual atomicity. In real implementations, transaction visibility also depends on **isolation/snapshots** and recovery. Atomicity does not mean readers on every replica immediately see the new state, nor does it guarantee serializability.

### Prerequisites for Cross-Shard Transactions

1. The engine actually supports transactions across the required **multi-shard/partition scope**.
2. Deployment, topology, and version meet prerequisites.
3. All operations run within the **same transaction/session/coordination context**.
4. Read/write concerns, commit semantics, and retries are used properly.
5. Required invariants can be locked/checked under the transaction's isolation level.
6. Runbooks exist for transaction timeouts and ambiguous commit outcomes.

You cannot wrap `BEGIN TRANSACTION` from one database around Redis, Kafka, and a payment API and expect a cross-service ACID transaction.

## 10. Two-Phase Commit (2PC) Conceptually

One way to coordinate participants is **two-phase commit**:

```text
                  Transaction Coordinator
                     /               \
                    v                 v
                Shard S1           Shard S2

Phase 1 — PREPARE:
  Coordinator -> S1: prepare T
  Coordinator -> S2: prepare T
  S1 -> Coordinator: prepared
  S2 -> Coordinator: prepared

Phase 2 — COMMIT/ABORT:
  Coordinator decides and logs decision durably
  Coordinator -> S1: COMMIT T
  Coordinator -> S2: COMMIT T
  Participants apply decision and finish
```

**This is a generic protocol diagram**, not a complete description of MongoDB's or any other NoSQL engine's internals.

### Why Is `PREPARE` Needed?

If the coordinator decided to commit before confirming all shards can do so, one shard could fail and leave a half-committed transaction.

Prepare lets each shard promise it **can uphold the joint decision**, via engine locking/logging.

### Costs and Difficult Cases

- Extra network round trips.
- Coordinator and participants must persist decisions for recovery.
- Participants may hold locks/resources while awaiting the decision.
- Prolonged failovers or partitions can leave transactions **blocked/in-doubt**.
- Commit may succeed while the client response is lost.
- Multi-shard transactions expand failure domains and contention.

2PC solves **atomic commit** within supported scopes; it does not automatically provide serializable isolation, global uniqueness, or rollback of external email/payment providers.

## 11. Atomicity, Isolation, and Uniqueness Are Three Different Questions

### Atomicity

“Debit A and credit B either both commit or both abort.”

### Isolation

“Can two concurrent transactions observe intermediate states or cause write skew / lost updates?”

### Uniqueness

“Can two distinct records ever own the same business key?”

A distributed transaction with atomicity yet weaker-than-serializable isolation can still violate **check-then-insert** invariants without a unique constraint or serializable predicate locking.

Example of two transactions:

```text
T1: READ no email; INSERT U101
T2: READ no email; INSERT U902
```

If each transaction writes only its own document on a different shard, they may have **no direct write-write conflict**; under some isolation models, both commit. Transactions do not automatically turn “no email exists across any shard” into a global unique constraint.

**Solution:** enforce the unique key at one authority via conditional insert/unique index, or use isolation/locking that truly guards the predicate per contract.

### Snapshot Isolation Is Not Always Serializable

Reading a consistent snapshot then updating one key does not make every concurrent schedule equivalent to a serial schedule. Workloads can suffer **write skew**.

When invariants require uniqueness or non-overselling, verify **the invariant itself**, rather than trusting a marketing bullet saying “supports transactions”.

## 12. MongoDB: Unique Indexes on Sharded Collections

MongoDB provides relevant primitives:

- Single-document atomic updates.
- Unique indexes with specific rules on **sharded collections**.
- Distributed transactions on supported deployments, with coordination cost.
- Write concerns, read concerns, sessions, and commit rules.

### 12.1. Shard Key and Unique Index Must Be Compatible

On MongoDB sharded collections, unique indexes follow strict rules; **typically, a unique index must contain the full shard key as a prefix** of the index key (or fall under documented exceptions in that specific version).

Example sharded by:

```javascript
// Illustrative example: requires a sharded cluster and proper privileges.
sh.shardCollection("shop.users", { tenantId: 1 });
```

A suitable index to protect per-tenant email uniqueness:

```javascript
db.users.createIndex(
  { tenantId: 1, emailKey: 1 },
  { unique: true }
);
```

Two documents with the same `tenantId=T1` and `emailKey=an@example.test` are rejected; that same email can still exist validly under `T2`.

### 12.2. Unsuitable Design Example

If the collection is sharded by:

```javascript
{ tenantId: 1, userId: 1 }
```

then a unique index:

```javascript
{ tenantId: 1, emailKey: 1 }
```

**does not contain the full compound shard key as its prefix**, so you cannot rely on this index alone to enforce per-tenant email uniqueness on a sharded collection. Change the shard key, use a registry, or apply another version-appropriate guard.

### 12.3. `_id` Is Not Always Globally Unique Across Shards

In sharded collections where `_id` is not the shard key, read MongoDB's exact documentation on `_id` uniqueness enforcement. **Never assume per-shard `_id` uniqueness is automatically global** under every sharding layout.

If `_id` does not route to a single owner, enforce uniqueness at the application/authority level or pick an aligned shard key.

### 12.4. Hashed Shard Keys and Unique Constraints

MongoDB places restrictions on **hashed indexes** and unique indexes. Do not assume you can create arbitrary hashed unique indexes globally. When hashing for distribution while enforcing uniqueness, distinguish:

- MongoDB's native hashed shard key/index.
- An application-computed `emailHash` stored as a regular field.
- Compound unique indexes and sharded-collection rules.

If hashing emails yourself, relying solely on the hash without checking collisions/canonical keys risks **false conflicts**; even rare collisions must be accounted for in design. Usually you define a canonical key explicitly and guard it in an authority.

### 12.5. Unique Indexes Are Not Magic If Not Yet Built

If duplicates already exist in a collection, creating a unique index fails or is blocked depending on deployment mechanics. Clean up duplicates and migrate under control. Never assume “we'll add the index later” while APIs keep inserting duplicates.

**Key takeaway:** a unique index enforces only the scope the engine explicitly guarantees; sharding limits, collations, null/missing fields, partial/sparse indexes, and versions all matter.

## 13. MongoDB: Distributed Transactions When Multiple Shards Must Commit Together

Example transaction mutating two accounts:

```javascript
// Node.js MongoDB driver — illustrates operations within one session.
async function transfer(db, client, fromId, toId, amount) {
  const accounts = db.collection("accounts");
  const session = client.startSession();

  try {
    await session.withTransaction(async () => {
      const debit = await accounts.updateOne(
        { _id: fromId, balance: { $gte: amount } },
        { $inc: { balance: -amount } },
        { session }
      );

      if (debit.matchedCount !== 1) {
        throw new Error("INSUFFICIENT_BALANCE_OR_NOT_FOUND");
      }

      const credit = await accounts.updateOne(
        { _id: toId },
        { $inc: { balance: amount } },
        { session }
      );

      if (credit.matchedCount !== 1) {
        throw new Error("DESTINATION_NOT_FOUND");
      }
    }, {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    });
  } finally {
    await session.endSession();
  }
}
```

In deployments supporting cross-shard transactions, MongoDB coordinates participants to decide commit. Remember this is a **pattern illustration**, not a complete money-transfer service.

### Critical Limitations of This Example

1. `amount` must be an integer minor unit or proper decimal type, validated `amount > 0`; avoid floats for currency.
2. `fromId` and `toId` must be distinct and authorized for the caller.
3. Persist a **transferId / idempotency ledger** for client retries, otherwise the same transfer could execute twice despite each transaction being atomic.
4. On lost commit responses, **never assume the transaction aborted**. Drivers handle transient errors/unknown commit results; applications must still verify idempotency.
5. Two updates in one transaction are atomic within the engine; they do **not** atomically cover external payment gateways or message brokers.
6. Accounting systems should use immutable ledger entries, transaction IDs, reconciliation, and audits rather than mutable balance increments alone.
7. Cross-shard transactions carry latency and resource/time limits; read docs for your exact MongoDB version, topology, and options.

### Uniqueness Still Needs Explicit Design

Even when transferring with transactions, if business rules require a unique email across shards, use a **properly scoped unique index or ownership guard**—never assume transactions create global predicate locks across all shards.

## 14. DynamoDB: Conditional Writes + Unique Guard Items

DynamoDB identifies items by primary key; **a GSI is not a general unique index over attribute values**. To enforce per-tenant email uniqueness, maintain a **guard item** keyed by the email.

Single-table example:

```text
Users table:

PK="USER#U101"
  type="USER", tenantId="T1", emailKey="an@example.test"

PK="UNIQUE#EMAIL#T1#an@example.test"
  type="EMAIL_CLAIM", ownerUserId="U101", tenantId="T1"
```

Two requests with the same email must write to the **exact same guard key**. `attribute_not_exists(PK)` on the guard lets at most one request win that key under API guarantees.

### 14.1. Guard and User Need a Transaction When Committed Together

A low-level `TransactWriteItems` example assuming a table with **partition key `PK` only**:

```json
{
  "TransactItems": [
    {
      "Put": {
        "TableName": "Users",
        "Item": {
          "PK": { "S": "USER#U101" },
          "type": { "S": "USER" },
          "tenantId": { "S": "T1" },
          "emailKey": { "S": "an@example.test" }
        },
        "ConditionExpression": "attribute_not_exists(PK)"
      }
    },
    {
      "Put": {
        "TableName": "Users",
        "Item": {
          "PK": { "S": "UNIQUE#EMAIL#T1#an@example.test" },
          "type": { "S": "EMAIL_CLAIM" },
          "ownerUserId": { "S": "U101" }
        },
        "ConditionExpression": "attribute_not_exists(PK)"
      }
    }
  ],
  "ClientRequestToken": "signup-T1-request-R101"
}
```

This is an **illustrative request payload**, omitting credentials and SDK invocation code. Both items have **different PKs**, written together in a service-supported transaction. Check API docs for `ClientRequestToken` idempotency semantics, validity windows, and payload matching rules; **never** treat that token as permanent deduplication across days.

### 14.2. Conditions for Using This Pattern

- Every account-creation path must go through the guard; any import job bypassing it breaks the invariant.
- Canonicalize `emailKey` identically across all writers before building the guard key.
- On email changes or user deletions, update old/new guards and the user via transactions or a proper state machine.
- Service transactions have API, item-count, size, region/account, and version limits; check current docs.
- Transactions do not span external payment providers, Redis, Kafka, or cross-region replication semantics.
- If multiple regions accept independent writes, **a transaction in Region A does not guarantee global uniqueness across all regions**. Account for Global Tables modes and authority architecture.

### 14.3. Why Querying a GSI Before Inserting Fails

```text
Query EmailGSI("an@example.test") -> empty
Put USER#U101 -> success
```

Two requests can both see empty, because **check-then-put** is non-atomic. GSIs also lag; regardless of API read consistency, a query plus a `Put` is not a transaction guard. **The guard key + conditional insert is where contention is arbitrated.**

## 15. Cassandra/ScyllaDB: Primary Keys and Per-Partition Lightweight Transactions

In Cassandra, data distributes by **partition key**, and clustering columns order rows inside a partition. A `PRIMARY KEY` identifies a row within its partition, without enforcing arbitrary global uniqueness on other attributes across different partitions.

Example storing users by ID:

```sql
CREATE TABLE users_by_id (
    user_id text PRIMARY KEY,
    tenant_id text,
    email_key text,
    display_name text
);
```

Two distinct `user_id`s can share the same `email_key` unless the application adds protection.

### 15.1. Guard Table Partitioned by the Unique Key

```sql
CREATE TABLE email_claims (
    tenant_id text,
    email_key text,
    owner_user_id text,
    request_id text,
    state text,
    PRIMARY KEY ((tenant_id, email_key))
);
```

Each `(tenant_id, email_key)` is its own partition key. Use a lightweight transaction:

```sql
INSERT INTO email_claims (
    tenant_id, email_key, owner_user_id, request_id, state
) VALUES (
    'T1', 'an@example.test', 'U101', 'signup-R101', 'RESERVED'
)
IF NOT EXISTS;
```

The application must inspect `[applied]`:

```text
[applied] = true  -> claim succeeded
[applied] = false -> claim already exists; inspect owner/request per contract
```

LWTs have specific coordination/serial consistency semantics per partition and version, costing more than normal writes.

### 15.2. LWT Guard and `users_by_id` Are Not Automatically One Transaction

```text
LWT email_claims -> claim OK
INSERT users_by_id -> crash
```

These remain **two separate partitions/write paths**. An LWT on the guard does not fold the `users_by_id` insert into an atomic transaction. Use a `RESERVED`/`ACTIVE` state machine with retries and reconciliation, or pick an engine design offering cross-partition atomicity.

### 15.3. CQL `BATCH` Is Not a General SQL Transaction

`BEGIN BATCH ... APPLY BATCH` in Cassandra has specific semantics for grouping mutations and logging, yet **does not provide general multi-partition isolation/serializability like an RDBMS transaction**. Never use batches as a shortcut for global uniqueness.

Do not confuse **batch atomicity within supported scope** with “serializable check-then-insert across shards”.

### 15.4. Limitations to Note

- LWTs and serial consistency incur network/latency cost.
- Conditional operations have explicit scoping and syntax rules; consult your Cassandra/ScyllaDB version docs.
- Cross-DC quorum latency and failure modes affect availability.
- Guard tables can develop hot partitions if keys skew heavily.
- Tombstones, TTLs, repairs, and clock semantics require careful release/cleanup design.

## 16. Redis and Distributed Locks: Aid Coordination, Do Not Complete Uniqueness

Redis supports atomic single-key/instance operations such as:

```redis
SET claim:email:T1:an@example.test U101 NX PX 30000
```

Conceptually: set the key if absent with a 30-second TTL. This **can act as a temporary reservation/coordination lock**, yet is not a durable global unique registry across failovers, expirations, and storage crashes.

### Race When a Lease Expires

```text
T0 Worker A acquires email lock, 30s lease
T1 A pauses for 45s
T2 Lease expires
T3 Worker B acquires lock, creates user U902
T4 Worker A resumes, creates user U101
```

If writes to the MongoDB/DynamoDB source **do not verify ownership/fencing tokens**, both users get created.

A distributed lock reduces contention, yet **never replaces unique constraints or conditional writes at the authoritative data store**.

### Redis Cluster and Multiple Keys

Multi-key operations, scripts, and transactions face hash-slot and version constraints in Redis Cluster. Never assume `MULTI/EXEC` or a Lua script atomically updates keys on different shards.

For durable per-tenant uniqueness, place decision authority in a datastore/protocol with fitting guarantees rather than relying solely on a TTL cache key.

## 17. Search Indexes Are Not Uniqueness Authorities

A search index or `users_by_email` table populated via CDC/outbox serves:

```text
find users where emailKey = "an@example.test"
```

Yet if updated asynchronously:

```text
Source: email already claimed by U101
Search projector: hasn't received event yet
Search query: empty
Client B: creates U902 because search returned empty
```

the application writes duplicates.

**Search/index projections are lookup paths, not uniqueness arbiters**, unless that system itself is designed as the authoritative unique-key store with atomic conditional creates on the write path.

### Scatter–Gather Queries Do Not Make Check-Then-Insert Atomic

Even if querying all shards returns accurate results at `T0`, another writer can insert right afterward:

```text
Time T0: scatter READ -> none
Time T1: writer A INSERTS email on S1
Time T2: writer B INSERTS email on S2
```

Turning a check into write authority requires **locks/guards/transactions/predicate serialization** respected by every writer.

## 18. Canonicalizing Unique Keys: A Business Problem, Not Just Indexing

For emails, how `emailKey` is computed must be **precisely defined**. For instance, a product may treat certain case differences or Unicode forms as equivalent per policy.

```text
User input: "An@Example.Test"
Product canonicalization policy -> "an@example.test"
Guard key -> (T1, "an@example.test")
```

### Never Normalize Emails Arbitrarily

Lowercasing the local-part of an email does not always match every provider's technical rules; dots, plus signs, Unicode, and internationalized domains also carry distinct semantics. **Never blindly apply “strip dots” or “drop everything after `+`” across all domains** unless explicitly defined by business policy.

Only once the product settles on a **canonicalization contract** and validates it should every writer run the exact same function to derive `emailKey`.

### Canonicalization Algorithm Versioning

Changing policies:

```text
canonicalization v1: key K1
canonicalization v2: key K2
```

can expose collisions among existing accounts. Plan controlled migrations, dual validation, or transitional guards. Never simply deploy new app code assuming old unique indexes enforce the new rule.

### Null/Missing Values and Partial Uniqueness

Some systems support unique indexes over nullable/partial/sparse fields with specific rules. If many users lack emails, decide:

- Are they excluded from uniqueness?
- When moving from null to an email, who grants the claim?
- Does the unique index permit multiple null/missing entries under your chosen config?

Never assume identical semantics across MongoDB, DynamoDB, and Cassandra; check each engine's index rules.

## 19. Transferring Email Ownership: Harder Than Creation

Suppose `U101` owns `emailOld` and wants to change to `emailNew`.

### With Transactions Spanning Related Records

If supported within one transaction:

```text
BEGIN TRANSACTION
    Acquire guard(emailNew) if absent
    Update user U101 emailOld -> emailNew with expectedVersion
    Release guard(emailOld) only if owner=U101
COMMIT
```

If any step fails its condition, abort the transaction and preserve the prior state.

### Without Transactions

Use a workflow:

```text
1. Reserve emailNew for U101, requestId=R1
2. Update user U101 with expectedVersion and R1
3. Mark emailNew ACTIVE
4. Release emailOld if it still belongs to U101
5. Reconcile any interrupted step
```

**Order and API states must be explicit:** if step 2 succeeds yet step 4 lags, `U101` temporarily holds both old and new claims. That preserves uniqueness while **holding the old email longer**. This is a liveness/cleanup trade-off; never “fix” it by releasing the old email before confirming the source no longer uses it.

### Concurrent Renames

If `U101` concurrently sends:

```text
R1: emailOld -> emailA
R2: emailOld -> emailB
```

use CAS/versioning on the user, stable request IDs, and guard ownership so only one transition succeeds. The losing request releases its claim **only after verifying it is unneeded and was not committed**.

## 20. Deletes, Soft-Deletes, and Reusing Unique Keys

An email is re-registered after an old account is deleted. Rules must define:

1. Does a *soft-deleted* account still hold the email?
2. Is there a cooldown window before reuse?
3. For how long can stale events replay?
4. Does the system need ownership audit history?
5. Can stale sessions or tokens still mutate anything?

### Tombstones and Generations

Guard example:

```json
{
  "_id": "email:T1:an@example.test",
  "ownerUserId": "U101",
  "generation": 5,
  "state": "RELEASED",
  "releasedAt": "2026-11-14T09:30:00Z"
}
```

If the email is re-granted to `U902`, increment `generation`. A stale worker from generation 5 must never complete an update on generation 6 just because it holds an old request.

Conditions like:

```text
WHERE guard.generation = expectedGeneration
  AND guard.ownerUserId = expectedOwner
```

must execute **atomically at the authority**, not checked in RAM before writing.

### TTLs Can Break Invariants

If an `ACTIVE` guard expires via TTL while the user still exists, someone else can claim that email. Use TTLs only when product rules truly allow claims to expire and pair them with **stale-writer protection** such as explicit leases/fencing and conditional source updates.

**Deletions and stale event replays** must carry versioning/tombstones so deleted accounts are not resurrected in read models.

## 21. Shard Migration and Resharding: Ownership Must Transfer Safely

During rebalancing, a shard-key range or partition moves from `S1` to `S2`:

```text
Before migration:
    uniqueKey K -> shard S1

During migration:
    copying records, routing metadata changes

After migration:
    uniqueKey K -> shard S2
```

If an old router still hits `S1` while a new router hits `S2` and **both allow claiming `K` independently**, the invariant breaks.

### Rules to Uphold

- Only one valid owner for a unique key per **epoch/generation**.
- Requests sent to the old owner redirect, reject, or forward via a safe transfer protocol.
- In-flight transactions/claims finish or drain cleanly.
- Unique indexes/guards remain enforced throughout migration.
- Retries from stale routers must not bypass checks.
- Reconcile duplicates and ownership after cutover.

In systems with native balancers/resharding, rely on the **engine's official rules** and router/metadata management; never DIY “copy then delete old shard” for strictly constrained data.

### Fencing by Epoch

General pattern:

```text
S1 owns K at epoch=11
S2 receives ownership at epoch=12

S1 write with epoch=11 -> rejected after transfer
S2 write with epoch=12 -> allowed
```

Fencing must be enforced at the data store or authoritative coordinator. Logging epochs without checking them on writes protects nothing.

## 22. Uniqueness Across Different Data Types

### 22.1. System-Wide Usernames

A registry sharded by `usernameKey` fits well. User records shard by `userId` for profile lookups; transactions or workflows keep registry and user aligned.

### 22.2. Per-Organization Invoice Numbers

If `(tenantId, invoiceNo)` is unique, assign invoice-number issuance to a per-tenant authority or scoped allocator. Never rely on `MAX(invoiceNo) + 1` concurrently across shards.

If invoices also require gapless sequences, that is a **harder invariant than uniqueness**: aborted transactions create gaps in sequence generators, so confirm real legal/business requirements rather than accidentally imposing “gapless”.

### 22.3. One Show, One Seat

Route by `(showId, seatId)` to the seat's authority. Conditionally update `AVAILABLE` to `HELD` or use a granting transaction. Never confirm bookings from a cached availability count.

### 22.4. Single-Use Coupons

Key redemptions by `(campaignId, userId)` with a conditional claim. If the campaign has a 10,000-use cap, you also need a **global quota**; per-user uniqueness alone does not cap total usage.

### 22.5. Payment Idempotency

`(merchantId, idempotencyKey)` must be unique, yet this constraint alone **does not guarantee** an external payment provider charges only once if called twice. Sync side effects to the provider using stable keys and reconciliation.

**Each problem carries a distinct invariant**; a bare unique index cannot solve all of them.

## 23. Multi-Key Transactions vs. Sagas

### Strong Transactions

A system supporting distributed transactions commits multiple records atomically:

```text
T: reserve seat + create reservation document + update ledger
COMMIT all or ABORT all
```

Provided every resource lives inside the engine's supported transaction scope.

### Sagas / Workflows

When inventory lives in Service A, payments in Service B, and shipping in Service C:

```text
Reserve inventory -> Charge payment -> Schedule shipment
         |                 |                    |
         v                 v                    v
    Local commit       Local commit         Local commit
```

There is no shared ACID transaction. A saga coordinates steps and **compensations**:

```text
Charge failed -> Release inventory
Shipping failed after charge -> Refund/manual review
```

A refund is a **new transaction**, not erasing charge history. Sagas guide workflows to valid eventual states, yet **do not automatically enforce a global uniqueness invariant at every instant**.

If “only one user owns an email” must hold at account creation, use a strong guard/authority; sagas do not replace atomic claims.

## 24. Durability and Quorums Affect Post-Failover Outcomes

A guard/unique index may look airtight during normal operation, yet ask:

```text
T0 Node A accepts guard K, ACK
T1 Replica B has not received guard K yet
T2 Node A goes down
T3 Replica B is elected leader
T4 Another request tries to claim K
```

If the initial ACK used weak durability and that write rolls back, guard `K` vanishes after failover. `B` lets another request claim it even though the app already returned “registration succeeded”.

Combine:

- **Uniqueness primitives** truly atomic in scope.
- **Write ACKs/durability** matching promises returned to clients.
- **Read consistency** matching claim-status queries.
- **Failover protocols** preserving committed history per promised mode.
- **Idempotency** for timeouts and lost ACKs.

Quorum intersection overlaps replica sets under fitting assumptions, yet is not a **global unique constraint**. If two shards own different users without a shared guard, each shard can still commit a duplicate business key even when both use majorities.

## 25. Unknown Commit Results and Safe Retries

A very common failure:

```text
Client -> DB: create U101 + claim email
DB: transaction COMMITTED
Network: response dropped
Client: timeout, outcome unknown
```

The client must never assume failure and generate a fresh user ID:

```text
Retry with U902, new requestId -> conflicts or creates duplicate side effects
```

### Idempotency Design

Pick a stable `requestId` for **one logical business request**:

```json
{
  "requestId": "signup-T1-R101",
  "tenantId": "T1",
  "userId": "U101",
  "emailKey": "an@example.test"
}
```

After a timeout:

1. Retry with the **exact same `requestId` and matching valid payload**.
2. If the transaction committed, read back the ledger/guard/user to confirm.
3. If a claim exists for the **same `requestId`/owner**, return that result or resume.
4. If a claim belongs to a different request, handle conflict per contract.
5. If verification fails due to lost quorum, return explicit `UNKNOWN`/`PENDING`, **never issuing a new promise**.

### Do Not Trust Short-Lived Tokens Blindly

Some APIs offer transaction idempotency tokens with **finite validity windows**. If retries can span days, keep a durable ledger/`requestId` store rather than assuming SDK tokens deduplicate forever.

### HTTP Responses Must Distinguish States

| Business Response | Meaning |
|---|---|
| `CREATED` | User and unique-key ownership committed per contract |
| `CONFLICT` | Unique key already belongs to another request |
| `PENDING` | Workflow accepted but not yet completed/verified |
| `UNAVAILABLE` | Cannot decide safely right now |
| `UNKNOWN` | Outcome of prior attempt could not be verified |

Never return `CREATED` solely because an email claim is `RESERVED` before the user exists if the API promises an active account.

## 26. Constraint Indexes vs. Search Indexes Play Different Roles

An application often needs two paths:

```text
              WRITE (authoritative)
Client ------------------------------> Unique authority
                                     conditional claim
                                          |
                                     create user
                                          |
                                    outbox / CDC
                                          |
                                          v
                                      Search index
                                          ^
Client ------ SEARCH / FILTER ------------+
```

The unique authority decides **who owns the email**. The search index makes **looking up** by email or name fast.

If search lags, a newly created user may not appear in search yet. Yet the system **must never accept duplicates** just because search missed it; all writes check the authority.

### Rebuilding Search Must Not Recreate Ownership

If the search index is lost, projectors rebuild from the source. Never “recreate guards” from old search data without verifying authoritative state, as search may hold stale or deleted entries.

**Read projections** and **identity constraints** must have a clear single source of truth.

## 27. Detailed Failure Modes and Recovery

| Incident | Risk | Needed Mechanism |
|---|---|---|
| Two requests for same email on two shards | Duplicates under check-then-insert | Unique owner/guard/constraint |
| Registry claim wins, user insert fails | Orphaned `RESERVED` claim | Retries/reconciliation/state machine |
| User insert wins, `ACTIVE` update times out | Ambiguous state | Idempotency and ownership verification |
| Transaction commits, ACK drops | Retries duplicate side effects | Request ledger, safe commit retries |
| Lease expires, paused worker wakes up | Stale worker creates user | Generation fencing / conditional source writes |
| Primary rolls back un-durable guard write | Lost client-promised ownership | Proper write concern/durability |
| Stale shard-router metadata | Writes hit wrong owner | Protocol redirects/fencing/epochs |
| Resharding intersects transaction | Conflicts/timeouts/tricky retries | Engine-supported migration, safe retries |
| Stale GSI/search | False “not found” | Never use GSI/search as guard |
| Concurrent email rename in two places | Two new guards, inconsistent source | CAS versions + conditional cleanup |
| Guard purged early by TTL | Email hijacked | Protect `ACTIVE` claims, state machines |
| Late delete event arrives | Projection resurrects data | Tombstones + version guards |
| Slow cross-shard transactions | Locks/timeouts, lower throughput | Colocation, smaller scope, tuning |
| Independent multi-region writes | Two authorities grant same key | Home region/quorum or domain conflict policy |

This is why sound designs pair **write-path duplicate prevention with post-failure recovery**, not happy-path transactions alone.

## 28. Multi-Region and Independent Regions

Suppose Regions A and B:

```text
Region A: email guard K does not exist
Region B: email guard K does not exist

Network partition between regions

Client A -> claim K at A -> ACK
Client B -> claim K at B -> ACK
```

If both regions grant `K` independently, two claims exist before replication converges.

### Common Solutions Considered

1. **Home region/owner per key:** all claims for `K` go to one authority; if unreachable, do not confirm.
2. **Strong cross-region coordination:** commit only after meeting uniqueness guarantees, trading off latency/availability.
3. **Pre-allocation:** for divisible resources, use per-region escrow/quotas; unsuitable for one unique username given to two people.
4. **Allow conflicts and compensate:** works only if business treats initial claims as provisional—**never call it instant uniqueness**.

### CAP in This Problem

When regions cannot communicate, you cannot simultaneously let **every region independently confirm the same unique key** and preserve “at most one valid owner” across all histories. One region must wait/reject or shift responses to `PENDING`.

Avoid slapping blanket CP/AP labels on entire products; describe the **granting operation, key scope, specific partition, and ACK conditions**.

## 29. Hot Keys and Unique Registry Performance

A registry keyed by `hash(tenantId, emailKey)` spreads distinct emails, yet an **ultra-hot email** still funnels all contesting requests to **one owner**. That is not a bug; it reflects the necessity of one arbiter for the **same unique key**.

### Metrics to Track

| Group | Suggested Metrics |
|---|---|
| Uniqueness | Conditional conflict counts, duplicate-key errors |
| Routing | Shard lookup latency, stale-metadata redirects |
| Hot keys | Top contested keys (anonymized/grouped), retries |
| Transactions | Commit latency p50/p95/p99, aborts/conflicts, in-doubt |
| Registry workflow | `RESERVED` age, `ACTIVE` count, orphaned claims |
| Idempotency | Duplicate request hits, unknown-result recoveries |
| Failover | Leader elections, rollback events, replica lag |
| Reconciliation | Registry↔source mismatches, repair counts |
| Migration | Transfer progress, route errors, epoch conflicts |
| Capacity | Per-shard QPS, CPU, disk I/O, cache hit rate, network RTT |

Never put raw emails/usernames into **metric labels**, causing cardinality explosions and data exposure. Keep audit logs access-restricted.

### Why Are Cross-Shard Transactions Usually Costlier?

- Multiple network round trips across shards.
- Multiple participants persisting logs and holding resources.
- Conflict/abort probability rises with participant count and transaction duration.
- Failovers/network partitions prolong transactions.
- Coordinating commit decisions inflates tail latency.

An effective optimization is **shrinking the number of shards per transaction via data modeling**, rather than merely bumping timeouts.

## 30. Designing Concurrency Tests: Two Clients Are Not Enough

Testing two requests is a start, but you must test under load and faults.

### 30.1. Test Dataset

```text
tenant=T1
same emailKey=an@example.test
100 requestIds: R001..R100
100 distinct userIds: U001..U100
All requests start near-simultaneously
```

Post-condition:

\[
count(\text{ACTIVE owners of }(T1,emailKey))\le1
\]

For a “single registration succeeds” contract, expect **at most one `CREATED` response matching the valid committed owner**; remaining responses are conflict/pending/unknown and reconcilable.

### 30.2. Tests to Include

1. Many concurrent requests on the **same unique key**.
2. Many distinct unique keys to measure shard spread.
3. Retrying the same `requestId` after a timeout.
4. Crashing after guard claim, before user insert.
5. Crashing after user insert, before marking `ACTIVE`.
6. Primary failover right after ACK under different write concerns.
7. Network partition between registry and source.
8. Shard migration mid-claim/rename.
9. Two concurrent email-rename requests.
10. Delete/re-register while stale events arrive late.
11. Multi-region concurrent claims if deployed multi-region.
12. Backup restore / CDC replay and source–guard reconciliation.

### 30.3. Verify Against the Authoritative Source

Never count duplicates solely via GSI/search, which may lag. Use authoritative snapshots/read paths and verify:

- `ACTIVE` guards per unique key.
- `ACTIVE` users sharing the key.
- Whether `ownerUserId` exists and matches the tenant.
- Expired `RESERVED` claims needing cleanup.
- Any `CREATED` response lacking committed data.
- Any duplicate payment/email-verification side effects.

Assertions must cover both **database state and promises returned to clients**, not merely current counts.

## 31. Java Example: Testing Invariants Under Concurrent Load

The Java 17 harness below is database-driver agnostic. `RegistrationService` must be backed by a real uniqueness mechanism; this code **does not create uniqueness itself**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

interface RegistrationService {
    // CREATED, CONFLICT, PENDING, or UNKNOWN.
    String register(
        String tenantId,
        String emailKey,
        String userId,
        String requestId
    ) throws Exception;

    long countActiveOwners(String tenantId, String emailKey)
        throws Exception;
}

public final class UniqueRegistrationRace {
    static void run(RegistrationService service) throws Exception {
        int clients = 100;
        ExecutorService pool = Executors.newFixedThreadPool(clients);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<String>> results = new ArrayList<>();

        try {
            for (int i = 0; i < clients; i++) {
                final int index = i;
                Callable<String> attempt = () -> {
                    String requestId = "R-" + index;
                    String userId = "U-" + index;
                    start.await();

                    try {
                        return service.register(
                            "T1", "an@example.test", userId, requestId
                        );
                    } catch (Exception timeoutOrFailure) {
                        return "UNKNOWN";
                    }
                };
                results.add(pool.submit(attempt));
            }

            start.countDown();

            long created = 0;
            for (Future<String> result : results) {
                if ("CREATED".equals(result.get())) {
                    created++;
                }
            }

            // Counting must query the authoritative source
            // after resolving or classifying UNKNOWN requests.
            long activeOwners = service.countActiveOwners(
                "T1", "an@example.test"
            );

            if (created > 1 || activeOwners > 1) {
                throw new AssertionError(
                    "Global uniqueness invariant violated"
                );
            }
        } finally {
            pool.shutdown();
        }
    }
}
```

### Reading the Limitations

- The `UUID` import is unused in this minimal harness; real tests need **stable IDs across retries**, never generating a fresh UUID on every retry of one logical request.
- If the API returns `UNKNOWN`, never discard it as failed; **verify the commit outcome**.
- Counting only `ACTIVE` is incomplete if a `RESERVED` claim is guarding the email mid-flow. Reconcile the state machine.
- Tests must read the source/guard at fitting consistency, not a search projection.
- One clean test run **does not prove** all schedules are safe. Inject faults in an isolated lab across shards, regions, and histories.
- If launching 100 threads fails to hit exact race windows, add barriers, controlled pauses, or network fault injection in an **isolated environment**, never in production.

## 32. Investigating Duplicate Incidents

When two users appear with the same email, never hastily delete one at random.

### Step 1 — Preserve Evidence

Collect:

- User IDs, tenant, canonical unique key.
- Request IDs and invoke/ACK timestamps.
- Shard ownership/routes and topology.
- Unique index/guard states and epochs.
- Transaction IDs, write concerns, retries.
- Change streams/outbox events and import jobs.
- Failover/resharding events near the incident time.

Follow security and privacy policies when accessing personal data.

### Step 2 — Identify Root Cause

Common culprits:

- Per-shard uniqueness only, lacking global authority.
- An ingestion path bypassed the guard.
- Mismatched canonicalization across services.
- Check-then-insert race.
- Expired guard lease with stale worker still writing.
- Retries generated new IDs after timeouts.
- Non-durable write rolled back on failover.
- Shard migration allowed two owners to accept writes simultaneously.
- Restore/CDC replay created invalid duplicates.

### Step 3 — Stop Further Duplicates

Route all writes through the proper authority/guard; if correctness cannot yet be guaranteed, temporarily reject a class of writes rather than compounding duplicates.

### Step 4 — Determine the Authoritative Owner

Never pick blindly by newest `updatedAt` without checking semantics. Inspect valid ACKs, transaction/epoch order, source of truth, and downstream business side effects.

### Step 5 — Repair and Reconcile

Merge or resolve records per policy, repair guards/sources/derived indexes, notify affected users if needed, and track side effects like emails/payments. Run an **idempotent** repair job with full audit trails.

### Step 6 — Prove Non-Recurrence

Add matching concurrency/failover/migration tests, duplicate alerts, and dashboards for conflicts and orphaned guards.

## 33. Choosing an Approach by Problem

| Problem | Where to Start | Avoid |
|---|---|---|
| Unique email in small tenants | Colocate by tenant + aligned unique index | Pre-insert existence check alone |
| System-wide unique username, users sharded by `userId` | Normalized-username registry + conditional claim | Unique index on user shards alone |
| Create user + guard with cross-shard txns supported | Atomic transaction spanning both records | Sending emails/charging inside txn callbacks |
| Create user + guard without shared txns | Durable state machine, retries, reconciliation | Relying on TTL lock as sole proof |
| Debit A and credit B across two shards | Authoritative transaction/ledger, idempotency | Two independent updates treated as complete |
| Exclusive seat booking | Conditional atomic reservation at seat owner | Confirming from availability cache/previews |
| Coupon with shared quota | Quota owner / escrow / atomic counter + per-user claim | Per-user uniqueness forgetting global cap |
| Search by email | Projection/index for lookup, not confirmation | Granting usernames when search returns empty |
| Email rename | Atomic acquire+update+release or versioned workflow | Releasing old guard before committing change |
| Multi-region active-active | Assign key owner/coordination or accept contract conflicts | Promising instant global uniqueness with uncoordinated writes |

### 10-Step Decision Process

1. **Write the invariant** using logical keys and tenant/global scope.
2. **List every write path**, including APIs, imports, batches, CDC replays, and admin scripts.
3. **Identify the actual shard key** and how routers pick owners.
4. **Check index constraints** for your engine, version, and sharding topology.
5. **Choose colocation, registry, or distributed transactions**.
6. **Separate atomicity from isolation**; verify transactions guard the exact predicate.
7. **Design idempotency and commit-ambiguity handling** so retries never duplicate side effects.
8. **Design releases, migrations, and fencing**, not only the create path.
9. **Run concurrency and fault tests**, reading authoritative sources and auditing ACKs.
10. **Monitor metrics and write runbooks**, covering orphaned-guard cleanup and resharding.

## 34. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “A unique index on every shard gives global uniqueness.” | Local uniqueness does not enforce global uniqueness |
| “Querying all shards and seeing empty makes insert safe.” | Check-then-insert still races |
| “Strong reads prevent duplicate inserts.” | Strong reads do not lock the gap between read and write |
| “Every transaction is serializable.” | Atomicity and isolation vary in scope and level |
| “Cross-shard transactions give free uniqueness on all fields.” | Still needs guards/indexes/predicate coordination |
| “Any shard key supports any unique index.” | Engines enforce sharded unique-index rules |
| “MongoDB `_id` is always globally unique regardless of shard key.” | Check version-specific sharded `_id` enforcement rules |
| “DynamoDB GSIs enforce unique emails.” | GSIs do not replace conditional-write guards |
| “Cassandra LWT on one partition is a cross-partition transaction.” | LWTs are partition-scoped |
| “Cassandra `BATCH` equals an RDBMS serializable transaction.” | Batch semantics differ from general isolation |
| “Redis `SET NX` provides permanent global uniqueness.” | TTL, failover, persistence, and fencing risks exist |
| “A distributed lock is enough.” | Authoritative source still needs conditional writes/fencing |
| “Kafka exactly-once covers MongoDB + Redis too.” | Broker transactions do not cover external stores |
| “Sagas equal ACID rollbacks.” | Compensation is a new forward business action |
| “Timeout = transaction aborted.” | It may have committed before the ACK dropped |
| “Guard TTLs release claims safely.” | Old owners may still be alive and writing |
| “Resharding is just copying bytes.” | Ownership, routing, epochs, and concurrent writes matter |
| “LWW suffices for unique usernames.” | Two independent ACKs can promise conflicting ownership |
| “Search index says user absent, so email is free.” | Search/CDC pipelines lag |
| “One clean 100-request test is formal proof.” | Just one sample run; test diverse fault schedules |

## 35. Practice Exercises

### Exercise 1 — Prove the Check-Then-Insert Race

Two clients both check that `an@example.test` does not exist, then create `U101` on `S1` and `U902` on `S2`. Draw the interleaved timeline and explain why atomic per-shard inserts still fail global uniqueness.

### Exercise 2 — Pick Uniqueness Scope

A SaaS lets the same email appear in different tenants, yet each tenant allows only one owner. Write the uniqueness key and explain why indexing solely on email rejects valid users.

### Exercise 3 — MongoDB Shard Keys

A collection sharded by `{tenantId: 1}` wants unique `{tenantId: 1, emailKey: 1}`. Later an architect proposes changing the shard key to `{tenantId: 1, userId: 1}`. Analyze compatibility of the unique index with the new shard key and propose alternatives.

### Exercise 4 — Global Guard

Users shard by `userId`. Design a registry item keyed by `(tenantId, emailKey)` with `ownerUserId`, `requestId`, `state`, and `generation`. Why must all requests contesting the same email hit the same guard key?

### Exercise 5 — Crash After Claim

A worker wins an email claim and crashes before inserting the user. On retry, `RESERVED` remains. Design behavior for **the same `requestId`** vs. **a different `requestId`**. Why not delete the guard immediately?

### Exercise 6 — Expired Lease

Worker A gets a 30s lease and pauses for 45s; Worker B acquires the claim and commits. How do generation/fencing checks at the source reject Worker A when it wakes up?

### Exercise 7 — DynamoDB Transaction Guard

A table has primary key `PK`. Write two `Put`s in `TransactWriteItems`: `USER#U101` and `UNIQUE#EMAIL#T1#an@example.test`, both with `attribute_not_exists(PK)`. What happens when another request tries creating `U902` with the same email?

### Exercise 8 — Cassandra LWT

Create `email_claims` with partition key `(tenant_id, email_key)` and `INSERT ... IF NOT EXISTS`. Why does `[applied]=true` not mean the `users_by_id` row in another partition also committed?

### Exercise 9 — Distributed Transaction

Transfer 100 units from A on `S1` to B on `S2`. List states possible with two sequential updates. Explain how 2PC prevents half-commits and what retry/isolation issues remain.

### Exercise 10 — Email Rename

`U101` wants to change from email X to Y while `U102` simultaneously tries to claim Y. Design claiming Y, updating the source with `expectedVersion`, and releasing X. If the final step fails, which invariant still holds and what does reconciliation do?

### Exercise 11 — Delete and Re-Register

Email X is released after the old user is deleted. A stale `UserUpdated` event arrives late. Use tombstones, generations, and idempotency to stop the old user from resurrecting or reclaiming the email.

### Exercise 12 — Shard Migration

Key K moves `S1 → S2` under concurrent contention. Router A still hits `S1`; Router B hits `S2`. Describe how owner epochs, redirects, or migration protocols prevent both shards from accepting K.

### Exercise 13 — Multi-Region

Regions A and B partition; both accept registration of username `anna` and return `CREATED`. After healing, LWW keeps one owner. Why does that violate the uniqueness promise already returned? Pick an architecture mitigating this risk.

### Exercise 14 — Retry After Timeout

A transaction commits account `U101` and its guard, then the response drops. The client retries using `U902` and a new `requestId`. Analyze the failure mode, propose a request ledger, and show how to return the same result on logical retries.

### Exercise 15 — Distinguish Uniqueness from Quotas

Each user can claim a coupon once, and the campaign allows at most 10,000 total redemptions. What does unique `(campaignId, userId)` protect? What does it miss? Propose an authoritative quota mechanism using atomicity or escrow.

### Exercise 16 — Design Concurrency Tests

Run 100 requests with distinct `userId`s but the same unique key. List log fields to capture, post-test assertions, and fault cases separating duplicates from check-then-insert, rollbacks, TTL races, or resharding.

### Exercise 17 — Canonicalization Policy

One service lowercases the whole email; another lowercases only the domain. What happens when one person registers case variants? Design a canonicalization contract and migration.

### Exercise 18 — Choose an Architecture

Compare three systems: (A) small tenants, (B) one huge tenant, (C) multi-region active-active. For per-tenant unique usernames, choose colocation, registry, distributed transactions, or owner routing, detailing latency, throughput, and availability trade-offs.

## 36. Conclusion

**Uniqueness constraints and transactions across multiple shards** cannot be enforced by running independent “check then write” commands across shards. Upholding invariants requires an **authoritative decision scope** and a **genuinely atomic commit or conditional-write mechanism** within that scope.

Key principles to remember:

1. **Define the exact unique scope.** Global usernames, per-tenant emails, per-store invoice numbers, and per-event seats are different constraints.
2. **Shard keys directly impact uniqueness.** If two records sharing a unique key can hit two uncoordinated shards, local unique indexes are insufficient.
3. **Colocation is usually cheaper than coordination.** When shard keys align invariants onto one owner, conditional writes/unique indexes protect faster and simpler.
4. **Unique registries are an essential pattern.** Route by unique key and claim conditionally, while handling claim/source atomicity, crashes, TTLs, releases, and reconciliation.
5. **Distributed transactions solve atomic commits within supported engine scopes**, at latency/locking/coordination cost; isolation and uniqueness still require explicit design.
6. **Technologies differ in scope.** MongoDB has sharded unique-index rules and distributed transactions; DynamoDB has conditional writes and transactional guards; Cassandra has partition-scoped LWTs; Redis locks and search indexes do not replace global authorities.
7. **Safe retries are mandatory.** A timeout does not mean transaction abort. Stable request IDs, ledgers, and outcome verification prevent duplicate side effects.
8. **Resharding, failovers, and multi-region are the real stress tests.** Ownership must be fenced and ACKs must honor promised durability/consistency.
9. **Post-incident reconciliation is non-optional.** Guards, user records, search projections, and client promises must all align.

Before relying on a unique index or transaction, ask:

> “**Who is the authority for this unique key?** In which **single atomic operation** do two competing requests meet? If an operation or network drops mid-flight, can **retries and recovery** restore a valid state without confirming duplicates?”

Only when you can answer those three questions consistently across your **shard key, consistency model, APIs, and failure modes** does a NoSQL architecture stand on solid ground for **global uniqueness and multi-shard transactions** at scale.
