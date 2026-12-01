# Examples in Redis, DynamoDB, or Other Systems with Explicitly Scoped Guarantees

## 1. From the Key–Value Idea to Real Systems

The **key–value model** stores data as a mapping from a **unique key within a defined scope** to a **value**. The core mental model is straightforward: knowing the key lets you retrieve, create, update, or delete the corresponding value.

~~~text
key                             value
----------------------------------------------------------------
session:user-17:token-8f2       {"userId":"17","role":"student"}
cart:user-17                    {"lines":[{"sku":"B01","qty":2}]}
stock:sku-B01                   42
feature:course-recommendation   "enabled"
~~~

However, describing "reads and writes by key" is not enough to operate a reliable system. You also need to answer:

- **Uniqueness scope:** Is the key unique within a table, a database, a tenant, or across the whole application?
- **Atomicity:** When two requests update the same key concurrently, can lost updates happen?
- **Read consistency:** After a successful write, is a subsequent read guaranteed to see the new value?
- **Durability:** After receiving a success response, can data still be lost if a process or server crashes?
- **Multi-key operations:** Can two operations on two different keys succeed or fail together?
- **Partitioning and multi-region:** Do guarantees on a single host or region still hold when data replicates elsewhere?
- **Expiration:** TTL helps clean up data, yet does it guarantee deletion at an exact timestamp?

Within NoSQL, **Redis** and **Amazon DynamoDB** both expose key–value-style operations, yet they differ sharply in architecture and guarantees. Redis is commonly used for low-latency caches, sessions, counters, and data structures. DynamoDB is a managed NoSQL database organizing data in tables with primary keys and item attributes.

This lesson practices representative operations on both systems while **explicitly stating the scope over which each correctness claim holds**. Never project one product's traits onto all key–value databases.

## 2. Concepts That Must Be Distinguished

### 2.1. Key, Value, Item, and Partition

In Redis, each key points to a value of a supported Redis type such as string, hash, list, set, or sorted set. Thus a "value" is not always plain text: it can be a collection of elements with dedicated Redis commands.

In DynamoDB, each **item** is a set of attributes; its **primary key** is defined in one of two forms:

1. **Partition key:** a single partition-key attribute.
2. **Partition key + sort key:** a composite of two attributes forming the item's primary key.

Two items in a table may share a partition key when a sort key is defined, yet no two items may share the same **partition key and sort key pair**. Duplicate values in non-key attributes are not rejected automatically.

Example table with primary key (PK, SK):

| PK | SK | Other Attributes |
|---|---|---|
| USER#17 | PROFILE | name = An |
| USER#17 | CART | totalItems = 2 |
| USER#17 | ORDER#1001 | status = PAID |
| USER#17 | ORDER#1002 | status = PENDING |

Storing multiple item types under one shared partition key is **a design pattern**, not a mandatory rule. Choose keys around actual access paths and load patterns.

### 2.2. Atomicity, Consistency, Isolation, and Durability

These terms are often mixed up:

| Property | Core Question | Example |
|---|---|---|
| **Atomicity** | Can a single operation succeed partially? | Can decrementing a counter be interleaved mid-step? |
| **Read consistency** | Which version does a read observe? | Does a read right after a write see the new value? |
| **Isolation** | Can concurrent operations observe intermediate states or interfere? | Do two money transfers preserve total balance invariants? |
| **Durability** | How are acknowledged writes protected against failures? | Can restarts or failovers lose recent writes? |
| **Availability** | Does the service keep serving requests during faults or network partitions? | Does losing one partition cause reads/writes to fail? |

An **atomic single-key operation** does not equal an **atomic multi-key transaction**. Likewise, strongly consistent reads do not imply multi-region updates coordinate instantaneously.

### 2.3. Conceptual Comparison of Guarantees

| Dimension | Typical Redis | Typical DynamoDB |
|---|---|---|
| Data addressing | Key within a logical database or configured keyspace | Primary key within a table |
| Single-object operations | Single commands execute atomically on the Redis server owning the key | Single-item writes can include atomic condition expressions |
| Multiple objects | MULTI/EXEC or Lua/Functions have specific scopes and limits; Redis Cluster enforces hash-slot rules | Supports multi-item transactions via transaction APIs within service limits |
| Read after write | Depends on read target: primary, replica, failover, and config | Supports eventually consistent or strongly consistent options on eligible reads |
| Durability | Depends on configured RDB/AOF, fsync, replication, and failover | Managed durable storage within service guarantees; cross-region visibility is separate |
| TTL | Commands set key expiration; keys may also be evicted by memory policy | TTL attribute drives asynchronous background deletion, not exact-second removal |
| Uniqueness beyond primary key | Typically modeled via reservation keys and conditional writes | Modeled via primary keys or conditional/transaction patterns; no general SQL-like unique index |

