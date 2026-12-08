# TYPE, EXISTS, and Data Lifecycle Inspection

## 1. Why Must Key Design Consider Both Type and Lifecycle?

Redis is a key–value data system. A key can point to a **String, Hash, List, Set, Sorted Set, or Stream**. Redis also manages expiration metadata (TTL) and can remove a key when the application requests it, when the key expires, or when memory policy forces data eviction.

When developing Java applications that use Redis for caching, counters, shopping carts, login sessions, queues, or business state, the questions do not stop at "what is the key named?":

- Does the key currently **exist** or has it disappeared?
- Which **data type** does the key hold, and is the command about to be called valid for that type?
- Does the key have a **lifetime** or can it live indefinitely?
- When a key disappears, was it **never created, deleted, expired, or evicted**?
- Is a `TYPE`/`EXISTS` check enough to guarantee the condition still holds when the application writes next?

In the *Key Design* section, two central commands are:

| Command | Question Answered | Typical Values |
|---|---|---|
| `TYPE key` | Which Redis data type does this key currently hold? | `string`, `hash`, `list`, `set`, `zset`, `stream`, or `none` |
| `EXISTS key [key ...]` | How many of the specified keys currently exist? | Non-negative integer |

To inspect **lifecycle**, you must combine them with `TTL`, `PTTL`, `EXPIRE`, `PERSIST`, `DEL`, `UNLINK`, and appropriate observability tools. `TYPE` and `EXISTS` do not reveal a key's full history.

### Learning Objectives

After this lesson, you will be able to:

1. Run `TYPE` and `EXISTS`, and interpret results accurately whether data is present or absent.
2. Distinguish between a nonexistent key, a key without a TTL, and a key about to expire.
3. Inspect a key's lifecycle from creation, update, and TTL assignment through expiration and deletion.
4. Handle `WRONGTYPE` errors and recognize that checking and writing are two separate operations.
5. Diagnose "disappearing" keys in caches, sessions, or queues without running dangerous scan commands in production.

## 2. Key, Value, and Metadata: Three Concepts to Separate

A Redis key can be visualized as follows:

~~~text
Key Name            Redis Type       Value                Expiration
---------------     -------------    -----------------    --------------------
user:42:profile      hash             {name, email, ...}   No TTL
cache:product:42     string           Product JSON         In 300 seconds
cart:42:items        hash             {sku -> quantity}    In 1800 seconds
ranking:weekly       zset             member + score       Per cleanup schedule
events:orders        stream           entries by ID        Per retention/trim
~~~

The **key name** is a byte string identifying an object in the selected logical database. The **type** describes the data structure Redis uses for the value; **TTL** is expiration state managed alongside the key, not a default field inside a Hash or a JSON property.

Therefore:

- `TYPE cache:product:42` returns `string`, even if that String holds JSON.
- `TYPE user:42:profile` returns `hash`, even if the Hash has `name` and `email` fields.
- An existing key **without a TTL** can still be removed by `DEL`, `UNLINK`, `FLUSHDB`, or eviction depending on policy.
- Two keys with the same name in **two different logical databases** on standalone Redis are two separate objects. Redis Cluster only supports DB `0`.

In applications, key names should reflect the **data domain, identifier, and usage purpose**. For example, `cache:product:42` expresses a different intent than `orders:42`, even though both may be Strings.

## 3. TYPE: Identifying a Key's Data Type

Syntax:

~~~redis
TYPE key
~~~

Lab example:

~~~redis
SET lab:key:message "hello"
HSET lab:key:profile name "An" level "3"
SADD lab:key:tags redis java
ZADD lab:key:ranking 10 player:1
RPUSH lab:key:queue task-1
XADD lab:key:events * event "created"
~~~

Verification:

~~~redis
TYPE lab:key:message
# string

TYPE lab:key:profile
# hash

TYPE lab:key:tags
# set

TYPE lab:key:ranking
# zset

TYPE lab:key:queue
# list

TYPE lab:key:events
# stream

TYPE lab:key:missing
# none
~~~

The result `none` means **Redis sees no existing key** at the moment the command is processed. In this response, Redis does not distinguish between a key that was never created, recently deleted, expired, or evicted due to memory pressure.

