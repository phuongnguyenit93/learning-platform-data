# Read-Your-Writes Guarantees and Replica Read Limits in Redis

## 1. Problem Statement: Write Succeeds, Yet Old Data Is Read Back

Suppose a Java application has a Redis primary and two replicas. A user updates a shopping cart from 2 items to 3. The Redis primary acknowledges the write, yet the very next read from the Java client is routed to a replica that has not finished receiving the update. The application returns a cart still showing 2 items. Both Redis commands may have succeeded on their respective endpoints; the bug lies in the **assumption about consistency across replicas**.

A familiar requirement is **read-your-writes (RYW)**: after a user or session writes a value successfully, subsequent reads within that session's scope must observe a state at least as recent as the write just performed. This is a session-level consistency guarantee; it does not follow automatically from having replicas or very low average latency.

This lesson belongs to the **Data Consistency** topic of the Redis module. It applies to Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, replication, Cluster, Sentinel, Java applications, and latency diagnostics. The focus is distinguishing a promise that holds under specific conditions from a promise that exceeds what the system can deliver.

Learning objectives:

1. Describe RYW accurately, session scope, and the conditions under which replica reads return stale values.
2. Choose primary reads, version-checked replica reads, or staleness bounds matching business requirements.
3. Explain what **`WAIT`** helps with, what it does not help with, and why it cannot replace data verification or durability commitments.
4. Design Java client routing, consistency tokens, retries, timeouts, and fallbacks across Redis Sentinel/Cluster.
5. Define metrics for replica lag, fault testing, and failover drills to verify the read-your-writes contract.

## 2. Consistency Commitments That Must Be Distinguished

### 2.1. Read-Your-Writes Is Not the Same as Every Read Seeing the Latest Data

Concepts to keep separate:

| Concept | Meaning | Test question |
|---|---|---|
| **Read-your-writes** | A session never reads state older than an earlier successful write by that same session | After I edit my name, do I myself see the new name when reading back? |
| **Monotonic reads** | A session never observes versions regressing backward after already seeing a newer version | I already saw version 10; can the next read return version 9? |
| **System-wide read-after-write** | Any read starting after a write completed is expected to see that write, regardless of client, per contract | Does client B see client A's update immediately after A receives ACK? |
| **Eventual consistency** | If updates stop and synchronization runs, replicas gradually converge | Do replicas eventually receive the new state? |
| **Bounded staleness** | Data may be stale within a measurable, verifiable bound | Can we tolerate information stale by at most 2 seconds? |
| **Durability** | Acknowledged writes survive defined failure classes | If the primary loses power right after ACK, does the write survive? |
| **Atomicity** | A group of changes is observed as a single unit within the guaranteed scope | Can reading the cart see half old version and half new version? |

**RYW is a property of the entire application protocol—including where reads go, where writes go, and session state.** Reading back from the primary is a common way to achieve RYW in normal operation, but claiming an absolute guarantee still requires specifying bounds around network failures, primary changes, failover write loss, and concurrent updates.

### 2.2. What Is a Session's Scope?

A session may be:

- A single TCP connection to Redis where commands run sequentially.
- An HTTP request following a user's update request.
- A sequence of requests from a mobile app that may hit multiple Java service instances.
- Activity across multiple devices under the same account.

You cannot assume "same user session" equals "same Redis connection." A load balancer can route consecutive requests to two different Java instances, each with its own connection pool and read preference. If RYW must hold across requests/instances, the application needs **routing rules or carried version markers**.

### 2.3. What Counts as a Successful Write?

Before testing RYW, identify the **ACK** milestone. For example:

- `SET` returns `OK` from the primary: the primary processed the command per Redis protocol. That is insufficient to claim replicas received it or that the data is safe across every failover.
- DB transaction `COMMIT`s and emits Redis invalidation: the DB may be the source of truth, yet the Redis primary cache can still hold old data until updated.
- `XADD` into a Stream: the event was accepted by the primary, yet consumers have not necessarily processed and `XACK`ed it.
- Java receives a timeout after `SET`: you cannot conclude the write failed, because Redis may have executed it before the reply was lost.

When the source of truth sits outside Redis, "reading the Redis primary after writing the DB" does not guarantee seeing the DB update. Distinguish **replication lag inside Redis** from **synchronization lag from another data source into Redis**.

## 3. How Redis Replication Creates a Stale-Read Window

In standard Redis replication, the primary streams changes to replicas. This process is **asynchronous**: the primary can reply success to the client before replicas receive and apply all changes.

~~~mermaid
sequenceDiagram
    participant U as Java client
    participant P as Redis primary
    participant R as Redis replica
    U->>P: SET cart:42 {"items":3}
    P-->>U: OK
    Note over P,R: Replica has not received the write yet
    U->>R: GET cart:42
    R-->>U: {"items":2}
    P-->>R: Sync change
    U->>R: GET cart:42
    R-->>U: {"items":3}
~~~

This is normal behavior for asynchronously replicated reads. Just because lag is usually a few milliseconds does not mean lag has a guaranteed upper bound under all conditions. Under CPU saturation, network faults, resyncs, failovers, or large backlogs, delay can grow much larger.

### 3.1. Why Can Replicas Diverge?

| Cause | Symptom | What to inspect |
|---|---|---|
| Replication lag | Replica has not seen recent writes yet | `INFO replication` on primary and replica; measure observed versions |
| Broken replication link | Replica keeps serving pre-disconnect data if configured to do so | `master_link_status`, time since last link contact, stale-serving policy |
| Full resynchronization | Replica must reload data; read-serving depends on state and config | `master_sync_in_progress`, resync logs/events, environment config |
| Replication / CPU / network saturation | Primary-to-replica delay climbs | Bandwidth, event loop latency, command rate, offset delta in same lineage |
| Client misrouting | Java client reads an unintended replica or an old primary | Topology discovery, read preference, endpoints, connection pools |
| TTL / eviction | Key vanishes even though the update arrived | `PTTL`, `expired_keys`, `evicted_keys`, memory policies |
| Delayed cache invalidation | Even the Redis primary holds stale data relative to the origin DB | Outbox/CDC lag, DB version vs. cache key |