**Table caveat:** This is a directional summary. Exact guarantees must be verified against the specific version, deployment mode, topology, replication settings, region setup, and APIs in use.

## 3. Redis Example: Storing User Sessions with TTL

### 3.1. Scenario

A learning application needs short-lived session state. The client holds a random token; the server uses the authenticated token to look up session data. Redis CLI example:

~~~redis
SET session:token-8f2 "{\"userId\":\"17\",\"role\":\"student\"}" EX 1800 NX
GET session:token-8f2
TTL session:token-8f2
DEL session:token-8f2
~~~

Role of each option and command:

- **SET key value**: stores a string value.
- **EX 1800**: requests key expiration after 1,800 seconds.
- **NX**: writes only if the key does not exist when Redis executes the command.
- **GET**: retrieves the value if the key still exists.
- **TTL**: checks remaining seconds; returns special codes when absent or lacking expiration.
- **DEL**: deletes the key.

Combining **SET ... EX ... NX** in **one command** performs conditional creation and attaches a lifetime without leaving a gap between separate commands.

### 3.2. Scope of Guarantees

**Guaranteed:** On the Redis primary executing the command, SET with NX and EX executes as one atomic command. Two concurrent requests targeting **the same key** along the same execution path cannot both succeed while the key remains present and unexpired.

**Not automatically guaranteed:**

- Redis does not automatically preserve session keys across every failure mode. Recovery depends on persistence, replication, and failover configuration.
- A command succeeding on the primary does not automatically mean replicas received and durably persisted it.
- Once a key expires, NX can create a brand-new value under the same key name per session rules.
- TTL is not a millisecond-exact job scheduler; never rely on "key deleted at exact timestamp X" as a guaranteed business event.
- Session tokens must be sufficiently random and secret; short demo tokens here are illustrative only. Redis never authenticates callers merely because a key exists.

For real login sessions, avoid storing overly sensitive data in exposed forms; enforce ACLs, TLS, token hygiene, expiration rules, and proper session revocation.

### 3.3. Watch Out for TTL When Updating Sessions

Example:

~~~redis
SET session:token-8f2 "{\"userId\":\"17\",\"role\":\"teacher\"}"
TTL session:token-8f2
~~~

A plain overwriting SET can clear the existing expiration on the key. To preserve TTL, use an appropriate option or pattern (such as `KEEPTTL` on supported Redis versions), or explicitly reapply `EX` per application policy.

This has security consequences: updating a role or session payload without preserving TTL can accidentally turn a short-lived session into one that never expires.

## 4. Redis: Atomic Counters and Conditional Updates

### 4.1. Why Can GET-Then-SET Lose Updates?

Suppose a view counter exists:

~~~redis
SET views:course-17 10
~~~

Two workers concurrently execute:

~~~text
Worker A: GET views:course-17 -> 10
Worker B: GET views:course-17 -> 10
Worker A: SET views:course-17 11
Worker B: SET views:course-17 11
~~~

After two increments, the counter is 11 instead of 12. This is a **lost update** caused by running read–compute–write in application code outside an atomic boundary.

Redis provides:

~~~redis
INCR views:course-17
INCRBY views:course-17 5
DECR views:course-17
~~~

**Scoped guarantee:** INCR and its variants execute as single atomic commands on the Redis server handling that key. Concurrent clients cannot interleave inside them like app-side GET-then-SET.

**Limit:** If a client sends INCR, Redis increments it, the response is lost, and the client **retries** INCR, the value increments a second time. **Atomicity does not equal idempotency**. Counting a business event exactly once requires an event identifier and deduplication logic.

### 4.2. INCR and EXPIRE: Two Commands Are Not Automatically One Operation

Suppose we count requests in a time window:

~~~redis
INCR rate:client-17:minute-1200
EXPIRE rate:client-17:minute-1200 60
~~~

If the client or network fails between INCR and EXPIRE, the key may end up without a TTL. Calling EXPIRE on every request can also **keep extending the deadline**, turning a fixed window into a sliding window.

An illustrative Lua script setting TTL **only when the counter hits 1**:

~~~lua
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

Invoked via EVAL in the Redis CLI:

~~~redis
EVAL "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],tonumber(ARGV[1])) end; return n" 1 rate:client-17:window-1200 60
~~~

**Guaranteed:** Commands inside the script execute on Redis without interleaving other client commands within that server's execution scope. This fits combining INCR and EXPIRE cleanly.

**Limits:**

- Long or CPU-heavy Lua scripts block Redis execution; keep scripts fast.
- In Redis Cluster, keys touched by a script must obey hash-slot co-location rules and version limits.
- If a script hits a runtime error after performing earlier writes, do not assume **full relational-database-style transaction rollback**.
- A window counter is only an **illustrative** rate limiter; production limiters must specify fixed window, sliding window, or token bucket along with boundary and retry behavior.