`TYPE` looks up a key's type with typical complexity **O(1)**. However, calling `TYPE` before every read/write adds unnecessary network round-trips. For keys managed by a single service with a defined schema, the application should already know the expected type; use `TYPE` only for diagnostics, data exploration, or validating potentially untrusted inputs.

### TYPE Does Not Reveal Business Schema

`TYPE user:42:profile` returns `hash` but does not confirm that the Hash contains `name` and `email` fields or valid business data types. Likewise, `TYPE cache:product:42` returns `string` without verifying whether the string is valid JSON.

Redis can also be extended with modules that introduce custom data types; the type name returned for module data may not belong to the six standard types above. During design and diagnostics, verify against the modules actually installed on the instance.

## 4. EXISTS: Checking One or More Keys

Syntax:

~~~redis
EXISTS key [key ...]
~~~

For **a single key**, the result is:

- `1` if the key exists at the time of inspection.
- `0` if the key does not exist or has expired and is no longer visible as a valid key.

Example:

~~~redis
SET lab:exists:one "present"
EXISTS lab:exists:one
# (integer) 1

EXISTS lab:exists:missing
# (integer) 0
~~~

With **multiple arguments**, `EXISTS` returns **the count of keys found to exist**, not a single combined boolean:

~~~redis
EXISTS lab:exists:one lab:exists:missing
# (integer) 1
~~~

An easily overlooked detail: **repeated key names are counted multiple times**.

~~~redis
EXISTS lab:exists:one lab:exists:one
# (integer) 2
~~~

Therefore, do not assume "the result of multi-key EXISTS equals the number of distinct existing keys" if the input list may contain duplicates. When you need the distinct key count, deduplicate the list first or structure the count according to the application's goal.

In terms of complexity, `EXISTS` across N arguments is **O(N)**. It is suitable for checking specific keys, not for enumerating every key in a database.

### How EXISTS Differs from GET

~~~redis
SET lab:exists:empty ""
EXISTS lab:exists:empty
# (integer) 1

GET lab:exists:empty
# Empty string, not a missing key

GET lab:exists:missing
# (nil)
~~~

A key holding an empty string still **exists**. In the Java layer, distinguish "key not found" from "empty String found"; never write logic that treats any falsy/empty value as nonexistent.

`GET` only works on the String type; if the key is a Hash or List, `GET` can return a `WRONGTYPE` error. `EXISTS` and `TYPE` do not depend on the internal structure of the value.

## 5. TTL and PTTL: How Long Will a Key Live?

`TYPE`/`EXISTS` report the **current** state. To check whether a key will expire automatically, use:

~~~redis
TTL key
PTTL key
~~~

`TTL` returns the remaining time in **seconds**; `PTTL` returns the remaining time in **milliseconds**. Values decrease over time, so do not expect repeated reads to return the exact same number.

| Return Value | Interpretation |
|---|---|
| Non-negative integer | Key exists and has an expiration; unit is seconds for `TTL`, milliseconds for `PTTL` |
| `-1` | Key exists but **has no expiration** |
| `-2` | Key **does not exist** |

Example:

~~~redis
SET lab:ttl:temp "cached" EX 120
TYPE lab:ttl:temp
# string
EXISTS lab:ttl:temp
# (integer) 1
TTL lab:ttl:temp
# Remaining seconds, typically near 120 right after creation
PTTL lab:ttl:temp
# Remaining milliseconds

SET lab:ttl:forever "persistent-until-deleted"
TTL lab:ttl:forever
# (integer) -1

TTL lab:ttl:missing
# (integer) -2
~~~

Do not interpret `-1` as a Redis TTL error. `-1` simply indicates the key currently has no expiry. However, if that key **is supposed to have a TTL by design** (such as a session, login token, or temporary cache), `-1` is a signal worth investigating because the key may persist longer than intended.

### TTL Is Not a Precision Clock for Every Task

A time-expired key is no longer treated as valid upon access. Redis removes expired keys via **passive** (on access) and **active** (scheduled sampling) mechanisms. Deletion/notification events can arrive later than the exact expiration timestamp; do not rely on expired event arrival as a millisecond-accurate timer.