**Lag is an operational metric, not standalone proof of session consistency.** Replication offset values are meaningful only when comparing nodes in the same replication lineage at matching collection times; offsets are not business versions across failovers or across shards.

### 3.2. When Reading from Different Replicas

A client might read version 20 from replica A and then read version 18 from a slower replica B. In that case, **monotonic reads** are violated too, even with no new writes from the client.

That is why a "pick a random node per request" replica-selection strategy only fits workloads that tolerate stale results and regressing versions. To preserve monotonic reads / RYW, the client must enforce a minimum required version or fall back to an authoritative read path.

## 4. Determining Consistency Needs by Business Use Case

Not all Redis data needs to be read from the primary; replica reads are valuable for scaling read throughput.

| Data / operation | Post-write requirement | Suggested read path |
|---|---|---|
| Newly logged-in or revoked session | Avoid stale reads causing failed logins or missed revocations | Read from the authoritative state store with matching guarantees |
| Shopping cart just edited by user | User needs to see their own changes immediately | Primary, or replica with version check and fallback |
| Display price on catalog page | Short staleness acceptable per SLO | Replica or cache governed by TTL/invalidation |
| Price confirmed at checkout | Must match the authoritative transactional source | Query source of truth or verify correctly at commit step |
| View count statistics | Tolerates lag | Replica and summary tables with staleness rules |
| Real-time leaderboard | Depends on tolerance for delayed display | Primary if immediate score visibility needed; replica if staleness allowed |
| Anti-abuse quota counters | Grant decisions must be consistent at the authoritative point | Operate on primary / quota authority; account for failover and idempotency |
| Redis Stream consumer groups | `XREADGROUP`/`XACK` are state-mutating/write operations | Execute on primary per topology and command role |

A good specification says: *"After the cart-update API returns 200 with version 37, the same user for the next 10 minutes must never receive a cart copy with version < 37; if the replica lags, read from the authoritative source."* This promise is testable. Saying *"Redis replicas sync fast so there's no issue"* is not enough.

## 5. Option A: Read from Primary for Operations Requiring RYW

### 5.1. How It Works

The simplest option with the fewest moving parts sends all writes to the primary and also sends RYW-requiring reads to the **primary owning that key/shard**.

~~~mermaid
flowchart LR
    C[Java client] -->|Write| P[(Redis primary)]
    C -->|Read needing RYW| P
    C -->|Stale-tolerant read| R[(Redis replica)]
    P -->|Asynchronous replication| R
~~~

Example using Redis CLI against a primary endpoint:

~~~text
127.0.0.1:6379> HSET cart:42 items 3 version 18
(integer) 2
127.0.0.1:6379> HGETALL cart:42
1) "items"
2) "3"
3) "version"
4) "18"
~~~

Assuming no other writer updates the key in between, the primary does not change, and no data-loss incident occurs, a read after `HSET` completes observes the effect of `HSET`. For multiple fields in one Hash, a multi-field `HSET` is a single atomic command on the Redis server.

Yet "read primary" does not solve everything:

- If another writer updates to version 19 after `HSET`, the read may return version 19; RYW normally permits **newer** versions.
- If the key expires via TTL, is evicted, or is deleted by another command, the key may be gone; separate those behaviors from replication lag.
- If the primary fails over and acknowledged writes did not reach the promoted replica, reading the new primary may miss old writes.
- If Redis data is only a DB cache, the Redis primary may still be un-updated after a DB `COMMIT`.

Thus, primary reads are practical for **RYW under normal conditions**, while guarantees across failure modes must be designed explicitly.

### 5.2. Read Primary for a Window After Writing

A cost-optimization technique reads from the primary only for users who recently wrote, while normal read traffic continues using replicas.

For example, after an update:

1. The API writes to the primary, receives ACK, and returns the response.
2. The client stores a "recently wrote" state bound to the session/entity.
3. Subsequent reads for that session over an interval route to the primary.
4. Once the window passes, the client returns to replica reads.

This lowers primary read traffic, yet **a 2-second or 10-second window does not create an absolute RYW guarantee**: replicas can lag longer. Use this only if the real requirement is "prefer fresh reads for the typical lag window," or pair it with post-window version checking so stale data is never returned.

A stronger approach stores **the minimum version that must be observed**, rather than only the timestamp of the last write.

### 5.3. Request Boundaries and Connection Pools

In Java, one request might grab a write connection from pool A and a read connection from pool B. If pool B is configured to read replicas, the very next request can still return stale data for the same user.

Manage read preferences at the API or data-access layer and define explicitly:

- **writeClient:** sends writes strictly to primary.
- **consistentReadClient:** reads from primary within required scope.
- **staleAllowedReadClient:** reads from replicas when policy permits.
- **routing context / minVersion:** session context used to pick the read path, propagated across service boundaries when requests span multiple microservices.

Do not tie RYW requirements to a single Java process's `ThreadLocal` if the next request can land on another process without carrying the required state.

## 6. Option B: Use Data Versions to Verify Replicas

Reading the primary for every query can overload it or negate read scaling. To leverage replicas while preserving RYW, use a **consistency token carrying the minimum version that must be observed**.

### 6.1. Which Versions Are Trustworthy?

Suppose a product goes through updates:

~~~text
Product 42:
    version 17 -> price 120000
    version 18 -> price 125000
    version 19 -> price 130000
~~~

The application includes **version 18** in the update response. The next read carries `"minVersion = 18"`. A replica may return data only when the version it reads is **>= 18** in the defined business order; if it only has 17, fall back to a more authoritative source.

Versions must come from a trustworthy generator:

- If a relational DB is the source of truth: generate versions inside DB transactions or optimistic locking.
- If Redis is the source of truth: mutate data and version atomically per key; reassess what happens if failover loses writes.
- If writing as a log: version/sequence must be ordered per aggregate in an authoritative log.

Never choose client-device timestamps as versions because clocks drift and events arrive out of order. Never compare versions across two distinct aggregates as if they shared one logical clock.

### 6.2. Data Structures

Version and data can live together in a Hash:

~~~redis
HSET cart:42 items 3 version 18
HGETALL cart:42
~~~

Or a JSON String holding both data and version:

~~~redis
SET cart:42 "{\"items\":3,\"version\":18}" EX 900
GET cart:42
~~~

Reading version and payload as **one consistent logical snapshot** avoids seeing half-old, half-new state. A single `HGETALL` on a Hash returns all fields read within one Redis command. Using two separate commands (`HGET version` then `HGET payload`) at different times allows a writer to interleave, checking a new version against an old payload or vice versa. Writing multiple fields in one `HSET` updates them together; if business state spans multiple keys, broader guarantees are needed.

### 6.3. Version-Verification Flow

~~~mermaid
flowchart TD
    A[Read with session minVersion] --> B[Read entry from replica]
    B --> C{Entry exists and version >= minVersion?}
    C -->|Yes| D[Return replica data]
    C -->|No| E[Fallback to authoritative read source]
    E --> F{Satisfies minVersion?}
    F -->|Yes| G[Return data + update token]
    F -->|No| H[Cannot verify RYW; return controlled error or wait within deadline]
~~~

Distinguish **a legitimately non-existent key** from **a replica that has not received a new key yet**. If a write just created a new cart, the replica may return `nil` because it has not synced yet; never treat `nil` as proof the cart was deleted. For deletions, use a **tombstone/deletion version** or verify deletions at the authoritative source so a stale replica holding old data does not keep claiming the item exists.

### 6.4. Java Pseudocode: Returning Results with a Minimum Version

~~~java
// Adapter pseudocode, independent of specific Lettuce/Jedis versions.
record VersionedCart(long cartId, long version, int items) {}

VersionedCart readWithMinVersion(long cartId, long minVersion) {
    VersionedCart fromReplica = replicaReader.getCart(cartId);

    if (fromReplica != null && fromReplica.version() >= minVersion) {
        return fromReplica;
    }

    metrics.increment("redis_replica_ryw_fallback");
    VersionedCart fromPrimary = primaryReader.getCart(cartId);

    if (fromPrimary != null && fromPrimary.version() >= minVersion) {
        return fromPrimary;
    }

    // Could be failover write loss, key expiration, sync failure,
    // or minVersion not belonging to the lineage/source being read.
    throw new ConsistencyUnavailableException(
        "No readable copy satisfies requested version"
    );
}
~~~

Production systems should add timeouts/deadlines, circuit breakers, object/tenant identifiers, deletion metadata, serialization checks, and investigative logging. Never retry indefinitely if a replica cannot catch up.

If cart version 18 just succeeded yet the new primary after failover only has version 17, falling back to primary **cannot recreate the lost write**. The API must treat that as a durability/commit incident rather than silently returning 17 and claiming RYW held.

### 6.5. Session Tokens Across Multiple Java Instances

An update response can return:

~~~json
{
  "cartId": 42,
  "items": 3,
  "version": 18
}
~~~

The subsequent `GET` request passes the minimum required version token, e.g., via an application-controlled internal header:

~~~text
GET /carts/42
X-Min-Cart-Version: 18
~~~

This is an **illustrative API convention**, not a standard Redis header. Never blindly trust client-tampered versions: enforce object access control, bound tokens, handle invalid inputs, and define how tokens update. If a client sends a version higher than anything ever written, return a meaningful error after deadline instead of looping forever.

When the same user reads across multiple devices, "your writes" may expand to the account level; the app must define how `minVersion` is shared or adopt a narrower session scope.

### 6.6. Versions and Monotonic Reads

After a read returns version 21, the client can update **`observedVersion = max(observedVersion, 21)`**. When switching to another replica, it still requires at least 21. Thus, a session will not accidentally observe a lower version upon switching replicas.

However, **numeric version comparison alone** suffices only if versions are monotonic and never reused after restore, delete/recreate, or source changes. If recreating a key resets version to 1, add a **generation/epoch** to distinguish lifetimes—for example `(generationId, version)`. When restoring from an old backup or losing writes on failover, handle the relationship between old tokens and new generations.

## 7. Option C: Bound Replica Reads with Staleness Policies

Some data only needs eventual consistency within an acceptable staleness window. In that case, reads can go to replicas without falling back every time.

### 7.1. Query Policy Tiers

| Policy tier | Goal | Read routing |
|---|---|---|
| **Critical read** | Must read from source of truth / satisfy `minVersion` before business decision | Primary or authoritative transactional DB/protocol |
| **Session-consistent read** | Observe at least what was written or read in the session | Replica if `minVersion` met; fallback otherwise |
| **Bounded-stale read** | Allow stale data up to an agreed limit | Monitored replica; reject/fallback if evidence is insufficient |
| **Best-effort read** | Optimize load/latency, tolerate stale values | Replica per client topology and availability SLO |

A common design bug is applying best-effort policies to checkout flows or token validation merely because the client uses a global **`replicaPreferred`** preference. Read policies must be bound to **operations**, not applied blanket-wide across an entire application.

### 7.2. What Should a Staleness SLA Be Based On?

Define how "at most 2 seconds stale" is determined:

- If each entry carries an **`updatedAt`** issued by an authoritative source, time windows and versions can be checked within measurement limits.
- If an event log/CDC exists, compare the replica/read-model watermark against the required update milestone.
- If observing only replication offsets, recognize that offsets are byte positions in the replication stream, not direct measurements of "how many seconds old the data is." A zero offset delta at one instant does not prove whether a new business mutation just happened elsewhere.
- Clock skew between two machines distorts staleness calculations. Synchronize clocks and leave error margins, or rely on versions/sequences instead of time comparisons for strict decisions.

Lag metrics can detect risky replicas and pull them from pools, yet if a **hard per-request guarantee** is needed, pair it with actual data/version verification.

### 7.3. When a Replica Does Not Meet Requirements

Three policies exist:

1. **Fallback to primary:** increases latency and primary load, while returning fresher data if the primary still holds it.
2. **Wait for replica to catch up:** wait only within a bounded deadline, re-check the token, and avoid blocking threads indefinitely.
3. **Return an error or a stale-annotated response:** suitable only when permitted by the API contract, especially for dashboards/analytics.

Do not "fall back to another arbitrary replica" without checking versions: the other replica may lag even further behind the first. For RYW, acceptance rests on the minimum version, not node names.

