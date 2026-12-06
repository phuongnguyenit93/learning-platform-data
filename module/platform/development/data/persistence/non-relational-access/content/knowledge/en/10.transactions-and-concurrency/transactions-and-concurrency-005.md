# Unique Constraints and Arbitration Points Under Contention

## 1. Problem Statement: Two Requests Competing for One Value

Consider a Java service allowing account creation with a unique username per tenant. Two people try to register `"minh"` nearly simultaneously:

~~~text
Request A: register username="minh", userId=U-101
Request B: register username="minh", userId=U-202

Both SELECT/FIND username="minh" -> does not exist yet.
Both decide: "I can register this."
~~~

If the application performs **check-before-write** via two independent calls, both may succeed. This is a *time-of-check to time-of-use* (TOCTOU) bug. It cannot be reliably fixed by speeding up queries, adding `synchronized` inside one Java instance, or retrying arbitrarily.

A sound model must define two things:

1. **Uniqueness invariant:** within what scope may there be at most one owner? For example, one `(tenantId, usernameCanonical)` belongs to only one user.
2. **Arbitration/linearization point:** which atomic operation or consensus protocol decides that one request is the **winner**, while the competing request **loses** or must re-read the result?

In the **Transactions and Concurrency** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, we design Java operations across MongoDB documents, Redis key-values, Cassandra wide-columns, and Neo4j graphs. These systems differ in indexes, conditional writes, transactions, and replication; therefore, determining the winner must rest on **the concrete guarantees of the data store that owns the constraint**, rather than assuming all NoSQL stores handle contention identically.

After this lesson, you should be able to:

- Define unique keys by tenant, schema version, canonicalization, and data lifecycle.
- Distinguish early API checks from **constraints enforced at write/commit time**.
- State accurately when a request is considered the winner; avoid conflating arrival time, thread order, and HTTP response receipt time.
- Use MongoDB unique indexes, Redis `SET NX` or Lua, Cassandra LWT `IF NOT EXISTS`, and Neo4j uniqueness constraints within their right scopes.
- Handle duplicates, idempotency, indeterminate timeouts, expired locks, and cross-database side effects.
- Write tests that intentionally trigger races, measure conflicts, and separate business failures from infrastructure errors.

## 2. First Define "Unique With Respect to What?"

A system may have several uniqueness definitions:

| Invariant | Usable logical key | Scope | Common pitfalls |
|---|---|---|---|
| Username | `(tenantId, usernameCanonical)` | Within a tenant | Inconsistent canonicalization; indexing only `username` or omitting tenant |
| Order number | `(tenantId, orderNumber)` | Within a tenant | Two services independently generating the same number |
| Request identifier | `(tenantId, operation, requestId)` | One business intent | Reusing a key for a different payload; TTL too short |
| One like per user per post | `(postId, userId)` | One post–user pair | Two requests both check "not yet liked" and both increment `likeCount` |
| One membership relationship | `(tenantId, groupId, memberId)` | One group–member pair | Creating duplicate edges and counting members twice |
| One booking slot | `(resourceId, startAt, endAt)` | Time range on a resource | Unique `(startAt, endAt)` alone does not prevent **two overlapping ranges** |

**Note:** a unique constraint on a set of fields only prevents two records from having **the exact same key tuple**; it cannot express every complex invariant. For instance, appointments `10:00–11:00` and `10:30–11:30` have different keys yet overlap in time. Forbidding overlapping intervals requires a boundary/slot model or an appropriate transaction/coordination mechanism, not merely a unique index.

### 2.1. Canonicalization Must Happen Before Uniqueness Checks

Suppose the username contract is case-insensitive:

~~~text
"Minh", "minh", "MINH" -> usernameCanonical = "minh"
~~~

Every write path (HTTP, consumers, admin tools, migrations) must apply **the exact same canonicalization**, or the database must use matching collation/index rules. Before canonicalizing, lock down rules for Unicode normalization, whitespace, allowed characters, and length. Never blindly lowercase passwords, tokens, signatures, or IDs that the contract treats as case-sensitive.

Rules for `null`, empty strings, and missing fields must also be defined. If username is mandatory, enforce it both at the API **and** via appropriate schema constraints; do not expect a unique index alone to make an optional field required.

### 2.2. Identify Who Has Authority to Arbitrate

If MongoDB stores canonical accounts, Redis acts as cache, Cassandra holds lookup tables, and Neo4j models relationships, **MongoDB should be the authority deciding whether a username is taken** under that design. Do not grant four independent stores equal ownership over usernames and hope they converge to a single winner.