### 4.3. What Do MULTI/EXEC and WATCH Solve?

Redis provides command grouping:

~~~redis
MULTI
INCR balance:wallet-1
INCR balance:wallet-2
EXEC
~~~

Commands queue into a transaction and execute sequentially without interleaving other clients' commands during EXEC. However, **Redis MULTI/EXEC does not automatically roll back earlier succeeded commands if a later command fails at runtime**. Never treat it as equivalent to multi-row SQL ACID transactions.

**WATCH** provides optimistic concurrency control: the client watches a key, reads its value, then runs MULTI/EXEC. If the key mutates before EXEC, the watched transaction aborts and the client retries per policy.

~~~text
WATCH wallet:A
GET wallet:A
// Application computes new value and checks preconditions
MULTI
SET wallet:A <newValue>
EXEC
~~~

This is a **mental pattern**, not a runnable verbatim script, since the application computes values in between. Reading with GET alone is unsafe; WATCH paired with checking EXEC's outcome determines whether the mutation succeeded against the observed version.

## 5. Redis: Cache-Aside and What a Cache Does Not Guarantee

### 5.1. Scenario

A system stores a courses table in its primary database. Course details are read heavily but updated infrequently. Redis acts as a cache.

~~~mermaid
flowchart TD
    A["Client requests course C17"] --> B["App GET course:C17"]
    B --> C{"Cache hit?"}
    C -->|Yes| D["Return cached value"]
    C -->|No| E["Read from primary data store"]
    E --> F["SET cache with TTL"]
    F --> G["Return data"]
~~~

Example:

~~~redis
GET course:C17
SET course:C17 "{\"title\":\"NoSQL Fundamentals\",\"version\":12}" EX 300
~~~

A 300-second TTL is merely an **illustrative value**. Choose lifetimes based on freshness requirements, mutation frequency, and tolerance for stale reads.

### 5.2. Scope of Guarantees

**Guaranteed:** If Redis returns an existing value, the application may use it according to cache policy. Once expired, Redis treats reads under key-expiration semantics and returns not found.

**Not automatically guaranteed:**

- Cached values are **not guaranteed to match the latest primary version**. If the source updates before cache refresh or invalidation, clients see stale data.
- TTL bounds retention per policy; it does not synchronize two stores.
- Cache data can disappear on restarts, failovers, or **eviction** under memory policies; applications must handle cache misses.
- Two clients can miss simultaneously and query the primary store together (cache stampede).
- A slow reader can overwrite a freshly updated cache entry with older data unless versioning or conditional writes prevent it.

A common pattern is **cache-aside**: on miss, load from primary and populate cache; on writes, actively invalidate or update cache per workflow. For data requiring strict real-time accuracy—like balances or sensitive permissions—carefully verify whether caching belongs on the decision path at all.

## 6. Redis Cluster, Replicas, and "Atomicity" Scope

Standalone single-primary Redis differs from replicated Redis or Redis Cluster.

### 6.1. One Server Executing Commands

A SET NX or INCR command executes atomically on the server handling it. That is the scope relied upon in earlier examples.

### 6.2. Primary and Replicas

Redis typically replicates from primary to replicas **asynchronously**. Therefore:

- Replicas may lag behind writes just acknowledged by the primary.
- During failover, recent un-replicated writes can be lost depending on timing and configuration.
- Success on the primary is not a promise that all replicas persisted the write durably.

Redis provides mechanisms like `WAIT` or `WAITAOF` in supported setups to wait for certain replication or persistence conditions. Still, verify **exactly what condition was acknowledged**; neither provides an unconditional promise of zero write loss under every failure.

### 6.3. Redis Cluster and Multiple Keys

Redis Cluster partitions keys across hash slots. Many multi-key operations and scripts cannot span keys residing in different slots.

Example keys using hash tags:

~~~text
cart:{user17}:items
cart:{user17}:summary
cart:{user18}:items
~~~

The first two share `{user17}` inside curly braces and thus map to the same hash slot under Redis Cluster rules; the third need not share that slot.

**Benefit:** Keys mutated together can be co-located in one slot to use supported multi-key commands.

**Limit:** Pinning too many keys to one slot creates load skew. Sharing a slot satisfies routing rules for certain commands, yet does not create cluster-wide transactions or survive every failover unscathed.

### 6.4. Caution on Distributed Locks

A common temporary lock pattern is:

~~~redis
SET lock:job-17 random-owner-token NX PX 10000
~~~

This acquires a lock on **one key on the executing Redis instance** for the specified lease duration, yet is insufficient to prove "only one actor can touch an external resource" across slow networks, lease expirations, or failovers.