## 8. The `WAIT` Command: Improves Replica Receipt Chances, with Limits

### 8.1. What Does `WAIT` Do?

Redis provides the command:

~~~text
WAIT numreplicas timeout
~~~

This command blocks until the requested number of replicas acknowledge receiving prior write operations from **the same client connection**, or until timeout expires. It returns the **number of acknowledging replicas**, which may be fewer than requested. Example in an interactive primary session:

~~~text
127.0.0.1:6379> SET cart:42 "{\"items\":3,\"version\":18}"
OK
127.0.0.1:6379> WAIT 1 1000
(integer) 1
~~~

If the result is `1`, one replica confirmed reaching the relevant offset per Redis `WAIT` semantics. If the result is `0` when requesting `1`, the timeout elapsed or insufficient replicas qualified; **`SET` is not rolled back** when `WAIT` returns `0`.

**Common pitfall:** `WAIT` applies to writes sent **earlier on the exact connection calling `WAIT`**. If Java uses a pool and `SET` ran on connection A while `WAIT` ran on connection B, `WAIT` does not prove it waited for A's write. Ensure connection affinity or use an API/protocol that guarantees it.

### 8.2. What Guarantees Does `WAIT` *Not* Provide?

- Does not convert Redis replication from asynchronous into a system-wide strongly consistent protocol.
- Does not guarantee received data has been durably `fsync`ed to disk on every replica.
- Does not guarantee the replica chosen by the **next read** is one of the replicas that acknowledged.
- Does not guarantee data survives every failover: replica promotion rules, network partitions, and persistence settings still dictate outcomes.
- Does not replace business transactions between Redis and external DBs.
- Does not provide cross-shard guarantees in Redis Cluster from calling `WAIT` on one node.

`WAIT` shrinks the lag/loss window in certain situations and can be part of a reliability strategy, **but should not be used as an excuse to drop `minVersion` or fallback** when strong RYW is required.

### 8.3. Checking Return Values and Handling Timeouts

Pseudocode example:

~~~java
// Same logical connection executes both write and WAIT.
String result = connection.set(key, payload);
long acknowledged = connection.waitForReplicas(1, 1000);

if (!"OK".equals(result)) {
    throw new WriteException("Primary did not acknowledge SET");
}
if (acknowledged < 1) {
    metrics.increment("redis_replication_wait_shortfall");
    // Business decision: read primary, report degraded mode,
    // or reject operations requiring this replica acknowledgement level.
    // SET may have succeeded: never blindly retry side-effecting commands.
}
~~~

This code is **pseudocode**; replica-wait API names vary by client and library version. When `WAIT` runs in a non-blocking context (such as inside transactions/scripts per Redis rules), it does not block the same way as a top-level command; verify against your exact Redis version and usage. With `MULTI/EXEC`, call `WAIT` **after `EXEC` completes** on the same connection rather than assuming `WAIT` inside the transaction blocks normally.

If the system requires verifying **durable AOF persistence**, check persistence-acknowledgement features in your Redis version, `fsync` policies, and failover behavior; never confuse `WAIT` replication acknowledgements with disk durability.

### 8.4. Comparing `WAIT` with Version Checking

| Question | `WAIT` | Version + fallback |
|---|---|---|
| Did a number of replicas receive writes on this connection? | Useful, per ACK count | Does not directly report replica count |
| Will a read from the chosen replica see a specific version? | Not directly guaranteed | Verified directly on that replica's response |
| What if reading a different slower replica? | Not excluded | Detects lower version and falls back |
| What if primary failover loses an ACKed write? | Still a risk depending on setup | Can detect lower version; cannot recover lost write alone |
| What if the app wrote to a DB and Redis cache lags? | Does not solve DB → cache lag | Can use DB version to detect missing/stale cache |
| Cost | Extra round trip and replication wait | Extra metadata/checks/fallback and authoritative source load |

Both mechanisms can work together, but neither replaces the other. **`WAIT` increases the chance replicas received a command; version checks verify the specific read result meets session requirements.**

## 9. Redis Sentinel, Redis Cluster, and Java Read Routing

### 9.1. Sentinel: The Primary Can Change

Under Sentinel, Java clients discover the current primary and may connect to replicas based on read preference. During failover:

1. The old primary may become isolated.
2. A replica is promoted to become the new primary.
3. Clients refresh topology, close/discard old connections, and reconnect.
4. Writes prior to failover that had not reached the new primary may be missing on it.

To maintain RYW across failover, check results against the consistency token (or an authoritative durable log) rather than merely asking "what is the current primary's address?". If the token requires version 42 yet the new primary only has 41, that signals **lost acknowledged writes or incomplete authority transfer**; treat it as a data incident.

### 9.2. Cluster: Consistency Bound to Hash Slots

Redis Cluster distributes keys across hash slots; each slot has an owning primary and optionally replicas. For example:

~~~text
cart:{user42}:items
cart:{user42}:version
~~~

Both keys share hash tag **`{user42}`** and map to one slot, enabling permitted multi-key operations within one shard per Redis Cluster rules. Keeping fields together inside a single Hash key is also convenient for atomic reads/updates.

When a client selects a replica, it must pick a replica belonging to the slot's shard that is eligible for reads and satisfies version policy. Redis Cluster uses `MOVED`/`ASK` redirects during topology shifts; Java clients must support topology refresh, controlled retries, and detecting stale connections pointing to an old primary.

**There is no single global replication version/offset across all shards merely from running Redis Cluster.** If a business update spans keys across different slots, atomic read-after-write must be designed at the business layer or via an appropriate data/transaction model.

### 9.3. `READONLY` on Replicas Is Not a Freshness Guarantee

In Redis Cluster, client `READONLY` mode allows a connection to send eligible read commands to a replica. `READONLY` **does not mean the replica is synced up to the latest write**. Applications must still accept staleness or verify `minVersion`. `READWRITE` returns the connection to normal mode per Cluster rules; it does not turn a replica into a primary either.

Distinguish:

- **Connection read-only:** restricts/permits command types on a connection.
- **Replica read preference:** client policy for choosing endpoints.
- **Read-your-writes:** guaranteeing read results match writes performed in the session.

