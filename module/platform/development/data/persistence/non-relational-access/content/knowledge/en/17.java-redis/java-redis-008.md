# Redis Cluster, Hash Slots, and Multi-Key Operation Constraints

## 1. Why Does It Work on Standalone Redis Yet Fail on Cluster?

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications access NoSQL models including document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j). The **Java and Redis** chapter moves from basic driver usage to practical constraints when Redis is deployed as **Redis Cluster**. This lesson centers on one question: **where do multiple keys in an operation live, and when can they be processed together?**

Consider a shopping-cart application using two keys:

```text
cart:c-77:items  -> Hash(p-42 = 2, p-51 = 1)
cart:c-77:meta   -> Hash(owner = u-42, revision = 8)
```

On single-instance Redis, Java can use `MULTI/EXEC` or a Lua script touching both keys. When moved to Redis Cluster, those two keys **may map to two different hash slots**, owned by different primaries. Any multi-key operation requiring same-slot locality fails with:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

This does not mean the Java driver is broken or Redis Cluster forbids storing multiple keys. Redis Cluster **stores keys across many slots**, yet imposes explicit rules on commands that access **multiple keys simultaneously server-side**.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Explain that Redis Cluster partitions data across **16,384 hash slots**, rather than sharding by business domain or Hash fields.
2. Understand **CRC16**, **hash tag** rules, and distinguish *same prefix*, *same slot*, *same node*, and *same key*.
3. Know when `MGET`/`MSET`, `MULTI/EXEC`, `WATCH`, Lua scripts, and Redis Functions are constrained on Cluster.
4. Use Java with **Lettuce/Spring Data Redis** to execute single-key and slot-compatible multi-key operations.
5. Design key naming, TTLs, transactions, idempotency, and load distribution without funneling an entire tenant into one hot slot.
6. Handle topology movements such as **MOVED/ASK**, connection errors, indeterminate retries, and integration testing on real Redis Cluster.

## 2. How Does Redis Cluster Organize Data?

Under standard hash-slot sharding in Redis Cluster, the entire keyspace is divided into **16,384 slots**, numbered **0 through 16,383**. Each slot is assigned to one primary node at any point in time; replicas replicate data and support failover per cluster configuration.

```mermaid
flowchart TD
    A[Java + Lettuce cluster-aware client] --> B[16,384 hash slots]
    B --> C[Primary A: a subset of slots]
    B --> D[Primary B: a subset of slots]
    B --> E[Primary C: a subset of slots]
    C --> F[Replica A]
    D --> G[Replica B]
    E --> H[Replica C]
```

This diagram illustrates three primaries and three replicas; real clusters vary in node count, slot distribution, topology, and replica policies. **Slots are the unit of key distribution**, not fixed physical servers: when adding/removing nodes or rebalancing, slot ownership shifts.

### 2.1. How Hash Slots Are Computed

In principle, Redis Cluster computes:

```text
slot = CRC16(keyBytes) mod 16384
```

Here `keyBytes` are the actual bytes received by Redis, which **may not match the string logged by Java** if a serializer adds prefixes, alters encodings, or uses Java object serialization.

The deliberate exception is a **hash tag**. When a key contains a valid pair of curly braces enclosing a non-empty substring, Redis Cluster hashes **the substring inside the chosen brace pair** to determine the slot:

```text
cart:{c-77}:items     -> CRC16 of "c-77"
cart:{c-77}:meta      -> CRC16 of "c-77"
cart:{c-77}:receipt   -> CRC16 of "c-77"
```

These keys are distinct yet **guaranteed to map to the same slot** under this slot-calculation rule.

Conversely:

```text
cart:c-77:items
cart:c-77:meta
```

merely share a common prefix; there is **no same-slot guarantee**. Two untagged keys *might* land in the same slot by modulo coincidence, yet systems must never rely on accidental hash collisions.

### 2.2. Hash Tags Are Neither Namespaces Nor Transactions

Distinguish clearly:

| Concept | Example | Meaning |
|---|---|---|
| **Same prefix** | `cart:c-77:items` and `cart:c-77:meta` | Application naming convention; no same-slot guarantee |
| **Same hash tag** | `cart:{c-77}:items` and `cart:{c-77}:meta` | Both keys hash identical substring `c-77` and share a slot |
| **Same slot** | Both keys hash to slot 815 (illustrative) | Same slot owner at a point in time; precondition for many multi-key ops |
| **Same primary node** | Two different slots currently hosted on Node A | Does not make cross-slot keys valid for same-slot multi-key commands |
| **Same single key** | Fields inside `cart:{c-77}:items` Hash | Only one key/slot; single-key Hash commands update multiple fields atomically |
| **Same transaction** | `MULTI/EXEC` on eligible keys | Commands grouped per Redis semantics; hash tags alone do not open a transaction |

Common mistake: **two different slots sitting on the same node still cannot be combined in a single multi-key command** that requires same-slot locality. Likewise, **sharing a slot does not turn two separate `HSET` calls into a transaction**.

### 2.3. How Are Hash Tags Parsed?

Examples:

```text
{u-42}:profile       -> tag "u-42"
user:{u-42}:roles    -> tag "u-42"
user:{u-42}:cache:v2 -> tag "u-42"
user:{}:roles        -> empty {} pair, ignored (not an empty tag)
user:{u-42}:roles    -> different key from "user:u-42:roles"
```

Never let formatters accept arbitrary `{` or `}` characters from user input. Redis's hash-tag extraction follows specific first-brace rules; strings with multiple braces may hash unexpectedly. **Enforce a single valid tag** generated from sanitized IDs.

## 3. Inspecting Slots and Cluster State

Against a running Redis Cluster, launch `redis-cli` in cluster-aware mode:

```bash
redis-cli -c -h redis-node.example.test -p 6379
```

Inside the Redis CLI session:

```text
CLUSTER KEYSLOT cart:{c-77}:items
CLUSTER KEYSLOT cart:{c-77}:meta
CLUSTER KEYSLOT cart:{c-78}:items
CLUSTER INFO
CLUSTER SLOTS
```

The first two keys **must yield identical slot numbers**. `c-78` will likely yield a different slot, though not guaranteed since 16,384 slots are far fewer than possible key names. `CLUSTER SLOTS` inspects slot ranges and advertised nodes; newer discovery commands like `CLUSTER SHARDS` may be used depending on server/client version.

These are **diagnostic commands**, often restricted by ACLs or managed services. Never put passwords/tokens on the command line or in shell history; use secure environment credential mechanisms.

### 3.1. Distinguishing Redis Cluster from Sentinel

**Sentinel** manages monitoring and failover for a primary/replica group without hash-slot key sharding. **Redis Cluster** routes by hash slots and can distribute slots across multiple primaries. A Java client configured for Sentinel does not become a Redis Cluster client merely because both involve replicas and failover.

| Deployment Mode | Key Distribution | Client Requirement |
|---|---|---|
| Single Redis instance | One server | Standard URI/client, no cluster slot routing |
| Redis primary/replica + Sentinel | Keys are not partitioned into 16,384 slots | Sentinel-aware discovery/failover |
| Redis Cluster | Keys partitioned across 16,384 hash slots | **Cluster-aware** routing and topology updates |

Managed offerings may expose custom proxies or endpoints; check the provider's contract rather than assuming every multi-node service follows OSS Redis Cluster semantics.

## 4. Single-Key vs Multi-Key Commands

A **single-key operation** like `GET k`, `HGET hash field`, `HINCRBY hash field delta`, or `ZADD zset score member` simply routes to the primary owning that key's slot (aside from configured and supported replica-read modes).

**Multi-key operations** access two or more keys simultaneously, for example:

```text
MGET cart:c-77:items cart:c-77:meta
MSET cart:c-77:items "..." cart:c-77:meta "..."
DEL cart:c-77:items cart:c-77:meta
SUNION group:1 group:2
RENAME old:key new:key
```

On standard Redis Cluster, multi-key commands requiring server-side same-slot execution return `CROSSSLOT` if keys hash to distinct slots. **Command support, exceptions, and client behaviors can vary by driver/server version**. Some libraries *split* a client-level operation into multiple single-key commands and merge results (e.g. multi-slot `MGET` implementations), yet that is **not an atomic server-side multi-key command**.

### 4.1. Failure Example

