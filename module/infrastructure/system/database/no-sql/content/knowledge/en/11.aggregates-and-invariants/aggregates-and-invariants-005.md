# Uniqueness Checks and Contention When Creating New Records

## 1. Why Can “Check Then Create” Corrupt Data?

In NoSQL systems, data is typically organized into **groups sharing a lifecycle and business invariants**: users, shopping carts, orders, booking sessions, or organization accounts. A group of data may be stored in one document, one item, one partition, or multiple related records. That grouping determines which mutations can be checked and written **atomically**.

Consider a simple requirement:

> Each user may register at most one account with the same normalized email address.

The application receives a registration request for `an@example.com`. A common implementation looks like:

```text
1. SELECT/FIND user WHERE email = "an@example.com"
2. If not found:
      INSERT/PUT user(email = "an@example.com")
3. Return creation success
```

With a single request, this flow appears to work. However, when two requests run concurrently:

```text
Time            Request A                 Request B
   |
   v            Check email               |
                -> does not exist         |
                                          Check email
                                          -> does not exist
                Create user U1            |
                -> succeeded              |
                                          Create user U2
                                          -> succeeded
   |
   v            Both U1 and U2 share the same email
```

Each request behaved correctly **given the check result it observed**, yet the system as a whole violated the uniqueness rule. This is a **race condition** caused by the check and the write lacking a shared atomic guarantee.

This lesson explains how to specify uniqueness constraints, pick the invariant enforcement point, use conditional writes or unique indexes, handle retries, and account for special limits of distributed NoSQL stores.

## 2. Uniqueness Constraints Are Business Invariants

An **invariant** is a condition that must remain true whenever the system commits a valid business state. For example:

- Within a tenant, no two accounts share the same canonical username.
- An order code belongs to at most one order.
- A booking code cannot be created twice for two different users.
- For each event, a seat has at most one active confirmed booking, per the chosen state model.
- An external transaction ID must never produce two distinct business transactions.

A sufficiently clear specification must define **scope**, **the unique key**, **applicability conditions**, and **conflict behavior**.

For example:

> For every `tenantId`, at any point in time there is at most one active account with `usernameCanonical` equal to a given value. When two create operations compete, at most one operation may commit ownership of that username.

This statement differs from “usernames cannot duplicate” because it clarifies:

1. Unique **system-wide** or only **within a tenant**?
2. Compared by raw user input or by canonical form?
3. Do deleted/locked accounts still hold the username?
4. If two requests arrive together, which one wins?
5. If a request succeeds but the response is lost, how does a retry behave?

### 2.1. Modeling with Logic

Let `Users` be the set of active accounts and `norm` be the username canonicalization function per business policy.

Per-tenant uniqueness invariant:

\[
\forall u,v \in Users:
(u.tenantId=v.tenantId \land norm(u.username)=norm(v.username))
\Rightarrow u.id=v.id
\]

Put simply: two accounts in the same tenant with the same canonical username **must be the same account**.

A different invariant merely requires `userId` to be globally unique. Guaranteeing `userId` **does not automatically guarantee** unique usernames. Picking the wrong check key is a very common NoSQL bug.

### 2.2. Uniqueness Differs from Completeness and Validity

| Constraint | Example | Question answered |
|---|---|---|
| Uniqueness | No duplicate `emailCanonical` | Do multiple entities hold the same key? |
| Required | `emailCanonical` cannot be missing | Does every entity have this field? |
| Data type | Email is a string | Does the value have the right type? |
| Format | Email passes agreed validation | Does data conform to format policy? |
| Referential | `tenantId` references an existing tenant | Is the link valid? |
| Business condition | A user may create at most 3 projects | Requires counting, checking, and writing within an atomic scope |

Unique indexes enforce one crucial class of invariants, but do not replace all validation and business transactions.

## 3. Why Reading Before Writing Is Not a Protective Lock

Consider this pseudocode:

```java
User existing = repository.findByEmailCanonical(emailCanonical);

if (existing != null) {
    throw new EmailAlreadyUsedException();
}

repository.insert(new User(newId(), emailCanonical));
```

The flaw lies in **the window between the condition check and the state change**.

- Requests A and B can read the same stale state.
- Both pass the check.
- If the database enforces uniqueness only on record IDs, two different IDs will not collide at the storage layer.
- The final outcome violates the email invariant.

This is commonly called **time-of-check to time-of-use (TOCTOU)**. It happens even when two requests run on the same machine; across multiple instances or geographic regions, coordination is even harder.

### 3.1. Is Replacing `findByEmail` with a Stronger Read Enough?

**Not by default.** A strongly consistent read only tells you the state at the moment of the read. If both requests read before either writes, both can still see “does not exist.”

You need a mechanism that **makes checking the condition and claiming creation rights atomic**:

- Unique constraints/indexes enforced at write time.
- Conditional insert / compare-and-set on the same guard key.
- Transactions with appropriate isolation and conflict handling.
- A unique name/ID allocator through a component capable of serializing requests.
- An equivalent model, with its guarantee scope explicitly verified.

Never conclude that sequential calls `read(); write();` form a transaction merely because they appear back-to-back in a Java method.

### 3.2. Pre-Checks Remain Useful, Only for User Experience

An application can perform a preliminary check (“this email looks taken”) for early UI feedback. However, **the result of a pre-check is not a guarantee**. The final creation step still needs an atomic mechanism at the invariant enforcement point.

Sound flow:

```text
Client enters email
       |
       v
Validate format / canonicalize
       |
       v
[Optional] check existence for early hint
       |
       v
Create operation with atomic unique/condition guard
       |
       +--> succeeded: return record
       |
       +--> conflict: return appropriate error or idempotent result
```

## 4. Choosing the Right Guarantee Scope: Record, Partition, or System-Wide

NoSQL databases have different atomicity boundaries. When specifying “no duplicates,” you must know where **one winner and one loser** can be decided.

| Scope needing uniqueness | Example | Potentially suitable organization |
|---|---|---|
| Within one document | A SKU appears at most once in an array per rules | Conditional atomic update or restructure into keyed elements |
| By one item key | Only one item `USERNAME#tenant#name` | Conditional put / insert-if-absent |
| Within one partition | One name within a tenant/partition with an identifying key | CAS/LWT/transaction per product guarantees |
| Within one collection | `emailCanonical` across all users | Unique index/constraint if product supports the scope |
| Across multiple collections/tables | Username record and profile must be created together | Appropriate transaction or reservation + recovery protocol |
| Across multiple independent write regions | Globally unique name | Requires sequential decision point/consensus or another design proving the invariant |

