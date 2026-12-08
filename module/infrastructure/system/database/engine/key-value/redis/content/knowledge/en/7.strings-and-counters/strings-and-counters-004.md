# SET NX and SET XX for Initialization or Updates

## 1. The Problem: Create Only If Absent, Update Only If Present

Redis is a key–value data store supporting String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, and clustering. In the **Strings and Counters** group, the **SET** command plays a foundational role in writing a String value to a key. When multiple Java application instances or processes operate concurrently, a plain SET command can overwrite existing state even when that is not what the developer intended.

For example, suppose two service instances concurrently initialize an order status:

~~~text
Instance A: if order:901:status does not exist, write "created"
Instance B: if order:901:status does not exist, write "created"
~~~

If each instance executes GET to check and then SET to write, both may observe the key missing and proceed to write. The interval between **checking** and **writing** is a race condition. Redis solves this exact requirement inside **a single command** using two conditional options:

- **SET key value NX**: writes only if the key **does not exist** (*Not eXists*). Suitable for conditional initialization.
- **SET key value XX**: writes only if the key **already exists** (*eXists*). Suitable for conditional updates, avoiding accidentally creating a new key.

These two options perform the existence check and the write **atomically within the scope of one Redis command**: between the condition check and the write action of that command, no other client command can interleave to alter state on the same Redis server. However, they do not compare the previous value and do not establish a distributed transaction across multiple keys, multiple primaries, or external stores.

### Learning Objectives

After this lesson, you will be able to:

1. Write valid **SET NX** and **SET XX** syntax and interpret **OK** versus **null** replies.
2. Explain the atomicity of existence conditions and their limits under multiple writers.
3. Combine NX/XX with **EX**, **PX**, and **KEEPTTL**; recognize how SET writes can alter TTL.
4. Choose NX for initialization, XX for updates, INCR for counters, and CAS/WATCH when old values must be verified.
5. Write Java Lettuce examples, test concurrency with `redis-cli`, and avoid dangerous retries after timeouts or failovers.

## 2. Syntax and Meaning of Each Option

Modern SET command syntax (verify specific options against your deployed Redis version):

~~~text
SET key value [NX | XX] [GET]
              [EX seconds | PX milliseconds |
               EXAT unix-time-seconds | PXAT unix-time-milliseconds |
               KEEPTTL]
~~~

Here, **NX** and **XX** are mutually exclusive conditions and cannot be used together in the same SET. Expiration options in the EX/PX/EXAT/PXAT/KEEPTTL group are also mutually exclusive. The **GET** option was added in newer Redis versions; this lesson focuses on the default behavior without GET, and separately explains precautions needed when using GET.

| Component | Meaning | Example |
| --- | --- | --- |
| **key** | Name of the Redis key to write | **cart:42:status** |
| **value** | String value stored as bytes | **active**, **42**, JSON payload |
| **NX** | Write only if the key does not exist | **SET k v NX** |
| **XX** | Write only if the key already exists | **SET k v XX** |
| **EX seconds** | Set expiration in positive seconds | **EX 300** |
| **PX milliseconds** | Set expiration in positive milliseconds | **PX 1500** |
| **EXAT / PXAT** | Set an absolute expiration timestamp in Unix time | Used when an exact deadline is known |
| **KEEPTTL** | Preserve the existing expiration if SET actually writes | **SET k v XX KEEPTTL** |
| **GET** | Return the previous String value instead of the usual status reply | Must distinguish the old value from whether the write succeeded |

**Data type note:** Redis **SET** can overwrite a key that previously held a Hash, List, Set, or another type, converting the key to a String. The XX option only checks that the key exists; it **does not check whether the current key is a String, matches a version, or has the expected owner**. Therefore, in applications with fixed key schemas, name keys clearly and avoid reusing the same key name for different data types across features.

## 3. SET NX: Initialize a Key Only If Absent

### 3.1. Basic Example and Replies

On a learning Redis instance, try:

~~~bash
redis-cli -p 6379 DEL lab:set:state
redis-cli -p 6379 SET lab:set:state initialized NX
redis-cli -p 6379 SET lab:set:state overwritten NX
redis-cli -p 6379 GET lab:set:state
~~~

When the key does not initially exist, the expected output is:

| Command | Reply | Key State |
| --- | --- | --- |
| **DEL lab:set:state** | Integer 0 or 1 | Key deleted if present |
| **SET ... initialized NX** | **OK** | New value **initialized** |
| **SET ... overwritten NX** | **null** (`redis-cli` usually prints **(nil)**) | Still **initialized** |
| **GET lab:set:state** | **initialized** | Unchanged |

**Null is not an Error reply.** Redis processed a valid command and skipped writing because the NX condition was not met. In RESP2, the reply is a null bulk string; Java client libraries typically map this to **null**. In RESP3, null has a dedicated type, while the semantics remain identical.

### 3.2. Why Is NX Correct When Two Clients Initialize Concurrently?

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary
    participant B as Client B
    A->>R: SET k value-A NX
    Note over R: Key does not exist
    R-->>A: OK
    B->>R: SET k value-B NX
    Note over R: Key already exists
    R-->>B: null