```text
> MSET cart:c-77:items "a" cart:c-77:meta "b"
(error) CROSSSLOT Keys in request don't hash to the same slot
```

It does not matter that both keys “look like they belong to the same cart” or share a prefix. **The boundary Redis enforces is the hash slot.**

### 4.2. Fixing with Tags — When Joint Operations Are Needed

```text
MSET cart:{c-77}:items "a" cart:{c-77}:meta "b"
MGET cart:{c-77}:items cart:{c-77}:meta
```

Both keys contain `{c-77}` and map to the same slot. Note this example uses Strings to demonstrate `MSET`. If `cart:{c-77}:items` is designed as a **Hash**, never overwrite it with a String just to use `MSET`: switching types triggers `WRONGTYPE` and breaks your data contract. For Hash items and Hash meta, use Hash commands or an appropriate script/transaction.

### 4.3. Do Not Misunderstand Java Driver Scatter/Gather

Suppose a Java client successfully returns values for 100 keys spread across 5 slots. Under the hood, it may have sent separate `GET`s to multiple nodes and reassembled results. While convenient for reducing boilerplate:

- Keys may mutate between individual reads.
- If one node times out, part of the batch may succeed while another fails.
- Client aggregation creates **no cluster-wide consistent snapshot**.
- There is **no cross-slot rollback** if a write succeeds on one node and fails on another.

Always separate **client API convenience** from **Redis server atomicity guarantees**.

## 5. Multi-Key Operations and Their Exact Constraints

Not every command taking “multiple arguments” is *multi-key*. For example:

```text
HGET  cart:{c-77}:items p-42
HMGET cart:{c-77}:items p-42 p-51
HSET  cart:{c-77}:items p-42 2 p-51 1
```

All three target **one Redis key** `cart:{c-77}:items`; `p-42` and `p-51` are **Hash fields**, not Redis keys. By contrast:

```text
MGET cart:{c-77}:items cart:{c-77}:meta
```

targets **two Redis keys**. If one key is a Hash, `MGET` still cannot read it as a String; it will fail with `WRONGTYPE` even though both keys share a slot. Check **both slot constraints and data types**.

### 5.1. Typical Operations Matrix

| Operation | Redis Keys Touched | Cluster Requirements & Notes |
|---|---:|---|
| `GET key`, `SET key value` | 1 | Routes by key slot; normally never hits cross-slot errors |
| `HGET hash field`, `HSET hash field value` | 1 | Multiple Hash fields still live in one slot |
| `MGET key1 key2`, `MSET key1 val1 key2 val2` | Multiple | Server-side multi-key requires compatible slot; some clients scatter/gather without atomicity |
| `DEL key1 key2`, `EXISTS key1 key2` | Multiple | Respect server/client cross-slot limits; issue per-key calls if atomicity is unneeded |
| `SUNION set1 set2` | Multiple | Server-side execution typically requires same-slot co-location |
| `RENAME source destination` | 2 | Requires compatible slot conditions; never use for arbitrary cross-shard moves |
| `MULTI/EXEC` touching multiple keys | Multiple | Keys in a Cluster transaction must satisfy same-slot locality; transactions never span independent slots |
| `WATCH key1 key2` | Multiple | Connection and keys must satisfy transaction/slot constraints |
| `EVAL`/`EVALSHA` with `KEYS` | Multiple | Keys must be declared properly and satisfy script slot restrictions |
| Multi-key Redis Functions | Multiple | Subject to similar Cluster execution and version rules |

**Version warning:** This table reflects typical Redis Cluster semantics; newer Redis releases, proxies, or Java drivers may differ in specific command support or cross-slot behavior. When designs rely on atomicity, verify **actual server-side command execution** rather than merely observing a Java API returning data.

### 5.2. Batching and Pipelining Are Not Transactions

Suppose you fetch status for 100 products:

```text
GET product:p-1:summary
GET product:p-2:summary
...
GET product:p-100:summary
```

A Cluster-aware client can dispatch these `GET`s concurrently to nodes owning the respective slots, or pipeline per connection. This **cuts round trips and boosts throughput**, yet produces no atomic snapshot across 100 products; each key can mutate independently.

Likewise, batching 100 `SET`s offers no rollback if the 75th fails after 74 succeeded. When invariants require **all-or-nothing**, scope transactions within a **single slot** or change storage models.

### 5.3. Multi-Key Deletion: Avoid Prefix Scans

Suppose a user deletes an entire cart cache:

```text
cart:{c-77}:items
cart:{c-77}:meta
cart:{c-77}:receipt:R42
```

Never run `KEYS cart:*` in production to discover keys for every delete. Instead:

- Know the exact key list upfront or maintain an explicit index when lifecycle demands it.
- Delete known keys via single-key commands or a same-slot multi-key script.
- For bulk cleanups, use bounded `SCAN`/`UNLINK` batches with resource caps and awareness of incomplete coverage.
- Never delete idempotency receipts while they must still protect a retry window; **receipt TTL may exceed cart lifetime**.

Never pack all keys sharing a prefix under one tenant-wide tag just to wipe a tenant easily: the load, permission, and data-loss blast radius is huge.

## 6. Lua Scripts: Atomicity Bounded by Hash Slot

Redis scripts can check preconditions and update related keys in one execution free from interleaved client commands. On Redis Cluster, however, **a script cannot arbitrarily read/write keys across different slots**; every accessed key must be declared in `KEYS` properly and obey Cluster constraints.

Cart example with two Hash keys:

```text
cart:{c-77}:items  -> Hash(SKU -> quantity)
cart:{c-77}:meta   -> Hash(updatedAt -> ISO timestamp)
```

In Redis CLI:

```text
EVAL "redis.call('HSET', KEYS[1], ARGV[1], ARGV[2]); return redis.call('HSET', KEYS[2], 'updatedAt', ARGV[3])" 2 cart:{c-77}:items cart:{c-77}:meta p-42 2 2026-11-29T10:00:00Z
```

`2` after the script specifies the number of **key arguments**. Both keys share hash tag `{c-77}`, while SKU, quantity, and timestamp belong in **ARGV**, not `KEYS`. This snippet demonstrates syntax only; production code must never construct scripts from unvalidated request strings.

### 6.1. Never Hide Redis Key Names Inside ARGV

**Model violation prone to Cluster failures:**

```lua
-- ARGV[1] is used dynamically as a Redis key name at runtime.
return redis.call('GET', ARGV[1])
```

Scripts must declare **all accessed Redis keys** upfront via `KEYS`. Redis relies on this for slot validation, routing, and execution scheduling; never derive key names from Hash values, ARGV, or query results to reach across slots.

**Better:**

```lua
-- KEYS[1] is the client-declared Redis key name.
-- ARGV[1] is a Hash field name.
return redis.call('HGET', KEYS[1], ARGV[1])
```

Distinguishing Redis key names from Hash fields is vital: `HGET KEYS[1] ARGV[1]` remains a **single-key operation** even though the field name travels in `ARGV`.

### 6.2. Same-Slot Transactions Still Do Not Prevent Duplicate Retries

Suppose you run:

```text
MULTI
HINCRBY cart:{c-77}:items p-42 1
HSET cart:{c-77}:meta lastModifiedAt 2026-11-29T10:01:00Z
EXEC
```

Depending on network/server timing, the transaction may commit while the `EXEC` reply times out before reaching Java. If the client resends the batch as a fresh request, `HINCRBY` **increments a second time**.

`MULTI/EXEC` governs command interleaving inside Redis, **not end-to-end exactly-once** business intent. When “each requestId increments quantity at most once” is required, store idempotency markers inside the same atomic boundary.

### 6.3. Lua Has No General SQL-Style Rollback

Never interpret “Lua script is atomic” as “if the last line errors, previous lines automatically revert”. If a script mutates data and hits a runtime error later, prior writes persist. Therefore:

1. Validate key types, inputs, numeric bounds, and structure before writing.
2. Keep scripts short without giant loops that stall the event loop.
3. Order writes to minimize failure likelihood once mutation begins.
4. Test `WRONGTYPE`, malformed stored data, timeouts, and failovers.
5. Never rely on Redis scripts as cross-store transactions with MongoDB, Cassandra, Neo4j, or payment providers.

## 7. Complete Example: Cart and Same-Slot Idempotency Receipt