If worker A acquires a lease, pauses past expiration, worker B acquires the lock, and A resumes, both workers can mutate the external target concurrently. Strict invariants require mechanisms like **fencing tokens** verified by the target system, versioned conditional writes, or a consensus-backed coordinator. Redis `SET NX` with TTL alone does not provide those guarantees.

## 7. DynamoDB Example: Key–Value Table for Shopping Carts

### 7.1. Key Design

Suppose an application stores each user's current cart in a DynamoDB table named `LearningStore`:

| PK | SK | items | updatedAt |
|---|---|---|---|
| USER#17 | CART#CURRENT | List of SKUs and quantities | Last updated timestamp |
| USER#18 | CART#CURRENT | List of SKUs and quantities | Last updated timestamp |

To access user 17's cart, both PK and SK are known. This is an **access-key-driven model**. If you also need to query carts by status, total value, or date across all users, design additional access paths, indexes, or structures; never assume primary-key GETs handle arbitrary filters.

### 7.2. Reading an Item by Primary Key

JavaScript example using AWS SDK for JavaScript v3 with the Document Client:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  GetCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

const result = await client.send(new GetCommand({
  TableName: "LearningStore",
  Key: {
    PK: "USER#17",
    SK: "CART#CURRENT"
  },
  ConsistentRead: true
}));

console.log(result.Item);
~~~

Key points:

- **GetItem/GetCommand** fetches an item using its complete primary key.
- **ConsistentRead: true** requests a strongly consistent read on DynamoDB-supported targets, such as base-table reads within the same Region.
- A strongly consistent read **is not a pre-write lock**. Immediately after the read returns, another request can mutate the item.

**Guarantee scopes for DynamoDB reads:**

| Read Target / Type | Consistency Behavior to Understand |
|---|---|
| Base table item read in one Region | Eventually consistent by default; supports strongly consistent reads where applicable |
| Local secondary index (LSI) | Can support strongly consistent reads |
| Global secondary index (GSI) | Eventually consistent reads only; does not support `ConsistentRead: true` |
| Replicas in another Region | Depends on Global Tables mode/replication config; strong reads in one Region do not imply global strong consistency |

"Strongly consistent" must always be qualified by **target object, Region, and deployment mode**. It never prevents lost updates from an unconditional GET-then-PUT.

### 7.3. Creating a New Cart Without Overwriting

~~~javascript
import { PutCommand } from "@aws-sdk/lib-dynamodb";

await client.send(new PutCommand({
  TableName: "LearningStore",
  Item: {
    PK: "USER#17",
    SK: "CART#CURRENT",
    items: [],
    updatedAt: new Date().toISOString()
  },
  ConditionExpression: "attribute_not_exists(PK)"
}));
~~~

If an item with that PK/SK pair already exists, the condition fails and the write is rejected. Concurrent requests creating **an item with the same primary key** serialize at the conditional write—never replace this with "Get then Put."

**Scope:** The condition evaluates against the target item in the table within the receiving Region. It is not a global uniqueness constraint across arbitrary attributes, nor does it alter multi-region replication semantics.

When creation fails, distinguish conditional-check failures from permission errors, throttling, or service errors. Never infinitely retry a request failing due to a key collision.

## 8. DynamoDB: Atomic Conditional Updates

### 8.1. Non-Negative Inventory Example

Suppose an item looks like:

~~~json
{
  "PK": "STOCK#SKU-42",
  "SK": "WAREHOUSE#HCM",
  "available": 1,
  "version": 7
}
~~~

Two shoppers try to buy one unit simultaneously. Wrong approach:

~~~text
A reads available = 1
B reads available = 1
A writes available = 0
B writes available = 0
~~~

Both unconditional writes succeed, causing the app to create two orders for a single item in stock.

Instead, use **UpdateItem with ConditionExpression**, combining check and decrement in one atomic operation:

~~~javascript
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

await client.send(new UpdateCommand({
  TableName: "LearningStore",
  Key: {
    PK: "STOCK#SKU-42",
    SK: "WAREHOUSE#HCM"
  },
  UpdateExpression: "SET available = available - :one",
  ConditionExpression:
    "attribute_exists(PK) AND available >= :one",
  ExpressionAttributeValues: {
    ":one": 1
  },
  ReturnValues: "ALL_NEW"
}));
~~~

**Guaranteed:** Within this DynamoDB operation on the target item, if `available` is below 1 when evaluated, the decrement fails; there is no application-level "read-then-write" gap.

**Not automatically guaranteed:** Deducting inventory and **creating an order in another item** do not succeed together automatically. If one commits and the other fails, you need a multi-item transaction or a stateful/reconciled workflow.

### 8.2. Versioning to Prevent Blind Overwrites

For a cart item at `version = 7`, the application can enforce:

~~~javascript
await client.send(new UpdateCommand({
  TableName: "LearningStore",
  Key: {
    PK: "USER#17",
    SK: "CART#CURRENT"
  },
  UpdateExpression:
    "SET items = :items, version = version + :one",
  ConditionExpression: "version = :expected",
  ExpressionAttributeValues: {
    ":items": [{ sku: "B01", qty: 2 }],
    ":one": 1,
    ":expected": 7
  }
}));
~~~

If someone else already bumped `version` from 7 to 8, the stale client receives a conditional-check failure, allowing it to re-read, merge, or return a conflict.

**Note:** This assumes `version` already exists as a number. New items need explicit version initialization and update rules. Single-item CAS still does not enforce cross-item invariants.

### 8.3. Atomicity Differs from Idempotency

Suppose the conditional stock deduction succeeds, yet the response drops in transit. The client retries the same decrement command; if stock remains, the second command **can also succeed**.

That is not an atomicity bug: each decrement executed faithfully. The bug is deducting twice for **one purchase intent**. Use an idempotency key or order-state tracking so one business event applies at most once.

## 9. DynamoDB: Multi-Item Transactions

### 9.1. Reserving a Seat and Creating a Booking

Suppose a seat for showtime S1 has key:

~~~text
PK = SHOW#S1
SK = SEAT#A10
~~~

And a booking record uses key:

~~~text
PK = BOOKING#B9001
SK = META
~~~

To avoid double-booking a seat while creating the booking atomically, use **TransactWriteItems**. Example:

~~~javascript
import { TransactWriteCommand } from "@aws-sdk/lib-dynamodb";

await client.send(new TransactWriteCommand({
  TransactItems: [
    {
      Put: {
        TableName: "LearningStore",
        Item: {
          PK: "SHOW#S1",
          SK: "SEAT#A10",
          bookingId: "B9001",
          state: "HELD"
        },
        ConditionExpression: "attribute_not_exists(PK)"
      }
    },
    {
      Put: {
        TableName: "LearningStore",
        Item: {
          PK: "BOOKING#B9001",
          SK: "META",
          seat: "A10",
          showId: "S1",
          state: "HELD"
        },
        ConditionExpression: "attribute_not_exists(PK)"
      }
    }
  ]
}));
~~~

**Scoped guarantee:** DynamoDB transactions execute grouped writes atomically within the supported API, table, account/Region, and item-count limits. If the seat condition fails, the transaction will not leave an orphaned booking from the second Put.

**Limits to remember:**

- Transactions have strict limits on operation count, total payload size, and item access rules; never use them for unbounded batch updates.
- Never assume transactions span multiple Regions or external systems like payment gateways.
- With Global Tables, cross-region replication and consistency depend on the Global Tables mode. A single-Region transaction does not automatically produce an instant global atomic snapshot across every Region in all modes.
- On timeouts, the transaction may still have committed. Transaction APIs support client request tokens for idempotency within service time windows and rules; respect those bounds in application logic.

The example uses two permanent items to highlight the "one seat, one booking" invariant. Real applications also need **hold expiration**, payment, cancellation, refunds, and conditional state transitions—never rely solely on TTL to release seats on time.

### 9.2. Scenarios Requiring Design Beyond Transactions

Suppose an application must:

1. Create a booking.
2. Deduct inventory.
3. Send a charge request to an external payment provider.
4. Send a confirmation email.

A DynamoDB transaction can coordinate items inside its API scope, yet cannot force **external payment gateways and email providers** to commit inside that transaction.

A production solution typically includes:

- Explicit states: PENDING / RESERVED / PAID / FAILED / EXPIRED.
- Idempotency keys for payment requests.
- Outbox tables or queues for post-commit side effects.
- Bounded retries and reconciliation for ambiguous outcomes.
- Compensating actions when a multi-step flow fails partway.

This is **multi-step workflow orchestration**, not a single key–value operation.

## 10. DynamoDB: TTL Does Not Mean On-Time Deletion

DynamoDB supports TTL using an attribute holding Unix epoch seconds.

Example item:

~~~json
{
  "PK": "SESSION#T100",
  "SK": "META",
  "userId": "17",
  "expiresAt": 1795000000
}
~~~

Here **expiresAt** is configured as the table's TTL attribute. The number is illustrative; real applications compute Unix epoch seconds from the intended deadline.

**Guaranteed:** When enabled with valid numeric timestamps, the service identifies expired items and deletes them **asynchronously** in the background.

**Not guaranteed:**

- DynamoDB does not promise deletion at the exact `expiresAt` second. Expired items can still appear in queries/reads until background deletion runs.
- TTL does not automatically deny access to an expired session.
- TTL is not a task queue for triggering time-exact business workflows.

Accordingly, when reading sessions, the app must compare `expiresAt` against current time and **reject expired sessions** even if the item still sits in the table. Conditional updates/reservations must also guard on state and timestamp if expired items must never be reused.