If business logic requires high precision, store/check an explicit deadline and use a scheduling mechanism built for that requirement, rather than assuming Redis emits an event the exact instant TTL hits `0`.

## 6. Key Lifecycle: From Creation to Disappearance

A basic lifecycle:

~~~mermaid
flowchart LR
    A["Does not exist"] -->|"SET / HSET / SADD ..."| B["Exists"]
    B -->|"EXPIRE / SET EX / PEXPIRE"| C["Has expiration"]
    C -->|"PERSIST"| B
    C -->|"Extend TTL"| C
    C -->|"Expires"| D["Does not exist"]
    B -->|"DEL / UNLINK"| D
    C -->|"DEL / UNLINK"| D
    B -->|"Eviction if policy allows"| D
    C -->|"Eviction if policy allows"| D
    D -->|"Write new key"| B
~~~

The diagram shows states observable by a Redis user; you cannot tell from `TYPE none` or `EXISTS 0` alone **which branch** caused the key to disappear.

### Simulating Each Stage

~~~redis
EXISTS lab:lifecycle
# (integer) 0

SET lab:lifecycle "draft"
TYPE lab:lifecycle
# string
TTL lab:lifecycle
# (integer) -1

EXPIRE lab:lifecycle 60
# (integer) 1 if expiration was set successfully

TTL lab:lifecycle
# Remaining seconds

PERSIST lab:lifecycle
# (integer) 1 if existing expiration was removed

TTL lab:lifecycle
# (integer) -1

DEL lab:lifecycle
# (integer) 1 if key existed and was deleted

TYPE lab:lifecycle
# none

TTL lab:lifecycle
# (integer) -2
~~~

Real-world lifecycles are also affected by updates, overwrites, renames, restores, restarts/failovers, and eviction policies; understand these factors thoroughly before designing TTLs.

## 7. Setting, Extending, and Clearing TTLs Properly

Common expiration management commands:

| Command | Meaning | Example |
|---|---|---|
| `EXPIRE key seconds` | Set relative lifetime in seconds | `EXPIRE cache:item 60` |
| `PEXPIRE key milliseconds` | Set relative lifetime in milliseconds | `PEXPIRE cache:item 1500` |
| `EXPIREAT key unix-time-seconds` | Set absolute expiration timestamp in Unix time (seconds) | `EXPIREAT cache:item 1893456000` |
| `PEXPIREAT key unix-time-milliseconds` | Set absolute expiration timestamp in Unix time (milliseconds) | `PEXPIREAT cache:item 1893456000000` |
| `PERSIST key` | Remove expiration while keeping the value | `PERSIST cache:item` |
| `TTL key` / `PTTL key` | Read remaining lifetime | `TTL cache:item` |

`EXPIRE` normally returns `1` if the TTL was applied, `0` if not applied (for instance, the key does not exist or did not satisfy an optional condition). Setting a non-positive timeout, or an absolute deadline in the past, can cause Redis to delete the key immediately. Validate deadline calculations when values come from application logic.

### Setting Value and Expiration in a Single Command

When initializing a new cache/session, avoid writing:

~~~redis
SET cache:product:42 "..."
EXPIRE cache:product:42 300
~~~

If the application crashes between the two commands, the key can persist **without a TTL**. Prefer:

~~~redis
SET cache:product:42 "{\"price\":15000}" EX 300
~~~

Redis performs the value update and TTL assignment in **one atomic command**. When the key must only be created if absent:

~~~redis
SET lock:batch:42 "owner-token" NX PX 30000
~~~

`NX` ensures the write happens only if the key does not exist when Redis executes the command; `PX` sets the expiration in milliseconds. Using this key as a distributed lock also requires an ownership token, conditional release, and expiration handling; do not treat `SET NX` as a complete distributed locking algorithm.

### Conditional EXPIRE in Modern Redis

Redis supports `NX`, `XX`, `GT`, `LT` conditional options on `EXPIRE` in supported versions (for example, Redis 7 and later):