~~~

On a healthy Redis primary, two SET NX commands for the **same key** execute sequentially. If the key is initially absent and no delete or expiration occurs in between, **only one NX command can write successfully**. Which one succeeds depends on which command Redis processes first, not which client created the request first according to application clocks.

The caveat "no delete or expiration in between" matters: if a key is created and later deleted or expires, a subsequent NX **can succeed again**. NX does not mean a key can only ever be initialized once over the entire lifetime of the system.

### 3.3. Why Can't GET Then SET Replace NX?

~~~text
Client A                       Client B
GET key -> null
                               GET key -> null
SET key "A" -> OK
                               SET key "B" -> OK
Final result: "B"
~~~

Both clients see the key missing before writing. Even though each individual GET/SET command is atomic, **the two-command sequence is not atomic**. Replace it with:

~~~text
Client A: SET key "A" NX
Client B: SET key "B" NX
~~~

Redis evaluates the condition and performs the write in a single operation; one client receives **OK**, while the other receives **null** as long as the key remains present.

### 3.4. Initialization with TTL Must Happen in the Same Command

A common scenario is creating a token or marker valid only for a bounded time:

~~~bash
redis-cli -p 6379 SET lab:signup:token:42 pending NX EX 600
redis-cli -p 6379 TTL lab:signup:token:42
~~~

If the key is absent, Redis creates the String **pending** and sets a 600-second TTL in one command. If the key already exists, Redis leaves the value unchanged and **does not reset the TTL** because the NX condition fails.

Avoid splitting into two commands:

~~~text
SETNX lab:signup:token:42 pending
EXPIRE lab:signup:token:42 600
~~~

Between SETNX and EXPIRE, the application could crash or lose connectivity, leaving a created key without its intended TTL. **SET ... NX EX** closes the atomicity gap between initialization and expiration assignment. When no TTL is needed, plain SET NX remains valid.

### 3.5. What NX Does Not Guarantee

- **Does not identify the creator:** if NX returns null, another client may have created the key, or an earlier retryable request of your own may have succeeded whose reply was lost.
- **Not immutable:** another client can still use an unconditional SET to overwrite the value after NX succeeds.
- **Does not inspect values:** NX checks only existence. It never compares content against an expected value.
- **Not permanently unique:** once the key expires or is deleted, NX can succeed again.
- **Not a consensus guarantee across failover:** Redis replication is typically asynchronous, so a write acknowledged on the primary might not yet have reached a promoted replica.

NX is suited for **create-if-absent on a single Redis key**; long-term business correctness must be evaluated separately.

## 4. SET XX: Update Only If the Key Still Exists

### 4.1. Basic Example

~~~bash
redis-cli -p 6379 DEL lab:set:profile-state
redis-cli -p 6379 SET lab:set:profile-state active XX
redis-cli -p 6379 GET lab:set:profile-state
redis-cli -p 6379 SET lab:set:profile-state pending
redis-cli -p 6379 SET lab:set:profile-state active XX
redis-cli -p 6379 GET lab:set:profile-state
~~~

Expected results:

| Step | Primary Reply | Explanation |
| --- | --- | --- |
| XX when key is absent | **null** | Does not create a new key |
| GET when key is absent | **null** | Still absent |
| Unconditional SET | **OK** | Creates String **pending** |
| XX when key is present | **OK** | Replaces **pending** with **active** |
| Final GET | **active** | Updated |

**XX does not mean "modify the value only if the old value equals X."** It only checks whether the key **exists**. A key holding data written by another client also satisfies XX and will be overwritten.

### 4.2. Updating Without Recreating Expired Keys

Suppose a login session has a TTL and a delayed session-status update arrives. A plain SET would accidentally recreate a deleted or expired session. Using XX rejects the write when the key is gone:

~~~bash
redis-cli -p 6379 SET lab:session:42 active EX 300
redis-cli -p 6379 SET lab:session:42 refreshed XX EX 300
~~~

If the session still exists when Redis processes XX, the value becomes **refreshed** and the TTL resets to 300 seconds from the update. If the session was already deleted or expired before then, XX returns null and **does not recreate the session**.

This addresses part of the "do not resurrect expired keys" requirement. However, XX **does not validate session identity, tokens, or permissions**: an existing session key whose value was altered by another actor still gets updated by XX. For security-sensitive workflows, verify version/token conditions and authorization in application logic or via an appropriate atomic operation.

### 4.3. XX Is Not Compare-and-Swap

Suppose two writers concurrently update a state:

~~~text
Key order:901:state = "created"

Client A: GET -> "created"
Client B: GET -> "created"
Client A: SET order:901:state "paid" XX      -> OK
Client B: SET order:901:state "cancelled" XX -> OK

Final result = "cancelled"
~~~