**A distributed system cannot let two independent locations accept writes creating a global name without coordination and still assume global uniqueness holds at the moment both writes are accepted.** Allowing temporary conflicts and resolving them later is a completely different contract from “never duplicate.”

### 4.1. Key What the Database Actually Protects

Suppose we store:

```json
{
  "_id": "user-001",
  "tenantId": "T1",
  "usernameCanonical": "an"
}
```

If the database only protects `_id`, two documents with different `_id` values yet identical `tenantId` and `usernameCanonical` can coexist.

To protect per-tenant usernames, we need a **key or constraint matching the tuple `(tenantId, usernameCanonical)`**, not merely the user ID.

## 5. Approach 1: Unique Indexes in a Document Database

### 5.1. MongoDB Example

Suppose each account has:

```javascript
{
  _id: "user-001",
  tenantId: "T1",
  username: "An",
  usernameCanonical: "an",
  displayName: "An Nguyễn"
}
```

If usernames must be unique per tenant, create a unique compound index:

```javascript
db.users.createIndex(
  { tenantId: 1, usernameCanonical: 1 },
  {
    unique: true,
    name: "uq_users_tenant_username"
  }
);
```

Once the index is created successfully, two inserts with the same protected key pair will not both be accepted as valid documents within that unique index's scope:

```javascript
db.users.insertOne({
  _id: "user-001",
  tenantId: "T1",
  username: "An",
  usernameCanonical: "an"
});

// Insert with different _id but duplicate tenantId + usernameCanonical
db.users.insertOne({
  _id: "user-002",
  tenantId: "T1",
  username: "AN",
  usernameCanonical: "an"
});
// Rejected by unique index if the first record already exists.
```

In MongoDB, a unique index collision typically returns **duplicate key error** code `11000`. The application should recognize it and translate it into an appropriate business error rather than leaking raw database errors to clients.

### 5.2. Unique Index Differs from a Prior Lookup Query

The `insertOne` operation and unique index check are coordinated by the database on write. Two competing requests can both attempt to insert, yet only one record for that unique key is accepted per index guarantees.

Therefore, the true decision point is **the final write outcome**, not a preceding `findOne`.

Backend handling pattern:

```text
try:
    insert user
    return 201 CREATED
catch duplicate-key:
    return 409 CONFLICT
catch network-error:
    determine whether write committed before retry
```

A duplicate key on `usernameCanonical` may mean “name already taken”; however, if the document carries multiple unique indexes, identify **which index was violated** or cross-check properly so you do not report the wrong conflict type.

### 5.3. Pre-Existing Duplicates Before Index Creation

If a collection already holds two documents with the same username, creating a unique index fails because the database cannot build a uniqueness-enforcing index over violating data.

Rollout procedure for a live system:

1. Define username canonicalization.
2. Find duplicate pairs within tenant scope.
3. Decide the canonical record and how to handle duplicate accounts.
4. Stop or update write paths that could create new duplicates during migration.
5. Create the unique index and verify index creation succeeded.
6. Deploy duplicate-key handling on creation paths.

Never assume calling `createIndex` succeeded just because the code issued the command; verify the database actually built the index without error.

### 5.4. Missing Fields and Null Values

In MongoDB, standard unique indexes treat missing/null fields differently from “every user must have an email.” For example, a single-field unique index may treat documents missing the field as holding a null index entry, restricting how many documents can share that missing/null state.

If email is **optional**, use a **partial unique index** so the constraint applies only to documents matching a filter:

```javascript
db.users.createIndex(
  { emailCanonical: 1 },
  {
    unique: true,
    name: "uq_users_email_when_string",
    partialFilterExpression: {
      emailCanonical: { $type: "string" }
    }
  }
);
```

Here, the constraint applies only to documents whose `emailCanonical` is a string; documents lacking the field or holding a non-string sit outside index scope. This **does not mean** data outside index scope is automatically valid: add validation if email is required or if null/wrong-typed values must be rejected.

Likewise, `""` is a string; if multiple users have an empty string email, a string partial index can still collide. Normalize and reject empty emails per business rules.

### 5.5. Constraints Under Sharding

In a sharded MongoDB collection, unique index support is **constrained by the shard key and cluster configuration**. Typically, a unique index on a sharded collection must contain the shard key as a prefix per MongoDB rules; hashed shard keys carry additional restrictions.

For example, if usernames must be **globally unique** while data is sharded by `tenantId`, an index on `usernameCanonical` alone cannot naturally enforce global uniqueness in every topology. Design an aligned shard key/unique index or maintain a separate guard collection/store.

Never choose a shard key independently of the invariants you must enforce.

### 5.6. Updates and Upserts Can Also Violate Uniqueness

Unique indexes do not apply only at account creation. If a user renames their username to someone else's, `updateOne` is also checked against the constraint.

With `upsert`, two requests that both fail to find a record may both attempt an insert. A unique index prevents duplicate records, yet **the application can still receive a duplicate-key error from a competing request** and must handle it. `upsert: true` does not replace designing the right filter and key.

A “find or create” pattern must carefully consider the case where the name exists under a different owner. Never blindly treat every duplicate-key error as “already created for this caller.”

## 6. Approach 2: Conditional Writes in a Key–Value or Item Store

Some NoSQL stores provide a way to create an item **only if the key does not exist yet**, often called conditional put, insert-if-absent, or compare-and-set.

Idea:

```text
AtomicCreate(key, value)
    IF key does not exist
    THEN write key=value and return success
    ELSE do not write and return conflict
```

Both the “absent” check and the “create” write must be executed as a single operation guaranteed atomic by the database for that key.

### 6.1. Amazon DynamoDB Example

Suppose a `Usernames` table has partition key `PK`. Model each username as **an ownership-guard item**:

```json
{
  "PK": "USERNAME#T1#an",
  "userId": "user-001",
  "state": "OWNED"
}
```

Use `PutItem` with a condition:

```json
{
  "TableName": "Usernames",
  "Item": {
    "PK": {"S": "USERNAME#T1#an"},
    "userId": {"S": "user-001"},
    "state": {"S": "OWNED"}
  },
  "ConditionExpression": "attribute_not_exists(PK)"
}
```

This illustrates the DynamoDB request structure. If an item with the same primary key already exists, the condition fails instead of overwriting. The database evaluates the check and write under its conditional write guarantees.

The crux is that **the full uniqueness scope is mapped onto the same item key**. If each user has `PK = USER#userId` with `usernameCanonical` only as an attribute, `attribute_not_exists(PK)` guards only the user ID, **not the username**.