~~~redis
EXPIRE lab:ttl:temp 120 NX
EXPIRE lab:ttl:temp 180 XX
EXPIRE lab:ttl:temp 240 GT
EXPIRE lab:ttl:temp 30 LT
~~~

- `NX`: set expiration only if the key **has no expiry**.
- `XX`: set expiration only if the key **already has an expiry**.
- `GT`: update only if the new expiration is **greater than** the current one.
- `LT`: update only if the new expiration is **less than** the current one.

A key without a TTL is treated as having an infinite expiration time for `GT`/`LT` comparisons; therefore `GT` will not set an initial TTL on a persistent key. Use `NX` or a plain `EXPIRE` if you want to assign a TTL when none exists.

**Note:** consecutive examples may return `0` or `1` differently depending on the existing TTL and elapsed time. When testing, recreate specific keys to verify each condition independently.

## 8. Value Updates Can Preserve or Clear TTL

Not all write commands handle expiration the same way.

### Plain SET Clears Previous TTL

~~~redis
SET lab:update:string "version-1" EX 120
TTL lab:update:string
# > 0 if not yet expired

SET lab:update:string "version-2"
TTL lab:update:string
# (integer) -1
~~~

`SET` overwrites the value and **clears the old TTL by default**. Without care, cache/session update code can accidentally create a key that never expires.

When the Redis version supports it:

~~~redis
SET lab:update:string "version-3" KEEPTTL
TTL lab:update:string
# Preserves existing expiry if the key had a TTL before the command
~~~

`KEEPTTL` retains the existing expiration when updating a String, but **does not create a new TTL** on a key that had no expiry. When you need to reset the lifetime, use `SET ... EX/PX` appropriately.

### HSET, INCR, and In-Place Mutations Usually Preserve TTL

~~~redis
HSET lab:update:hash item:42 1
EXPIRE lab:update:hash 180
HINCRBY lab:update:hash item:42 1
TTL lab:update:hash
# Still has TTL if the key has not expired
~~~

In-place data structure mutations normally **do not remove an existing expiry**. Likewise, `INCR` on a numeric String with a TTL usually keeps the old expiration. This works well for caches/sessions intended to have a fixed lifetime from creation, but not when business rules require sliding expiration from last access; in that case, an explicit refresh operation must be designed.

Commands that overwrite, rename, or replace an entire key follow different rules. For example, `RENAME` transfers the value **along with the source key's expiry** to the destination name. Check each command's semantics when writing logic that affects TTL.

## 9. TYPE and EXISTS Are Not Transaction Locks

Suppose a cart service wants to create a Hash only if it does not already exist:

~~~text
Client A: EXISTS cart:42:items -> 0
Client B: SET cart:42:items "bad-format"
Client A: HSET cart:42:items sku-1 2
          -> WRONGTYPE
~~~

Each `EXISTS` and `HSET` command is atomic on its own, but **A's check result can become stale** by the time A sends its next command.

A similar variant:

~~~text
Client A: TYPE cart:42:items -> hash
Client B: DEL cart:42:items
Client C: SET cart:42:items "recreated"
Client A: HGETALL cart:42:items
          -> WRONGTYPE
~~~

Therefore:

- Use `TYPE` and `EXISTS` for **observation/diagnostics** or flows without strict timing constraints.
- When a condition and action must hold simultaneously, prefer **built-in atomic commands** like `SET ... NX`, `HSETNX`, or a Lua script/Redis Function.
- If business logic must read multiple values before deciding, consider `WATCH` + `MULTI/EXEC` with retry handling, or server-side logic.
- The application still needs to handle `WRONGTYPE`, keys that just expired, or permission errors; pre-checks do not replace post-command error handling.

### Example: Create Only If Absent

**Prone to race conditions:**

~~~text
IF EXISTS job:42 == 0:
    SET job:42 "pending"
~~~

**Better:**

~~~redis
SET job:42 "pending" NX EX 600
~~~

This command checks existence and creates the key with a TTL in **a single execution**. `EXISTS` does not need to precede it.

## 10. WRONGTYPE: When a Command Does Not Match the Data Type

Redis does not automatically convert a Hash into a String when read by an application:

~~~redis
HSET lab:wrongtype name "Redis"
TYPE lab:wrongtype
# hash