A business command `AddItem(cartId, sku, delta, operationId)` requires:

- `delta` is a positive integer, and resulting quantity stays within `maxQty`.
- Cart items and metadata update together in one script.
- Retries with identical `operationId` and fingerprint never double-increment quantity.
- Receipts retain a TTL covering the retry contract.
- Every key touched sits in the **cart's slot**, without funneling all tenant carts into one slot.

Three key names:

```text
cart:{c-77}:items         -> Hash(SKU -> quantity)
cart:{c-77}:meta          -> Hash(updatedAt -> ISO timestamp)
cart:{c-77}:op:R42        -> Hash(fingerprint, result)
```

Hash tag `{c-77}` defines the co-location boundary. Across many carts, `{c-78}` and `{c-79}` distribute across slots.

### 7.1. Check, Update, and Persist Receipt Script

```lua
-- KEYS[1] = cart:{c-77}:items
-- KEYS[2] = cart:{c-77}:meta
-- KEYS[3] = cart:{c-77}:op:R42
--
-- ARGV[1] = SKU
-- ARGV[2] = delta (positive integer)
-- ARGV[3] = maxQty (positive integer)
-- ARGV[4] = request fingerprint
-- ARGV[5] = application-validated updatedAt
-- ARGV[6] = cartTtlMs
-- ARGV[7] = receiptTtlMs
--
-- Returns: >= 0 final quantity; -1 bad input;
-- -2 exceeds limit; -3 key reused with different fingerprint;
-- -4 invalid stored data type.

local delta = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])
local cartTtl = tonumber(ARGV[6])
local receiptTtl = tonumber(ARGV[7])

if not delta or delta <= 0 or delta % 1 ~= 0
   or not maximum or maximum < 1 or maximum % 1 ~= 0
   or not cartTtl or cartTtl <= 0 or cartTtl % 1 ~= 0
   or not receiptTtl or receiptTtl <= 0 or receiptTtl % 1 ~= 0
   or ARGV[1] == '' or ARGV[4] == '' then
  return -1
end

-- Validate types before performing any writes.
for i = 1, 3 do
  local t = redis.call('TYPE', KEYS[i]).ok
  if t ~= 'none' and t ~= 'hash' then
    return -4
  end
end

local savedFingerprint =
    redis.call('HGET', KEYS[3], 'fingerprint')
if savedFingerprint then
  if savedFingerprint ~= ARGV[4] then
    return -3
  end
  local prior = redis.call('HGET', KEYS[3], 'result')
  if not prior or not tonumber(prior) then
    return -4
  end
  return tonumber(prior)
end

local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = 0
if raw then
  current = tonumber(raw)
  if not current or current < 0 or current % 1 ~= 0 then
    return -4
  end
end

if current + delta > maximum then
  return -2 -- Policy: no receipt persisted for rejected attempts.
end

local newQty = redis.call(
    'HINCRBY', KEYS[1], ARGV[1], delta)
redis.call('HSET', KEYS[2], 'updatedAt', ARGV[5])
redis.call('PEXPIRE', KEYS[1], cartTtl)
redis.call('PEXPIRE', KEYS[2], cartTtl)
redis.call('HSET', KEYS[3],
    'fingerprint', ARGV[4],
    'result', tostring(newQty))
redis.call('PEXPIRE', KEYS[3], receiptTtl)

return newQty
```

**Scope and limitations of this example:**

- Validate **numeric caps** and `HINCRBY` ranges further to prevent excessive Lua float values or Redis signed 64-bit overflow; the sample assumes small quantities (hundreds).
- If a runtime failure still occurs post-write (such as OOM), Redis Lua **does not auto-rollback**. Pair with durability/reconciliation matched to business risk.
- Negative numbers encode error statuses; valid quantities here are non-negative, avoiding ambiguity.
- This script **records receipts only on successful increments**. Exceeding the limit permits retrying later if cart quantities drop. That is an explicit policy choice; APIs wanting deterministic replay of rejections too must persist rejected receipts per contract.
- If the client times out after the script succeeded, reading `cart:{c-77}:op:R42` or retrying with the **same requestId/fingerprint** returns the saved quantity while the receipt remains live.
- `cartTtlMs` and `receiptTtlMs` need not match. If the receipt expires before the promised retry window ends, stale retries can re-execute.
- Atomic script execution on a primary **does not guarantee durability across all failovers**; persistence/replication must match the business criticality of carts and receipts.

### 7.2. Key Design Choices in Real Systems

If each cart accumulates many operation IDs, many receipt keys land in the **same cart slot**, which preserves per-cart atomicity yet increases memory load. Bound retention, request counts, and cleanup; never let callers supply unbounded `operationId`s.

When receipts must survive months or payments settled externally, Redis TTL receipts are insufficient. Route commands/receipts to an authoritative datastore or durable workflow, using Redis for caching/coordination where suitable.

## 8. Spring Boot, Lettuce, and Connecting to Redis Cluster from Java

In Java, **Lettuce** is a widely used client supported by Spring Data Redis. Lettuce offers sync, async, and reactive APIs; Spring Data Redis adds `RedisTemplate`, `StringRedisTemplate`, and operation abstractions. Connecting to Redis Cluster requires a **cluster-aware client** capable of topology discovery and slot-based routing.

### 8.1. Spring Boot Cluster Node Configuration

Configuration example for Spring Boot versions compatible with `spring.data.redis.*`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
      timeout: 2s
      connect-timeout: 2s
```

These hostnames are placeholders. Production must configure **TLS, authentication/ACL, secret sources, DNS, and client topology discovery** matching real infrastructure. Never hardcode passwords in repositories or sample URIs.

Applications usually need only a few seed nodes: Lettuce discovers the full slot → node map from the cluster. However, every hostname/port advertised by Redis must be **reachable from where the Java app runs**. If Redis inside Docker/Kubernetes advertises internal IPs unresolvable from outside, the driver connects to seeds fine and then fails when routing to other nodes.

### 8.2. When Should You Configure Lettuce Explicitly?

Spring Boot auto-configuration typically suffices when only nodes, timeouts, and TLS/ACL are needed. When fine-grained **topology refresh** or client options are required, configure the factory explicitly on the matching Spring Data Redis/Lettuce stack:

```java
import java.time.Duration;
import java.util.List;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration
class ExampleClusterRedisConfiguration {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisClusterConfiguration cluster =
            new RedisClusterConfiguration(List.of(
                "redis-a.internal:6379",
                "redis-b.internal:6379",
                "redis-c.internal:6379"));

        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

        ClusterClientOptions clientOptions =
            ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build();

        LettuceClientConfiguration client =
            LettuceClientConfiguration.builder()
                .clientOptions(clientOptions)
                .commandTimeout(Duration.ofSeconds(2))
                .build();

        return new LettuceConnectionFactory(cluster, client);
    }

    @Bean
    StringRedisTemplate stringRedisTemplate(
            RedisConnectionFactory factory) {
        return new StringRedisTemplate(factory);
    }
}
```

This is an **illustrative configuration**. If Spring Boot auto-configuration is already active, do not register duplicate factories/templates without understanding which bean takes precedence. Spring Data Redis, Spring Boot, and Lettuce versions may alter builder overloads and defaults; check your actual dependencies. This sample deliberately omits credentials/TLS: production deployments must add them via secure configuration rather than copying verbatim.

**Topology refresh** helps clients update slot/node maps during cluster changes; it does not enable cross-slot atomic transactions, nor does it prevent duplicate effects when retrying after a write timeout.

### 8.3. Cluster-Aware Drivers vs Standalone Clients

A Cluster-unaware Redis client can:

- Send every command to the single seed node regardless of key slot.
- Receive `MOVED` errors without knowing how to refresh slot routing.
- Connect to one node and falsely assume keys are absent when redirects fail or get swallowed.

Cluster-aware clients handle redirects, topology refreshes, and key-based routing. Never hand-roll “if MOVED then parse address and open a new client” loops when Lettuce handles it natively; custom loops easily break under resharding, TLS, and multi-endpoint networking.

### 8.4. Reading from Replicas Does Not Guarantee Latest Data

Redis Cluster normally replicates from primaries to replicas **asynchronously**. Clients can configure replica reads where supported by topology, yet replica reads can return stale data. Mutating commands must always follow primary routing semantics.

If Redis is used as a cache, replica lag causes stale reads; if Redis acts as an **authoritative quota issuer**, stale replica reads corrupt decisions. Never treat same-slot co-location as proof of *strong read-after-write* on replicas.

## 9. Java: Generating Same-Slot Key Groups Safely

Applications should centralize key generation in **one canonical key factory**. Never let individual repositories concatenate strings inconsistently and only discover `CROSSSLOT` in production.

### 9.1. Tenant- and Cart-Scoped Key Factory

```java
import java.util.Objects;
import java.util.regex.Pattern;