Both XX commands succeed because the key exists. If the transition requires **writing only while the value is still `created`**, use an atomic value-comparison-and-update mechanism such as **WATCH/MULTI/EXEC** or an appropriate Lua script, keeping keys in the same slot on Redis Cluster. Relying on XX alone causes **lost updates** and permits invalid business state transitions.

### 4.4. SET XX Can Replace the Data Type

~~~bash
redis-cli -p 6379 DEL lab:set:type
redis-cli -p 6379 HSET lab:set:type name An
redis-cli -p 6379 TYPE lab:set:type
redis-cli -p 6379 SET lab:set:type text XX
redis-cli -p 6379 TYPE lab:set:type
~~~

Before XX, the key has type **hash**; after SET XX succeeds, it becomes **string**. Do not assume XX only updates existing String values. If a key must remain a Hash, use Hash commands such as HSET/HSETNX or enforce schema checks appropriately; avoid sharing a key name across multiple data types.

## 5. NX and XX Replies: OK, null, and Errors

Without the GET option, typical behavior is:

| Key Before Command | Command | Condition | Reply | Key After Command |
| --- | --- | --- | --- | --- |
| Absent | **SET k A NX** | Met | **OK** | A |
| Holds value B | **SET k A NX** | Not met | **null** | Remains B |
| Absent | **SET k A XX** | Not met | **null** | Still absent |
| Holds value B | **SET k A XX** | Met | **OK** | A |
| Holds Hash/List/Set | **SET k A XX** | Met because key exists | **OK** | Replaced with String A |
| Expired just before command execution | **SET k A NX** | Typically met since key is treated as absent | **OK** | A |
| Expired just before command execution | **SET k A XX** | Not met | **null** | Absent |

Specifically:

- **OK**: the SET operation actually wrote successfully.
- **null**: the NX/XX condition was not met; this is a **normal outcome**, not an exception.
- **ERR**, **OOM**, **NOAUTH**, **NOPERM**, **READONLY**, **MOVED/ASK**, timeouts, etc.: syntax, permission, resource, routing, or connectivity issues; handle separately.

**An empty value is still an existing key.** If a key holds an empty string `""`, the string `"0"`, or literal JSON `"null"`, NX still refuses to write and XX still writes. Redis does not treat an "empty" value as an absent key. Use **EXISTS**, **GET**, and proper reply handling to distinguish business cases.

### 5.1. The GET Option Changes Reply Semantics

Redis versions supporting **SET ... GET** return the **previous String value** alongside the SET operation. When GET is used, the reply is no longer a simple **OK/null indicator of whether the write succeeded**. A returned old value can be valid payload data, and combinations of NX/XX with GET have Redis-version-dependent compatibility details.

If the application only needs to know **whether initialization or update occurred**, use **SET NX/XX without GET** and check **OK** versus **null**. If reading the old value simultaneously is required, consult the documentation for your deployed Redis version and test the exact GET + NX/XX combination; never blindly treat an old string as a boolean write flag. If the existing key holds a non-String type, SET with GET can also raise a type error.

### 5.2. Condition Failure vs. Command Failure

~~~mermaid
flowchart TD
    A["SET key value NX or XX"] --> B{"Received complete reply?"}
    B -- "Yes" --> C{"Reply?"}
    C -- "OK" --> D["Wrote new String"]
    C -- "null" --> E["Not written: condition not met"]
    C -- "Error reply" --> F["Inspect Redis error"]
    B -- "No" --> G["Timeout/disconnect: outcome unknown"]
~~~

If the client fails to read a reply due to a timeout, do not treat it as equivalent to **null**. The command may already have executed on the server with the reply lost in transit. This is especially critical when NX serves as a deduplication marker or XX updates an important status.

## 6. TTL, Expiration, and Write Conditions

### 6.1. A Successful SET Usually Clears Old TTL Unless Expiration Policy Is Stated

Consider:

~~~bash
redis-cli -p 6379 SET lab:ttl:state pending EX 120
redis-cli -p 6379 TTL lab:ttl:state
redis-cli -p 6379 SET lab:ttl:state active XX
redis-cli -p 6379 TTL lab:ttl:state
~~~

After SET EX, TTL is a positive decreasing number of seconds. After a **successful SET XX without EX/PX/KEEPTTL**, the key **loses its old expiration** and TTL returns **-1** (key exists without expiration). This is a major pitfall when updating sessions, short-lived locks, caches, or markers.

Because SET replaces the value, it clears the key's prior TTL by default. If the NX/XX condition **is not met**, Redis neither replaces the value nor **modifies the TTL**.

### 6.2. Three TTL Strategies When Updating

| Goal | Command | Effect If Condition Succeeds |
| --- | --- | --- |
| Create key with TTL if absent | **SET k v NX EX 300** | New key receives a 300-second TTL |
| Update existing key and **refresh** TTL | **SET k v XX EX 300** | Key takes value v and TTL restarts from write time |
| Update existing key and **preserve** expiration time | **SET k v XX KEEPTTL** | Value changes; old TTL continues counting down |
| Update existing key and **clear** expiration | **SET k v XX** | Value changes; TTL becomes -1 |
| Write only if absent, finer precision | **SET k v NX PX 1500** | Writes and sets 1,500 ms TTL if key is absent |