A sound rule:

> **Every invariant needs a single authoritative place and an operation capable of arbitrating contention.** Projections and caches may reflect the outcome afterward, but must never pick a different owner on their own.

If business requirements demand independent writes across multiple geographic regions during network partitions, state the reconciliation mechanism and consistency/availability trade-offs explicitly; instant global uniqueness cannot be assumed when two regions cannot communicate.

## 3. "The Winning Moment" Is Not the Pre-Check Moment

### 3.1. Timeline With Only a Pre-Check

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: FIND username="minh"
    B->>DB: FIND username="minh"
    DB-->>A: Not found
    DB-->>B: Not found
    A->>A: Validate
    B->>B: Validate
    A->>DB: INSERT U-101
    B->>DB: INSERT U-202
    Note over DB: Without an atomic constraint:<br/>both may be created
~~~

An application with multiple instances, threads, or consumers should treat `FIND first` merely as a UX optimization. **The final decision must occur at the constrained INSERT/conditional write/transaction commit step.**

### 3.2. Timeline When the Database Arbitrates

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Authoritative store
    A->>DB: INSERT unique key K, owner=U-101
    B->>DB: INSERT unique key K, owner=U-202
    Note over DB: Atomic arbitration for K
    DB-->>B: One request not applied / conflict
    DB-->>A: One request applied and acknowledged
    Note over A,B: Example outcome: A wins;<br/>this cannot be inferred from arrival order
~~~

The **arbitration point** is the point where the storage contract considers one request to have claimed the key ahead of another; the **durability/commit point** is when the outcome is confirmed under the respective write and replication model. In some systems they are tightly coupled; in others (e.g., asynchronous Redis primary), an `OK` reply does not guarantee the write survives every failover.

Never conclude "the request sent first will win." Thread scheduling, networks, queues, locks, retries, leader elections, and replication can allow a later request to be accepted first. **The winner is whoever the authoritative store confirms per protocol, not whoever had the smallest client timestamp.**

### 3.3. Four Outcomes to Distinguish

| Outcome | Meaning | What the application should do |
|---|---|---|
| **Applied / created** | Request was applied within the documented guarantee scope | Return confirmed result; store evidence/ID for retries |
| **Conflict / not applied** | Key already belongs to another party or condition no longer holds | Read/reconcile owner, classify duplicate vs. real contention |
| **Retryable concurrency error** | Transaction aborted / transient conflict; no final application decision yet | Bounded retry, no non-DB side effects inside callbacks |
| **Unknown outcome / timeout** | Client does not know whether the final result committed | Look up by stable key/idempotency ID; do not declare win or loss |

For logic affecting money, inventory, or permissions, treating `timeout = lost` or `timeout = uncommitted` is wrong. The server may have committed successfully while the response was lost.

## 4. Choosing the Right Primitive for the Constraint

| Primitive | Solves | Does not automatically solve |
|---|---|---|
| Unique index/constraint | Prevents two records with the same logical key from being stored within constraint scope | Idempotent responses, external side effects, uniqueness in other stores |
| Insert-if-absent / `SET NX` | Single operation claiming key creation if absent | Durable leases across failover; cross-store transactions |
| Compare-and-set (CAS) | Updates only when state/version still matches | Same request applied twice if conditions remain valid |
| Transaction | Groups supported changes into one commit or rollback | Shared transactions across MongoDB, Redis, Cassandra, and Neo4j |
| Distributed lock/lease | Limits concurrent tasks while lease is active | Invariant protection if lease expires/worker stalls; needs fencing or CAS |
| Idempotency ledger | Recognizes repeated intent and returns processed outcome | Correctness if ledger and effect are written non-atomically in two places |

A "unique key" is a **data invariant**, whereas a "distributed lock" is an **execution coordination tool**. Uniqueness can be solved with a unique constraint without external locks; conversely, an external lock alone is not enough to stop duplicate records.

## 5. MongoDB: Unique Indexes Decide Write Contention

### 5.1. Designing Schema and Indexes Around Business Keys

For a MongoDB `users` collection, store both display and canonical names:

~~~javascript
{
  _id: "U-101",
  tenantId: "TENANT-A",
  username: "Minh",
  usernameCanonical: "minh",
  requestId: "K-001",
  requestFingerprint: "sha256:...",
  createdAt: ISODate("2026-11-29T00:00:00Z")
}

db.users.createIndex(
  { tenantId: 1, usernameCanonical: 1 },
  { unique: true, name: "uniq_username_per_tenant" }
);