These are three separate concepts.

### 9.4. Designing Purpose-Built Java Adapters

An application interface can be structured as follows:

~~~java
enum ReadConsistency {
    PRIMARY_REQUIRED,
    MIN_VERSION,
    STALE_ALLOWED
}

record ReadPolicy(ReadConsistency consistency, long minVersion) {}

interface CartStore {
    VersionedCart writeToPrimary(
        long cartId, UpdateCart update, String idempotencyKey
    );
    VersionedCart read(long cartId, ReadPolicy policy);
}
~~~

Adapters backed by Lettuce, Jedis, or Spring Data Redis must faithfully honor the policy. For instance:

- With **`PRIMARY_REQUIRED`**, never silently fall back to a replica just because the primary timed out if doing so violates the contract.
- With **`MIN_VERSION`**, read the replica first, check version, and fall back to the authoritative source when needed.
- With **`STALE_ALLOWED`**, use replicas while still monitoring connection errors or unusually lagging replicas.

The enum/interface names are design suggestions, **not standard Redis APIs**. Prefer explicit integration-testable policies over a single global `readFrom` setting applied implicitly to every repository.

## 10. When Redis Is Only a DB Cache: Even the Redis Primary Can Be Stale

This is a major source of confusion. Consider a system where a **transactional DB is the source of truth**, and Redis primary + replicas hold only caches:

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant D as Source DB
    participant Q as Outbox/CDC
    participant P as Redis primary
    participant R as Redis replica
    A->>D: UPDATE price=125000, version=18
    D-->>A: COMMIT
    A-->>A: API reports success
    A->>P: GET cache product 42
    P-->>A: price=120000, version=17
    D-->>Q: Committed event
    Q->>P: Invalidate or update version 18
    P-->>R: Replicate change
~~~

Between DB `COMMIT` and invalidation, **both the Redis primary and its replicas** can still hold the old value. Reading the Redis primary is not enough. Choose one of these approaches:

1. After DB updates, read directly from the authoritative DB for operations needing RYW.
2. Carry **DB version** in responses and cache entries; if `cache.version < minVersion`, bypass cache, query DB, and repair cache under race-safe rules.
3. Use a sufficiently strong synchronous cache update protocol with documented failure constraints; still handle DB commit succeeding when Redis errors.
4. For data tolerating eventual consistency, accept stale cache per SLA and display/route appropriately.

Never confuse Redis replication offsets with DB business versions. Before the outbox runs, Redis primary and replicas may be completely caught up with one another while neither has the DB change yet.

### 10.1. Stale Fill Race

Request A misses cache and reads DB version 17. Request B commits DB version 18 and deletes the Redis key. A then `SET`s version 17 into the cache. If the design uses only `DEL` after commit, the cache reverts to stale data.

To prevent this, embed versions in payloads and block lower versions from overwriting newer ones, or use controlled invalidation epochs/tombstones with atomic version-check rules. Remember that **`DEL` erases the old version from the key**, letting a stale loader treat the empty key as valid to write. Consider storing invalidation markers separately or choosing a protocol aligned with required consistency.

### 10.2. What If DB Reads Also Hit a Lagging Replica?

Even when bypassing Redis, if the DB client hits a lagging DB read replica, RYW still breaks. The rule **"read an authoritative source meeting `minVersion`"** must hold across every layer: Redis cache, DB replicas, read models, and downstream APIs.

Thus, the RYW contract should be tied to the API and business version rather than only a Redis connection setting.

## 11. TTL, Key Deletion, and Missing Data

### 11.1. TTL Can Erase Version History

Suppose a client wrote cart version 18 with a 60-second TTL. After 60 seconds, the key legitimately disappears. Reading `GET nil` does not necessarily mean replica lag; the key may simply have expired by policy.

If RYW is promised **for 10 minutes**, you cannot rely on a 60-second key without a recovery/read path from another source or clearly defining "after key expiry, state no longer exists."

Remaining lifetime can be inspected with:

~~~redis
PTTL cart:42
~~~

Result **`-2`** means the key does not exist, **`-1`** means the key exists with no TTL, and a non-negative integer is remaining milliseconds. Differing TTLs across primary and replica do not by themselves prove lost replication writes, since measurement times differ and keys expire over time.

### 11.2. Deletions and Tombstones

A successful `DELETE` while a replica still holds the old key causes **deleted items to reappear on reads**. If `minVersion` is tracked only for existing objects, a stale replica returning the old copy can slip past logic lacking a deletion marker.

Designs with strict requirements can use a **tombstone**:

~~~json
{
  "cartId": 42,
  "version": 19,
  "deleted": true
}
~~~

A read requiring `minVersion 19` accepts only the "deleted" state at a sufficiently new version. Once a tombstone expires or is evicted, you still need a way to distinguish missing info from valid deletion while RYW applies. Tombstones therefore need deliberate retention or another authoritative source to consult.

### 11.3. Eviction Is Not Replication Lag

If `maxmemory-policy` permits eviction, keys can be evicted from the Redis primary and replicas then reflect their removal. A missing key does not prove "replica not synced yet"; investigate `evicted_keys`, TTL policies, and authoritative sources.

When Redis is the primary state store, eviction can lose business data. When Redis is a cache, eviction is normally acceptable as long as read-through recovers from the origin DB and enforces session versions.

## 12. Differences Across Hash, Sorted Set, List, and Streams Reads

### 12.1. Hashes and Multi-Field Records

A Hash holding multiple cart fields:

~~~redis
HSET cart:42 owner 42 items 3 version 18
HGETALL cart:42
~~~

If the application issues multiple separate `HSET` commands per field without consistency controls, readers can observe a mixed business snapshot—even on the primary. When updating multiple fields of one record, group them into a single `HSET`, Lua script, or appropriate transaction. RYW for one field does not turn multiple separate commands into a business transaction.

### 12.2. Sets and Sorted Sets

For Sets, `SADD` followed by `SISMEMBER` on a lagging replica can return `0` even though the primary added the member. For Sorted Sets, `ZADD`/`ZINCRBY` updates scores while `ZSCORE`/`ZRANK`/`ZREVRANGE` on a replica can return stale scores or ranks.