GET lab:wrongtype
# (error) WRONGTYPE Operation against a key holding the wrong kind of value

HGET lab:wrongtype name
# "Redis"
~~~

Common causes:

1. Two services use **the same key name** while assuming different types.
2. An application release changes schema from a JSON String to a Hash without changing the key prefix/version.
3. An overwrite command like `SET` replaces an existing Hash/List value with a String.
4. Misconfiguration pointing to the wrong logical database or Redis instance.
5. A cleanup/migration job recreates keys in the new type while older code is still running.

Remediation must be grounded in **key ownership and lifecycle**:

~~~text
1. Confirm the right Redis instance and DB.
2. Run TYPE on the failing key to inspect its actual type.
3. Check the key name/prefix/schema the service expects.
4. Identify which application created or modified the key.
5. Plan data conversion and version compatibility.
6. Delete/recreate the key only after verifying data can be recovered.
~~~

Do not blindly run `DEL` or `FLUSHDB` to "fix" `WRONGTYPE`. If the key holds primary data, deleting it can destroy business records. Nor should you rely on calling `TYPE` before `GET` to eliminate race conditions, since the type can change between the two commands.

## 11. Disappearing Keys: Causes Beyond TTL

When `TYPE key` returns `none` or `EXISTS key` returns `0`, at least the following categories of causes should be considered:

| Possibility | Signs | How to Verify |
|---|---|---|
| Key was never created | No creation logs; application never ran write path | Trace write flow, key naming, and creation command results |
| Key expired | Earlier `EXPIRE`/`SET EX` or short TTL | Check TTL policy, app logs, and expired events if enabled |
| Key explicitly deleted | Cleanup/logout/invalidation flow called `DEL`/`UNLINK` | Check operation logs and application-level audit |
| Evicted due to memory pressure | Redis hit limit and has an eviction policy | `INFO stats` for `evicted_keys`, `CONFIG GET maxmemory-policy` |
| Key was renamed or replaced | `RENAME`/migration changed the keyspace | Check migration code and naming conventions |
| Reading wrong DB/instance/shard | New connection picked different DB, environment, or wrong routing | Verify host, port, `SELECT`, topology, client config |
| Restart/failover lost recent writes | Persistence/replication did not retain recent writes | `INFO persistence`, restart/failover logs, AOF/RDB policy |
| Key has different type so app "misses" it | `WRONGTYPE` or deserialization failure handled as cache miss | Read actual errors and run `TYPE` to distinguish |

**TTL and eviction are two distinct mechanisms.** TTL governs time-based expiration; eviction governs whether Redis can discard keys due to memory pressure, depending on `maxmemory` and `maxmemory-policy`. Under `allkeys-*` policies, keys **without a TTL** can still be evicted.

`EXISTS 0` carries no information about why a key is missing. Determining the cause requires monitoring metrics, business logs, or event mechanisms configured beforehand.

## 12. Observing Data Lifecycle Without Scanning All of Production

For a specific key, the initial diagnostic command set is:

~~~redis
TYPE cache:product:42
EXISTS cache:product:42
TTL cache:product:42
PTTL cache:product:42
~~~

For large applications, supplement with aggregate and batch-based observation:

### INFO keyspace

~~~redis
INFO keyspace
~~~

Illustrative output:

~~~text
# Keyspace
db0:keys=12000,expires=9800,avg_ttl=245000
~~~

`keys`, `expires`, and `avg_ttl` give an overview of key count, keys with an expiry, and average TTL (typically in milliseconds). These are **database-wide statistics**; they do not tell you whether `cache:product:42` specifically exists.

### Use SCAN Instead of KEYS When Discovering Keys

`KEYS pattern` can scan the entire keyspace in a blocking manner for a significant duration on large datasets; avoid arbitrary `KEYS *` usage in production.

Use cursor-based `SCAN`:

~~~redis
SCAN 0 MATCH cache:product:* COUNT 100
~~~

The command returns a new cursor and the current batch of keys. Repeat with the new cursor until Redis returns cursor `0` to finish **one scan pass**.

Redis supports filtering by type in `SCAN` on compatible versions:

~~~redis
SCAN 0 MATCH app:cart:* TYPE hash COUNT 100
~~~

Notes:

- `COUNT` is a work hint, **not a guarantee** of returning exactly 100 keys per iteration.
- `SCAN` can return an **empty** batch before the cursor reaches `0`; keep iterating.
- A key may appear **multiple times** during a single scan pass.
- While data is changing, results are **not a consistent snapshot**; keys added or deleted mid-scan may be seen or missed depending on timing.
- In Redis Cluster, observing the full keyspace requires checking multiple nodes/shards; `SCAN` on one node does not automatically cover the entire cluster.
- Obtaining a list of key names does not mean every key will still exist when you call `TYPE`/`TTL` afterward.

The CLI also offers a convenient SCAN loop option:

~~~bash
redis-cli --scan --pattern 'cache:product:*'
~~~

Use only when authorized and within permitted scope; avoid printing key lists containing sensitive content or generating uncontrolled scan load.

## 13. Should You Enable Keyspace Notifications to Track Expired Keys?

Redis supports **keyspace notifications** to publish events related to key operations. For instance, expired events can be subscribed to via Pub/Sub channels. In a lab environment, an administrator can configure notifications for expiration events:

~~~redis
CONFIG SET notify-keyspace-events Ex
SUBSCRIBE __keyevent@0__:expired
~~~

`E` enables keyevent channels; `x` enables expired events. The example assumes logical database `0` is being observed. This is a runtime configuration change that can affect instance behavior and should only be performed in authorized environments. Some managed Redis services may restrict `CONFIG SET`.

In another terminal:

~~~redis
SET lab:notify:temp "x" EX 2
~~~

When Redis actually processes the removal of the expired key, subscribers may receive the key name. However:

1. Notifications use **Pub/Sub**, which does not buffer events for disconnected subscribers.
2. Expired notifications are emitted when Redis **deletes** the expired key, with no guarantee of firing at the exact instant TTL hits 0.
3. Expiration events must not be used as the sole trigger for critical tasks like billing, inventory release, or payment processing.
4. In cluster/replication topologies, you must understand event scope and which node you subscribe to; never assume a single subscriber receives all events from every node.

For workflows requiring reliable delivery, design explicit state/queues/Streams or a dedicated scheduler with retries and idempotency rather than relying entirely on notifications.

## 14. Designing Key Naming, Data Types, and TTLs Together

A helpful key naming convention can look like:

~~~text
<app>:<domain>:<entity-id>:<purpose>[:<version>]
~~~

Examples:

| Key Name | Expected Type | Illustrative Suggested Lifecycle |
|---|---|---|
| `shop:product:42:cache:v1` | JSON String | 5-minute TTL; source of truth in database |
| `shop:user:42:session` | String or Hash | TTL matching session duration |
| `shop:cart:42:items` | Hash | TTL when cart is treated as temporary |
| `shop:ranking:week:2026-W48` | Sorted Set | TTL or cleanup job after ranking period |
| `shop:orders:events` | Stream | Retention/trimming per event processing rules |

These lifetimes are **design examples**, not universal defaults. TTL choices must consider data freshness, security, access frequency, rebuild cost, and business impact when a key disappears.

### Pre-Creation Key Design Checklist

- **Who owns the key?** Which service is allowed to create/modify/delete it?
- **What is the Redis type?** String, Hash, Set, List, Sorted Set, or Stream?
- **Where does the business schema live?** For JSON Strings/Hashes, how are versions and compatibility managed?
- **What TTL fits?** No TTL, TTL from creation, or sliding renewal on activity?
- **What happens if the key is lost?** Reloadable from another source, forces re-login, or loses critical state?
- **Who cleans up the data?** TTL, cleanup job, retention/trim, or user action?
- **Do multiple app instances modify it concurrently?** If so, which constraints must be enforced atomically?
- **Is Redis Cluster used?** Set appropriate hash tags if multi-key operations need the same slot.

Prefixes and versions in key names help reduce type collisions when multiple application versions are deployed. However, prefixes **do not create security isolation on their own**; ACLs and infrastructure boundaries remain necessary.

## 15. Practical Example: Checking a Shopping Cart with TTL