record CartKeySet(String items, String meta, String receipt) {
    private static final Pattern SAFE =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    static CartKeySet forOperation(
            String tenantId, String cartId, String operationId) {
        check(tenantId);
        check(cartId);
        check(operationId);

        // Length-prefix avoids collisions when IDs contain '_'.
        String tagValue = "t" + tenantId.length() + ":" + tenantId
            + "|c" + cartId.length() + ":" + cartId;
        String tag = "{" + tagValue + "}";

        return new CartKeySet(
            "cart:" + tag + ":items",
            "cart:" + tag + ":meta",
            "cart:" + tag + ":op:" + operationId
        );
    }

    private static void check(String id) {
        Objects.requireNonNull(id, "id");
        if (!SAFE.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid key component");
        }
    }
}
```

Example output:

```text
cart:{t8:tenant-7|c4:c-77}:items
cart:{t8:tenant-7|c4:c-77}:meta
cart:{t8:tenant-7|c4:c-77}:op:R42
```

All three keys share the hash tag built from **the `(tenant, cart)` tuple**. Length-prefixing prevents two different ID pairs from colliding on the same tag. Braces `{`/`}` are controlled solely by the formatter; clients cannot inject arbitrary hash tags inside IDs. Tagging per cart rather than per entire tenant allows carts to spread across slots and nodes.

**Never assume distinct carts definitely land in distinct slots.** Hash functions have finite output spaces so slot collisions occur; the goal is balanced distribution across IDs, not dedicated slots per cart.

### 9.2. Computing Hash Slots in Java (For Learning and Testing)

You can implement CRC16/XMODEM to verify the rules, though production routing should rely on the driver and verification via `CLUSTER KEYSLOT` rather than replacing Lettuce topology routing with custom hashing.

```java
import java.nio.charset.StandardCharsets;

final class RedisHashSlots {
    static int slot(String redisKey) {
        String part = redisKey;
        int open = redisKey.indexOf('{');
        if (open >= 0) {
            int close = redisKey.indexOf('}', open + 1);
            if (close > open + 1) {
                part = redisKey.substring(open + 1, close);
            }
        }

        byte[] bytes = part.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM, polynomial 0x1021.
        for (byte b : bytes) {
            crc ^= (b & 0xff) << 8;
            for (int i = 0; i < 8; i++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xffff;
                } else {
                    crc = (crc << 1) & 0xffff;
                }
            }
        }
        return crc % 16384;
    }
}
```

Note: this assumes UTF-8 key strings as emitted by `StringRedisTemplate`; with custom binary serializers, hash the **exact bytes** sent to Redis. For non-canonical Unicode or arbitrary byte keys, test directly on raw bytes and cross-check against the server.

Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RedisHashSlotTest {
    @Test
    void allKeysOfOneCartHaveTheSameSlot() {
        CartKeySet keys =
            CartKeySet.forOperation("tenant-7", "c-77", "R42");
        assertEquals(
            RedisHashSlots.slot(keys.items()),
            RedisHashSlots.slot(keys.meta()));
        assertEquals(
            RedisHashSlots.slot(keys.items()),
            RedisHashSlots.slot(keys.receipt()));
    }
}
```

This is a **naming-rule unit test**, not a real Redis Cluster test. Integration tests must still check `CLUSTER KEYSLOT`, transaction execution, and topology failures to confirm client and server agree on byte layouts.

## 10. Spring Data Redis: Executing Same-Slot Multi-Key Scripts

We invoke the script from Section 7 using `StringRedisTemplate` and `RedisScript<Long>`. In a real Java project, place the script in a resource such as `src/main/resources/redis/add-cart-item.lua`. **This Markdown lesson already provided the complete Lua content in Section 7**; the resource file path is an implementation step when building the app, not a pre-existing file included with this lesson.

### 10.1. Registering `RedisScript`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.script.RedisScript;

@Configuration
class CartScriptConfiguration {
    @Bean
    RedisScript<Long> addCartItemScript() {
        return RedisScript.of(
            new ClassPathResource("redis/add-cart-item.lua"),
            Long.class);
    }
}
```

Spring Data Redis caches script hashes and chooses `EVALSHA`/`EVAL` per library/server support. Script caches can clear on server restarts/failovers; script executors must tolerate missing scripts on target nodes. Never assume a script loaded on Node A automatically exists on every Cluster primary.

### 10.2. Invoking the Script with the Key Factory

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

final class ClusterCartWriter {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> addScript;

    ClusterCartWriter(
            StringRedisTemplate redis, RedisScript<Long> addScript) {
        this.redis = Objects.requireNonNull(redis);
        this.addScript = Objects.requireNonNull(addScript);
    }

    long addItem(
            String tenantId, String cartId, String operationId,
            String sku, int delta, int maxQty, String fingerprint) {
        if (sku == null || sku.isBlank()
                || delta < 1 || maxQty < delta || maxQty > 1000
                || fingerprint == null || fingerprint.isBlank()) {
            throw new IllegalArgumentException("Invalid cart command");
        }

        CartKeySet keys =
            CartKeySet.forOperation(tenantId, cartId, operationId);

        Long result = redis.execute(
            addScript,
            List.of(keys.items(), keys.meta(), keys.receipt()),
            sku,
            Integer.toString(delta),
            Integer.toString(maxQty),
            fingerprint,
            Instant.now().toString(),
            Long.toString(Duration.ofMinutes(30).toMillis()),
            Long.toString(Duration.ofDays(7).toMillis()));

        if (result == null) {
            throw new IllegalStateException(
                "Redis script returned no result");
        }
        if (result < 0) {
            throw new IllegalStateException(
                "Cart update rejected with code " + result);
        }
        return result;
    }
}
```

Verification points:

- `List.of(keys.items(), keys.meta(), keys.receipt())` binds to **KEYS[1..3]** in exact script order. Remaining arguments bind to **ARGV[1..7]**.
- Spring Data Redis/Lettuce routes the script using the valid keys; all three share a tag and satisfy slot locality.
- `StringRedisTemplate` enforces String encoding for keys/hash fields/values; if other clients write raw data, schemas/serializers must match.
- Mapping `result < 0` to an exception is purely illustrative. Production should map `-2` to domain conflict, `-3` to key-reuse mismatch, `-4` to data alert, and retry only genuinely transient errors.
- `operationId` and `fingerprint` **must stay constant across retries of the same request**. Never regenerate IDs inside the method on timeouts.
- Each cart may accumulate multiple receipt keys; TTLs and quotas must align with the documented retry window.
- The script does not enforce authorization: `tenantId`/`cartId` permissions must be verified against authoritative records.

### 10.3. Separating Error Paths from Script Return Codes

Negative return codes are **business/data-structure outcomes** explicitly returned by the script; Lettuce timeouts are **infrastructure/indeterminate outcomes**. Never funnel both into one retry policy:

```text
Lua returns -2         -> quantity exceeds cap; do not retry blindly.
Lua returns -3         -> operationId reused with different fingerprint.
Lettuce timeout        -> script may have run; check receipt / reuse same key.
CROSSSLOT              -> fix key model; never retry with backoff.
MOVED/ASK              -> cluster-aware client routes/refreshes per protocol.
Redis failover         -> verify durability/receipt per fault model.
```

Drivers automatically retry certain low-level errors. For **non-idempotent** mutations like `INCR`/`HINCRBY`, avoid unbounded application retries that risk double-applying when replies drop. Receipts form part of the solution, though failover loss of receipts must still be evaluated.

## 11. WATCH/MULTI/EXEC: Preserving Connection, Slot, and Replies

Without Lua scripts, Redis supports optimistic concurrency via `WATCH` paired with `MULTI/EXEC`. A client:

1. `WATCH`es target keys.
2. Reads data and computes conditions in Java.
3. Calls `MULTI` to queue writes.
4. Calls `EXEC` to execute; if watched keys mutated during the window, the transaction aborts.

Single-connection example:

```text
WATCH cart:{c-77}:items
HGET cart:{c-77}:items p-42
# Suppose 2 is returned; Java computes 2 + 1 = 3.
MULTI
HSET cart:{c-77}:items p-42 3
HSET cart:{c-77}:meta updatedAt 2026-11-29T10:01:00Z
EXEC
```

Because `cart:{c-77}:items` and `cart:{c-77}:meta` share a slot, this fits Redis Cluster where supported. If another writer modifies the items Hash before `EXEC`, the reply indicates abort and must not be treated as success.

### 11.1. Why Does Java Code Easily Get This Wrong?

Anti-pattern:

```java
// Anti-pattern: three separate operations lacking connection affinity.
redis.watch("cart:{c-77}:items");       // pseudo-API
Integer quantity = repository.readQuantity("c-77", "p-42");
transactionService.commitNewQuantity(3);
```

This is **pseudocode illustrating a bug**, not compilable `StringRedisTemplate` API. In real applications, pools and helper layers can borrow different connections per call, breaking `WATCH`.

In Spring Data Redis, organize `WATCH → read → MULTI → write → EXEC` inside **one `SessionCallback`** or supported connection-scoped mechanism; verify Redis Cluster transaction limits and Spring Data connection binding. Never run uncontrolled async calls on a connection inside a transaction.

### 11.2. Differences Between WATCH and Lua

| Criterion | WATCH/MULTI/EXEC | Lua Script / Redis Function |
|---|---|---|
| Where conditions evaluate | Mostly in Java before MULTI | Conditions execute on Redis server |
| Under contention | EXEC aborts; Java re-reads and retries | Script executes atomically relative to other server commands |
| Round trips | Multiple steps: read/queue/EXEC | Usually one request for the entire script |
| Cluster scope | Keys/transaction must obey slot and connection constraints | Declared keys must satisfy slot compatibility |
| Retries on timeout | Uncertain whether EXEC ran | Uncertain whether script ran |
| Runtime-error rollback | No general SQL-style rollback | No general SQL-style rollback |
| Best suited for | Small client logic, low contention, CAS | Short check-and-update, multi-step conditional logic |

Under high contention, `WATCH` aborts repeatedly. Enforce **bounded retries, backoff/jitter**, and monitor conflict rates. Never assume Lua is always faster: long scripts stall other server commands while executing.

### 11.3. Never Confuse Redis Transactions with Multi-Store Transactions

`MULTI/EXEC` operates strictly within Redis semantics. Even if a Java service opens `@Transactional` on MongoDB, Redis commands **do not join the MongoDB transaction**. When business writes happen in MongoDB and Redis caches them, use outbox/invalidation or durable workflows instead of keeping a MongoDB transaction open while calling Redis expecting two-phase rollback.

## 12. MOVED, ASK, and Changing Slot Ownership

Hash slots group keys, yet **which primary owns a slot** can change when:

- The cluster reshards to add or remove primaries.
- A primary fails and a replica is promoted.
- Operators rebalance data.
- Connection drops or stale client topology caches occur.

Redis Cluster uses redirect signals and cluster state updates so clients locate the right node.

### 12.1. MOVED: Client Is Routing Using Stale Information

Example error reply:

```text
-MOVED 815 redis-b.internal:6379
```

Meaning: for slot 815, the contacted node indicates requests should go to the specified node. Cluster-aware clients like Lettuce follow redirects and refresh topology automatically.

**Never hardcode** that slot 815 “permanently belongs to redis-b”. Ownership changes again on subsequent resharding or failovers.

### 12.2. ASK: Slot Is Mid-Migration

During live slot migration, Redis can return `ASK` directing the client to retry a single command at the target node **temporarily**, typically preceded by an `ASKING` command. It differs from `MOVED` because migration is still incomplete, so subsequent requests should not permanently switch routes yet.

Cluster-aware Lettuce handles this; Java apps should configure appropriate topology refresh and retry policies rather than sending raw `ASKING` manually unless building low-level protocol code.

### 12.3. Common Errors and Signals

| Error / Signal | Likely Root Cause | Appropriate Response |
|---|---|---|
| `CROSSSLOT` | Multi-key operation spans distinct slots | Fix key design/commands; never retry blindly |
| `MOVED` | Stale client slot/node routing map | Cluster-aware routing and topology refresh |
| `ASK` | Slot temporarily mid-migration | Client follows protocol redirect |
| `TRYAGAIN` | Operation cannot finish during active slot migration | Bounded retry per command idempotency rules |
| `CLUSTERDOWN` | Cluster unable to serve under current health/coverage/quorum | Assess health, failover, recovery |
| `READONLY` | Write sent to replica/old primary or unsuitable connection | Refresh topology, target primary, preserve command semantics |
| `WRONGTYPE` | Key holds unexpected Redis data type | Inspect schema/serializers/migrations; usually non-transient |
| `NOSCRIPT` | Script hash not cached on target node | Script executor falls back/reloads as supported |
| Timeout after write | Dropped response, uncertain outcome | Use operation ID/receipt; never resend non-idempotent ops with a new ID |

Do not treat every Lettuce/Spring Data Redis exception as retryable. `CROSSSLOT` is a **design/config error**, whereas timeouts represent **indeterminate state**. Retries only make sense when retry conditions are explicitly defined.

### 12.4. Why Can Connecting to Seed Nodes Still Fail Later?

A client can connect to `redis-a.internal` yet fail on keys belonging to `redis-c.internal` because:

- Firewalls allow access only to seed nodes, blocking redirected nodes.
- Redis Cluster advertises internal IPs unreachable from Java's network.
- TLS/hostname certificates mismatch on redirect targets.
- DNS caching or slow topology refresh after failover.
- Inconsistent credentials/ACLs or insufficient key permissions across nodes.

All of these often masquerade as “Redis is slow”. Verify **advertised endpoints, real routing, and network reachability from the exact Java runtime environment**.

## 13. Availability, Replication, and Durability Differ from Atomicity

A multi-key script on one slot runs atomically against concurrent commands on the primary. Yet that **does not promise data survives every crash**.

Replication inside Redis Cluster is typically **asynchronous**. If a primary ACKs a write and crashes before replicating it, failover promotes a replica missing those latest writes. Redis offers RDB/AOF persistence and tuning options; real durability depends on configuration and the failure model.

### 13.1. Timeline of a Lost Receipt on Failover

```text
T1  Java runs script AddItem(requestId=R42).
T2  Primary updates quantity, writes receipt R42, returns ACK.
T3  Replication has not yet shipped that write to the replica.
T4  Primary fails; former replica is promoted to new primary.
T5  Client retries R42.
T6  Receipt R42 may be absent on the new primary.
```

In this scenario, the script cannot rely on a vanished receipt to prove “R42 already applied”. Quantity updates might also be missing, or external side effects outside Redis may have already triggered. Thus:

- For regenerable cart caches, limited data loss may be acceptable per contract.
- For stock deduction, payments, or critical quota allocation, use an **authoritative store** and proper confirmation/recovery protocols.
- Replica-acknowledgment commands like `WAIT` can be evaluated, yet they **never convert Redis into a consensus-durable transaction across all failures**, nor replace backups/durability policies.

### 13.2. Reading from Replicas and Stale Data

Clients configured for replica reads (where supported) can read stale data lagging behind the primary. If an algorithm does:

```text
GET quota from replica -> sees 1
Issue order command based on that value
```

stale snapshots lead to bad decisions unless verified **at the authoritative mutating source**. Hash-tag co-location does not make replicas synchronous.

### 13.3. Cluster Does Not Provide Infinite Logical Databases

Redis Cluster distributes keys by slots across nodes with bounded RAM/CPU/network. A massive single key still lives in one slot; Redis Cluster never splits fields of a Hash or members of a Sorted Set across nodes. Nor can logical databases 1, 2, 3 serve as sharding: Redis Cluster normally operates strictly on **database 0**, and `SELECT` is unsupported as a partitioning scheme.

Partitioning must appear in **key naming and data boundaries**, not just connection-pool settings.

## 14. Choose Hash Tags by Invariant, Not Convenience