Core distinction:

| Feature | Redis EX/PEXPIRE | DynamoDB TTL |
|---|---|---|
| Deadline semantics | Key expires so reads treat it as nonexistent once past deadline | Marks item eligible for background deletion |
| Physical cleanup | Active/passive reclamation; not an exact callback timer | Asynchronous deletion, not immediate |
| Suitable as a "job scheduler"? | No | No |
| Must app check business validity/time separately? | Yes | Yes, especially since expired items may linger before removal |

## 11. DynamoDB Consistency and Durability Boundaries

### 11.1. Read Consistency Within One Region

DynamoDB supports **eventually consistent reads** and, where applicable, **strongly consistent reads**. Read mode affects latency/cost and which values can be observed.

Example:

~~~text
T1: Writer updates U17's CART.
T2: Reader queries the table in the same Region.
~~~

With eventually consistent reads, an immediate read may return stale data. With strongly consistent reads on supported targets, DynamoDB guarantees observing the latest acknowledged write **within that scope**.

Still, two clients both reading "empty cart" and overwriting blindly still cause lost updates without conditional writes. Strong reads **never replace** conditional updates.

### 11.2. GSIs Are a Different Read Model

Suppose an app creates a GSI to query orders by status and creation time:

~~~text
GSI-PK = ORDER_STATUS#PENDING
GSI-SK = createdAt
~~~

GSIs enable querying by alternate keys outside the table's primary key. However, GSIs update asynchronously and support only eventually consistent reads. An item whose status just changed may temporarily lag in GSI queries.

If "one seat cannot be booked twice" is a strict invariant, never Query a GSI to check "no booking found" before writing. Enforce protection via atomic conditional writes or transactions on the authoritative item/key.

### 11.3. Global Tables: Do Not Extrapolate One Region to All Regions

DynamoDB Global Tables operate across multiple Regions. Guarantee scopes depend on **deployment mode and consistency level**:

- Under **eventually consistent** multi-Region replication, updates do not appear instantaneously everywhere; concurrent cross-region writes can conflict and follow conflict-resolution rules.
- **Multi-Region strong consistency** modes (where supported and configured) carry specific constraints on reads/writes, Regions, and availability; never assume all global tables share identical strength.
- Single-Region transactions and cross-Region replication represent **two distinct guarantee boundaries**. Match business requirements against docs for the exact mode used.

For example, a globally unique username cannot rely on conditional creation **within individual Regions independently** if the configuration permits independent writes in two Regions without strong cross-region coordination.

### 11.4. Durability, Backups, and Recovery

DynamoDB is a managed storage service engineered for durability per service design. Yet **durability does not mean automatic recovery from business errors**:

- A valid accidental delete is still executed as a valid write.
- Corrupted data written by buggy app code replicates just like valid data.
- Backups/PITR, if enabled, have their own retention and recovery scopes.
- Restoring one table does not synchronize external payment gateways or downstream services.

Establish backup, restore, audit, and destructive-operation safeguards matching your data's criticality.

## 12. Direct Comparison Across Business Scenarios

### 12.1. Login Sessions

| Requirement | Redis | DynamoDB |
|---|---|---|
| Fetch session by token | Key-based GET | Primary-key GetItem |
| Expiration | EX/PEXPIRE; key expires per Redis semantics | `expiresAt` + TTL; app must validate deadline |
| Create only if absent | `SET ... NX ... EX` | PutItem + `attribute_not_exists` |
| Read latest state | Read primary in appropriate scope; replicas may lag | Strong reads where API/target/Region support it |
| Persistent storage | Depends on persistence/replication/failover | Managed durable storage; still needs backup/lifecycle policies |

Never choose Redis just because it is "fast" or DynamoDB just because it is "durable" while ignoring access patterns, cost, freshness, data volume, and tolerance for lost sessions.

### 12.2. Enforcing Unique Usernames

| Requirement | Redis | DynamoDB |
|---|---|---|
| Username reservation key | `username:T1:alice` | `PK = USERNAME#T1#alice`, `SK = META` |
| Atomic create-if-absent | `SET ... NX` | PutItem `ConditionExpression` |
| Writing separate user profile | Must coordinate two keys manually; options depend on slots and Redis scope | Can use `TransactWriteItems` across eligible items |
| Across hosts / Regions | Account for topology, replication, failover; single-primary SET NX is not globally consistent | Account for table, Region, and Global Tables mode |

### 12.3. Inventory and Payments

For inventory, key lookup by SKU is only the start; you must ensure:

1. Never sell negative stock.
2. Never deduct twice on retries.
3. Tie every deduction to its exact order.
4. Restore or adjust stock cleanly on cancellations/refunds.