If users must see their own updated scores immediately, read the primary during the post-write session or version/epoch ranking snapshots. For global rankings with multiple writers, a single member's version token cannot prove the entire leaderboard is current: define the unit of consistency as the member, top-N set, or a complete leaderboard computation pass.

### 12.3. Streams and Consumer Groups

`XADD` creates entries on the primary. Reading a Stream from a lagging replica may miss new entry IDs. In particular, consumer-group commands such as **`XREADGROUP`, `XACK`, `XCLAIM`, and `XAUTOCLAIM`** mutate consumer state and must route to the primary / command-capable node rather than being treated as arbitrary replica reads.

Stream entries and consumer-group/PEL state are distinct state components. **Equal `XLEN` does not prove `last-delivered-id`, PEL, or downstream side effects match.** If the requirement is "enqueued events must be seen by workers," guarantee ingestion per RPO and handle retries/consumer groups rather than relying only on read preferences.

### 12.4. Transactions and Multi-Key Operations

If one request updates both **`cart:42`** and **`cart-total:42`** in two keys mapping to different slots, there is no default single transaction across two Redis Cluster shards. Reading both primaries does not yield a globally consistent snapshot either. Consider colocating keys in the same slot, combining fields into one key, or using a business protocol with versions/commit markers.

In short, **RYW does not replace atomicity**: a read may see your own writes while still observing an intermediate state of a multi-command workflow.

## 13. Diagnosing Replication Lag and Read Routing

### 13.1. Inspecting Roles and Topology

These read-only commands aid observation (use appropriate authentication/TLS for your environment):

~~~bash
redis-cli -h redis-primary.internal -p 6379 ROLE
redis-cli -h redis-primary.internal -p 6379 INFO replication

redis-cli -h redis-replica.internal -p 6379 ROLE
redis-cli -h redis-replica.internal -p 6379 INFO replication

redis-cli -h redis-primary.internal -p 6379 INFO stats
redis-cli -h redis-replica.internal -p 6379 INFO stats
~~~

For Redis Cluster, run across the relevant nodes/shards as well:

~~~bash
redis-cli -h redis-cluster-node.internal -p 6379 CLUSTER INFO
redis-cli -h redis-cluster-node.internal -p 6379 CLUSTER SLOTS
~~~

**`ROLE`** and **`INFO replication`** report roles and replication progress; field names may still use `master`/`slave` for cross-version compatibility. Interpret fields according to your deployed Redis version; never assume a server metric substitutes for checking actual application request data.

### 13.2. Key Signals

| Signal | Interpretation | Limitation |
|---|---|---|
| `role` on each node | Primary or replica at query time | Can flip right after collection due to failover |
| `master_link_status` | Whether replica is currently connected to replication source | `up`/connected does not prove all latest writes arrived |
| `master_sync_in_progress` | Replica currently syncing | Not a direct measure of a specific key's staleness |
| Replication offsets | Progress within a replication lineage | Cannot compare arbitrarily across lineages/shards; not a business version |
| `master_last_io_seconds_ago` | Seconds since last replication interaction reported by replica | Does not equal age of served data |
| `expired_keys` / `evicted_keys` | Keys removed by TTL or eviction | Rising counts do not identify which keys were affected |
| Client errors / timeouts | Can cause rerouting or uncertain retries | Do not prove whether a write failed or succeeded |

To measure RYW, add **application-level probes**: write a test object with an incrementing version, read immediately via the app's real read path, verify the version, and track fallback rates.

### 13.3. Reconciling by Key Rather Than Relying on `DBSIZE`

Two Redis nodes can have identical key counts while holding different values. Checking key counts, memory usage, or `INFO` does not prove RYW. Across data types:

- String: compare bytes or canonical value/version.
- Hash: compare all relevant fields and version.
- Set: compare member sets.
- Sorted Set: compare scores and membership.
- Stream: compare entry IDs, payloads, and group state per business goals.

While the source keeps receiving writes, `SCAN` does not capture a consistent snapshot. Establish a version checkpoint/cut-off if you must prove full convergence.

## 14. Failure Scenarios That Change Routing Decisions

### 14.1. Primary ACK Then Failover Loses Writes

Suppose:

1. Client runs `SET` version 51; primary returns `OK`.
2. Replica is still at version 50.
3. Primary becomes isolated before the replica catches up.
4. Replica at version 50 is promoted.
5. Client reads the new primary and sees version 50.

This is a **durability failure of acknowledged writes**, not merely reading a lagging replica. Switching read preference to the new primary will not restore version 51. To guarantee RPO = 0, select write protocols, durability settings, and failover mechanics backed by verification; default async Redis replication cannot promise this.

An app carrying `minVersion 51` can **detect the anomaly** and refuse returning stale data, though the token itself cannot recover the lost write. Durable logs, reconciliation, or runbook recovery are needed.

### 14.2. Retrying When Write Outcome Is Uncertain

Client sends **`INCR quota:user:42`**, server increments the counter, and the response drops on a network timeout. Retrying `INCR` can increment twice. RYW says reads after writes see the update; it does not stop duplicate writes.

The fix is idempotency or request-ID coordination guaranteed at the authoritative source. If the operation must return the new value, detecting prior execution must occur at the appropriate server/DB/log. Never blindly retry side-effecting commands merely because a client library has default retries enabled.

### 14.3. Replica Caught Up Yet Client Hits Wrong Shard

In Cluster, `cart:{user42}` belongs to a specific slot. If a client has a stale topology cache or mishandles `MOVED`/`ASK`, requests can fail or route unexpectedly. Ensuring RYW requires topology management, routing to the slot's true primary/replica, and version checks—not just a static Redis hostname.

### 14.4. Primary Overload When Many Requests Fall Back

Suppose 80% of traffic reads replicas, one replica lags, and every request falls back to the primary simultaneously. Primary CPU/connections spike, slowing writes down too. This is a **cascading effect** of the consistency policy.

Add fallback rate limits, short per-session caching, singleflight, circuit breakers, timeouts, and controlled error responses. Never silently shift critical reads to a lagging replica when the primary is overloaded, as that breaks the contract.