### 6.2. Conditional Writes Differ from Querying a Secondary Index

An error-prone design:

```text
1. Query GSI emailIndex to see if anyone uses the email
2. If not found -> PutItem USER#newUserId
```

Do not treat a global secondary index as a uniqueness enforcer when the product offers no such guarantee. Queries cannot stop concurrent races, and in DynamoDB GSIs update asynchronously.

When unique emails are needed, maintain an email guard item/key and perform a **conditional write** directly on that key.

### 6.3. Creating Both the Username Item and the User Profile

If creation requires two items:

1. `USERNAME#T1#an` — holds username ownership.
2. `USER#user-001` — holds the user profile.

Using two separate `PutItem` calls can leave a half-done state:

```text
Reservation write succeeds
     |
     X  User profile write fails
     |
Username is occupied while user does not exist
```

DynamoDB offers `TransactWriteItems` to group item mutations into a single transaction within supported limits and guarantees. Both `Put` operations can go into one transaction, with `attribute_not_exists(PK)` on the username item and a corresponding condition on the user item.

Conceptual request pattern:

```text
TransactWriteItems:
  Put USERNAME#T1#an
      IF attribute_not_exists(PK)
  Put USER#user-001
      IF attribute_not_exists(PK)
=> Commit both or commit neither
```

Verify limits, transaction preconditions, conflict errors, and idempotent client tokens against the actual API. Atomicity between two items **does not automatically enforce** other rules, such as a tenant user cap, unless included in the protection protocol.

### 6.4. Tenants and Key Normalization

If usernames are unique only within a tenant:

```text
USERNAME#T1#an
USERNAME#T2#an
```

are distinct keys and may coexist. If the business requires system-wide uniqueness, omit the tenant segment or replace it with an appropriate namespace.

Key formatting rules must be deterministic and unambiguous. Values containing `#` must be escaped or encoded with unambiguous delimiters. Strong systems define an explicit key-encoding contract rather than concatenating strings casually in ways that risk collisions.

## 7. Approach 3: Lightweight Transactions / IF NOT EXISTS in Wide-Column Stores

In Apache Cassandra, `INSERT IF NOT EXISTS` uses a **lightweight transaction (LWT)** to apply a conditional insert only when the primary key does not yet exist.

For example, needing unique usernames within a tenant:

```sql
CREATE TABLE usernames_by_tenant (
    tenant_id text,
    username_canonical text,
    user_id uuid,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, username_canonical))
);
```

In this table, the composite partition key `(tenant_id, username_canonical)` matches the exact tuple the application wants to guard.

Creation query:

```sql
INSERT INTO usernames_by_tenant
    (tenant_id, username_canonical, user_id, created_at)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

The CQL result includes an `[applied]` column indicating whether the condition succeeded:

```text
[applied] = true  -> reservation inserted successfully
[applied] = false -> key already exists (typically returning existing row values)
```

### 7.1. Why Not Just Use a Standard INSERT?

Standard Cassandra `INSERT` behaves as an upsert by primary key. If two requests write the same key for different users, timestamp-based conflict resolution may pick a winner silently without notifying either caller that **one of them lost the name**.

LWT combines the condition check and mutation inside a consensus protocol for the protected key scope, making it suitable when you must determine **strictly who won ownership of a key**.

### 7.2. LWT Scope Does Not Automatically Extend to Other Tables

Suppose after reserving the username, the app writes the profile to another table:

```text
INSERT usernames_by_tenant ... IF NOT EXISTS  -> applied = true
INSERT users_by_id ...                        -> network failure
```

The username is claimed, yet the profile may not exist. The condition on the first table does not turn both operations into a cross-table atomic transaction.

A recovery protocol is required:

- Persist reservation status such as `PENDING`/`ACTIVE` along with the owner ID.
- Retry creating the profile idempotently using the same owner ID.
- Verify outcome when it is unknown whether the previous write committed.
- Run jobs to detect stuck reservations and reclaim or complete them per rules.
- Never reclaim a reservation solely based on a timeout if the original operation might still be finishing.

If strong multi-entity transactions are mandatory, evaluate whether Cassandra fits that requirement or choose a store providing suitable transactions.

### 7.3. Do Not Use LWT Indiscriminately

LWT incurs extra round trips and consensus overhead compared to standard writes. It is valuable for invariants requiring a unique decision, not necessarily for telemetry logs or events that can safely generate independent IDs.

A key-guard table must also define the right partition key. If modeled poorly so LWT protects only `user_id`, it provides no uniqueness for email.

## 8. Approach 4: Anchoring Decisions on One Key via Aggregate Design

One of the simplest ways to eliminate races is to **place the condition to guard and the state mutation inside the same unit supporting atomic operations**.

For example, a key–value/document store with an item per username:

```text
PK = TENANT#T1#USERNAME#an
value = {
    ownerUserId: "user-001",
    createdAt: "...",
    state: "OWNED"
}
```

Every request claiming `an` in T1 hits **the exact same key**. A database supporting “create only if absent” on that key decides the winner.

This illustrates why **grouping data around invariants** matters: routing competing requests to one decision point makes uniqueness far simpler than letting them insert separate records and trying to detect duplicates afterward.

### 8.1. Should One Document Hold a List of Claimed Names?

You could put an array of usernames in a tenant document and update it atomically only if the name is absent. However, this scales poorly if a tenant has millions of usernames:

- Documents have size limits.
- A single document handling every signup becomes a hotspot.
- Concurrent updates contend on one aggregate.
- Looking up or deleting individual usernames becomes awkward.

It is usually better to use **one guard item/key per username** when the database supports conditional creation per key. What matters is enforcing the rule on **the exact invariant key**, not cramming everything into one unbounded document.

### 8.2. Choosing Aggregate Boundaries by Business Domain

| Invariant | Candidate guarding aggregate/key | Caveats |
|---|---|---|
| Unique username in tenant | `TENANT#id#USERNAME#canonical` | Sync with profile |
| Unique ticket code for an event | `EVENT#id#TICKET#code` | Avoid unintended ticket re-issuance |
| One entry per user in a campaign | `CAMPAIGN#id#USER#id` | Retries and participation states |
| Process each webhook event once | `PROVIDER#name#EVENT#id` | Deduplication and business side effects |
| One seat held by one valid booking | `EVENT#id#SEAT#number` | TTL, states, booking session, and payment |

Note the seat case: “each seat has at most one active hold” involves **states and expirations**. Having a unique seat ID alone does not solve hold expiration, seat release, or late payments.

## 9. Unique Indexes Differ from Idempotency Keys

Two mechanisms are frequently confused:

- **Uniqueness** ensures no two distinct entities hold the same business key.
- **Idempotency** ensures repeating **the same request** does not produce unintended extra side effects.

Suppose two requests arrive:

- Request A: register `an@example.com` for user `U1`, idempotency key `req-A`.
- Request B: register the same email for user `U2`, idempotency key `req-B`.

Even though each request has its own idempotency key and is sent once, they still collide on email. You need a unique constraint / conditional create.

Conversely, Request A might be retried 3 times by a client due to slow networking. If each attempt generates a new user ID, the system might try to create 3 records, hitting duplicate-email errors on the last two. The uniqueness invariant still held, yet the client never learns that its retry should receive **the first attempt's success result** instead of “email belongs to someone else.”

### 9.1. An Idempotency Record

Example:

```json
{
  "idempotencyKey": "req-A",
  "requestHash": "hash-of-canonical-request",
  "status": "COMPLETED",
  "resultUserId": "user-001",
  "responseCode": 201
}
```

When a request arrives with an existing key:

- If the payload matches and processing is complete, return the stored result.
- If the key matches but the payload differs, reject due to improper key reuse.
- If the original request is still running, return in-progress or wait per policy.
- If the key is absent, compete for processing via a conditional/atomic create.

To prevent two concurrent requests with the same idempotency key from both running as fresh requests, the idempotency store itself needs a **unique key or conditional create**.

### 9.2. Scoping and Retention of Idempotency Keys

An idempotency key should generally be scoped to:

- Subject or tenant.
- Operation type.
- Canonicalized payload or payload hash.
- Processing status and stored outcome.
- Retention/TTL policy.

Purging idempotency records too early lets a very late retry re-run side effects. Keeping them forever incurs storage cost and data-retention obligations. Pick retention windows based on max retry windows, business rules, and API contracts.

**Idempotency does not replace business-key uniqueness.** It solves an orthogonal dimension of concurrency.

## 10. When Write Outcomes Are Unknown: Timeout Does Not Mean Failure

A frequently overlooked failure mode:

```text
Client                     Database
  | -- conditional create --> |
  |                            | write succeeds
  | <----- response lost ------X
  |
  |  client times out
```

The client only knows **it did not receive a response**, not whether the write committed. Retrying hastily with a **new ID** or ignoring prior state can create bugs elsewhere.

How to handle it:

1. Resend with the same idempotency key / owner ID if the design supports it.
2. Read the guard key with sufficient consistency to verify the owner.
3. If the key belongs to **this exact request**, resume/complete remaining steps.
4. If the key belongs to another request, return conflict.
5. If no key exists, retry the conditional operation.
6. If still indeterminate, return an **unknown/pending** status with a lookup path rather than falsely claiming failure.

For example, if `PutItem` wrote `USERNAME#T1#an` and the HTTP response dropped, a retry may receive `ConditionalCheckFailed`. That does not automatically mean **someone else took the name**; check the `userId`/request token holding the key.

### 10.1. Consequences of Generating Fresh Random IDs on Retry

If attempt 1 generates `U1` and a retry generates `U2` for the same user intent, checking ownership becomes messy. Generate a **stable identifier for the operation or aggregate** up front and bind it to the idempotency key.

One approach is generating the user's UUID in the service before starting the workflow and reusing it across all retries of that operation.

## 11. Reservation Pattern: Claim the Key First, Finalize Data Later

When a store lacks transactions strong enough to create two related structures together, use a **reservation** workflow.

Suggested states:

```text
        Claim unique name
               |
               v
         PENDING(ownerId)
               |
         +-----+------+
         |            |
         v            v
     Complete    Cancel/recover
       |                |
       v                v
 ACTIVE(ownerId)   RELEASED or deleted
```

Registration workflow:

1. Canonicalize username and generate a stable `operationId`/`userId`.
2. Run `insert-if-absent` to claim the name key with owner and `PENDING` state.
3. On conflict with a different owner, stop and return an error.
4. Create the user profile idempotently under the same `userId`.
5. Transition the reservation to `ACTIVE` conditionally on owner/version.
6. If a step fails, a recovery worker resumes or compensates based on persisted state.

### 11.1. Why Do Reservations Need Owner and Version?

If you only store:

```text
username = "an"; reserved = true
```

you cannot tell who claimed the key or which operation is allowed to finalize it. `ownerId` and `operationId` distinguish a retry of the same request from a competing caller.

Adding `reservationVersion` / a fencing token is needed when a hold can be revoked and reissued, preventing an old worker from finalizing over a new owner's tenure.

Example:

```json
{
  "key": "TENANT#T1#USERNAME#an",
  "ownerUserId": "user-001",
  "operationId": "req-A",
  "reservationVersion": 4,
  "state": "PENDING"
}
```

A worker may transition `PENDING` to `ACTIVE` only if owner and version still match—checked **atomically** at the key holder.

### 11.2. Never Release Arbitrarily on Timeout

Suppose Worker A places a reservation and stalls. A cleanup worker sees the reservation is “over 30 seconds old” and deletes it. Worker B claims the name. Worker A then wakes up and creates its user profile.

Without fencing/version checks, two profiles may believe they both own the username.

TTL or timeouts are only signals to inspect a reservation. Reclamation must verify state, owner, and operation validity, and ensure stale writers cannot complete once ownership has changed.

### 11.3. Sagas and Compensating Actions

A **saga** models work across multiple independent steps, each retryable and paired with a possible compensating action. For user signup:

- Claim username.
- Create profile.
- Activate username.
- If profile creation ultimately cannot succeed, release the username after verifying it is safe to do so.

Compensation does not necessarily turn back time like a transaction rollback; in distributed systems, externally observed actions may require dedicated workflows. Persist progress so restarts never lose track of a step.

## 12. Why Redis `SET NX` or Distributed Locks May Not Be Enough

A Redis-backed system might run:

```text
SET unique:tenant:T1:username:an user-001 NX
```

By command semantics, `NX` writes only if the key does not exist. Subject to Redis persistence and failover guarantees, this can arbitrate ownership of **a key inside Redis**.

However, if the profile lives in another database:

```text
Redis: SET NX -> succeeded
MongoDB: INSERT user -> failed
```

there is no shared transaction between the two stores. Or Redis failover/durability settings might lose a recently written key while the profile remains in the primary store. Thus, holding a Redis key **does not permanently prove uniqueness** in an external source.

### 12.1. Distributed Locks Are Coordination Helpers, Not Final Data Constraints

A distributed lock can reduce contention, yet keep in mind:

- Leases expire while slow workers are still running.
- GC pauses or network delays leave a worker unaware it lost the lock.
- Two workers can act on conflicting beliefs if the locking protocol lacks sufficient guarantees.
- **Fencing tokens** may be needed, with the final write target rejecting stale tokens.
- If the primary datastore supports unique indexes or conditional writes, those remain far stronger invariant guards for supported keys.

**Do not treat “acquire lock, then read/write” as sufficient proof of cross-system uniqueness** unless the entire locking protocol, fencing, failure handling, and storage layers are designed and verified together.

### 12.2. Using Redis in the Right Place

Redis fits well for:

- Shedding high contention on the same username before hitting the primary DB.
- Holding short-lived temporary claims when accepted by the business and backed by an authoritative final check.
- Caching preliminary lookup results.
- Coordinating work that does not require hard uniqueness invariants.

When guaranteeing at most one user holds an email, put the **atomic guard at the authoritative store or durable guard key**.

## 13. Conditional Uniqueness: Active Records, Soft Deletes, and Lifecycles

Uniqueness does not always mean “unique across all of history.”

Example policy:

> Only one active account within a tenant may hold username `an`. Once an account is deleted and passes a cooldown period, the username may be reassigned.

Then you must define:

- Do both `ACTIVE` and `PENDING` accounts hold the name?
- Do `DISABLED` or `DELETED` accounts hold the name?
- Can users restore a deleted account?
- After how long can a name be reassigned?
- Who can reclaim a disputed name?
- In what order are concurrent delete and create requests handled?

### 13.1. Partial Unique Indexes for Active Data

In MongoDB, create a partial unique index scoped to specific states, for example:

```javascript
db.users.createIndex(
  { tenantId: 1, usernameCanonical: 1 },
  {
    unique: true,
    name: "uq_active_username_per_tenant",
    partialFilterExpression: {
      state: "ACTIVE"
    }
  }
);
```

The constraint only guards documents satisfying `state = "ACTIVE"`. Two users with the same username in other states can coexist if other rules permit.

**Consequence:** two requests transitioning different profiles to `ACTIVE` will contend at the unique index; one will be rejected. If `PENDING` must also hold the name, an `ACTIVE`-only index does not fully protect the invariant. In that case, use a reservation or a partial filter covering all name-holding states.

### 13.2. Races Between Reclamation and Reassignment

Suppose:

- User U1 holds username `an`.
- Request A deletes U1.
- Request B creates U2 with username `an`.
- Request C restores U1.

If rules leave ordering and ownership ambiguous, B and C might both think they own the name.

You need a **single ownership decision point** with atomically guarded state transitions. For example, only the current owner or authorized workflow may release; restoring U1 must reclaim the name and fail if policy already awarded it to U2.

### 13.3. TTL Does Not Guarantee Exact-Time Cleanup

With TTL/expiration, records may be purged asynchronously according to the engine's background schedule. Never equate “expiration timestamp passed” with “key was released and all stale writers lost authority.”

When uniqueness involves short-lived holds, include versions, statuses, and clock/predicate checks at the authoritative source.

## 14. Normalizing Names and Emails Before Uniqueness Checks

If a system treats usernames case-insensitively:

```text
"An"   -> "an"
"AN"   -> "an"
"an"   -> "an"
```

store an explicit **canonical key**:

```json
{
  "usernameDisplay": "An",
  "usernameCanonical": "an"
}
```

and enforce the unique index/conditional key on `usernameCanonical`.

### 14.1. A Fixed Canonicalization Policy Is Essential

Questions to answer:

- Is casing treated as equivalent?
- Is leading/trailing whitespace trimmed?
- Is Unicode allowed?
- Is Unicode normalization (NFC/NFKC) applied?
- Are character comparisons locale-dependent?
- Are visually confusable characters permitted?
- How will data migrate if policy changes later?

**Do not call `toLowerCase()` casually across services** assuming all languages and locales behave identically. One service using different rules can produce a different key for visually identical usernames.

Java example:

```java
import java.text.Normalizer;
import java.util.Locale;

public final class UsernamePolicy {
    private UsernamePolicy() {}

    public static String canonicalize(String input) {
        if (input == null) {
            throw new IllegalArgumentException("username is required");
        }

        String normalized =
                Normalizer.normalize(input.trim(), Normalizer.Form.NFC);
        String canonical = normalized.toLowerCase(Locale.ROOT);

        if (canonical.isBlank()) {
            throw new IllegalArgumentException("username is blank");
        }
        return canonical;
    }
}
```

This is an **illustrative policy**, not a universal standard for every product. It does not address all Unicode case-folding edge cases, homoglyphs, or allowed character sets. Many systems adopt a narrower username alphabet and stricter validation to avoid confusion.

### 14.2. Emails Require Their Own Policy

Email addresses are trickier than usernames:

- Domains are typically treated case-insensitively per DNS rules.
- The local part before `@` should not arbitrarily follow one provider's normalization rules unless the business explicitly decides so.
- Dot handling or `+tag` aliases vary across email providers.
- Unicode and internationalized domains need dedicated validation and representation rules.
- Email verification may be required to prove ownership, which is a separate invariant from uniqueness.

If a product chooses “case-insensitive across the entire email” as its business rule, apply it consistently across APIs, databases, signup flows, and migrations; do not assume it is a universal rule of all mail systems.

### 14.3. Collations and Normalized Fields

Some databases support **collation** for case-insensitive or locale-aware comparisons. You can build a unique index with an appropriate collation within product capabilities, provided the application and every query align with those rules.

Storing an explicit `canonicalKey` is also a strong option, especially across polyglot services and stores. Avoid mixing collation rules with conflicting manual normalization that produces surprising results.

## 15. Generating Non-Colliding IDs vs. Unique Business Keys Are Different Problems

### 15.1. Random IDs Do Not Constrain Emails

UUIDs are designed to minimize collision probability and work well for distributed record IDs. Yet two users created with distinct UUIDs can still share the exact same email.

~~~text
userId=UUID-A, email=an@example.com
userId=UUID-B, email=an@example.com
~~~

If the business invariant is unique emails, protect the **email**, not just UUID generation.

### 15.2. Sequential and Ordered ID Allocation

A system needing sequential invoice numbers may use a sequence allocator or dedicated ID service. That differs from uniqueness of user-chosen usernames:

- System-generated IDs avoid contention by partitioning or algorithmic allocation.
- User-chosen usernames let two people request the exact same value, requiring a winner and a loser.

Never try to substitute a unique ID generator for an ownership-arbitration mechanism on a business name.

### 15.3. Business Keys Can Change