The real question is not “how do I force every key into one slot?”, but **“which keys genuinely must participate in the same server-side atomic operation?”**.

### 14.1. Shopping Carts: Scope per Cart

Suppose each cart holds items, metadata, and receipts:

```text
cart:{tenant-7|c-77}:items
cart:{tenant-7|c-77}:meta
cart:{tenant-7|c-77}:op:R42

cart:{tenant-7|c-78}:items
cart:{tenant-7|c-78}:meta
cart:{tenant-7|c-78}:op:R43
```

These illustrate **tag naming**, while the production formatter in Section 9 uses length-prefixing. All keys of one cart share a slot; two different carts **do not need** the same slot. This fits when invariants span only a single cart.

### 14.2. User Profiles and Sessions: Separate by TTL

```text
user:{u-42}:profile      -> Hash, long TTL
user:{u-42}:presence     -> String, short TTL
user:{u-42}:session:s-1  -> String, per-session TTL
```

Co-location helps if an operation must mutate several user keys atomically. Note **TTLs remain independent**: hash tags select slots only and never expire three keys together. If sessions are numerous for heavy users, packing all user keys into one slot concentrates load; omit shared tags when multi-key atomicity is unneeded.

### 14.3. Per-User and Global Rate Limiting

Suppose an API enforces both:

```text
rate:user:u-42:minute-123
rate:global:minute-123
```

These two counters sit in **different boundaries**. Checking and incrementing both inside one Lua script demands slot compatibility; tagging every user with `{global}` funnels the entire API's traffic into **a single slot**.

Architectural options:

1. If per-user limits are the primary invariant, keep **one key/Hash per user** and enforce global limits separately, documenting that the two checks are non-atomic.
2. If global limits must be strictly exact, use an **authoritative allocator** or token-chunk allocation scheme—accepting contention or documenting quota precision bounds.
3. If small drift or eventual consistency is tolerable, use sharded counters/aggregation with documented error bounds and monitoring.

**Never turn an entire Redis Cluster into one hot slot just to dodge `CROSSSLOT`.** That signals a business requirement needing different coordination, not a key-naming trick.

### 14.4. Intersecting Two Users' Friend Sets

Suppose:

```text
friends:{u-42} -> Set of u-42's friend IDs
friends:{u-99} -> Set of u-99's friend IDs
```

Running server-side `SINTER key1 key2` typically requires same-slot placement. Yet tagging all user Sets with a shared tag collapses sharding into one slot. Alternatives:

- For small sets and infrequent queries, fetch each Set with single-key reads and intersect in Java, accepting **no atomic cross-slot snapshot**.
- If relationship/intersection queries are core features, model them in **Neo4j** or an appropriate graph/query engine.
- To cache results, store derived keys per user pair with TTLs and event-driven invalidation.

In a polyglot NoSQL architecture, Redis should not absorb graph or document queries merely because some data happens to be cached there.

### 14.5. Boundary Decision Matrix

| Scenario | Same-Slot Keys Required? | Choice |
|---|---|---|
| Read three fields from one Hash | Not multi-key | Use `HMGET` on one Hash |
| Update cart items and meta in one script | Yes | Tag per cart, use Lua/transaction |
| Fetch 100 independent product caches | No cross-product atomicity needed | Multiple GETs, pipelining, or client scatter/gather |
| Atomically delete two keys for one user | Yes if deletion must be atomic | Same user-scoped tag, verify server semantics |
| Evict caches for 10,000 products | Never cram into one giant transaction | Batch or event-based invalidation, accept gradual progress |
| Sync Redis with MongoDB order | Same slot helps nothing | Authoritative source + outbox/idempotency |
| Joint global + per-user quota decision | Hard to shard cleanly | Separate quota model, trade precision explicitly |
| Multi-hop social graph queries | Unsuited to multi-key Redis scripts | Choose graph/read model |

## 15. Hot Slots, Big Keys, and Load Balancing

Redis Cluster scales by **distributing keys across slots**. Because one slot belongs to one primary at a time, grouping too many keys under one tag skews load even when overall cluster capacity looks idle.

### 15.1. Big Keys vs Hot Keys vs Hot Slots

- **Big key:** a Hash with millions of fields, a massive Sorted Set, or a multi-MB String JSON. Risks include slow full reads, memory spikes, blocking deletion, replication/failover stalls, and latency spikes.
- **Hot key:** a small key hit overwhelmingly often (e.g. global counter), bottlenecking one primary's CPU/command loop.
- **Hot slot:** many separate keys deliberately sharing one hash tag, concentrating their combined traffic onto one slot.

Example:

```text
tenant:{t-7}:user:u-1
tenant:{t-7}:user:u-2
...
tenant:{t-7}:user:u-999999
```

Because every key carries `{t-7}`, all of them sit in one slot even across many primaries—**negating sharding benefits** for that tenant.

### 15.2. Bucketing to Distribute Data

For event counters not needing strict global per-request atomicity:

```text
metrics:event:purchase:bucket:0
metrics:event:purchase:bucket:1
metrics:event:purchase:bucket:2
...
metrics:event:purchase:bucket:15
```

The app picks a bucket via a stable hash or worker ID, and sums all 16 values on read. Note:

- Summing across slots is not a consistent snapshot.
- Retried `INCR`s can still double-count; deduplicate if accuracy requires it.
- Changing bucket counts requires handling both old and new schemas.
- Never slap a shared `{purchase}` tag onto all buckets if the goal is cross-node load distribution.

For **inventory** or **balances** prohibiting overselling, never shard counters blindly and treat approximate sums as exact.

### 15.3. One Giant Key Is Never Internally Sharded

```text
HSET tenant:t-7:users u-1 "..."
HSET tenant:t-7:users u-2 "..."
...
```

A single Hash can hold millions of fields, yet Redis Cluster **never splits Hash fields across primaries**. To distribute, split into separate keys like `user:{u-1}:profile` and `user:{u-2}:profile`, or bounded buckets.

Trade-off: querying “all users of a tenant” now requires an index, scan, or read model rather than one `HGETALL`. If such filtered/sorted queries are frequent, use a store suited to them.

### 15.4. Measure with Real Telemetry

Useful metrics:

- **Slot ownership** distribution and data size per primary.
- Commands/s, CPU, network bytes, and memory per node.
- p50/p95/p99 for `GET`, `HGETALL`, `EVAL`, `MULTI/EXEC`, and business endpoints.
- Command timeouts, redirects, topology refreshes, `TRYAGAIN`/`CROSSSLOT` counts.
- Replication lag, failover frequency, and cache misses on primary shifts.
- Hash/Sorted Set cardinalities, field/member counts, scan/rebuild durations.

If one tenant generates 100× the traffic of others, balanced key counts across tenants **do not imply** balanced throughput. Measure **load per slot and per entity**, not merely key counts.

## 16. Moving from Standalone Redis to Cluster: Controlled Migration

An application starting on standalone Redis might name keys:

```text
cart:c-77:items
cart:c-77:meta
cart:c-77:op:R42
```

When moving to Cluster and running a three-key script, names may shift to:

```text
cart:{t8:tenant-7|c4:c-77}:items
cart:{t8:tenant-7|c4:c-77}:meta
cart:{t8:tenant-7|c4:c-77}:op:R42
```

Renaming keys is a **data schema change**, not a simple connection-URI swap. When old and new app versions run together, define clearly which data is authoritative.

### 16.1. When Redis Is Only a Cache

Typical steps:

1. Introduce the new key formatter in Java with a clear version/prefix.
2. Have new readers query new keys; on miss, populate from MongoDB or the authoritative source.
3. Switch writers/invalidations to the new keys.
4. Let old keys expire naturally or clean up via bounded jobs.
5. Monitor cache hits, serializer errors, and rebuild latency.

Cold caches are tolerable when backed by a **durable data source**, provided cache stampedes on hot items are mitigated. Never assume instant cache warm-up.

### 16.2. When Redis Is the Authoritative Store

Proceed far more carefully:

1. **Inventory:** catalog key schemas, types, TTLs, owners, counts, and mandatory data.
2. **Prepare readers:** new version understands both v1/v2 formats and compares versions.
3. **Define cutover:** who is the authoritative writer, is dual-writing allowed, and when do v1 writes stop?
4. **Checkpointed copy/backfill:** keys across different slots cannot be “atomically moved” by a single script.
5. **Prevent regressions:** verify revisions/sequences so delayed backfill writes cannot overwrite newer data.
6. **Preserve TTL semantics:** never convert a 30-second OTP/session into a permanent key during copy.
7. **Test rollback and restore:** avoid split-brain authoritative copies if migration aborts mid-way.

Dangerous dual-write race:

```text
Writer A: writes v2 quantity = 4.
Writer B: still writes v1 quantity = 3.
Backfill: reads v1=3 and overwrites v2=4 back to 3.
```

Without proper revisions/ordering, updates get lost. Use an authoritative protocol, version gates, or brief writer pauses at cutover depending on availability needs.

### 16.3. RENAME Is Not an Arbitrary Cross-Slot Migration Tool

A command like:

```text
RENAME cart:c-77:items cart:{t8:tenant-7|c4:c-77}:items
```

is not safe across Redis Cluster shards when source and destination hash to different slots. For bulk data moves, use supported migration tools accounting for write freezes, TTLs, key types, slot routing, and rollback. Never implement bulk copies by calling `GET` on every key because keys may be Hashes, Sets, Sorted Sets, or Streams.

### 16.4. SCAN Does Not Provide a Cluster-Wide Snapshot

`SCAN` iterates one server/connection's keyspace via cursor; Cluster-aware client APIs may abstract multi-node iteration, yet **verify actual coverage**. Scans can return duplicates and miss/include concurrent mutations inconsistently.

Therefore migrations need:

- Idempotent copying and checkpoints.
- Controlled writers/sequencing.
- Batch and resource caps.
- Business-level record checks/hashes rather than comparing raw scan counts.
- Backups/recovery plans whenever Redis holds non-regenerable data.

Never run `KEYS *` on large production systems for a “quick migration”; it severely impacts availability and does not cover all Cluster nodes automatically.

## 17. Runbook for Diagnosing Cluster Multi-Key Errors

Suppose Java logs:

```text
Redis command failed: CROSSSLOT Keys in request don't hash to the same slot
Operation: add-cart-item
Keys: cart:{c-77}:items, cart:{c-78}:meta
```

These keys carry **different hash tags**. The issue is not Redis latency; the service mixed metadata from another cart or formatted an ID wrongly.

### 17.1. Diagnostic Steps

**Step 1 — Identify exact commands and Redis keys.** For `EVAL`/`EVALSHA`, separate `KEYS` (actual keys) from `ARGV` (data arguments). For Hashes, fields do not count as separate Redis keys.

**Step 2 — Check actual slots.**

```text
CLUSTER KEYSLOT cart:{c-77}:items
CLUSTER KEYSLOT cart:{c-78}:meta
```

Do not eyeball key prefixes or node hostnames.

**Step 3 — Inspect key types.**

```text
TYPE cart:{c-77}:items
TYPE cart:{c-77}:meta
TTL cart:{c-77}:items
```

If a script expects a Hash yet finds a String, `WRONGTYPE` cannot be fixed with hash tags.

**Step 4 — Inspect deployment and client config.** Is Redis genuinely Cluster or Sentinel/standalone? Does Spring Boot configure cluster nodes? Has Lettuce learned topology? Are redirected endpoints reachable over firewall/TLS/DNS?

**Step 5 — Verify whether multi-key atomicity is truly needed.** For independent cache reads, split into single-key calls. If shared invariants are mandatory, fix tag/key boundaries or move the operation to an appropriate datastore.

**Step 6 — Audit retries/side effects.** If scatter/gather partially applied or a mutation timed out, never blindly retry as a brand-new operation without an operation ID.

### 17.2. Useful Diagnostic Commands

Subject to permissions and Redis version:

```text
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT cart:{c-77}:items
TYPE cart:{c-77}:items
HLEN cart:{c-77}:items
MEMORY USAGE cart:{c-77}:items
INFO stats
INFO memory
SLOWLOG GET 20
```

In Cluster, node-scoped commands reflect **only the contacted node**, so cluster-wide diagnostics must aggregate across nodes/cluster management tools. `SLOWLOG` omits network/client latency. Avoid heavy admin commands or dumping sensitive payloads in production.

### 17.3. Never Leak Sensitive Details in Logs

Key names may embed user IDs, emails, session IDs, or tokens. Log only essential diagnostics:

- Operation name and error category.
- Hash slot numbers (when safely obtainable), command type, and key count.
- Correlation IDs or hashed/redacted IDs per policy.
- Logical Redis node/cluster alias, never credentials.

Never log full Redis URIs/passwords, raw session tokens, OTPs, or full Lua `ARGV` payloads while debugging `CROSSSLOT`.

## 18. Testing Java/Redis Cluster: Correctness Before Performance

Unit tests for slot calculation are helpful yet **never replace integration tests on a multi-primary Redis Cluster**. Standalone or single-node servers permit multi-key commands that Redis Cluster rejects, hiding bugs until deployment.

### 18.1. Mandatory Test Matrix

| Scenario | Verification Target |
|---|---|
| Two keys different prefixes, same hash tag | `CLUSTER KEYSLOT` matches; multi-key script succeeds |
| Two keys same prefix, different tags | Never assume same slot; different slots reject multi-key script |
| One Hash key with many fields | `HMGET`/`HSET` behaves as single-key, not multi-key |
| One key is String while script calls `HGET` | Detects `WRONGTYPE`, never mislabeled `CROSSSLOT` |
| Same operationId & fingerprint sent 100 times | Quantity increments **once** while receipt is valid |
| Same operationId with different fingerprint | Mismatch rejected; no new mutation |
| Two different operationIds on same cart | Both execute within quantity caps |
| Two concurrent requests exceeding max quantity | Never exceeds defined cap |
| Client timeout after script succeeds | Retry keeps same key/fingerprint; no double increment while receipt lives |
| Receipt TTL expires | Contract defines whether key acts fresh or requires durable tracking |
| Slot resharding during reads/writes | Client handles redirects/refreshes; never mutates wrong cart |
| Primary failover after ACK | Evaluates mutation/receipt loss risk under durability policy |
| Redirected nodes unreachable from app | Classified as DNS/TLS/server-selection error, not missing key |
| High-traffic tenant | Carts spread across slots; measure hot-slot skew and p99 |
| Key migration v1 → v2 | Readers and backfill avoid revision regression |
| Cross-slot client scatter/gather | Never treats aggregated reply as atomic snapshot/transaction |

### 18.2. Minimal Integration Test for Lua Receipts

An integration test running against an isolated test Redis Cluster, assuming the Lua resource from Section 10 is packaged:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

@SpringBootTest
class ClusterCartIntegrationTest {
    @Autowired
    StringRedisTemplate redis;