Redis can serve high-speed counters or temporary reservations; DynamoDB can maintain inventory via conditional updates and multi-item transactions within supported limits. Real systems must designate one **authoritative source of truth**. Never let both a Redis cache and a DynamoDB table independently authorize quantities without synchronization and reconciliation.

## 13. Safe Operation Patterns by Problem

| Problem | Suitable Pattern | Scope to Verify |
|---|---|---|
| Create a unique key | Redis `SET NX`; DynamoDB conditional Put | Target key, execution host, topology |
| Increment/decrement a counter | Redis `INCR`/`DECR`; DynamoDB conditional UpdateItem/ADD/SET | Single key/item; handle retries separately |
| Prevent stale overwrites | Redis `WATCH` or Lua; DynamoDB version ConditionExpression | Key/item and retry policy |
| Write multiple values in one unit | Redis `MULTI/EXEC` or scoped script; DynamoDB transaction | Same-slot keys if needed, or transaction-eligible items |
| Clean up temporary data | Product-specific TTL | Expiration semantics, physical cleanup, app checks |
| Count events once per ID | Idempotency key paired with atomic update | Both ID record and side effect share the same atomic scope |
| Query by non-key attributes | Auxiliary keys/indexes or another store | Index sync lag, write overhead, freshness |
| Multi-Region operations | Deliberate topology / consistency mode | Global coordination scope and conflict resolution |

## 14. Common Mistakes When Applying the Key–Value Model

### 14.1. "One command is atomic, so the entire workflow is atomic"

False whenever a workflow spans multiple commands or services. Redis `INCR` is atomic, yet `INCR` + writing an order to SQL/DynamoDB does not form a shared transaction.

**Fix:** Identify which invariants must share one transaction boundary; use an appropriate atomic primitive or design compensating workflows and reconciliation.

### 14.2. "Strongly consistent read before write eliminates races"

Two clients can still read the exact same value before either writes. The **check-then-write** race persists.

**Fix:** Push the condition into the write itself—such as DynamoDB `ConditionExpression` or appropriately scoped Redis `WATCH`/Lua.

### 14.3. "TTL means the system deletes on the dot and runs scheduled tasks"

TTL is not an exact-time scheduler. DynamoDB may retain expired items prior to background cleanup. Redis expires keys logically yet does not guarantee business callbacks on arbitrary failures.

**Fix:** Validate validity timestamps in business logic; use a durable scheduler/queue when workflows must trigger reliably.

### 14.4. "The cache holds a value, so it's the source of truth"

Caches hold stale data or lose entries. On cache miss, the app must know where canonical data lives.

**Fix:** Clearly separate source of truth, TTLs, invalidation, read-after-write behavior, and cache-loss recovery.

### 14.5. "Adding retries makes the system more reliable"

Blindly retrying `INCR` or stock deductions can double-apply a request that already committed before its response dropped.

**Fix:** Use idempotency keys, conditional/transactional writes, and outcome lookups keyed by stable IDs.

### 14.6. "Unique within one Region means globally unique"

When two Regions accept independent writes under eventual consistency, both can claim the same name simultaneously.

**Fix:** Promise uniqueness only over scopes with real coordination—via a primary Region, centralized ID allocator, or strongly consistent multi-Region mode.

### 14.7. "Everything is fast in a key–value store"

Fetching an item by known key is fast, yet "find all orders over 10 million VND from last month" is not efficiently served by a plain `key -> value` map.

**Fix:** Catalog access patterns before designing keys; add indexes, auxiliary key sets, materialized views, or an analytics store with a sync plan.

## 15. Practice Exercises

### Exercise 1. Designing Sessions for a Learning App

Requirements:

- Each token maps to at most one active session.
- Sessions expire after 30 minutes of inactivity.
- Logout must revoke the session.
- Losing session cache on Redis failure is tolerable, but expired sessions must never be authorized.

Tasks:

1. Propose key naming and Redis commands to create, read, refresh activity, and delete sessions.
2. Explain what `SET NX EX` guarantees and what it does not guarantee.
3. When updating a session value with `SET`, how do you avoid accidentally clearing TTL?
4. Should sessions be read from a Redis replica when revocation must take effect immediately?

**Hint:** Include a random token digest in the key, create with `SET NX EX`, and use explicit TTL renewal commands for sliding expiration. Avoid relying on lagging replicas when immediate revocation freshness is required.

### Exercise 2. Counting Views in Redis

Initial state:

~~~redis
SET views:course-C1 5
~~~

Two workers concurrently record one new view. Compare:

~~~text
Option A:
  GET views:course-C1
  SET views:course-C1 <oldValue + 1>

Option B:
  INCR views:course-C1
~~~

1. Why does Option A risk lost updates?
2. What does Option B guarantee?
3. If a worker retries after a timeout, does Option B guarantee each event is counted once?
4. Propose adding an `eventId` to prevent duplicate counting, specifying how check and increment must share the same atomic scope.