`userId` is usually immutable, whereas `emailCanonical` or `usernameCanonical` can change. When a user changes email:

1. Claim the new email conditionally.
2. Update the email field in the profile via the proper mechanism.
3. Release the old email once safe.
4. Update secondary read models / search indexes.
5. Recover if any step fails.

If the store supports atomic transactions across the related records, transactions simplify this; otherwise, use an ownership-transfer protocol with versioning and reconciliation. You cannot just overwrite the email field and hope reservation tables or indexes catch up cleanly.

## 16. Writing Two Records Still Requires Distinguishing Ownership from Derived Data

A system might store:

```text
users_by_id:
    USER#U1 -> {emailCanonical: "an@example.com"}

users_by_email:
    EMAIL#an@example.com -> {userId: "U1"}
```

`users_by_email` acts as both a **guard key** and a lookup path. However, if it is updated asynchronously as a read model from an event stream, uniqueness **is not enforced at creation time**.

Example:

```text
T0: U1 is created in users_by_id
T1: event to update users_by_email has not run yet
T2: U2 is created, reading an empty email index
T3: both U1 and U2 coexist
```

To use `users_by_email` for uniqueness enforcement, the claim operation must run **before or in the same transaction** as user creation via an atomically guaranteed conditional create. An asynchronous search/analytics index must never be treated as the final uniqueness gate.

### 16.1. CQRS and Read Models Do Not Replace Command-Side Invariants

In architectures separating write and read models, the command side must protect invariants. A read model can show “username appears available” as a hint, but must never decide final username ownership if it carries sync lag.

Principle:

> **Invariants must be checked at the state-commit point**, against data and consistency guarantees sufficient for the task—not against a potentially lagging read replica.

## 17. Multi-Region Contention and Distributed Limits

### 17.1. Two Regions Creating the Same Key

Suppose an application accepts writes in both Region A and Region B. Each allows creating username `an` when absent in its local replica.

```text
Region A                          Region B
   |                                 |
   | Check "an" = absent             | Check "an" = absent
   |                                 |
   | Create owner U1                 | Create owner U2
   |                                 |
   +-------- Replication later ------+
                    |
                    v
             Conflict detected
```

If both regions accept and acknowledge operations without consensus/coordination on that key, the system cannot uphold “never duplicate at any point in time.”

Solutions depend on requirements:

- Designate **one authoritative region/partition** for issuing usernames.
- Use a database or protocol providing linearizable unique/conditional creation across the protected scope.
- Route requests for the same business key to the same decision authority.
- Or revise the contract: allow temporary holds and resolve conflicts afterward if the business genuinely accepts that model.

No “eventual consistency” setting magically guarantees strong uniqueness across independent writers without a coordination protocol.

### 17.2. Tradeoffs When a Region Is Unreachable

If global uniqueness is mandatory and regions partition, the system may need to **reject or delay** username creation in any region unable to confirm ownership. Letting every region accept creations while disconnected increases short-term availability at the cost of guaranteed conflicts on reconnection.

This is a concrete example of choosing between **invariant correctness** and **request availability during network partitions**.

### 17.3. Sharding and Namespace-Based Uniqueness

If usernames are unique per tenant, tenant ID can serve as part of the routing/guard key. If usernames must be globally unique, sharding by tenant scatters identical names across different shards, requiring a dedicated global key-guard mechanism.

**Business scope dictates coordination scope.** Never design partition/shard keys purely for load balancing only to discover later that protected invariants span multiple partitions.

## 18. Unique Constraints Do Not Replace Quantity Caps or State Validity

Consider **each account may have at most 3 projects**. This is not simple name-key uniqueness. Two competing create-project requests can both observe 2 existing projects:

```text
A: count projects -> 2
B: count projects -> 2
A: insert project P3
B: insert project P4
=> 4 projects, violating the limit
```

This is also TOCTOU, yet a unique index on `projectId` does not prevent it. You may need:

- An aggregate/counter updated with an atomic condition.
- A transaction checking and writing within the needed scope.
- Fixed slot allocation keys `slot#1..3` with conditional creation (when designed carefully with release/retry handling).
- Or another guaranteed workflow.

Similarly, “sell a seat to one person” can use a unique seat key, while “decrement stock without going negative” requires conditional decrements or transactions, not merely a unique index.

Grouping data by invariants helps match **each rule to the right enforcement mechanism**, rather than sprinkling unique indexes everywhere.

## 19. End-to-End Example: Username Registration API with MongoDB

### 19.1. Schema and Index

Suppose a `users` collection uses UUID strings for user IDs and canonical usernames must be unique per tenant:

```javascript
db.users.createIndex(
  { tenantId: 1, usernameCanonical: 1 },
  {
    unique: true,
    name: "uq_tenant_username"
  }
);
```

Sample document:

```json
{
  "_id": "eae3b945-1518-4eea-9d02-b10c29db4762",
  "tenantId": "T1",
  "usernameDisplay": "An",
  "usernameCanonical": "an",
  "createdAt": "2026-11-14T08:30:00Z"
}
```

This is a **JSON representation**; actual writes can store `createdAt` as a BSON Date. What matters for uniqueness is the `(tenantId, usernameCanonical)` key pair, not the timestamp type.

### 19.2. Service-Layer Creation Logic

Java example using the MongoDB sync driver, conceptual code with `MongoCollection<Document>`. Shows the core flow assuming the caller supplies a valid `tenantId`, `username`, and stable `userId` for the operation.

```java
import com.mongodb.MongoWriteException;
import com.mongodb.ErrorCategory;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.Date;

public final class UsernameRegistration {
    private final MongoCollection<Document> users;

    public UsernameRegistration(MongoCollection<Document> users) {
        this.users = users;
    }

    public String register(
            String tenantId,
            String usernameDisplay,
            String usernameCanonical,
            String userId) {

        Document user = new Document("_id", userId)
                .append("tenantId", tenantId)
                .append("usernameDisplay", usernameDisplay)
                .append("usernameCanonical", usernameCanonical)
                .append("createdAt", new Date());

        try {
            users.insertOne(user);
            return userId;
        } catch (MongoWriteException e) {
            if (e.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) {
                // Distinguish ID vs. username collision per schema/index,
                // then handle request retry vs. name already owned by someone else.
                throw new IllegalStateException(
                        "Unique key conflict while registering user", e);
            }
            throw e;
        }
    }
}
```

This pattern illustrates **letting the database arbitrate conflicts**. Production code also needs:

- Explicit mapping of duplicate-key errors per index to business errors / HTTP responses.
- Idempotency keys and retry rules for indeterminate write outcomes.
- Tenant validation and authorization.
- Appropriate timeouts, write concern, and logging.
- Transactions or recovery workflows if signup creates additional related entities.
- State verification after network errors when the database may have committed the write.

Never collapse this into “catch every exception and return email already exists”; that masks network outages and unrelated errors.

### 19.3. Should You Call `findOne` First?

You can call it to provide early UI hints, **never to enforce the invariant**. The `insertOne` must still race on the unique index.

A clean API might respond with:

| Outcome | Illustrative HTTP | Meaning |
|---|---:|---|
| Created successfully | 201 | Username claimed and profile created |
| Username owned by another request | 409 | Business key conflict |
| Invalid payload | 400/422 | Violates API contract |
| Retry with succeeded idempotency key | 200/201 per contract | Returns the same stored result |
| Outcome unknown due to network | 202 or error with clear retry policy | Query state; do not declare hard failure |

HTTP codes are illustrative API choices, not rigid rules. What matters is letting the client know whether it **succeeded**, **conflicted**, or **must verify an unknown outcome**.

## 20. Booking Example: Time-Bounded Uniqueness and Payment

Suppose an event has seat `A12`. Invariant:

> At any time, no two distinct `CONFIRMED` bookings hold the same `(eventId, seatId)`.

An ID-keyed booking model:

```json
{
  "bookingId": "B1",
  "eventId": "E1",
  "seatId": "A12",
  "userId": "U1",
  "state": "PENDING_PAYMENT"
}
```

May two `PENDING_PAYMENT` bookings coexist for the same seat? If only one person may hold it temporarily, guard uniqueness at the hold stage; otherwise two people can both reach payment.

### 20.1. Seat Lock Model

Guard item:

```text
PK = EVENT#E1#SEAT#A12
ownerBookingId = B1
state = HELD
holdExpiresAt = ...
fencingVersion = 15
```

A new booking request claims the seat only if no valid active owner exists per atomic conditions. Once expired, reissuing the seat must simultaneously **increment version/fencing** or apply equivalent protection so an old booking cannot confirm after losing its hold.

### 20.2. Late Payment

A classic race:

```text
T0: B1 holds seat A12
T1: B1's hold expires
T2: Seat is awarded to B2
T3: B1's payment callback arrives late
```

If the callback blindly sets `booking B1 -> CONFIRMED` without checking whether the seat hold is still valid, the system can confirm both B1 and B2.

Thus, **uniqueness on booking ID alone is completely insufficient**. Confirmation must atomically verify seat state/owner/version or use an appropriate transaction. When a callback cannot validly confirm, route to a business refund/reconciliation workflow.

This shows **“uniqueness” is often bound to lifecycle states and ownership**, not merely a single column.

## 21. Observing and Testing Race Conditions

Concurrency bugs rarely surface when sending a few sequential requests. When designing an invariant, specify **permitted outcomes when multiple clients compete simultaneously**.

### 21.1. Concurrency Test for the Same Username

Test scenario:

1. Reset test data or pick a brand-new tenant + username.
2. Prepare 100 requests with identical `tenantId` and `usernameCanonical`.
3. Release them nearly simultaneously behind a barrier.
4. Count how many operations actually committed.
5. Read the final state with consistency matching the source.
6. Verify there is exactly one valid owner; all others conflicted or matched the same idempotent operation per contract.

Expected results for **100 distinct operations competing for the same name**:

```text
Final owner count for (tenantId, usernameCanonical): 1
Operations creating a new owner successfully:      1
Remaining operations:                              conflicted / verified no extra creation
```

Do not assert “only one HTTP 201” if your idempotency model lets retries of the same operation receive the original success response. Distinguish **independent operations** from **success responses returned**.

### 21.2. Testing the Same Idempotency Key

Send the same request and idempotency key 20 times concurrently across multiple workers.

Expectations:

- At most one business effect.
- Every successful response converges on the same `userId` and payload.
- Reusing the key with a different payload is rejected.
- No permanently stuck reservation is left behind after errors.
- After crashes/restarts, the system recovers state cleanly.

### 21.3. Testing Failures Between Steps

For a reservation workflow:

| Fault injection point | Possible leftover state | What to verify |
|---|---|---|
| Before claim | No key exists | Does retry create exactly one owner? |
| After claim, before profile | `PENDING` reservation | Does a worker safely complete or release it? |
| After profile, before activate | Profile exists, claim not `ACTIVE` | Does it recover to a valid state? |
| After commit, before HTTP reply | Client has unknown outcome | Does retry return the same owner? |
| After release, before new claim | Key about to be reissued | Is the stale writer blocked by fencing? |
| During read-model sync | Search lacks data yet | Does command side still enforce uniqueness? |

### 21.4. Useful Metrics

- Rate of duplicate-key / conditional-check failures.
- Count of `PENDING` reservations and age of the oldest pending reservation.
- Retry counts and “unknown commit” outcomes.
- p95/p99 registration completion latency.
- Orphan counts: claim without profile, or profile without matching claim.
- Count of cases detecting two owners for the same business key (must trigger a critical alert).
- Idempotency replay rate and request-hash mismatch rate.
- Latency/response behavior when a data region or broker degrades.

High conflict counts do not automatically indicate a broken system: they may simply reflect many users wanting the same popular username. Distinguish **valid conflicts rejected by the database** from **actual invariant violations**.

## 22. Design Guidance When Uniqueness Requirements Change

### 22.1. From Global Uniqueness to Per-Tenant Uniqueness

Moving from globally unique usernames to per-tenant uniqueness lets multiple tenants share identical names. You must:

- Scope identity resolution in APIs and URLs.
- Update index/reservation keys.
- Audit all legacy lookup paths querying only by username.
- Prevent users from accidentally logging into the wrong tenant.
- Assess legacy data and migration paths.

### 22.2. From Case-Sensitive to Case-Insensitive

If `"An"` and `"an"` previously coexisted in the same tenant, adding a canonical field causes collisions.

Build a conflict-detection process and resolution policy: invite users to rename, preserve the name for a verified owner, or apply a documented conversion rule. Never run a migration forcing both into the same canonical key hoping the database sorts it out.

### 22.3. Adding Soft Deletes and Username Reuse

Allowing usernames to be reassigned changes the invariant. Define revocation timing, account restoration rules, and stale retry handling. Reservations or partial unique indexes must accurately reflect all name-holding states.

### 22.4. Moving from Single-Region to Multi-Region Writes

When scaling to multi-region writes, if usernames must stay globally unique, re-evaluate where the constraint is enforced. A design that worked when all writes hit one central database may lose its guarantee when two replicas accept writes independently.