db.users.createIndex(
  { tenantId: 1, requestId: 1 },
  { unique: true, name: "uniq_registration_request" }
);
~~~

The two indexes serve distinct purposes:

- `(tenantId, usernameCanonical)`: **only one user** can own that username within the tenant.
- `(tenantId, requestId)`: a registration intent is stably identified on client retry; the same requestId with a different username must be caught via fingerprint comparison and return a conflict.

Create indexes **before enabling writes**. If duplicate data already exists, creating a unique index will fail; legacy data must be audited and cleaned first. With MongoDB sharding, enforcing unique indexes on sharded collections has constraints tied to the shard key, configuration, and version; do not assume an arbitrary unique index automatically enforces cluster-wide uniqueness. Shard keys and indexes must be verified before deployment.

If using database-level case-insensitive comparison via collation, queries and unique indexes must match that collation. Alternatively, store a consistently normalized `usernameCanonical` field, ensuring every writer applies it. **Never place uniqueness checks only in application validators.**

### 5.2. Java: Insert, Catch Conflict, Then Reconcile

Example using the MongoDB Java Sync Driver. `MongoClient` and `MongoCollection` can be shared; each registration creates a separate document. `register` assumes inputs have been validated, length/format checked, and canonicalized in the service.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.Objects;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoUserRegistration {
    public enum Outcome { CREATED, REPLAY, USERNAME_TAKEN }

    private final MongoCollection<Document> users;

    public MongoUserRegistration(MongoCollection<Document> users) {
        this.users = users;
    }

    public Outcome register(
            String tenantId,
            String requestId,
            String fingerprint,
            String userId,
            String usernameCanonical
    ) {
        Document user = new Document("_id", userId)
                .append("tenantId", tenantId)
                .append("requestId", requestId)
                .append("requestFingerprint", fingerprint)
                .append("usernameCanonical", usernameCanonical);

        try {
            users.insertOne(user);
            return Outcome.CREATED;
        } catch (MongoWriteException ex) {
            // 11000 is duplicate key; other errors must preserve original error info.
            if (ex.getError().getCode() != 11000) {
                throw ex;
            }

            Document byRequest = users.find(and(
                    eq("tenantId", tenantId),
                    eq("requestId", requestId))).first();
            if (byRequest != null) {
                if (Objects.equals(
                        byRequest.getString("requestFingerprint"),
                        fingerprint)) {
                    return Outcome.REPLAY; // Same intent was already persisted.
                }
                throw new IllegalStateException(
                        "Idempotency key reused with different payload");
            }

            Document byName = users.find(and(
                    eq("tenantId", tenantId),
                    eq("usernameCanonical", usernameCanonical))).first();
            if (byName != null) {
                return Outcome.USERNAME_TAKEN;
            }

            // Could be a conflict on another index or a read not yet seeing the write.
            // Let upper layers classify/retry with a deadline; do not guess outcome.
            throw ex;
        }
    }
}
~~~

**Limitations of the example:** to return rich details on `REPLAY`, return the persisted `userId` and status rather than just an enum. For network errors or indeterminate commits, the service must also query by `(tenantId, requestId)` before retrying. Inspect duplicate key errors by relevant index or controlled lookups; a generic error code alone does not tell you which index conflicted. The `find` examples assume reading from the authoritative source with appropriate read concern/read preference settings.

At **single-document insert**, unique indexes are enforced by MongoDB as a contention barrier. Yet if you must insert a user **and** a quota record in another collection simultaneously to preserve an invariant, consider a **multi-document transaction** on a supporting deployment. Never treat two independent `insertOne` calls as one transaction.

### 5.3. Conditional Updates Also Have a "Winning Point"

For a `PENDING` order:

~~~javascript
db.orders.updateOne(
  { _id: "O-108", tenantId: "TENANT-A", status: "PENDING", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);
~~~

Two requests starting at version 7: at most one request updates successfully under the single-document filter. The other sees `modifiedCount = 0` or hits a concurrency conflict depending on context; it must never "force" a write by dropping the version condition. For `available >= quantity`, place `$gte` in the filter and `$inc` in the same `updateOne` to prevent TOCTOU.

**Do not equate `modifiedCount = 0` with "my request definitely lost."** It might be because the document does not exist, state changed, or an earlier write of **the same request** succeeded while its response was lost. Use a request ID/ledger if the domain needs to distinguish them.

## 6. Redis: `SET NX` Picks One Winner on Primary, but Leases Are Not Durable Unique Constraints

### 6.1. The Winning Moment of a Redis Key

On a healthy Redis primary, `SET key value NX` is atomic: if the key does not exist, one command succeeds; competing commands on the same key see it already exists. In Redis Cluster, **each key belongs to a single hash slot**, so single-key operations still have one execution point on the shard owning that slot.

~~~text
SET username:TENANT-A:minh U-101 NX -> OK   (wins on Redis primary)
SET username:TENANT-A:minh U-202 NX -> nil  (not applied)
~~~

Do not attach `EX 30` for **permanent username ownership**: after 30 seconds, someone else could claim the name while the old account still exists. Redis suits caches, temporary claims, or workloads accepting its durability model; for critical account constraints, keep unique constraints in a **durable authoritative source**.

### 6.2. Java With Jedis

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.SetParams;

public final class RedisNameClaim {
    private final JedisPool pool;

    public RedisNameClaim(JedisPool pool) {
        this.pool = pool;
    }

    public String claim(String tenantId, String canonicalName, String ownerId) {
        // Inputs are validated/escaped per the system's key namespace rules.
        String key = "name:" + tenantId + ":" + canonicalName;
        try (Jedis jedis = pool.getResource()) {
            String result = jedis.set(
                    key, ownerId, SetParams.setParams().nx());
            if ("OK".equals(result)) {
                return "CREATED";
            }
            String currentOwner = jedis.get(key);
            if (ownerId.equals(currentOwner)) {
                return "SAME_OWNER";
            }
            return "TAKEN";
        }
    }
}
~~~

**Note:** `get` after `SET NX` is **a second command**. If the owner can change due to deletion, expiration, or failover between the two commands, observed results may shift; the example assumes ownership keys do not expire and are not arbitrarily overwritten. `SAME_OWNER` only says it is the same owner, **not that it is the same request**: accurate replay requires also checking request ID and fingerprint in an appropriate ledger. Separate mechanisms are needed for renaming and releasing ownership. `JedisPool` is shared; `Jedis` resources must be returned to the pool.

### 6.3. Lua Arbitrates and Returns Outcomes in One Step

If you need an atomic `CREATED / REPLAY / TAKEN` decision on **a single Redis key**, use a Lua script:

~~~lua
-- KEYS[1]: validated key, ARGV[1]: verified ownerId.
local current = redis.call("GET", KEYS[1])
if current then
    if current == ARGV[1] then
        return 2  -- same owner; request ID/payload not yet verified
    end
    return 0      -- owned by someone else
end
redis.call("SET", KEYS[1], ARGV[1])
return 1          -- new owner recorded
~~~

Scripts run sequentially with other commands on the Redis server owning the key. On Redis Cluster, if a script touches **multiple keys**, they must map to the same hash slot per Cluster rules. Scripts do not provide transactions between Redis and MongoDB/Neo4j.

**Durability and failover:** Redis can replicate asynchronously; an `OK` from the primary is not by itself proof that uniqueness survives every failover or data-loss incident. `WAIT` can increase waiting for replicas to receive writes, yet does not turn Redis into a consensus commit protocol guaranteeing global invariants in every scenario. Never use non-durable Redis claims as the sole arbiter for money, inventory, or critical identities when the business cannot tolerate losing a decision.

### 6.4. Distributed Locks and the Returning Old Lock-Holder Problem

Suppose an application uses `SET lock:resource token NX PX 30000` so only one worker processes a resource:

~~~text
t0: Worker A acquires a 30-second lease, starts work.
t1: A pauses due to GC or network; the lease expires.
t2: Worker B acquires a new lease and writes data.
t3: A resumes, still thinking it holds the lock, and writes stale data.
~~~

This is why **a lock lease is insufficient for data correctness**. Deleting a lock must also verify the holder's own token rather than calling `DEL` blindly. For critical data, use **monotonically increasing fencing tokens checked by the write target**, or conditional updates/CAS at the authoritative database, so Worker A bearing an old token cannot write after B. Monotonically increasing tokens must come from a mechanism with suitable consistency/durability guarantees; `INCR` on a Redis instance subject to write loss during failover is not an absolute guarantee.

## 7. Cassandra: LWT `IF NOT EXISTS` Arbitrates on the Primary Key

### 7.1. Primary Key Must Represent the Unique Key

Cassandra can use **lightweight transactions (LWT)** for conditional writes. For usernames unique **per tenant**, design a claim table keyed on the exact logical key:

~~~sql
CREATE TABLE username_claims (
    tenant_id uuid,
    username_canonical text,
    user_id uuid,
    request_id uuid,
    fingerprint text,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

Each `(tenant_id, username_canonical)` pair is one claim partition/key. Ensure all contenders competing for **the same value** hit **the exact same normalized key**. If one writer uses `"Minh"` and another uses `"minh"`, they land on two separate Cassandra keys even though the business treats them as one.

~~~sql
INSERT INTO username_claims (
    tenant_id, username_canonical, user_id, request_id, fingerprint
) VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

LWT runs a consensus workflow for conditional updates within supported data scopes; one contender receives `[applied] = true`, while the other receives `false` or a contention/timeout error to handle. **The winning moment belongs to the acknowledged conditional write result**, not to a prior `SELECT` check.

### 7.2. Java Driver 4.x: Checking `wasApplied()`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.util.UUID;

public final class CassandraNameClaim {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public CassandraNameClaim(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare(
                "INSERT INTO username_claims " +
                "(tenant_id, username_canonical, user_id, request_id, fingerprint) " +
                "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean attempt(
            UUID tenantId,
            String canonicalName,
            UUID userId,
            UUID requestId,
            String fingerprint
    ) {
        var statement = insertIfAbsent.bind(
                tenantId, canonicalName, userId, requestId, fingerprint)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
~~~

This example uses `LOCAL_QUORUM` and `LOCAL_SERIAL` assuming appropriate cluster, datacenter, and replication configuration; consistency levels must be verified against requirements, especially with multi-datacenter clients. `false` means the claim was not applied, **not** whether it belongs to the same old request or another owner. The service should query the existing row and compare `requestId` and fingerprint to distinguish `REPLAY`/`TAKEN`. If the statement times out, never infer `wasApplied=false`: the commit outcome may still be unknown.

### 7.3. Scope Limits of LWT

An LWT on `username_claims` does not create a multi-partition transaction between the claim table and a `users_by_id` table. If the claim succeeds and writing the profile in another table fails, the claim can become "orphaned." You need a stateful workflow (e.g., `PENDING/ACTIVE` claim under a protected model), idempotent retries, completion confirmation, and conditional reconciliation/release.

**Do not blindly delete a claim on timeout:** another worker may have finished using it. If releasing is necessary, use an owner/version condition instead of an unconditional `DELETE`.

In Cassandra, `IF NOT EXISTS` also fails to enforce uniqueness for a `username` if the table's primary key includes a varying `day` or `event_time` component. For tenant-wide uniqueness, every claim write must go through the same logical key; time-bucketed projections must never act as identity arbiters.

## 8. Neo4j: Uniqueness Constraints Are the Real Guard, `MERGE` Is Not a Full Promise

### 8.1. Constraints for Nodes With Business Keys

In Neo4j 5, declare composite uniqueness:

~~~cypher
CREATE CONSTRAINT user_name_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.usernameCanonical) IS UNIQUE;
~~~

The constraint prevents two `:User` nodes from sharing the same value pair **when those properties are defined**. If the domain requires both `tenantId` and `usernameCanonical` to always exist, add validation and property existence constraints as supported by your edition/version; property uniqueness constraints do not replace required-field checks.

Create the user with parameters:

~~~cypher
CREATE (u:User {
  tenantId: $tenantId,
  usernameCanonical: $usernameCanonical,
  userId: $userId,
  requestId: $requestId
})
RETURN u.userId AS userId;
~~~

Two transactions concurrently creating `(tenantId, usernameCanonical)`: the constraint prevents both from **committing successfully** under the same key. The loser receives an appropriate constraint/transaction conflict error; the service must read the existing owner and decide between `REPLAY` and `USERNAME_TAKEN`. Never infer win order from query submission time.

### 8.2. `MERGE` and Contention

~~~cypher
MERGE (u:User {
  tenantId: $tenantId,
  usernameCanonical: $usernameCanonical
})
ON CREATE SET u.userId = $userId
RETURN u.userId AS userId;
~~~

`MERGE` expresses "find or create a pattern"; under concurrency, uniqueness requires **matching constraints/indexes**, error handling, and properly scoped transactions. Never assume `MERGE` automatically prevents duplicate nodes/relationships in a graph when constraints are absent or match patterns are complex.

If request A already owns the name, `MERGE` can return A's `userId` to B. **Do not treat that as B registering successfully.** Always verify the owner, tenant context, and request ID. If using `ON MATCH SET attempts = attempts + 1`, retries still mutate data; true idempotency requires an explicit contract.

### 8.3. Transaction Callbacks May Re-Execute

In the Neo4j Java Driver, the `session.executeWrite(tx -> ...)` callback is retried by the driver on certain transient errors. Therefore:

~~~java
// Scope illustration; createUserTx must be implemented by the application.
try (var session = driver.session()) {
    String userId = session.executeWrite(tx -> {
        // Only Neo4j operations, with stable request ID and parameters.
        return createUserTx(tx, tenantId, canonicalName, requestId);
    });
    // Emit notifications via a separate idempotent outbox/worker.
    return userId;
}
~~~

Do not send emails, process payments, or make external HTTP calls **inside** the callback without independent idempotency. Uniqueness errors representing business conflicts are not necessarily transient errors for the driver to retry; code must distinguish them instead of swallowing exceptions and retrying endlessly.

If uniqueness of a **relationship** is required (e.g., a member has at most one membership edge to a group), model the relationship or an intermediate claim entity with deterministic keys and appropriate constraints; do not assume node property uniqueness automatically prevents duplicate edges.

## 9. Direct Comparison: Who Arbitrates and When Can You Say "Won"?

| System | Where arbitration happens | Signal of success | Limits / trade-offs |
|---|---|---|---|
| **MongoDB** | Unique index, conditional update, or transaction commit within supported scope | Confirmed insert/transaction or `modifiedCount=1` for matching conditional filter | Sharding requires careful unique index design; commit timeouts/unknowns, retries, transaction conflicts |
| **Redis** | Atomic `SET NX` / Lua on the primary holding the key | `OK` / script returns created on primary | Failover and persistence affect durability; TTL/lease expiration; no shared commit with other DBs |
| **Cassandra** | LWT conditional write on primary key / supported scope | Confirmed `[applied]=true` | LWT latency, key/partition scope, multi-DC/consistency; no transactions across multiple projections |
| **Neo4j** | Uniqueness constraints and transaction commit | Transaction creating valid entity commits | `MERGE` does not replace constraints; callback retries; relationships and constraints must be modeled |

**Common thread:** both contenders must compete over **the exact same key recognized by the authoritative store**. If contenders write to two partitions, two independent clusters, two separate Redis primaries, or two different canonical values, they lack a shared arbitration point. In that case, redesign ownership rather than adding retries.

## 10. Transactions, Idempotency, and Repeated Requests

### 10.1. One Winner, Yet the HTTP Response Can Be Lost

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Java API
    participant DB as Authoritative data store
    C->>S: POST /users, requestId=K1
    S->>DB: INSERT unique(username), requestId=K1
    DB->>DB: COMMIT succeeds
    DB--xS: Response lost
    S--xC: HTTP timeout
    C->>S: Retry with same K1
    S->>DB: Lookup by K1, verify fingerprint
    DB-->>S: Owner already exists, same request
    S-->>C: Return original user creation result
~~~

If the server generates a fresh UUID `requestId` after a timeout, the retry may be told "username already taken" even though this user was the one who just succeeded. If code checks only the username, it might mistake a **different** request for a retry of the same intent. Keep the key stable and compare payload/fingerprint:

~~~text
K1 + (tenant=T1, username=minh, email=a@example.com) -> CREATED U-101
K1 + same normalized payload                  -> REPLAY U-101
K1 + (tenant=T1, username=minh, email=b@...)   -> CONFLICT: reused key
K2 + (tenant=T1, username=minh, email=b@...)   -> TAKEN: different owner
~~~

Store `requestId`/fingerprint and the authoritative outcome **in the same atomic unit as claiming the key** when the business requires strict accuracy. An independent ephemeral Redis key alongside a MongoDB transaction does not replace this.

### 10.2. Transactions Do Not Span Four Databases

Suppose an application:

1. Claims the username in MongoDB.
2. Writes Redis cache.
3. Inserts a Cassandra lookup row.
4. Creates a Neo4j node.

MongoDB's transaction alone does not roll back the other three operations. The proper design is usually **committing ownership at the source store**, emitting events via outbox/CDC, and updating projections via idempotent consumers. While projections lag, read uniqueness-critical decisions from the authoritative source or a read-barrier path; never let stale caches/projections permit duplicate claims.

If data in two stores are both meant to be authoritative, you need an orchestration/compensation protocol and explicit partial-failure contracts. Never write "atomic" when in reality it is just "two sequential calls."

## 11. Contention Cost, Key Selection, and Performance

High contention on a unique key does **not** mean you should remove the unique constraint. Identify which category the problem falls into:

| Situation | Approach to consider | Trade-offs |
|---|---|---|
| Many people registering the name `minh` | Keep unique constraint on the right key, fail fast for losers | This is real contention; two valid owners cannot be created simultaneously |
| Every like writing to one counter | Sharded counters/batching if total can lag; idempotency per like | Reads must merge; counts lag and cannot enforce strict invariants without extra design |
| Many workers updating the same version | CAS/optimistic concurrency + bounded backoff | High conflict/retry rates under extreme hot workloads |
| Lock lease held too long | Shrink critical section, use fencing tokens and deadlines | Adds state/coordination; still must analyze failover |
| Unique index hit across many keys | Choose well-distributed keys/shard keys; verify unique enforcement | Alters routing, queries, and index overhead |
| Cassandra LWT on one hot key | Reduce contender count, batch/serialize ownership | LWT has overhead; do not split a strict uniqueness invariant into independent keys |

**Do not create 16 copies of a username claim to "reduce heat"**: spreading the same logical key across 16 independent partitions allows 16 people to win at once. For uniqueness, one consistent arbitration point is **a feature to preserve**, while performance should be tuned via contender volume, indexes, timeouts, and loser handling.

### 11.1. Measure the Right Metrics

- Concurrent requests claiming a key, duplicate/contention rate, and rejections due to uniqueness.
- Latency from claim start to commit/response; track p50/p95/p99, not just averages.
- Transaction conflicts, deadlocks/lock waits (where applicable), Mongo duplicate keys, Cassandra LWT contention, and Neo4j constraint violations.
- Redis latency/blocked clients, replication lag, lease expirations, and counts of fenced stale owners.
- Timeouts/unknown outcomes, reconciliations by request ID, and time to return committed outcomes.
- Orphaned claim rate across multi-table/store updates, outbox/projection lag, and compensation counts.

Never put raw canonical usernames, tokens, or sensitive IDs into high-cardinality metric tags. Use trace/correlation IDs and bounded/anonymized data per policy.

## 12. Testing: Deliberately Trigger Real Races

### 12.1. Minimum Matrix

| Test | How to trigger contention | Required result |
|---|---|---|
| Two registrations for same name | Two concurrent HTTP requests with different `requestId`s, same `(tenantId, usernameCanonical)` | Exactly **one owner** at the authoritative store |
| Case-variant contention | `Minh` and `minh` in a case-insensitive system | Same canonical key, never two owners |
| Same request resent | Two requests with same key/payload | Single effect, proper replay response |
| Same request key with altered payload | One key, two fingerprints | Do not create two effects; clear conflict error |
| Two tenants same username | Different `tenantId` | Both allowed if contract scopes uniqueness per tenant |
| Lost response after commit | Drop response after database commits | Retry looks up owner, does not treat request as failed |
| MongoDB versioned update | Two commands with same `version=7` | At most one updates version cleanly, no lost updates |
| Expired Redis lock | A pauses past TTL, B takes new lock | A cannot overwrite B when source checks fencing/CAS |
| Cassandra LWT | Two `IF NOT EXISTS` contenders for same primary key | One applied, other not applied / reconciled with actual state |
| Neo4j uniqueness | Two transactions creating same `User(tenant, name)` | Never commit two nodes with the same key |
| Multi-store projection lag | MongoDB chose owner, cache/graph not synced yet | New claim API never lets stale projection pick a second owner |
| Crash between claim and profile | Cassandra claim succeeds yet profile not created | Verified recovery/compensation path; never reassign owner arbitrarily |

### 12.2. Concurrency Test Pseudocode

~~~java
// Integration test idea: run 2 requests at roughly the same time.
var gate = new java.util.concurrent.CountDownLatch(1);
var pool = java.util.concurrent.Executors.newFixedThreadPool(2);
try {
    var a = pool.submit(() -> {
        gate.await();
        return register("TENANT-A", "minh", "K-A");
    });
    var b = pool.submit(() -> {
        gate.await();
        return register("TENANT-A", "minh", "K-B");
    });
    gate.countDown();

    var resultA = a.get();
    var resultB = b.get();

    // Only one request may end up CREATED.
    // QUERY THE DATABASE to verify real owner count, not just HTTP status.
    assertExactlyOneCreated(resultA, resultB);
    assertSingleOwnerAtAuthoritativeStore("TENANT-A", "minh");
} finally {
    pool.shutdownNow();
}
~~~

This is **illustrative harness code**; `register` and `assert...` must be implemented in an integration test. A latch starts threads near-simultaneously but does not guarantee commands hit the database on the exact same nanosecond; run multiple iterations with fault injection and check write histories across clients. Single-threaded repository mocks cannot prove a real database arbitrates contention properly.

### 12.3. Tests Must Verify Side Effects

Beyond final user or record counts, verify **welcome emails, outbox events, account counters, provisioned permissions, graph data, and caches**. Having "unique index still has only one user" is not truly correct if both A and B sent emails, deducted quotas, or issued tokens outside the transaction before knowing who won.

## 13. Practice Exercises With Guided Answers

### Exercise 1 — Where Does Pre-Checking Fail?

A service calls `findByUsername("minh")`; if empty, `insert(user)`. Two requests run on two Java instances. Why does `synchronized` in the service not solve the root problem?

**Hint:** A Java lock protects only one JVM instance; two instances remain independent. Even on a single instance, data can be written by consumers/admin services. You need a unique constraint or conditional write at the authoritative source where the winner is arbitrated atomically.

### Exercise 2 — Who Wins First?

A sends a request at `10:00:00.000`; B sends at `10:00:00.003`. B is confirmed as the claim winner by the database; A gets a conflict. Is that a bug?

**Hint:** Not necessarily. Without a contract promising "earlier client send time wins," client dispatch time does not decide the winner; network, scheduling, and commit order determine arbitration. If business logic strictly requires chronological priority, you need an authoritative sequencer/priority mechanism and dedicated contention policy.

### Exercise 3 — MongoDB Index Missing Tenant

The application allows `"minh"` to exist in two different tenants, yet the unique index is only `{ usernameCanonical: 1 }`. What happens?

**Hint:** The index will reject registration in the second tenant even though business rules allow it. Fix it to a composite unique key `(tenantId, usernameCanonical)` after inspecting existing data and sharding strategy; all query/write paths must include the tenant scope.

### Exercise 4 — Expired Redis Lock

Worker A takes a 5-second lock and stalls for 8 seconds. Worker B acquires a new lock and writes version 12. A resumes and writes version 11. Why was the Redis lock insufficient, and what is missing?

**Hint:** The lease expired, making A a stale holder. The write target must reject stale versions or fencing tokens, or enforce CAS/version at the authoritative source. A lock only limits active holders during a lease window and cannot protect against paused workers.

### Exercise 5 — Cassandra Primary Key With Wrong Scope

Username claims are written to `claims_by_day` keyed by `((tenantId, day), usernameCanonical)`. Today `"minh"` is claimed; tomorrow someone else claims it. Does `IF NOT EXISTS` preserve long-term uniqueness?

**Hint:** No. A different day is a different partition/primary key, so both can apply. Use a claim table stably keyed on `(tenantId, usernameCanonical)` with a clear lifecycle; per-day tables should only be projections if needed.

### Exercise 6 — Is Neo4j `MERGE` Enough?

Code runs `MERGE (u:User {usernameCanonical:$name})` without a unique constraint; two transactions run concurrently and each increments `registeredCount`. Does this guarantee only one user and one increment?

**Hint:** No. Create the appropriate node identity constraint, classify constraint conflicts, return the existing owner on replay, and execute counters/outbox within a protected commit or idempotent projection. `MERGE` does not automatically make all side effects idempotent.

## 14. Checklist for Java Applications

Before claiming "only one request wins under contention," verify:

1. **Is the logical key clear?** Does it include tenant, canonical name, operation, request ID, and lifecycle scope?
2. **Who is the authoritative source?** Do both contenders actually hit the same arbitration mechanism?
3. **What is the winning moment?** Unique constraint, CAS, `SET NX`, LWT, or transaction commit? What does it guarantee after failover?
4. **What error does the loser get?** Are duplicate retries of the same request distinguished from another contender?
5. **How are post-commit timeouts handled?** Is there a ledger to look up outcomes without executing side effects twice?
6. **Are secondary changes atomic?** Could reservations, quotas, counters, outboxes, emails, or projections be updated wrongly when only one side wins?
7. **Can locks/leases expire?** Are stale workers blocked via fencing/CAS at the write target?
8. **Do partitioning and replication preserve uniqueness as expected?** Especially with MongoDB sharding, Redis failover, and Cassandra multi-DC.
9. **Was real concurrency tested?** Have two instances, races, retries, duplicates, failovers, and final source state been verified?

**Conclusion:** Uniqueness is not the result of "checking whether it exists yet," but an **invariant enforced by the authoritative store at a protected arbitration point**. MongoDB uses unique indexes/conditional updates, Redis offers atomic single-key operations subject to durability and lease limits, Cassandra uses LWT on properly keyed tables, and Neo4j relies on constraints and transactions. Alongside them, the Java application must manage idempotency, retries, indeterminate commits, and side effects so the true winner is the sole party receiving valid business effects.