Suppose a Java application stores product quantities in a Hash `shop:cart:42:items`. The cart is valid for 30 minutes from the last update.

Initialization:

~~~redis
HSET shop:cart:42:items sku-101 2 sku-202 1
EXPIRE shop:cart:42:items 1800
~~~

Inspection:

~~~redis
TYPE shop:cart:42:items
# hash

EXISTS shop:cart:42:items
# (integer) 1

HGETALL shop:cart:42:items
# sku -> quantity pairs

TTL shop:cart:42:items
# Remaining seconds
~~~

When a user adds an item:

~~~redis
HINCRBY shop:cart:42:items sku-101 1
EXPIRE shop:cart:42:items 1800
~~~

**The issue:** the last two commands do not form an atomic unit. If the application stops after `HINCRBY` but before `EXPIRE`, the TTL may not be renewed as intended. If another client deletes and recreates the key between the two commands, `EXPIRE` may apply to the new data version. When business logic requires combining quantity increment and TTL renewal in one step, consider Lua/Redis Functions or an appropriate transaction.

Example script executing both operations together on a Redis server:

~~~redis
EVAL "
local quantity = redis.call('HINCRBY', KEYS[1], ARGV[1], tonumber(ARGV[2]))
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))
return quantity
" 1 shop:cart:42:items sku-101 1 1800
~~~

This script assumes the key has not changed type and arguments are valid. Redis **does not automatically roll back** changes made prior to a runtime error inside a script; therefore, production applications must validate inputs and types before write operations that could fail.

Inspection commands:

~~~redis
TYPE shop:cart:42:items
EXISTS shop:cart:42:items
TTL shop:cart:42:items
~~~

help diagnose post-operation state, but do not by themselves prove that all business invariants held during updates.

## 16. Java Lettuce Example: Checking Type, Existence, and TTL