**KEEPTTL** applies only when the command actually writes; it does not turn a failed XX condition into a success. **EX**, **PX**, **EXAT**, **PXAT**, and **KEEPTTL** are mutually exclusive expiration options. When updating sessions, explicitly decide between **sliding expiration (extending lifetime)** and **preserving the absolute deadline** so sessions are not extended past policy limits.

### 6.3. Expired Keys Are Treated as Nonexistent

Redis removes expired keys either upon access (passive expiration) or via periodic background sweeps (active expiration). Therefore, even if a key has not yet been physically reclaimed at the instant its TTL reaches 0, XX will not succeed on an expired key. Redis enforces expiration semantics when evaluating commands.

For conditional checks:

- A key **already expired** at execution time → treated as **absent**: NX can write, XX rejects.
- A key **not yet expired** → treated as **present**: NX rejects, XX can write.
- A key deleted via **DEL** or removed by eviction → absent; NX can recreate it.

Do not rely solely on NX/XX state as a high-precision clock across distributed protocols. TTL can tick down between two commands; combine checks and conditional updates into a single Redis operation whenever atomicity is needed.

### 6.4. TTL Values to Remember

~~~bash
redis-cli -p 6379 TTL lab:ttl:state
redis-cli -p 6379 PTTL lab:ttl:state
~~~

**TTL** returns remaining seconds for a key with an expiration, **-1** if the key exists without a TTL, and **-2** if the key does not exist. **PTTL** returns remaining time in milliseconds. These are valid status values, not Redis Error replies.

## 7. Choosing NX, XX, or Another Command for Each Business Case

### 7.1. One-Time Default Initialization

An application might initialize a user's default preference:

~~~bash
redis-cli -p 6379 SET user:42:theme light NX
~~~

If the key already exists, Redis preserves the user's setting. This is safer than an unconditional SET when multiple app instances run initialization concurrently. **NX protects only a single key**; if a user has multiple default keys that must be created together atomically, use a properly scoped transaction/script or an appropriate composite structure.

### 7.2. Updating State Only While the Object Still Exists

~~~bash
redis-cli -p 6379 SET session:42:state active XX KEEPTTL
~~~

This avoids recreating a vanished session while keeping its existing deadline when present. Still, XX checks only **whether the key exists**. It does not verify user permissions, current token identity, or whether the state transition is legal. Those belong in business logic and appropriate atomic verification operations.

### 7.3. Counters: Use INCR, Not GET + SET XX

A page-view counter should never be incremented via:

~~~text
GET views
Compute in Java: old + 1
SET views newValue XX
~~~

If two clients read the same `old`, both write the same `newValue`, **losing an increment**. Use:

~~~bash
redis-cli -p 6379 INCR page:views
redis-cli -p 6379 INCRBY page:views 5
~~~

INCR/INCRBY perform integer increments atomically in a single command and return **the post-increment value**. INCR also defines behavior for missing keys: it treats an absent key as 0, so **INCR key** on a missing key creates it with value 1. Thus, when starting from 0, you do not need NX to pre-create `0`.

When initializing a counter from a non-zero baseline, **SET key baseline NX** followed by INCR can be used, though initialization ordering and concurrent workers must still be considered. If the counter needs a TTL, handle TTL assignment atomically rather than splitting sensitive steps into check-then-set.

### 7.4. Hash Fields: HSETNX Differs from SET NX

When data lives in a Redis Hash:

~~~text
HSETNX user:42:profile nickname An
~~~

HSETNX sets the **field `nickname`** only if that field does not yet exist **inside the Hash**, whereas SET NX checks existence of the **entire key**. They are not directly interchangeable.

| Need | Suitable Command | Condition Applied |
| --- | --- | --- |
| Create String key if absent | **SET k v NX** | Key does not exist |
| Update String key if present | **SET k v XX** | Key exists |
| Add a Hash field if field is absent | **HSETNX hash field value** | Field does not exist in Hash |
| Increment counter atomically | **INCR / INCRBY** | String holds valid integer or key is absent |
| Set multiple keys only if all are absent | **MSETNX** | Respects Cluster multi-key / same-slot limits |
| Change value only if old value matches | **WATCH/MULTI/EXEC** or appropriate script | Compares old state, not merely existence |

**MSETNX** differs from SET NX: it sets a group of keys if **no key in the group exists**, though Redis Cluster multi-key constraints still apply. Across multiple slots, MSETNX cannot serve as a cross-shard distributed transaction.

## 8. Write Contention: NX/XX Do Not Replace Version Control

### 8.1. Last Writer Wins When Two XX Calls Succeed

When a key exists, multiple writers can each execute SET XX successfully:

~~~text
T0: status = "draft"
T1: Service A reads status = "draft"
T2: Service B reads status = "draft"
T3: A SET status "submitted" XX -> OK
T4: B SET status "cancelled" XX -> OK
T5: status = "cancelled"
~~~