**Topology changes can alter invariant guarantees**, even when API code stays identical.

## 23. Common Mistakes

**“Checking `exists()` before insert is enough.”** False under concurrent requests. Checking and creating must be protected atomically.

**“Giving each user a unique UUID makes email unique too.”** No. Record IDs and business keys are separate conditions.

**“A strongly consistent read before writing prevents races.”** Not by default; two reads can still observe the old absent state. You need conditional writes, unique constraints, or suitable transactions.

**“Upsert is always equivalent to insert-if-absent.”** No. Upserts can update existing documents and still need unique keys, proper filters, and race handling.

**“On duplicate-key error, always return success.”** Wrong. The collision may belong to someone else; check the owner and idempotency operation.

**“A secondary index or search index protects uniqueness.”** Not if the index is only for queries or updates asynchronously without enforcing a constraint.

**“One LWT or conditional write keeps all tables consistent.”** No. It protects only its defined scope; multi-entity updates require transactions or workflows.

**“Taking a Redis lock before DB writes guarantees no duplicates.”** Not if leases expire, failovers happen, or the write target lacks fencing/constraints.

**“TTL expiration means a claim was safely reclaimed.”** No; consider actual deletion timing and stale workers still finishing.

**“A transaction suffices even when decisions read a lagged read model.”** No. Transactions must validate constraints against authoritative data or proper guard keys, not stale read views.

**“Two regions can both accept creates and sync without conflict.”** Not without coordination when sharing a business key.

**“Uniqueness always spans all historical records.”** Not necessarily; it may be scoped by tenant, active status, or expiration. Define the exact scope explicitly.

## 24. Practice Exercises

### Exercise 1: Spot the Race

Two concurrent requests register users with the same email:

```text
A: findByEmail -> null
B: findByEmail -> null
A: insert User U1
B: insert User U2
```

**Question:** Why can both requests succeed? What fix is better than adding another `findByEmail` check?

**Hint:** Both checks can run before either write. You need a unique index on canonical email or a conditional create on an email guard key, depending on the database.

### Exercise 2: Choose the Scope

Every tenant is allowed a username `admin`, while within a single tenant only one account may use `admin`.

**Question:** Should the unique key be `usernameCanonical` or `(tenantId, usernameCanonical)`?

**Hint:** `(tenantId, usernameCanonical)`, because uniqueness is per-tenant. Keying only by username would wrongly forbid other tenants from using that name.

### Exercise 3: State Changes

A system stores usernames with `state = ACTIVE` or `DELETED`. A username may be reissued once a user is `DELETED`.

**Question:** Is a partial unique index on `ACTIVE` alone sufficient if `PENDING_REGISTRATION` also reserves the name?

**Hint:** Not sufficient if `PENDING_REGISTRATION` must hold the name. The uniqueness guard must cover every ownership-holding state or use a dedicated reservation.

### Exercise 4: Choosing DynamoDB Keys

A `Users` table uses `PK = USER#userId`. A GSI supports lookups by `emailCanonical`.

**Question:** Why can you not just query the GSI and call `PutItem USER#newId` to guarantee unique emails?

**Hint:** A GSI is not a uniqueness constraint and does not make the query atomic with `PutItem`. You need an `EMAIL#canonical` guard item with a conditional write, potentially using a transaction to create the profile alongside the claim.

### Exercise 5: Cassandra LWT

Cassandra has table:

```sql
CREATE TABLE users_by_id (
  user_id uuid PRIMARY KEY,
  email text
);
```

The application runs `INSERT ... IF NOT EXISTS` keyed by `user_id`.

**Question:** Does this protect email uniqueness?

**Hint:** No. LWT guards `user_id` existence, not two records with different user IDs sharing the same email. You need an email-keyed guard table or a differently scoped model/constraint.

### Exercise 6: Timeout After Commit

A request claims name `an` with `ownerUserId = U1`, then the client times out. On retry, the name already exists.

**Question:** Should the server immediately report “name belongs to someone else”?

**Hint:** Check owner/`operationId`. If U1's request owns the name, return the idempotent result or resume the workflow. Only a different owner is a true conflict.

### Exercise 7: Project Quota

Each tenant may create at most 5 projects. Two competing requests both read `count=4` and insert projects with different IDs.

**Question:** Does a unique index on `projectId` solve this?

**Hint:** No. The invariant is a count cap; you need a conditional counter, bounded slots, or an appropriately scoped transaction for the tenant.

### Exercise 8: Multi-Region

Regions A and B both accept registrations for `globalUsername = "an"` while disconnected from each other. Each accepts a new user.

**Question:** Which invariant can be violated? What must change to preserve global uniqueness?

**Hint:** Two owners can end up claiming the same username. You need a global sequential/conditional decision point or suitable consistency protocol; a disconnected region may need to delay or reject requests when it cannot confirm ownership.

### Exercise 9: Handling Duplicate Events

A create-user request is sent 5 times with the same `idempotencyKey`. Another request arrives with a different key but the same email.

**Question:** What are the correct outcomes for both groups of requests?

**Hint:** All five deliveries of the first operation should resolve to the same single user result. The second operation for the same email must be rejected if the first claimed ownership, never treated as a retry of the first.

### Exercise 10: Expired Reservation

User U1 holds a seat for 3 minutes. After 3 minutes, U2 claims the seat; U1's payment callback arrives afterward.

**Question:** What must be checked before confirming U1?

**Hint:** Confirmation must atomically verify current owner, hold status, and version/fencing token. You cannot rely solely on the payment callback reporting “succeeded.”

## 25. Conclusion

**Uniqueness is an invariant that must be enforced at the moment a state change commits**, not merely checked via `exists()` before creation. When requests compete concurrently, a non-atomic “read absent, then insert” flow can produce two rule-violating records even though each request looked valid on its own.

In NoSQL, the enforcement mechanism depends on **business key scope and product guarantees**: unique indexes in document databases, conditional puts in item/key–value stores, `IF NOT EXISTS`/LWT in wide-column stores, appropriate transactions, or an authoritative reservation key. Distinguish ID uniqueness from email/username uniqueness, single-key guards from multi-entity transactions, and auxiliary read views from final decision authorities.

A complete design also covers **key canonicalization, duplicate-key errors, indeterminate-outcome retries, idempotency, renames, deletion/reassignment, multi-region behavior, and mid-workflow crashes**. Only when competing requests are forced through an atomic check-and-write on the true guard key can a system reliably uphold “at most one party may create or own this value,” even under heavy load and network faults.