In Java, an application can use Lettuce to query key metadata without knowing the value's type in advance:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisKeyLifecycleDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:cache:42";

            // Create the key and set its expiration in a single command.
            redis.setex(key, 60, "cached-product");

            String type = redis.type(key);
            Long existsCount = redis.exists(key);
            Long ttlSeconds = redis.ttl(key);
            Long ttlMillis = redis.pttl(key);

            System.out.println("TYPE = " + type);
            System.out.println("EXISTS = " + existsCount);
            System.out.println("TTL = " + ttlSeconds);
            System.out.println("PTTL = " + ttlMillis);

            redis.del(key);
            System.out.println("TYPE after DEL = " + redis.type(key));
            System.out.println("TTL after DEL = " + redis.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example assumes a local lab Redis instance without authentication. In real deployments, configure username/password, TLS, and topology via client settings. With Redis Cluster, use the Lettuce cluster client and pay attention to key routing.

Do not call `TYPE` + `EXISTS` + `TTL` before **every cache read** just to be safe. Each command costs a Redis operation, and state can change between commands. For typical caches, applications try `GET` directly, handle cache misses, and inspect metadata only when diagnosing issues. If you need a consistent multi-attribute snapshot at one instant, design an appropriate atomic server-side operation.

## 17. State-by-State Verification Practice

The following exercises are designed for `redis-cli` on a **test Redis environment**, using the `lab:` prefix. Do not run full-DB flush commands or alter production eviction policies.

### Exercise A — Identify the Types of Six Data Structures

Create each type:

~~~redis
SET lab:exercise:string "v"
HSET lab:exercise:hash field value
LPUSH lab:exercise:list a
SADD lab:exercise:set a
ZADD lab:exercise:zset 1 a
XADD lab:exercise:stream * event created
~~~

Run `TYPE` on each key name. Why does `TYPE lab:exercise:string` return `string` even when the value inside is JSON?

**Suggested answer:** Redis only tracks storage structures at the key level. JSON inside a String is serialized application content, not a separate core Redis type.

### Exercise B — Check EXISTS with Repeated Arguments

~~~redis
SET lab:exercise:exists "yes"
EXISTS lab:exercise:exists lab:exercise:exists lab:exercise:missing
~~~

**Expected:** returns `2`. Why is the value not `1` even though only one distinct key exists?

**Answer:** Redis counts every `EXISTS` argument found, including duplicate arguments.

### Exercise C — Read the Three TTL States

~~~redis
SET lab:exercise:ttl "temporary" EX 30
SET lab:exercise:no-ttl "forever"

TTL lab:exercise:ttl
TTL lab:exercise:no-ttl
TTL lab:exercise:missing
~~~

**Expected:** a non-negative number of seconds, `-1`, and `-2` respectively (assuming the first key has not yet expired). Try `PERSIST lab:exercise:ttl` and read `TTL` again to observe the change.

### Exercise D — Verify That SET Clears TTL

~~~redis
SET lab:exercise:update "one" EX 60
TTL lab:exercise:update
SET lab:exercise:update "two"
TTL lab:exercise:update
~~~

**Expected:** TTL changes from remaining seconds to `-1`. Try re-initializing with `SET ... EX` and updating with `SET ... KEEPTTL` on a supported Redis version to compare.

### Exercise E — Distinguish TYPE none from Cause of Key Loss

~~~redis
SET lab:exercise:gone "value"
DEL lab:exercise:gone
TYPE lab:exercise:gone
EXISTS lab:exercise:gone
TTL lab:exercise:gone
~~~

**Expected:** `none`, `0`, `-2`. Given only those last three results without seeing the prior `DEL`, can you conclude whether the key was actively deleted or expired?

**Answer:** No. Current-state commands carry no history of causes. You must inspect business logs, persistence/eviction metrics, or notifications configured prior to the event.

### Exercise F — Find Keys by Prefix Using SCAN

~~~redis
SCAN 0 MATCH lab:exercise:* COUNT 20
~~~

Repeat with the returned cursor until the cursor returns to `0`. Note that you may receive empty batches or counts differing from `COUNT`. This exercise demonstrates that `SCAN` is an incremental iterator, **not an absolute snapshot**.

## 18. Diagnostic Checklist and Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`TYPE none` means the key was never created." | It only means it does not exist right now; causes include never created, deleted, expired, evicted, or data loss. |
| "`EXISTS a b` always returns 0 or 1." | It returns the count of existing key arguments; it can be greater than 1. |
| "`EXISTS key key` returns 1." | If the key exists, Redis can return 2 because it counts repeated arguments. |
| "`TTL -1` means the key has expired." | `-1` means the key still exists **without a TTL**; `-2` means the key does not exist. |
| "All update commands preserve TTL." | `SET` clears the old TTL by default; in-place mutations like `HSET`/`INCR` usually preserve TTL. |
| "Once `EXISTS` is checked, the subsequent `SET` cannot race." | They are two separate commands; use atomic conditional commands when required. |
| "Keys without a TTL can never be lost." | They can still be deleted, evicted, or lost during crashes/failovers. |
| "`SCAN` returns every key once and completely." | It can repeat or miss keys changing mid-scan; it is not a snapshot. |
| "Expired events fire right at TTL 0 and are always saved." | Redis emits them when deleting the key; keyspace notifications use Pub/Sub and can be missed. |
| "`TYPE hash` proves all fields exist with the right schema." | TYPE only reports the Redis type, not business structure validation. |

A practical diagnostic workflow should follow this order: **verify instance/DB → check TYPE → check EXISTS/TTL → verify key name and schema expectations → review write/delete source logs/metrics → check race conditions and persistence**. Modify or delete keys only once data ownership is clearly understood.

## 19. Summary

In Redis, **`TYPE` returns a key's type**, **`EXISTS` returns how many specified keys exist**, and **`TTL`/`PTTL` indicate whether a key has an expiration and its remaining lifetime**. These three command groups complement each other for observing current state, but cannot establish **history**, **why a key disappeared**, or **correctness across concurrent commands**.

Good key design always clearly defines **namespace, data type, schema, owner, TTL policy, deletion/recovery strategy, and atomicity requirements**. These decisions help manage String, Hash, Set, Sorted Set, and Stream data consistently, reduce `WRONGTYPE` errors, prevent cache keys from living indefinitely by accident, and support diagnostics for performance, replication, or Redis Cluster as the system scales.