Each XX command is atomic on its own, yet **without an expected version or value check**, the later write overwrites the earlier one. Protecting a transition **draft → submitted** only while `status` remains `draft` requires **compare-and-set (CAS)**.

### 8.2. WATCH/MULTI/EXEC Example on One Connection

In a lab Redis instance, open a single interactive `redis-cli` session:

~~~bash
redis-cli -p 6379
~~~

Enter in order:

~~~text
SET lab:cas:status draft EX 300
WATCH lab:cas:status
GET lab:cas:status
MULTI
SET lab:cas:status submitted XX KEEPTTL
EXEC
~~~

In real application code, the app must **inspect the `GET` reply**, compare it against **draft**, and **execute MULTI/SET/EXEC only if it matches**. The terminal sequence shows the happy path when no other client modifies the key. If another client modifies, deletes, or expires the watched key between WATCH and EXEC (subject to Redis/version rules), EXEC returns **null**, meaning the transaction was aborted because optimistic concurrency failed. The app must re-read the value and either perform bounded retries or return a conflict.

Specifically:

- **QUEUED** inside MULTI only means the command was queued, not that the update succeeded.
- **EXEC**'s return value must be checked: either an array of results if the transaction ran, or an abort signal if WATCH detected a conflict.
- **WATCH** must execute on the **same connection** as its transaction; never switch pooled connections between WATCH and EXEC.
- **KEEPTTL** preserves the key's expiration when SET succeeds, avoiding accidentally turning a temporary key into a non-expiring key.
- In Redis Cluster, keys involved in a transaction must satisfy **same hash slot** constraints and use a cluster-aware client properly.

### 8.3. Lua When Comparing Value and Updating in One Operation

In certain workflows, a short Lua script can compare the **expected value** against the current value and run SET only if they match:

~~~lua
-- KEYS[1]: key to update
-- ARGV[1]: expected current value
-- ARGV[2]: new value
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'XX', 'KEEPTTL')
return 1
~~~

The script returns **1** when checked and updated successfully, and **0** when the value does not match or the key does not exist. A Redis script runs atomically relative to other commands on the same server, closing the gap between GET and SET. This sample operates on a single **String key** and must stay short so it does not block the event loop. On Cluster, pass keys via `KEYS` per slot rules; multi-key scripts must obey cluster constraints.

**Note:** this script illustrates CAS; if comparing a version number rather than an entire String, design an appropriate data structure and script/transaction. Never assume large Strings or JSON documents can be safely updated field-by-field via SET XX.

## 9. SET NX for Deduplication Markers and Short-Lived Leases

### 9.1. Processing-Once Request Marker

Suppose you have request ID **req-901** and a worker wants to record that it has claimed processing:

~~~bash
redis-cli -p 6379 SET "work:request:req-901" processing NX EX 600
~~~

If it returns **OK**, the worker created a new marker. If it returns null, a marker already exists, so the worker must consult business state rather than launching another duplicate execution.

**This does not automatically guarantee exactly-once processing.** For example, the worker might create the marker and crash before performing the work; subsequent attempts will be blocked by NX until the marker expires. Conversely, if work completes without being durably recorded, a retry after TTL expiration can trigger duplicate side effects. True business guarantees require explicit state machines, durable persistence, retry policies, and task idempotency.

### 9.2. Short-Lived Leases Using Token and TTL

A common pattern to **attempt acquiring temporary ownership**:

~~~bash
redis-cli -p 6379 SET "lock:invoice:901" "owner-token-unique" NX PX 30000
~~~

NX ensures only one key creation wins at that moment; PX ensures the lease expires if the owner crashes. Remaining risks include:

- The worker takes too long and the lease expires; another worker acquires the lock while the first worker is still running.
- Never run unconditional **DEL lock** on completion: if the old token expired and a new worker holds the lock, DEL would delete someone else's lock.
- On release, **compare the owner token and delete atomically** (using an appropriate script/command for your version); consider fencing tokens when external resources must reject stale owners.
- Asynchronous replication/failover can affect lock visibility; do not treat this simple pattern as absolute mutual exclusion across all distributed failures.

For critical tasks like recording payments or updating external systems, Redis locks must belong to a broader consistency architecture. This illustrates NX/TTL usage, not a complete distributed locking algorithm.

## 10. Java Lettuce: Checking Return Status and TTL