    @Test
    void duplicateOperationDoesNotIncrementTwice() {
        String cartId = "c-" + UUID.randomUUID();
        CartKeySet keys =
            CartKeySet.forOperation("tenant-test", cartId, "R42");

        RedisScript<Long> script = RedisScript.of(
            new ClassPathResource("redis/add-cart-item.lua"),
            Long.class);
        ClusterCartWriter writer = new ClusterCartWriter(redis, script);

        try {
            long first = writer.addItem(
                "tenant-test", cartId, "R42",
                "p-42", 1, 5, "fingerprint-1");
            long retry = writer.addItem(
                "tenant-test", cartId, "R42",
                "p-42", 1, 5, "fingerprint-1");

            assertEquals(1L, first);
            assertEquals(first, retry);
            assertEquals("1",
                redis.opsForHash().get(keys.items(), "p-42"));
        } finally {
            redis.delete(keys.items());
            redis.delete(keys.meta());
            redis.delete(keys.receipt());
        }
    }
}
```

This Spring Boot/JUnit 5 example requires a **real configured test Redis Cluster** with the Lua script placed at the expected resource path. `@SpringBootTest` itself **does not spin up a Cluster**. Never run this test against production since it creates and deletes keys.

In real applications, generate `operationId` **once** and reuse it across retries. The test above does not inject network faults; timeout/failover tests require fault-injection tools or network proxies in controlled environments.

### 18.3. Verify Slot Numbers on Real Server

Do not trust the Java CRC16 helper in Section 9 alone; verify directly with Redis:

```text
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:items
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:meta
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:op:R42
```

All three outputs must match. If not, key formatters, serializers, or parameter passing violated the contract. Vary `cartId` to observe different slots where applicable, without asserting every distinct cart ID must yield a unique slot because **hash collisions are normal**.

### 18.4. Injecting Faults Safely

In staging/test environments:

1. Inject client timeouts **after server script execution** via fault injection; verify receipts support safe replay.
2. Restart a primary / trigger controlled failover and verify which writes survive per durability settings.
3. Reshard a test slot subset and observe Lettuce handling `MOVED`/`ASK`/refreshes.
4. Attempt a cross-slot multi-key script and verify errors are classified cleanly.
5. Run high load on one cart vs many carts, measuring p99, CPU, and slot distribution skew.

Never run destructive failovers/reshards in production without runbooks, redundancy, and proper authorization. Atomicity tests must assert **final state and how many times business effects applied**, never just whether Java received `"OK"`.

## 19. Misconceptions to Avoid

| Misconception | Why It Is Wrong | Correction |
|---|---|---|
| “Two keys sharing a prefix share a slot” | CRC16 hashes the full key or hash tag, not logical prefixes | Use proper hash tags; verify via `CLUSTER KEYSLOT` |
| “Two keys on the same primary always allow multi-key commands” | Command restrictions enforce slot locality, not merely current node | Co-locate in the same slot or split operations |
| “Same hash tag means transactional” | Hash tags control key placement only | Use atomic commands, Lua, or `MULTI/EXEC` properly |
| “Lua can construct key names in ARGV and hit other shards” | Cluster requires declared keys and slot compatibility | Pass keys via `KEYS` and enforce same slot |
| “MGET over 10 keys guarantees an atomic snapshot” | Clients may scatter/gather non-simultaneous calls | Separate read-model semantics, versioning, or source snapshots |
| “Pipelining equals MULTI/EXEC” | Pipelining cuts RTT without forming an atomic group | Use transactions/scripts when invariants require them |
| “CROSSSLOT is just a transient error” | It indicates an invalid key/command model | Fix key formatting or split operations |
| “MOVED means data was lost” | It is a redirect to the node owning the slot | Use Cluster-aware clients and topology refresh |
| “ASK means the slot permanently moved” | ASK handles temporary in-flight migration | Let the client run ASKING/protocol handling |
| “Every tenant key should use `{tenant}`” | Funnels all tenant load/data into one hot slot | Tag at the smallest aggregate requiring atomicity |
| “Redis Cluster automatically splits one huge Hash across primaries” | Sharding operates per key, not per Hash field | Bucket or split into multiple keys |
| “WATCH works on any pooled connection” | WATCH is connection-scoped | Use `SessionCallback` and proper connection lifecycles |
| “Atomic Redis script rolls back on Lua error” | Writes prior to a runtime error can persist | Validate before writing, keep scripts short, test errors |
| “A script with a receipt can never lose results on failover” | Replication/persistence determine durability | Use durable sources, RPO planning, and reconciliation |
| “Spring Data Redis guarantees reading latest values” | Replica lag, stale caches, and event lag still happen | Use source-of-truth/version gates/consistency contracts |
| “Swapping Redis URI to Cluster is enough” | Key naming and multi-key semantics change | Audit commands, plan migrations, run Cluster integration tests |

## 20. Lab Exercises and Self-Check Questions

### Exercise 1 — Predicting Slots and Valid Commands

Given keys:

```text
order:100:items
order:100:meta
order:{100}:items
order:{100}:meta
order:{101}:items
```

1. Which group **definitely** shares a hash slot, and which could only match by coincidence?
2. Under Redis Cluster, explain why `MGET order:100:items order:100:meta` is not guaranteed to run as a single server-side multi-key command.
3. If `order:{100}:items` and `order:{100}:meta` sit in one slot, does that mean two consecutive `SET` commands execute atomically together?
4. Verify empirically with `CLUSTER KEYSLOT`.
5. If `order:{100}:items` is a Hash, why can `MGET` not fetch Hash fields like `HMGET`?

### Exercise 2 — Three-Key Cart and Idempotency

Design `items`, `meta`, and `receipt:<operationId>` for a tenant-scoped cart. Requirements:

1. All keys of one cart share a slot while multiple carts distribute across the cluster.
2. Script increments quantity only without exceeding 5.
3. Every request carries an operation ID and fingerprint; retries with identical keys never double-increment.
4. Reusing an operation ID with a different payload must be rejected.
5. Receipt TTL is 7 days while cart TTL is 30 minutes; discuss what happens when receipts outlive expired carts.
6. Describe a failover scenario erasing receipts/mutations and state the solution's guarantee boundaries.

### Exercise 3 — Redis Cluster with Spring Boot

1. Configure three seed nodes in `spring.data.redis.cluster.nodes`.
2. Explain topology refresh and why advertised DNS/ports must be reachable from Java.
3. Write tests for a key factory tagging by tenant/cart.
4. Place a Lua script in resources and invoke via `RedisScript<Long>`/`StringRedisTemplate`.
5. Define how to classify `CROSSSLOT`, `MOVED`, `TRYAGAIN`, timeouts, and `WRONGTYPE`.
6. Run tests against both standalone and multi-primary Redis Cluster; explain why standalone tests are insufficient.

### Exercise 4 — Hot Slot for a Major Tenant

A system has 100 tenants, with the largest generating 70% of traffic. Initially all keys for that tenant are named:

```text
tenant:{t-7}:cart:c-1
tenant:{t-7}:cart:c-2
tenant:{t-7}:cart:c-3
...
```

1. Explain why one slot can run hot even when cluster-wide resources remain plentiful.
2. Move the hash tag to cart granularity so independent carts distribute.
3. If reading total carts per tenant is required, describe the new aggregation cost.
4. Compare per-primary p95/p99 and CPU/network before and after changing keys.
5. Propose a migration avoiding dual-write lost updates.

### Exercise 5 — Multi-Key Redis vs Another Data Store?

An application wants a single command to decrement global stock, insert an Order, and update a customer relationship graph:

1. What fails to be solved even by tagging every Redis key with `{global}`?
2. If inventory lives in MongoDB, propose conditional updates/transactions and an outbox.
3. Within what boundaries should Redis act as cache/quota?
4. Which queries fit Cassandra or Neo4j as read models?
5. Design idempotency when a request times out after MongoDB committed yet the Redis consumer has not updated.

### Self-Check Questions

1. How many hash slots exist in Redis Cluster, and how are they numbered?
2. Is a key's slot computed from key name bytes or Hash field names?
3. What do `{...}` hash tags do, and is an empty `{}` tag used?
4. Are two keys on the same node yet in different slots automatically valid for `MSET`?
5. Why does `HMGET` across multiple fields differ from `MGET` across multiple keys?
6. Does client scatter/gather across multiple slots provide an atomic snapshot?
7. Through which parameter must Lua scripts receive key names?
8. Why must `WATCH` maintain connection affinity and handle aborts?
9. How does `MOVED` differ from `ASK` during slot resharding?
10. Should `CROSSSLOT` be retried automatically with backoff?
11. Why does tagging all carts of one tenant identically create a hot slot?
12. Does Redis Cluster automatically split one Hash's fields across multiple primaries?
13. Why does an `EVAL` timeout not prove the script failed to run?
14. How can failover or TTL affect Redis idempotency receipts?
15. Why does using Redis Cluster not create automatic transactions spanning MongoDB, Redis, Cassandra, and Neo4j?
16. Which tests must run on a multi-primary Cluster instead of standalone?

**Key Takeaway:** Redis Cluster distributes **keys** across **16,384 hash slots** via CRC16, with `{...}` hash tags allowing related keys to share the **same slot**. Sharing a prefix does not guarantee sharing a slot; sharing a slot does not create a transaction. Multi-key commands, `MULTI/EXEC`, `WATCH`, and Lua/Functions carry slot constraints that must be designed upfront, especially in Java with Spring Data Redis/Lettuce. Co-locate at the **smallest aggregate requiring atomicity**, never cram everything under a tenant-wide tag; validate data types, TTLs, idempotency, and hot-slot risks. Cluster-aware clients handle topology/redirects, yet cannot eliminate business errors or ACK loss across failovers. Test against a real Cluster and pick an **authoritative source** for invariants spanning multiple slots or multiple datastores.