### Exercise 3. Choosing DynamoDB Keys for Carts and Orders

An application needs to fetch:

- User U17's current cart.
- U17's 10 most recent orders.
- Details for order O1001 given only `orderId`.

Propose one or more tables/item types with PK/SK, stating which queries use `GetItem`, which use `Query`, and whether an extra index or `orderId` lookup item is needed. Explain why "most recent orders" needs an ordered sort-key component and stable pagination.

**Design hint:**

~~~text
PK = USER#U17, SK = CART#CURRENT
PK = USER#U17, SK = ORDER#<time>#<orderId>
~~~

Fetching details when **only `orderId` is known** may require a dedicated lookup item or an orderId-keyed table/GSI depending on access patterns. Never assume Querying a non-key attribute is efficient.

### Exercise 4. Reserving a Seat in DynamoDB

Showtime S1 has one seat A10, and two guests try to hold it simultaneously:

1. Propose a primary key representing the seat.
2. Sketch a conditional Put so only one guest secures the seat.
3. If a booking item must also be created atomically, which API should be used?
4. If the hold lasts five minutes, why is DynamoDB TTL alone insufficient to decide whether another guest may book?
5. If the client times out after booking succeeds, how do you avoid creating a second booking on retry?

**Hint:** Write-time conditions protect the seat; transactions protect both items within supported limits; hold status and `expiresAt` must be checked on write; an idempotency key identifies duplicate requests.

### Exercise 5. Scoping Guarantee Claims

Evaluate four statements:

1. "Redis INCR is atomic, so retried requests cannot double-count."
2. "DynamoDB GetItem with ConsistentRead true in Region A proves GSIs and Region B already have the update."
3. "Once DynamoDB TTL expires, the item is definitely gone from the table."
4. "Redis SET NX PX arbitrates a key on the active primary, yet distributed locks still require analyzing leases, failovers, and external fencing."

Evaluate each statement, identifying the **target object, timing, and deployment scope** it actually covers.

**Hint:** Statements 1–3 claim guarantees beyond the scopes established in this lesson. Statement 4 properly distinguishes single-command atomicity from full distributed-system safety.

## 16. Checklist for Choosing Between Redis and DynamoDB in Practice

Before selecting a technology, document these answers as a table:

| Question | Decision Impact |
|---|---|
| Is this data the authoritative source of truth? | Caches and core business records require different durability policies |
| What key inputs start each query? | Determines PK/SK design and required secondary access paths |
| Read/write rates and value/item sizes? | Drives throughput, cost, technical limits, and partitioning |
| Do multiple actors update the same key? | Requires INCR, CAS, conditional updates, or transactions |
| Are there cross-key invariants? | Defines transaction boundaries and recovery workflows |
| How much staleness is acceptable? | Guides primary/replica reads, eventual vs. strong reads, and caching |
| Do we need logical expiration or exact-time deletion? | TTL rarely replaces business time checks or durable schedulers |
| Are writes happening across multiple Regions? | Dictates consistency modes and conflict resolution |
| Are retries or duplicate events possible? | Idempotency must be designed separately from atomicity |
| How long must data live and how is it restored? | Drives persistence, backups, retention, auditing, and recovery |

**Decision example:** For reconstructible app sessions where cache loss only asks users to log in again, Redis fits well provided persistence/failover risks are explicitly accepted. For durable order records accessed by key with conditional writes and policy-backed recovery, DynamoDB can fit well. If complex multi-field analytics queries are needed, evaluate supplementary read models or another database engine.

## 17. Summary

The key–value model addresses data by key and executes simple, efficient operations. Moving from toy examples to production applications, **guarantees do not come from the model's name—they come from exact operations, data scopes, and deployment configurations**.

Key points to remember:

1. **Redis SET NX EX** conditionally creates and attaches TTL atomically on the executing Redis server; it does not automatically guarantee durable replication or safe distributed locks under all failures.
2. **Redis INCR** updates a counter atomically; retried requests can still double-count without idempotency.
3. **Redis MULTI/EXEC, WATCH, and Lua** solve specific coordination patterns within execution, sharding, and rollback limits.
4. **DynamoDB conditional Put/Update** enforces preconditions at write time on the target item; Get-then-Put is no substitute.
5. **DynamoDB TransactWriteItems** provides multi-item transactions within service boundaries, without automatically covering external services or all Regions.
6. **DynamoDB read consistency** depends on base table vs. LSI/GSI, Region, and Global Tables mode; strong reads on one target do not make the whole system strongly consistent.
7. **TTLs across the two systems carry different semantics**, and neither replaces business validity timestamp checks.

Whenever you hear claims like "atomic," "unique," "consistent," or "durable," always follow up with: **on which key, via which operation, on which server/Region, under which configuration, and against which failure scenarios?**