The example below uses **Lettuce** against a lab Redis instance at **127.0.0.1:6379**. Depending on your Lettuce version and environment, configure appropriate dependencies, TLS, authentication, timeouts, and codecs.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConditionalSetExample {
    private RedisConditionalSetExample() {}

    static boolean initializeIfMissing(
            RedisCommands<String, String> redis,
            String key,
            String value,
            long ttlSeconds) {
        String result = redis.set(key, value, new SetArgs().nx().ex(ttlSeconds));
        return "OK".equals(result);
    }

    static boolean updateIfExisting(
            RedisCommands<String, String> redis,
            String key,
            String value,
            long ttlSeconds) {
        String result = redis.set(key, value, new SetArgs().xx().ex(ttlSeconds));
        return "OK".equals(result);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:set:state";

            redis.del(key);

            boolean created = initializeIfMissing(redis, key, "new", 300);
            boolean createdAgain = initializeIfMissing(redis, key, "other", 300);
            boolean updated = updateIfExisting(redis, key, "active", 300);

            System.out.println("created=" + created);           // true
            System.out.println("createdAgain=" + createdAgain); // false
            System.out.println("updated=" + updated);           // true
            System.out.println("value=" + redis.get(key));      // active
            System.out.println("ttl=" + redis.ttl(key));        // counting down

            redis.del(key);
        } finally {
            client.shutdown();
        }
    }
}
~~~

**API interpretation:** Lettuce's `set` method typically returns the String **"OK"** when the write succeeds or **null** when the NX/XX condition is not met. Boolean wrappers like the ones above only distinguish those two valid outcomes; network or Redis errors throw exceptions and must **not** be silently converted to `false`.

The example uses **SetArgs().nx().ex(...)** and **SetArgs().xx().ex(...)** to combine the condition and TTL in a single request. In multi-worker apps, `created`/`updated` reflect only the instant the command executed and do not prove another writer did not alter the key immediately afterward.

### 10.1. Distinguishing Three Application-Layer Outcomes

~~~text
SET ... NX or SET ... XX
        |
        +-- "OK"  -> Write succeeded.
        |
        +-- null  -> Condition not met; follow appropriate business branch.
        |
        +-- exception / timeout / connection loss
                   -> No confirmed success reply.
                      Inspect error, idempotency, and retry policy.
~~~

Example API creating a default configuration:

| SET NX Result | Potentially Appropriate API Response | What to Verify |
| --- | --- | --- |
| OK | **Created** per API contract | Write succeeded in Redis; still check business durability needs |
| null | **Already exists** or re-read current state | Could be created by another client or an earlier retryable attempt |
| Timeout | **Unknown / retriable** per design | Do not treat timeout as guaranteed failure or absent key |

Do not automatically return the same HTTP status code for every system: business semantics, idempotency, and the authoritative data store define the API contract.

### 10.2. Cluster Connections and Single-Key Semantics

In Redis Cluster, each key maps to one of 16,384 hash slots. SET NX/XX remains an atomic condition for **a single key on the primary owning that slot**. Use **RedisClusterClient** or a cluster-aware library to route and refresh topology after MOVED/ASK redirects. If subsequent operations require multiple keys in a transaction or script, design hash tags for the related keys:

~~~text
cart:{user-42}:state
cart:{user-42}:version
~~~

Both keys share the tag **user-42** and map to the same slot. However, **a SET NX on `state` does not atomically create or update the `version` key**; when cross-key invariants are required, use a multi-key operation within one slot or adjust the data model.

### 10.3. Timeouts, Retries, and Failover

When an application times out after SET NX, Redis may have executed the command while the reply was lost. Retrying the same SET NX can return null because the first attempt already created the key; this **does not prove another client created it**. Reading back a value/marker containing a request ID or using an idempotent workflow helps disambiguate.

SET XX with a fixed value is often syntactically repeatable, yet **not always business-safe**. For example, repeating XX might overwrite a newer update from another client, reset TTL again, or reinstate an unwanted state if the key was recreated. Therefore, bound retries and check **versions, request IDs, ownership, and expected states**.

Redis replication is typically asynchronous: after failover, a promoted replica might lack the latest acknowledged write even though the old primary returned OK. SET NX/XX does not turn Redis into a strongly consistent durable store. When critical operations cannot be lost or duplicated, identify the authoritative store, confirmation flow, and RPO/RTO targets.

## 11. Step-by-Step Practice with redis-cli

This lab uses a Redis instance at **127.0.0.1:6379** and keys prefixed with **lab:set:**. The commands write and delete keys, so run them only in a learning environment or authorized namespace. Each step includes expected outcomes for comparison without needing external scripts.

### Step 1 — Initialize with NX and Verify Non-Overwrite

~~~bash
redis-cli -p 6379 DEL lab:set:demo
redis-cli -p 6379 SET lab:set:demo alpha NX EX 120
redis-cli -p 6379 SET lab:set:demo beta NX EX 300
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

Expectations:

1. The first NX returns **OK** and sets the key to **alpha**.
2. The second NX returns **(nil)** or null depending on display mode; **beta** is not written.
3. GET still returns **alpha**; TTL continues counting down from around **120 seconds**, not reset to 300 seconds by the failed NX.

Once the key exists, NX depends solely on **existence**, not on whether the value equals `alpha`.

### Step 2 — Update with XX and Preserve TTL

~~~bash
redis-cli -p 6379 TTL lab:set:demo
redis-cli -p 6379 SET lab:set:demo gamma XX KEEPTTL
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