### 14.5. Read-After-Write Across Multiple Services

API A writes the cart and returns version 72. API B calculates shipping from the cart, reading a replica at version 70. If B never receives **`minVersion 72`**, consistency is lost at the service boundary.

Pass the token via request context, events, or controlled metadata; B must ensure input data meets the required version before making business decisions. Data read from another service's stale cache is subject to the same rule.

## 15. Designing SLOs, Observability, and Alerts

A "RYW for carts" contract must measure both correctness and operational cost.

| Metric | Purpose | Measurement example |
|---|---|---|
| **`ryw_read_total`** | Total reads carrying `minVersion` | Counter by aggregate/API |
| **`ryw_replica_pass_total`** | Replica reads meeting version | `version >= minVersion` at chosen endpoint |
| **`ryw_replica_fallback_total`** | Reads forced to another source | Counter by shard/replica/cause |
| **`ryw_violation_total`** | Responses returned with version below promised | Must stay 0 within contract scope |
| **`ryw_unavailable_total`** | Requests failing to find `minVersion` within deadline | Distinguished from "returning stale" |
| **`replica_stale_age`** | Policy staleness observation | Derived from verifiable versions/event timestamps |
| **`primary_read_qps` / `p99`** | Measures fallback impact | Compared against baseline and write load |
| **`WAIT` shortfall/latency** | Checks replica-wait effectiveness | Missing ACKs, wait latency, replica count |
| **`failover` / `link status`** | Detects promotions and replication errors | Combines roles, offsets, logs, and events |
| **`cache_source_lag`** | DB/outbox/CDC delay to Redis | Measured separately from Redis replication lag |

Illustrative thresholds:

- Shopping cart: never return versions below confirmed **`minVersion`**; if unachievable within 300 ms, the API returns a controlled contract error.
- Product recommendations: permit stale replica reads within a measured, monitored bound; if exceeded, reroute appropriately or serve cached data per published policy.
- Redis replica: if offset delta grows and version probes fail, temporarily remove the replica from freshness-requiring read pools.
- If fallback rate jumps from 2% to 60%, alert on primary overload risk and investigate replication immediately.

These numbers only illustrate how policies are specified; tune them to actual SLOs, traffic, networks, and client behavior. Never look solely at latency: **a fast request returning wrong data is still a failure**.

## 16. Java Practice: Dual Read Paths and Consistency Tokens

### 16.1. Requirements

Design a cart API with two endpoints:

~~~text
PUT /carts/42/items
GET /carts/42
~~~

Rules:

- Redis is the cart state store for this phase; all cart updates pass through one coordinator.
- Each successful write produces a **new version** ordered per cart.
- `PUT` returns `cartId`, `version`, and the new value.
- `GET` carries `minVersion` from the session's latest `PUT`; if the replica lags behind, read the primary.
- If no endpoint meets the requirement, return an appropriate error and log the incident rather than silently returning stale data.

### 16.2. Illustrative Java API

~~~java
record CartSnapshot(long id, long version, int items) {}
record UpdateResult(CartSnapshot snapshot) {}

UpdateResult updateCart(long cartId, int newItems, String requestId) {
    // This adapter must provide:
    // 1) requestId checking to prevent duplicate writes,
    // 2) atomic update of items and version on the primary,
    // 3) returning the successfully written version.
    CartSnapshot committed = cartWriter.setItemsIdempotently(
        cartId, newItems, requestId
    );
    return new UpdateResult(committed);
}

CartSnapshot getCart(long cartId, long minVersion) {
    CartSnapshot snapshot = replicaReader.read(cartId);
    if (snapshot != null && snapshot.version() >= minVersion) {
        return snapshot;
    }

    snapshot = primaryReader.read(cartId);
    if (snapshot != null && snapshot.version() >= minVersion) {
        return snapshot;
    }

    throw new ConsistencyUnavailableException(
        "Cart has no readable version >= " + minVersion
    );
}
~~~

This is pseudocode focused on guarantees; **`setItemsIdempotently`** must be implemented with a transaction/script or verified protocol—not separate `GET version` and `SET version` commands. In Redis Cluster, each cart must be stored and routed consistently by slot. If changes span multiple keys, determine how atomicity will be ensured.

### 16.3. Quantitative Verification Tests

Set up two Redis primary/replica nodes in a permitted test environment, then:

1. Write cart version 1 to the primary and read from the replica before and after replication completes.
2. Perform rapid version-incrementing updates and verify no `GET` carrying `minVersion` returns a lower version.
3. Inject network delay or pause replication in the test environment; observe fallback ratio and p99.
4. Alternate read preference between replica A and replica B with differing speeds; verify monotonic reads.
5. Kill the primary after an ACKed write before replication finishes to verify write-loss/failover behavior and API policy.
6. Flush cache or let TTL expire; ensure `nil` keys are not treated as "replica synced" when `minVersion` is required.
7. Inject timeouts during `INCR`/`XADD` or cart updates to verify idempotency and unknown-outcome classification.

Passing condition: zero **API responses below `minVersion`** while the RYW contract is enabled. Some requests may miss deadlines, but they must be surfaced as consistency/availability failures rather than silently returning stale data.

## 17. Investigation Runbook When Users Report "Just Saved, Still Not Visible"

Follow this diagnostic sequence:

1. Verify the **write response**: endpoint, request ID, ACKed version, Redis shard/primary, or DB transaction.
2. Gather the **read response**: user session, expected `minVersion`, actual returned version, read endpoint, and timestamp.
3. Check Java read preferences and connection pools: did the read hit primary, which replica, or another cache layer?
4. Check `ROLE`/`INFO replication` and shard failover events; pinpoint primary/replica roles at failure time.
5. If reading a DB-backed Redis cache, inspect outbox/CDC, invalidation time, stale fill races, and the authoritative DB.
6. Check TTL, eviction, key deletions, schema versions, and serialization; an absent key does not automatically mean replica lag.
7. Check whether the version token propagated across services/instances and whether versions reset on recreation/restore.
8. If the new primary holds a lower version than ACKed, trigger lost-write investigation or data reconciliation per RPO.
9. Fix read policy/fallback, run fault-injection tests, and re-measure violations, fallback rate, latency, and primary load.