If the key has not expired, SET XX KEEPTTL returns **OK**, the value becomes **gamma**, and the TTL keeps counting down rather than extending. If the key already expired before this step, SET XX returns null; repeat Step 1 to recreate the key with a fresh TTL before observing.

### Step 3 — Update with XX and Accidentally Strip TTL

~~~bash
redis-cli -p 6379 SET lab:set:demo delta XX
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

If the key exists, SET XX returns **OK**, the value becomes **delta**, and TTL becomes **-1** because no expiration or KEEPTTL was supplied. This demonstrates why **explicitly specifying EX/PX or KEEPTTL** is essential in update workflows.

### Step 4 — XX Does Not Recreate a Missing Key

~~~bash
redis-cli -p 6379 DEL lab:set:demo
redis-cli -p 6379 SET lab:set:demo resurrected XX EX 60
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

XX returns null, GET returns null, and TTL is **-2** because the key does not exist. The value **resurrected** is not written.

### Step 5 — An Empty String Still Counts as Existing

~~~bash
redis-cli -p 6379 SET lab:set:empty ""
redis-cli -p 6379 EXISTS lab:set:empty
redis-cli -p 6379 SET lab:set:empty candidate NX
redis-cli -p 6379 SET lab:set:empty updated XX
redis-cli -p 6379 GET lab:set:empty
~~~

Expectations: EXISTS returns **1** because a key holding an empty string still exists. NX returns null, XX returns **OK**, and the final GET returns **updated**. Never use a "non-empty value" check in place of key existence.

### Step 6 — Observing That XX Does Not Check Data Type

~~~bash
redis-cli -p 6379 HSET lab:set:kind name An
redis-cli -p 6379 TYPE lab:set:kind
redis-cli -p 6379 SET lab:set:kind converted XX
redis-cli -p 6379 TYPE lab:set:kind
redis-cli -p 6379 GET lab:set:kind
~~~

TYPE before SET is **hash**, and after SET XX succeeds it becomes **string**. The command does not return WRONGTYPE because SET overwrites an existing key. If your application uses Hashes, use Hash commands and consistent key naming conventions.

### Step 7 — Observing Two Clients Racing to Initialize

Open two terminal windows, both connected to the lab Redis instance:

~~~bash
# Run once before starting.
redis-cli -p 6379 DEL lab:set:race
~~~

In Terminal A:

~~~bash
redis-cli -p 6379 SET lab:set:race "owner-A" NX EX 60
~~~

In Terminal B:

~~~bash
redis-cli -p 6379 SET lab:set:race "owner-B" NX EX 60
~~~

After both commands complete, inspect:

~~~bash
redis-cli -p 6379 GET lab:set:race
redis-cli -p 6379 TTL lab:set:race
~~~

With the key initially absent and no expiration or deletion in between, only one SET NX receives **OK**. Whether the winner is **owner-A** or **owner-B** depends on which command arrives and executes first. Running manually in A-then-B order lets A win; creating true simultaneous contention requires a test harness issuing concurrent requests, though the atomic semantics remain identical.

### Step 8 — Clean Up Test Data

~~~bash
redis-cli -p 6379 DEL lab:set:demo lab:set:empty lab:set:kind lab:set:race
redis-cli -p 6379 DEL lab:set:state lab:set:profile-state lab:ttl:state
redis-cli -p 6379 DEL lab:signup:token:42 lab:session:42 lab:cas:status
~~~

Delete only the lab keys you created. If you used example keys without the **lab:** prefix in a personal practice environment, clean up strictly within data you control; avoid running FLUSHALL to clear a single lesson.

## 12. Distinguishing Conditional Replies, Redis Errors, and Connection Failures

A production system must never lump every non-**OK** outcome into a single "Redis failed" error. Typical cases include:

| Reply / Symptom | Nature | Initial Handling |
| --- | --- | --- |
| **null** from SET NX | Key already existed when checked | Re-read state / check idempotency if needed |
| **null** from SET XX | Key absent or already expired | Do not recreate unintentionally; follow business not-found branch |
| **ERR syntax error** | Invalid syntax or option combination | Fix the command; do not retry verbatim |
| **ERR invalid expire time in 'set' command** | Invalid expiration duration | Validate positive time units/parameters |
| **NOAUTH / NOPERM** | Unauthenticated or insufficient ACL permissions | Fix auth/ACL config with least privilege |
| **OOM** | Redis cannot write due to memory limit/policy | Inspect maxmemory, eviction, key sizes, and workload |
| **READONLY** | Accidentally wrote to a read-only replica | Rediscover primary/master and route writes properly |
| **MOVED / ASK** in Cluster | Slot belongs to another node or is migrating | Use a Cluster-aware client handling topology/redirections |
| **Timeout / closed socket** | Complete reply not received | Assume command may have run; apply idempotency and bounded retries |

In Java code, Redis returning **null** for an unmet NX/XX condition is a **normal outcome**. Authentication, resource, or syntax errors are typically raised as exceptions by the Redis client. Timeouts require extra care because the client does not know whether the command took effect.

### 12.1. What Logs and Metrics to Record?

Track at the application level:

- **SET NX/XX** counts by outcome: succeeded, condition unmet, Redis error, timeout.
- p50/p95/p99 latency of Redis calls, including connection pool wait time and command execution time.
- Retry counts, reconnects, topology errors, and post-failover failures.
- Unexpected expiration rates or keys whose TTL became **-1** after update paths requiring expiration.
- For markers/leases: NX contention rate, lock hold duration, and duplicate-execution counts.

Do not log raw values, tokens, or key names containing sensitive data. Log the command name, resource type, appropriate request ID, and error code to diagnose issues without exposing payload data.

On the Redis side, **INFO commandstats**, **SLOWLOG GET**, **INFO clients**, **INFO memory**, and network/CPU metrics help isolate latency and resource bottlenecks. **SLOWLOG** captures server-side execution time exceeding a threshold and does not reflect client-side network or connection pool waits.

## 13. Decision Summary and Common Traps

### 13.1. Decision Table

| Business Question | Approach | What to Verify |
| --- | --- | --- |
| Create a String if absent? | **SET key value NX** | If key exists, reply is null and no write occurs |
| Create if absent with TTL? | **SET key value NX EX/PX ...** | Condition and TTL in the same command |
| Update if key still exists? | **SET key value XX** | Clears old TTL by default |
| Update and extend TTL? | **SET key value XX EX/PX ...** | Does not recreate expired keys |
| Update while keeping old deadline? | **SET key value XX KEEPTTL** | TTL keeps counting down |
| Increment an integer counter? | **INCR / INCRBY** | Avoid GET + SET lost updates |
| Create a single Hash field if absent? | **HSETNX** | Condition applies to the field, not the whole key |
| Update only if old value matches? | **WATCH/MULTI/EXEC** or Lua CAS | Protects expected value/version; handle conflicts |
| Create a bounded deduplication marker? | **SET ... NX EX/PX** with idempotency | Do not infer exactly-once guarantees |
| Temporary lease? | **SET lock token NX PX ...** with atomic token-checked release | Expiration, stale owners, failover, and fencing |

### 13.2. Misconceptions to Avoid

| Misconception | Accurate Explanation |
| --- | --- |
| "NX makes a key permanently un-overwritable." | NX only guards that single SET call; later commands can overwrite or delete the key. |
| "NX returning null proves another client created the key." | An earlier attempt by the same client may have succeeded with a lost reply. |
| "XX only updates String keys." | SET XX checks existence only and can overwrite a Hash/List/Set with a String. |
| "XX prevents lost updates." | Two XX writers on the same key can both succeed, with the later overwriting the earlier. |
| "SET XX always preserves existing TTL." | A successful SET clears old TTL by default unless an expiration option or KEEPTTL is given. |
| "SETNX followed by EXPIRE equals SET NX EX." | Two separate commands have a crash window in between; SET NX EX is atomic. |
| "NX returning OK guarantees the marker is never lost." | Failover with asynchronous replication or data loss can still lose the marker. |
| "GET returning an empty string means the key is absent." | An empty string is a valid String value of an existing key. |
| "NX/XX can replace multi-key transactions." | One SET conditions only one key; multi-key invariants need an appropriate transaction or script. |

### 13.3. Self-Check Questions

1. Two processes concurrently run **SET k A NX EX 60** and **SET k B NX EX 60** on an initially absent key. Can both return OK if no deletion or expiration happens in between?
2. A key has 100 seconds of TTL left. After **SET k new XX**, what is the typical TTL? How does it differ with **KEEPTTL**?
3. If `GET k` returns an empty string, will `SET k v NX` write successfully? Why or why not?
4. If a key holds a Hash, does **SET k value XX** necessarily return WRONGTYPE? What is the key's data type afterward?
5. Why can using GET then SET XX to increment a counter lose increments? Which command should be used instead?
6. If **SET k value NX EX 300** times out and a retry returns null, can you conclude for certain that the initial request failed?
7. A worker holds a Redis lock, but its work runs longer than the TTL. Is that worker still guaranteed to be the sole owner?
8. Why is SET XX insufficient to guarantee transitioning **draft → approved** only when the status is still `draft`?

**Suggested answers:** (1) No, unless the key expired/was deleted and recreated in between; (2) typically **-1** after SET XX without TTL, whereas KEEPTTL keeps the old deadline; (3) no, because the key exists; (4) it overwrites it as a String; (5) use INCR/INCRBY; (6) no, the earlier request may have run; (7) no, another owner can acquire the lock; (8) you need atomic comparison of expected value/version, not just key existence.

The core idea of **SET NX** and **SET XX** is conditioning a write on **key existence at the moment Redis executes the command**: NX is for conditional initialization; XX is for conditional updates. Both are valuable when coordinating multiple Java clients, caches, and TTL-bound state, provided you choose explicit expiration policies and handle OK/null replies properly. When business logic requires integer increments, version comparisons, durable deduplication, or multi-key transactions, choose the matching mechanism rather than placing full consistency expectations on NX/XX alone.