Incident reports must log **acknowledged version, returned version, point-in-time topology, root cause, and blast radius**. Simply writing "replica was slow" is insufficient if the true cause was delayed DB cache invalidation or reading the wrong source.

## 18. Common Mistakes

1. **"Redis replicas sync in milliseconds, so immediate reads are guaranteed fresh."** Async replication gives no hard lag bound across failures.
2. **"Just picking primary guarantees RYW forever."** Failover can drop unreplicated writes; TTL/eviction and concurrent writers also affect results.
3. **"`WAIT 1 1000` succeeded, so every replica has the new data."** `WAIT` only confirms the requested qualifying replica count per its semantics, not all nodes.
4. **"`WAIT` waited, so the write is safely on disk."** Replication acknowledgement is not `fsync`/durability.
5. **"Calling `SET` on pool connection A then `WAIT` on pool connection B checks write A."** `WAIT` tracks prior writes on the same connection.
6. **"Reading from the Redis primary is always fresher than the DB."** The Redis primary may be a cache that has not received DB updates yet.
7. **"Random replica reads still preserve monotonic reads."** Replica B may lag behind replica A read earlier.
8. **"`GET` returning `nil` means the key was deleted in the source of truth."** The key may be unreplicated, expired by TTL, evicted, or not yet populated.
9. **"A newer timestamp version is always right."** Business ordering needs an authoritative version source; clocks drift.
10. **"A `minVersion` token guarantees zero write loss."** Tokens detect stale copies; they do not recover writes lost during failover.
11. **"RYW solves multi-key transactions."** Atomicity and snapshots must be designed separately.
12. **"Client timeout means the write never executed."** The ACK can drop after server execution; retries need idempotency.
13. **"There are no stale reads because dashboard replication lag shows 0."** Sampled offsets do not prove every response met `minVersion`.
14. **"Two-second sticky routing is all you need."** After 2 seconds a replica can still lag; verify versions when strict guarantees apply.
15. **"All read APIs should go to replicas to scale."** Critical business decisions may require the primary or authoritative transactional source.

## 19. Self-Check Exercises

1. Explain why a Redis primary can return `SET OK` while an immediate `GET` from a replica returns an old value. Which milestones must appear on the timeline?
2. Distinguish read-your-writes from monotonic reads. If the first read returns version 12 and the next returns version 10 on another replica, which requirement was violated?
3. When a DB is the source of truth and Redis is only a cache, why can routing `GET` to the Redis primary still fail to achieve RYW after a DB `COMMIT`?
4. `WAIT` returns `1` when asking for `2` replicas with a 1-second timeout; should the preceding `SET` be considered rolled back? Why or why not?
5. Why must `WAIT` run on the exact same connection containing the write to interpret the result for that write?
6. If a client asks for `minVersion 24` yet the replica returns 23 and the new primary after failover holds 22, what should the API do and why?
7. If a key is intentionally deleted, how do you prevent a stale replica from "resurrecting" the key on reads after `DELETE`?
8. If a business transaction updates three keys across two Redis Cluster slots, is reading both primaries enough to yield a transactional snapshot?
9. One user uses two devices: how must tokens/sessions be extended if RYW must hold across both?
10. Name at least four metrics showing whether replica-read policies are overloading the primary or eroding correctness.

### Analysis Scenario

A Java order service runs a Redis Cluster with three primaries, each having one replica. A `PUT` API writes cart version 80 and returns success. Subsequent `GET`s follow this trace:

~~~text
T0: PUT cart 42 -> primary slot S -> version 80, ACK OK
T1: GET cart 42 -> replica R1     -> version 79
T2: GET cart 42 -> primary S      -> version 80
T3: GET cart 42 -> replica R2     -> version 78
T4: Failover occurs
T5: GET cart 42 -> new primary    -> version 79
~~~

Answer:

- At T1 and T3, when does the architecture violate RYW or monotonic reads?
- At T2, what condition is required to conclude `GET` satisfied `minVersion 80`?
- At T5, is this ordinary lag or potential failover write loss? What evidence is needed?
- If critical `GET`s must return `version >= 80`, how should the app respond when neither the new primary nor replicas meet it?
- Propose how to store consistency tokens, fallback routes, primary load caps, and verification tests for the updated policy.

## 20. Production Readiness Checklist

- [ ] APIs requiring RYW are separated from APIs needing only eventual consistency or bounded staleness.
- [ ] The source of truth and exact write-acknowledgement milestone are defined.
- [ ] Session scope is defined: connection, HTTP session, user, or multi-device.
- [ ] For standard RYW, reads go to the proper primary or check `minVersion` before returning replica results.
- [ ] `minVersion` comes from an authoritative version generator with generation/epoch handling on resets.
- [ ] Payloads and versions are read/updated consistently; multi-key operations have clear atomicity boundaries.
- [ ] Java client routing cannot silently send critical reads to stale replicas.
- [ ] If using `WAIT`, connection affinity, return-value checks, and durability/failover limits are verified.
- [ ] Policies exist for lagging replicas, primary timeouts, primary overload, and deadline-exceeded fallbacks.
- [ ] Sentinel/Cluster failovers, slot migrations, reconnects, `MOVED`/`ASK`, and topology refreshes are tested.
- [ ] TTL, eviction, tombstones, deletions, and missing keys have consistent, well-defined semantics.
- [ ] When Redis caches a DB, DB → Redis lag and stale fill races are accounted for.
- [ ] Retried write commands have idempotency or uncertain-outcome detection.
- [ ] Dashboards track RYW violations, `minVersion` fallbacks, primary load, replica lag, and replication health.
- [ ] Fault injection has been run for replica lag, network splits, primary loss, restarts, restores, and concurrent writers.
- [ ] A runbook exists for when a new primary lacks an ACKed version.

**Key takeaway:** Redis replication improves scalability and recovery, yet replicas can return stale state by default. To guarantee read-your-writes, explicitly define the source of truth, ACK milestone, and session scope; either read from the primary or require every replica result to satisfy the minimum required version. `WAIT` can reduce the chance replicas lag behind a write, but it does not replace version verification, data durability, and failover handling procedures.
