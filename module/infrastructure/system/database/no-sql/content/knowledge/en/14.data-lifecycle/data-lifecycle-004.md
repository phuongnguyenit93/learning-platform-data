# Distinguishing Data Expiration from Cache Eviction

In NoSQL systems, especially when using Redis as a cache, two phenomena are frequently conflated: **data expiration** and **cache eviction**. Both can produce the exact same outcome when an application reads a key: **no value found in cache**. Yet their **causes, timing, triggers, and business semantics** differ fundamentally.

Suppose an e-commerce application caches product details for 10 minutes:

~~~text
cache:product:P1001
  value = {"name":"Fountain pen","priceVnd":25000}
  TTL = 600 seconds
~~~

Two scenarios can occur:

- After 10 minutes, the key **expires** because its lifetime ended, even if the cache server still has plenty of free RAM.
- Just 30 seconds after writing, the cache **evicts the key** due to memory pressure and the eviction policy deciding to make room for other data, even though more than 9 minutes of TTL remain.

In both cases, the application must handle a **cache miss**. However, mistaking TTL for a guarantee that "the value will stay in cache for a full 10 minutes," or treating eviction as a guaranteed deletion mechanism after a deadline, can introduce performance, freshness, security, and lifecycle-design bugs.

This lesson places both mechanisms in the context of the NoSQL **data lifecycle**: distinguishing caches from authoritative sources, illustrating behavior with Redis examples, evaluating application impact, and explaining how to measure and handle edge cases.

## 1. Four concepts that should not be conflated

Before going deeper, separate at least four distinct operations:

| Concept | Why is the value no longer usable? | Primary trigger | Decision maker |
| --- | --- | --- | --- |
| **Expiration** | The attached expiration timestamp has been reached | Time/TTL or expiration deadline | TTL rules and system clock |
| **Eviction** | The cache must free resources or apply a replacement policy | Memory/capacity pressure and eviction policy | Cache engine and resource config |
| **Invalidation** | The application knows the cached data is no longer valid | Source data changed, event, or business requirement | Application or sync workflow |
| **Explicit deletion** | An explicit request removed the key/record | `DEL` command, admin or business action | Authorized client/DBMS |

**Expiration** answers: *how long is this value allowed to live in the cache under time-based rules?*

**Eviction** answers: *when capacity is constrained, which values stay and which are dropped to make room?*

**Invalidation** answers: *when the source data changes, is the stale cache entry still valid?*

**Deletion** answers: *who explicitly requested removing a data item?*

A record can disappear for any of the reasons above. Seeing a `GET` return "not found" alone usually leaves the application **unable to know the exact cause** without supporting metrics or logs.

### "Missing from cache" does not mean "business data was deleted"

Suppose:

~~~text
Primary database:
  products/P1001 → {"name":"Fountain pen","priceVnd":25000}

Cache:
  cache:product:P1001 → copy of products/P1001
~~~

If the cache loses key `cache:product:P1001` due to expiration or eviction, product `P1001` **may still exist in the primary database**. The application needs to read from the authoritative source and repopulate the cache if appropriate.

Conversely, if the source record was deleted while the cache has not yet been invalidated or expired, the cache **may still hold a stale copy**. Thus **TTL and eviction do not replace source synchronization policies**.

## 2. Expiration: the lifetime of a key

**TTL** (*time to live*) is the duration a value is permitted to exist under a time policy. In Redis, applications can set TTL in seconds or milliseconds, or set an absolute expiration timestamp using appropriate commands.

Example:

~~~redis
SET cache:product:P1001 '{"name":"Fountain pen","priceVnd":25000}' EX 600
GET cache:product:P1001
TTL cache:product:P1001
~~~

The command `SET ... EX 600` writes a Redis string and attaches a **600-second** lifetime starting when Redis processes the command. Without subsequent deadline changes, eviction, or explicit deletes, once the deadline passes, the value **is no longer considered present on access under Redis semantics**.

### Reading TTL in Redis

~~~redis
TTL cache:product:P1001
PTTL cache:product:P1001
~~~

- `TTL` returns remaining time in **seconds**.
- `PTTL` returns remaining time in **milliseconds**.
- Result `-1`: the key **exists with no expiration set**.
- Result `-2`: the key **does not exist** at check time.

Example:

| Key state | What `TTL key` may return |
| --- | --- |
| Roughly 120 seconds left | A number near 120 |
| Exists, no expiration set | `-1` |
| Expired or deleted/evicted | `-2` |

**You cannot rely on `TTL = -2` to conclude the cause was expiration.** The key may also have never been created, been explicitly deleted, been evicted, or disappeared for another reason.

### Relative lifetime versus absolute expiration timestamp

Redis supports setting deadlines via:

~~~redis
EXPIRE cache:product:P1001 300
PEXPIRE cache:product:P1001 300000
~~~

These commands set a relative lifetime of 300 seconds or 300,000 milliseconds from processing time.

Redis also provides `EXPIREAT`/`PEXPIREAT` to set expiration at a Unix timestamp. A system may need an absolute deadline—such as **a verification code valid only until 10:00 UTC**, rather than "10 minutes from the latest write."

When using absolute business deadlines, standardize calculation rules, timezones, and clocks. Do not casually use relative TTLs if rewriting a key could accidentally extend usage beyond the original deadline.

## 3. How does TTL behave when the application updates a key?

A common pitfall is that **TTL is not necessarily preserved when a value is overwritten**.

Example in Redis:

~~~redis
SET cache:product:P1001 '{"priceVnd":25000}' EX 600
TTL cache:product:P1001

SET cache:product:P1001 '{"priceVnd":26000}'
TTL cache:product:P1001
~~~

After the second `SET`, under normal Redis behavior, the old TTL **is cleared**; `TTL` may return `-1` while the key persists. As a result, an entry intended to be temporary can linger indefinitely because the app forgot to reapply the TTL.

If you want to overwrite the value while **keeping the existing TTL**, Redis offers:

~~~redis
SET cache:product:P1001 '{"priceVnd":26000}' KEEPTTL
~~~

If you want to **extend the lifetime from the write time**, pass a new expiration:

~~~redis
SET cache:product:P1001 '{"priceVnd":26000}' EX 600
~~~

These two behaviors are not equivalent. `KEEPTTL` preserves the existing deadline; `EX 600` resets the deadline to 600 seconds from the current write.

### Do field-update commands preserve TTL?

In Redis, commands that mutate values **without replacing the entire key**, such as `HSET` on a Redis hash, normally **do not strip the key's existing expiration**:

~~~redis
HSET cache:user:U42 name "An" city "Da Nang"
EXPIRE cache:user:U42 300

HSET cache:user:U42 city "Ha Noi"
TTL cache:user:U42
~~~

The `HSET` command does not reset the lifetime back to 300 seconds. The remaining TTL keeps counting down unless the application explicitly extends it.

**Takeaway:** check the exact semantics of **each write command**. Never assume "every mutation resets TTL" or "every mutation preserves TTL."

### Intentionally removing a key's expiration

~~~redis
PERSIST cache:product:P1001
~~~

`PERSIST` removes the expiration on an existing key so it no longer expires from its old TTL. It **does not guarantee the key will stay forever**, as it can still be evicted, explicitly deleted, or lost during failures depending on configuration.

## 4. Expiration does not necessarily free memory at the exact millisecond

When a TTL reaches zero, distinguish two things:

1. **Logical expiration:** the DBMS considers the key expired, so it must not be returned as a valid value on normal access paths.
2. **Physical resource reclamation:** associated memory is freed when the DBMS detects and sweeps the expired entry via its cleanup mechanism.

Redis uses both **lazy expiration** and **active expiration**:

- **Lazy expiration:** when a key is accessed, Redis detects that it has expired and handles it.
- **Active expiration:** Redis periodically samples and cleans up expired keys in the background without waiting for reads.

Therefore, **an expired key is not guaranteed to be physically freed at the exact deadline with millisecond precision**. Yet that **never means** an application can use expired values merely because their bytes linger briefly in memory.

### Timeline illustration

~~~text
10:00:00  SET key value EX 600
          Logical TTL ends around 10:10:00

10:03:00  GET key
          → Returns value if not yet deleted/evicted

10:10:00  Expiration deadline
          → Key loses validity under TTL

10:10:01  GET key
          → Cache miss; Redis processes the expired key if needed

Later    Memory held by the key is reclaimed by cleanup
~~~

In other DBMSs, **expiration may run asynchronously with larger lag**. For example, a primary database TTL feature may mark a record eligible for deletion while the physical sweeper runs later. Never generalize that every feature named "TTL" has the same precision or read-hiding guarantee as reading a Redis key.

## 5. Eviction: removing entries to reclaim memory

**Eviction** is a cache resource-management policy. When total key memory approaches a configured limit, the cache selects keys to drop to make room for new writes.

Example:

~~~text
Cache maxmemory: configured limit

At 10:00:
  K1: product P1001, 20 min TTL left
  K2: product P1002, 12 min TTL left
  K3: category books, 3 min TTL left

At 10:01:
  Many new keys written; memory becomes insufficient
  → Eviction policy selects one or more keys

K1 may be evicted at 10:01
even though K1's expiration deadline is far away.
~~~

A key written with a 20-minute TTL **has no guarantee of staying present for 20 minutes**. TTL sets an **upper bound on logical lifetime**, while eviction can end residency **much earlier**.

### Eviction has no awareness of source data changes

Eviction operates on resources and key-selection heuristics; it knows nothing about business events:

- Whether a product price just rose or fell.
- Whether a user just logged out.
- Whether a cart is mid-checkout.
- Which update events have not yet synced.

Hence **eviction is not a business invalidation mechanism**. It might coincidentally evict a stale entry, yet offers zero guarantee that stale cache entries are cleared on time.

## 6. Eviction policies in Redis

Redis provides `maxmemory` to cap memory usage under its memory accounting. When memory must be freed to accept writes, Redis applies the configured **maxmemory policy**.

Common policies:

| Redis policy | Eligible key set | High-level selection criterion |
| --- | --- | --- |
| `noeviction` | Does not proactively evict to free memory | Operations needing more memory may fail when limit is exceeded |
| `allkeys-lru` | All keys in general | Prefers keys estimated to be least recently used |
| `allkeys-lfu` | All keys in general | Prefers keys with lowest estimated access frequency |
| `allkeys-random` | All keys in general | Selects randomly |
| `volatile-lru` | Only keys with an expiration set | Selects by least recently used |
| `volatile-lfu` | Only keys with an expiration set | Selects by lowest access frequency |
| `volatile-random` | Only keys with an expiration set | Selects randomly among keys with TTL |
| `volatile-ttl` | Only keys with an expiration set | Prefers keys with shorter remaining TTL |

These policy names are Redis-specific; **not all NoSQL DBMSs offer these options**. Redis's LRU/LFU implementations use approximation algorithms and compact metadata tuned for performance; do not interpret them as strictly finding the globally least-used key across the entire cluster.

### Difference between allkeys and volatile

Suppose:

~~~text
cache:product:P1001   → TTL = 300 seconds
cache:product:P1002   → TTL = 300 seconds
cache:config:global   → no TTL
~~~

- Under **`allkeys-lru`**, all three keys are eviction candidates if deemed infrequently used.
- Under **`volatile-lru`**, only the two keys with TTLs are candidates; `cache:config:global` will not be selected by that policy purely due to memory pressure.
- Under **`volatile-ttl`**, Redis prioritizes keys with shorter remaining lifetimes **among keys that have an expiration**.

**Caution:** if you choose a `volatile-*` policy when almost no keys have TTLs, Redis may fail to find enough eviction candidates, causing write commands to fail at the memory limit. Never assume "`volatile-lru` will free whatever is needed when RAM fills up."

### What does `noeviction` mean?

`noeviction` means Redis will not evict keys to satisfy operations requiring additional memory. Upon reaching the limit, memory-allocating commands can be rejected. This **does not disable TTL expiration**: keys with expired TTLs still disappear.

This policy is sometimes chosen when Redis holds data you do not want silently dropped under memory pressure. However, **not being evicted does not mean data is persisted with full database durability**. Persistence, replication, backups, failover, and expiration are separate dimensions.

### Inspecting configuration without altering production

In authorized environments, you can check:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
~~~

These commands return current config and stats per account permissions. Never lower `maxmemory` or swap policies on a live production Redis instance just to watch eviction happen: doing so can wipe large portions of cache, spike cache misses, and overload the primary database.

## 7. Comparing expiration and eviction along a timeline

Consider key `cache:product:P1001` written at 09:00 with a 30-minute TTL:

~~~text
09:00               09:08                  09:30
  │                   │                      │
  │ SET EX 1800       │ RAM pressure         │ TTL deadline
  ▼                   ▼                      ▼
┌─────────────────────────────────────────────────┐
│ Value usable while present                      │
└─────────────────────────────────────────────────┘

Scenario A — no eviction:
  09:00 ────────────────────────── 09:30 [EXPIRED]

Scenario B — evicted early:
  09:00 ─────────── 09:08 [EVICTED]
  Original TTL not yet reached, yet value is gone.

Scenario C — source data changed and invalidated:
  09:00 ─── 09:04 [INVALIDATED]
  Key deleted/marked unusable because copy became stale.
~~~

| Question | Expiration | Eviction |
| --- | --- | --- |
| Time-dependent? | Yes, driven by TTL/deadline | Not necessarily; primarily driven by resource pressure |
| Can it happen with plenty of free RAM? | Yes | Usually not from `maxmemory` pressure, barring other cache rules |
| Can it happen before TTL? | Not as expiration of that deadline | Yes |
| Can it happen if the key has no TTL? | Not via key TTL | Yes, if a policy like `allkeys-*` allows it |
| Guarantees cache keeps key until TTL? | No | No |
| Deletes the record in the source DB? | No, if TTL is cache-only | No, if eviction is cache-only |
| Means source data has changed? | No | No |
| Sufficient as a legal/security data-deletion mechanism? | Usually no | No |

**The same cache-miss symptom does not imply the same cause or policy.**

## 8. Cache-aside: applications must function on cache misses

A widespread pattern is **cache-aside** (*lazy loading*):

~~~text
                    GET product
                        │
                        ▼
                  ┌───────────┐
                  │ Redis GET │
                  └─────┬─────┘
                        │
                  ┌─────┴─────┐
                  │           │
                HIT          MISS
                  │           │
                  ▼           ▼
            Return cache   Read source DB
                              │
                       ┌──────┴─────┐
                       │            │
                     Found       Not found
                       │            │
                       ▼            ▼
                   SET cache    Return not-found
                    with TTL
                       │
                       ▼
                   Return result
~~~

Pseudocode example:

~~~javascript
async function getProduct(productId) {
  const key = "cache:product:" + productId;
  const cached = await redis.get(key);

  if (cached !== null) {
    return JSON.parse(cached);
  }

  const product = await productRepository.findById(productId);
  if (product === null) {
    return null;
  }

  await redis.set(key, JSON.stringify(product), {
    EX: 300
  });
  return product;
}
~~~

This is an **illustrative pattern resembling Node.js Redis client APIs**, not complete production code. You still need cache error handling, access authorization, malformed-JSON handling, payload size limits, deleted source records, and fallback behavior when Redis is unavailable.

### The golden rule of cache-aside

The application **must never assume a key will stay present for 300 seconds**. Any read may miss due to expiration, eviction, invalidation, restarts, manual deletion, or other reasons.

When the cache is purely an acceleration layer, **a cache miss is normal behavior, not a business error**. The authoritative source must remain reachable whenever the cache lacks a value.

### Cache misses and the source of truth

On a cache miss:

1. Query the source DB by appropriate key or index.
2. Enforce the exact same authorization and validation rules as without caching.
3. If data exists, repopulate the cache with appropriate TTL and version.
4. If absent, return not-found or apply controlled **negative caching**.
5. Never conclude "deleted from business state" merely from a cache miss.

This is why you must clarify whether **the cache holds reconstructible copies** or is being misused as a sole data store.

## 9. A cache hit does not guarantee fresh data

TTL limits lifetime **from a point in time**; it does not check whether cached content still matches the source DB.

Example:

~~~text
10:00  Cache product P1001 price = 25,000 VND, TTL 600 seconds
10:02  Source database changes price to 27,000 VND
10:03  Cache has not hit TTL and has not been invalidated
       Cache GET can still return 25,000 VND
~~~

This is a **stale cache**. It differs from eviction:

- **Eviction:** data vanishes even though it might still be fresh.
- **Stale cache:** data persists yet may already be outdated.

Your design must answer:

- What is the maximum acceptable staleness?
- Is immediate invalidation required when source data changes?
- If cache updates fail, may the system keep serving stale data?
- Which queries must bypass cache and read the primary source directly?

### TTL is not a strong consistency guarantee

Suppose `TTL = 60 seconds`. Many assume maximum sync lag is 60 seconds, yet that holds only approximately under **extra assumptions**: the key was populated right after the latest source read, TTL is never extended on old payloads, stale-while-revalidate does not exceed the window, and no multi-tier caches hold separate lifetimes.

For example, if a service calls `EXPIRE key 60` every minute to refresh TTL on stale values **without re-reading the source**, stale cache entries can survive indefinitely.

To guarantee freshness, define an explicit **freshness policy**, such as requiring values to be re-verified or reloaded within a bounded window, or enforcing reliable invalidation on source updates.

### Invalidation after write

A common pattern:

~~~text
UPDATE product in authoritative database
         │
         ▼
Commit succeeds
         │
         ▼
DEL cache:product:P1001
         │
         ▼
Next read → cache miss → reload fresh value
~~~

This shrinks the stale-price window, yet still has a **race condition** if one thread populates the cache from stale data while another updates the DB and invalidates. For instance, a reader reads the DB before the writer commits, the writer commits and deletes the cache, and then the reader writes the old value into the cache. When strong guarantees are needed, design data versions, conditional cache writes, event ordering, or authoritative-source reads.

## 10. Cache stampedes when many keys expire together

Both expiration and eviction cause **cache misses**, yet simultaneous expiration can trigger a **cache stampede**:

~~~text
11:00  20,000 popular keys expire simultaneously
11:00  Continuous incoming requests
       → thousands of cache misses
       → thousands of source DB queries
       → source DB overloaded
~~~

Eviction can trigger the same failure if massive numbers of hot keys are evicted together under memory pressure or config changes.

### Mitigating stampedes

**1. TTL jitter — stagger expiration times**

Instead of giving every key an exact 300 seconds:

~~~text
TTL = 300 + random(0..60) seconds
~~~

Spreading deadlines reduces simultaneous expirations. However, if business rules enforce a **hard deadline**, never add positive jitter extending a value past its allowed lifetime; use negative jitter or manage the deadline separately.

**2. Single-flight / request coalescing**

Within an application instance, multiple concurrent requests missing the same key can share a single source fetch instead of hammering the DB together. Across multiple instances, distributed locks/leases with timeouts and fencing tokens can help.

**3. Background refresh**

For ultra-hot keys, proactively refresh before TTL expires. Avoid refreshing TTL on stale payloads without fetching fresh values.

**4. Stale-while-revalidate (SWR)**

Where business rules allow, temporarily serve stale data during a grace window while refreshing asynchronously in the background. Because SWR **deliberately serves stale data**, do not use it carelessly for balances, conditional inventory, or payment confirmations.

**5. Source load limits and fallbacks**

When cache misses spike, apply rate limits, backpressure, circuit breakers, or controlled degradation per business rules. Never let a cache meant to protect the primary DB become the reason it crashes during mass evictions.

## 11. Negative caching: caching "not found" results

A nonexistent product may be queried repeatedly by bots or clients sending invalid IDs. Querying the source DB every time still creates heavy load even though the key yields nothing.

**Negative caching** temporarily caches the "not found" result:

~~~text
GET product P9999
  → Source DB: does not exist
  → Cache: NOT_FOUND with 15-second TTL

Next query:
  → cache returns NOT_FOUND without hitting DB
~~~

Example key convention:

~~~redis
SET cache:product:P9999:missing "1" EX 15
~~~

When applying this, distinguish:

- **Cache key missed:** unknown whether the record exists in the source.
- **Cache holds a `NOT_FOUND` marker:** a recent source lookup found no object.
- **Source genuinely deleted the object:** a business state that must be verified at the authoritative source.

If product `P9999` is created right after negative caching writes the marker, the app may return "not found" briefly. Therefore, negative TTLs are usually kept short and invalidated on creation events when immediate visibility is required.

## 12. How do expiration and eviction affect login session data?

Avoid assuming "everything in Redis is merely a cache" across all applications. Redis is often used for **sessions**, **verification codes**, **rate-limit counters**, or temporary states with business significance.

Example:

~~~redis
SET session:S-123 '{"userId":"U42"}' EX 1800
~~~

If the session expires after 30 minutes, the app validly treats the session as ended. Yet if the session is evicted after 2 minutes due to RAM exhaustion, the user is logged out prematurely without violating any time policy.

### Session expiration differs from losing a session via eviction

| Scenario | Cause | User impact |
| --- | --- | --- |
| Session expires by time | Deadline/TTL | Prompted to re-authenticate per policy |
| Session evicted early | Memory pressure and eviction policy | Unexpected logout |
| Session revoked | Logout request, account lock, permission change | Access denied immediately |
| Redis crashes and loses data | Durability/availability per config | Potential mass session loss |

If sessions are critical state, decide **whether early loss is acceptable**, choose persistence/replication mechanisms, handle Redis unavailability, and configure eviction policies accordingly. Never just set a 30-minute TTL and claim users are guaranteed a 30-minute session.

### TTL does not replace immediate permission revocation

Suppose an account is locked at 10:00 while a token/session TTL runs until 10:30. Waiting passively for TTL expiry lets the user retain old privileges in the meantime unless another check intervenes.

For **immediate revocation**, delete sessions, check account state at the authoritative source, track token revocations, or bump permission versions. Eviction is resource-driven and must never be relied upon for guaranteed access revocation.

## 13. Cache expiration differs from primary database TTL

The term TTL appears in many layers with different operational properties.

### Cache TTL

Its goal is usually bounding the age of **an acceleration copy**:

~~~text
Authoritative products collection
       │
       ▼
Redis cache:product:P1001
  5-minute TTL
~~~

When the cache key expires, the primary source still exists; the application can reload it.

### Source record TTL in a DBMS

A database may support auto-deleting records by age, such as ephemeral events, logs, intermediate outputs, or fixed-lifetime entities. Here, expiration is part of **the record's existence policy**, not merely a cache optimization.

Product behavior differences:

- In Redis, key expiration directly affects access semantics; physical cleanup uses lazy/active expiration.
- In MongoDB TTL indexes, the DBMS sweeper runs asynchronously in the background; never expect millisecond-exact deletion at the deadline.
- In DynamoDB TTL, a timestamp attribute marks items eligible to expire while physical deletion runs asynchronously; queries must filter expired-but-unpurged items if business logic requires.
- In Cassandra, TTL expiration involves tombstones and compaction—not cache eviction.

These examples underscore that **TTL is a time concept, whereas physical reclamation timing and mechanics depend on the DBMS**. Never infer a universal deletion SLA solely from the feature name "TTL."

### Source data expiration does not mean ignoring backups

If a business rule states "data must be deleted after X days," verify:

- Does the data live in **caches**, primary DBs, replicas, search indexes, warehouses, logs, or export files?
- Do backups or snapshots hold copies, and what are their expiration/deletion policies?
- If deletion proof is required, are auditing and reconciliation in place?
- Can an API still read a record that passed its deadline before physical cleanup?

**Cache eviction never replaces retention or compliance controls**, because eviction responds to resource pressure rather than legal deadlines and does not erase all copies.

## 14. Measuring expiration and eviction in Redis

When cache misses rise, determine whether the cause is **TTL expiration**, **eviction**, or something else.

Redis exposes diagnostics via:

~~~redis
INFO stats
INFO memory
CONFIG GET maxmemory-policy
~~~

Useful metrics:

| Metric / property | Interpretation | Question to ask |
| --- | --- | --- |
| `expired_keys` | Cumulative count of keys expired per Redis stats | Are many keys hitting TTL? |
| `evicted_keys` | Cumulative count of keys evicted per Redis stats | Is the cache dropping keys due to memory exhaustion? |
| `keyspace_hits` | Successful key lookups per Redis stats | Is the cache serving heavy read volume? |
| `keyspace_misses` | Failed key lookups | Are misses spiking suddenly? |
| `used_memory` | Memory Redis reports as allocated | Is usage nearing the configured cap? |
| `maxmemory` | Configured memory ceiling | Is memory pressure likely causing eviction? |
| `maxmemory_policy` | Key-selection or write-rejection policy | Which keys are eligible for eviction? |

Counters like `expired_keys` and `evicted_keys` are **cumulative totals**, not per-second rates. When monitoring, compute **deltas over a time interval** (rates) and account for counter resets on restarts.

### Example of reading metrics properly

Suppose at 10:00:

~~~text
expired_keys = 100000
evicted_keys = 200
~~~

At 10:05:

~~~text
expired_keys = 105000
evicted_keys = 10200
~~~

Over 5 minutes:

~~~text
Expired: +5,000 keys
Evicted: +10,000 keys
~~~

This signals **eviction is surging**, warranting investigation of `maxmemory`, policies, and hot-key distribution. Still, two aggregate counters alone cannot attribute any specific cache miss to eviction. Compare against `keyspace_misses`, source DB load, cache hit rates, and recent config/deployment changes.

### Never evaluate a cache by hit rate alone

A cache with a 99% hit rate where the 1% misses trigger expensive queries can still overload the source DB. Conversely, a 70% hit rate on cheap queries may keep the system completely healthy.

Measure **by key group or access pattern**:

- Hit/miss ratio and request frequency.
- P95/P99 latency for cache hits versus cache misses.
- Source DB latency, CPU, and I/O on cache misses.
- Growth rates of expirations and evictions.
- Memory footprint, key sizes, and TTL distributions.
- Rebuild frequency of large keys and traffic bursts.

Do not automatically treat high `expired_keys` as bad: if an app intentionally sets short TTLs on ephemeral entries, high expiration is completely normal. By contrast, continuous eviction of hot keys undermines cache effectiveness.

## 15. Why increasing TTL does not fix every cache problem

When seeing many cache misses, a common reflex is **raising TTL from 5 minutes to 1 hour**. That may cut some expiration misses, yet:

1. **Does not prevent eviction:** memory pressure can still evict keys well before one hour.
2. **Increases staleness risk:** if source data changes without invalidation, the cache serves outdated values longer.
3. **Expands the working set:** keeping keys alive longer fills memory faster, which can actually trigger more eviction.
4. **Can violate lifecycles:** sessions or single-use codes get extended improperly.

To diagnose properly, differentiate:

~~~text
Cache misses rising
    │
    ├── expired_keys rising
    │      → Inspect TTL, refresh policy, stampedes, request patterns
    │
    ├── evicted_keys rising
    │      → Inspect maxmemory, key sizes, eviction policy,
    │        working set, and access distribution
    │
    ├── both low
    │      → Inspect key naming, invalidation, cold starts,
    │        cache bypasses, connection errors, or uncached keys
    │
    └── multiple causes together
           → Measure by service and key prefix instead of one global number
~~~

A system can experience heavy expiration and heavy eviction simultaneously. Diagnose from measurements rather than applying a "raise TTL" rule of thumb everywhere.

## 16. Choosing TTL by freshness and reload cost

An appropriate TTL depends on data semantics and access needs, not just memory capacity.

| Data type | TTL tendency | Reasoning / questions to verify |
| --- | --- | --- |
| Slowly changing catalogs | Can be longer, paired with update invalidation | Infrequent changes, reloading may be costly |
| Product prices | Usually short or backed by reliable invalidation | Stale prices harm user trust and transactions |
| Search results | Slight staleness often acceptable per product | Balance freshness, speed, and index cost |
| Tokens/verification codes | Strict security deadline | Never extend arbitrarily just to cut misses |
| Sessions | Per security/session lifecycle policy | Early eviction disrupts logins; revocation needs separate control |
| Analytics outputs | Aligned to refresh cycles or data cutoffs | Display lag and cutoffs if required |
| Inventory used for purchase decisions | Never trust stale cache alone | Perform conditional operations on authoritative source |

**No universal default TTL fits every application.** Choices must weigh the business value of freshness, miss cost, mutation rate, memory capacity, and invalidation capability.

### Absolute TTL versus activity-based lifetime

Compare two policies:

> "Session expires 30 minutes after login."

versus:

> "Session expires after 30 minutes of inactivity."

The second requires **extending the deadline** on valid activity, known as *sliding expiration*. In Redis, the application must explicitly refresh the TTL or use an appropriate API; a plain `GET` does not automatically extend TTL.

Fixed-deadline expiry is *absolute expiration*. Sensitive resources sometimes need **both an inactivity timeout and a hard absolute ceiling**, preventing a session from staying alive forever through continuous activity.

## 17. When Redis serves as both cache and critical state store

A risky pattern shares one Redis instance for:

~~~text
cache:product:*          → reconstructible, eviction acceptable
cache:search:*           → reconstructible, eviction acceptable
session:*                → early loss logs users out
rate-limit:*             → affects traffic throttling
job:progress:*           → loss can corrupt processing progress
~~~

With `allkeys-lru`, even keys without TTLs become eviction candidates. That works fine for a **pure cache**, yet becomes dangerous if the application treats certain keys as **sole state storage**.

### Classify data before choosing an eviction policy

| Group | Reconstructible? | Early loss acceptable? | Evaluation direction |
| --- | --- | --- | --- |
| Product copies | Yes, from primary DB | Usually yes | Cache eviction appropriate |
| Query results | Yes, rerun query | Usually yes, guard against stampedes | Cache eviction + rate limiting |
| Sessions | Possibly not fully | Per policy | Evaluate storage engine, persistence, eviction |
| Job progress | Depends on DB checkpoints | Maybe not | Do not treat as pure cache |
| Unprocessed events | Depends on pipeline | Usually not | Needs storage/delivery with durability guarantees |

When requirements diverge sharply, consider **separating instances or storage tiers** so eviction policies and durability guarantees do not clash. Prefixing keys `cache:` and `session:` inside the same Redis instance does not automatically give them separate eviction policies.

### Caches can lose data for more reasons than TTL and eviction

Beyond those two mechanisms, cached keys can vanish when:

- Applications invoke `DEL`, `UNLINK`, or batch cleanups.
- Instances restart without persistence enabled or recover incompletely.
- Administrators issue flush/delete commands.
- Failover or replication produces temporary divergence per engine guarantees.
- Caches are redeployed, resharded, or key namespaces change.

Therefore, designing **never to depend on the cache retaining every key** is a fundamental principle for derived cache data.

## 18. Redis hands-on: observing the differences

Run the following examples only on a **sandbox Redis instance**; never alter `maxmemory` on a production instance serving users.

### 18.1. Observing expiration

~~~redis
SET demo:cache:short "value" EX 5
TTL demo:cache:short
GET demo:cache:short
~~~

Running `GET` after more than 5 seconds:

~~~redis
GET demo:cache:short
TTL demo:cache:short
~~~

Expected: `GET` finds nothing; `TTL` returns `-2`.

Here, the trigger we intentionally engineered was **deadline expiration**, yet in a real system `TTL = -2` alone cannot prove every cache miss came from expiration.

### 18.2. Observing a key without TTL

~~~redis
SET demo:cache:no-expiry "value"
TTL demo:cache:no-expiry
~~~

Expected while the key exists without TTL: `TTL` returns `-1`. This **does not guarantee the key persists forever**: `allkeys-*` eviction, explicit deletion, or infrastructure failures can still remove it.

### 18.3. Observing SET's effect on TTL

~~~redis
SET demo:cache:refresh "old" EX 300
TTL demo:cache:refresh

SET demo:cache:refresh "new"
TTL demo:cache:refresh
~~~

A plain second `SET` strips the TTL, yielding `-1`. Compare using `KEEPTTL` on a fresh key:

~~~redis
SET demo:cache:keep "old" EX 300
SET demo:cache:keep "new" KEEPTTL
TTL demo:cache:keep
~~~

Expected: `demo:cache:keep` retains its counting-down TTL.

### 18.4. Observing eviction safely without risking production

Eviction requires **a memory cap and a policy permitting key removal**. Writing a few tiny keys into a Redis instance with abundant free RAM triggers zero eviction.

On a personal sandbox Redis instance controlled by the learner, you can:

1. Start it with a small dedicated memory cap and eviction policy for testing.
2. Write many moderately sized keys until memory pressure kicks in.
3. Inspect `INFO stats`, specifically watching `evicted_keys` climb.
4. Pick a key that still had a long TTL yet disappeared when selected by policy.
5. Compare against `expired_keys` and current memory usage.

**No single command guarantees a specific key will be evicted**, because policies use approximations, randomization, or access sampling. Repeated runs show varying outcomes depending on policy and load.

If you need visibility into which keys are removed, Redis offers keyspace/keyevent notifications when enabled, though these are not durable guaranteed audit logs. Applications requiring complete auditing should never rely on best-effort cache notifications as a sole log source.

## 19. End-to-end scenario: caching product catalog data

A store keeps an authoritative product database. Redis holds product copies to speed up detail reads.

**Requirements:**

- Product reads vastly outnumber updates.
- Caching shields the primary database.
- After editing a product, stale content must not linger past published policy bounds.
- Redis may run low on memory and evict keys.
- On a cache miss, the system must recover data from the source.

A candidate design:

~~~text
Database:
  product P1001 {id, price, updatedAt, revision}

Redis:
  cache:product:P1001 → JSON data + revision
  TTL of a few minutes per policy

On read:
  GET cache
    hit  → return per freshness policy
    miss → read source and repopulate cache

On write:
  update source conditionally / transactionally when needed
  after commit → invalidate cache or write newer cache version

Observability:
  hit rate, miss rate, expired_keys, evicted_keys,
  source DB QPS and p95/p99 latency
~~~

### Three scenarios the application must handle

**Scenario A — normal expiration:**

~~~text
09:00  Load P1001, 300-second TTL
09:05  Key reaches expiration deadline
09:06  User reads → cache miss
       → Source DB has P1001 → repopulate cache
~~~

**Scenario B — early eviction:**

~~~text
09:00  Load P1001, 300-second TTL
09:01  Cache memory hits cap
       Policy picks and evicts P1001
09:02  User reads → cache miss
       → Source DB has P1001 → repopulate cache
~~~

**Scenario C — source data mutates:**

~~~text
09:00  Load price P1001 = 25,000 VND, 300-second TTL
09:01  Admin updates source price to 27,000 VND
       → requires proper cache invalidation/sync
09:02  User reads → must see price per freshness policy
~~~

All three scenarios can trigger a source DB read, yet **only Scenario C is a business event requiring stale cached data to stop being served**. TTL merely bounds time; eviction provides no guarantee that invalidated values get dropped.

### What happens if the source DB is unavailable?

If a key was just evicted or expired while the source DB is down, cache-aside **cannot reconstruct the data on its own**. Depending on business needs:

- Return a clear error.
- Serve a separately retained stale fallback copy if policy permits.
- Use a pre-designed fallback response.
- Reject critical operations like payments or inventory deductions rather than guessing state.

**Never treat long TTLs as a source-recovery plan.** Eviction or restarts can wipe the cache before the source recovers.

## 20. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A 10-minute TTL guarantees the cache keeps the key at least 10 minutes." | Eviction, invalidation, deletion, or crashes can remove it early. |
| "Key disappeared means TTL expired." | Many causes exist; `TTL = -2` does not identify which one. |
| "Eviction is a type of expiration." | Eviction stems from resource policy; expiration stems from time deadlines. |
| "Keys without TTL can never vanish." | `allkeys-*` policies can evict them; deletes or crashes can remove them. |
| "`noeviction` keeps keys forever." | Expirations and explicit deletes still apply; memory-adding writes fail. |
| "Switching policy from volatile to allkeys won't affect non-TTL keys." | Keys without TTL become eviction candidates. |
| "Increasing TTL always reduces cache misses." | Eviction misses may remain high; larger working sets can worsen eviction. |
| "A key still within TTL is guaranteed fresh." | Source mutations can make cached values stale. |
| "A cache miss means the object doesn't exist in the database." | Check the authoritative source or use an explicit negative-cache contract. |
| "Eviction automatically revokes sessions/tokens." | Security requires reliable revocation, never memory-pressure luck. |
| "Primary database TTL equals Redis cache TTL." | Semantics and physical cleanup differ by DBMS and data role. |
| "Keyspace events are a full audit log." | Cache notifications are not durable guaranteed event logs. |
| "`SET` updates always preserve TTL." | Standard Redis `SET` strips TTL unless explicitly instructed otherwise. |

## 21. Practice exercises

### Exercise 1 — Expiration or eviction?

A key is written at 10:00 with a 600-second TTL. At 10:02, the app fails to read the key. List at least four possible causes and explain why you cannot yet conclude the key expired.

**Hint:** Theoretically ~8 minutes of TTL remain; consider eviction, invalidation, manual deletion, restart/data loss, wrong namespace, or an unsuccessful initial write.

### Exercise 2 — Volatile and allkeys policies

Redis holds two keys:

~~~text
cache:product:P1 → 300-second TTL
config:service   → no TTL
~~~

If memory nears capacity:

1. Which key is eligible under `volatile-lru`?
2. Which key is eligible under `allkeys-lru`?
3. What happens with `volatile-lru` if zero keys have an expiration set?

**Hint:** `volatile-*` policies only consider keys with TTL; `allkeys-*` consider all keys. Having no eligible candidates can cause memory-allocating writes to be rejected.

### Exercise 3 — SET commands and TTL

Given:

~~~redis
SET session:S1 "old" EX 1800
SET session:S1 "new"
TTL session:S1
~~~

What does `TTL` normally return? Rewrite the second command for two cases:

- Keep the existing deadline.
- Extend 1,800 seconds from now.

**Hint:** Plain `SET` clears TTL; use `KEEPTTL` to preserve or `EX 1800` to set a new deadline.

### Exercise 4 — A cache stampede

An app caches 50,000 product categories, all given an exact 300-second TTL and loaded almost simultaneously. After 300 seconds, source DB load spikes sharply. Describe the root cause and propose three risk mitigations.

**Hint:** TTL jitter, single-flight coalescing, preemptive refresh, concurrency limits, and backpressure. Avoid stale-while-revalidate if strict freshness is mandatory.

### Exercise 5 — Stale data while key still exists

A product price changes at 09:05, while the cache key was loaded at 09:00 with a 30-minute TTL. At 09:10, can the cache still return the old price? Is eviction the right mechanism to refresh prices?

**Hint:** Yes, it can be stale; you need invalidation, versioning, or a proper sync mechanism rather than relying on eviction.

### Exercise 6 — Analyzing metrics

Over 10 minutes:

~~~text
expired_keys grew by 2,000
evicted_keys grew by 15,000
keyspace_misses grew by 30,000
used_memory consistently near maxmemory
~~~

Which hypothesis should you check first? Why might raising TTL make things worse?

**Hint:** Strong evidence of memory pressure and eviction. Raising TTL keeps more keys alive longer, growing the working set further.

### Exercise 7 — Session with a security deadline

A session has a 30-minute absolute lifetime. On every request, the application calls `EXPIRE sessionKey 1800`. What can go wrong? Propose a representation that avoids accidentally exceeding the deadline.

**Hint:** Repeated `EXPIRE` creates sliding expiration instead of an absolute deadline; store the hard max expiration timestamp and never extend past it.

### Exercise 8 — Primary database TTL and retention

A system expires logs via database TTL yet retains copies in a search index and export files. Can it claim data is completely removed merely because source logs expired?

**Hint:** Not yet; retention policies must cover every store holding copies, account for asynchronous deletion, and reconcile per requirements.

## 22. Lifecycle specification template for a cache group

When adopting Redis or another cache, teams can align on a concise specification:

~~~yaml
dataset: Product detail cache
keyPattern: "cache:product:<productId>"
owner: Catalog service
sourceOfTruth: "Product database"
cachedValue: "Product read model with revision"
cacheMiss:
  action: "Read authoritative product; repopulate cache"
  negativeCaching: "Short TTL only when allowed"
expiration:
  ttlSeconds: 300
  semantic: "Maximum normal cache age, not guaranteed residency"
  refresh: "Re-fetch source before extending freshness"
eviction:
  allowed: true
  configuredAt: "Cache infrastructure level"
  applicationAssumption: "Any key may be absent at any read"
invalidation:
  trigger: "Product source update/delete"
  design: "Remove/refresh entry after committed change"
freshness:
  policy: "Defined by Catalog product requirements"
  strongReadBypass: "Use source for critical authoritative decisions"
failureHandling:
  redisUnavailable: "Use controlled source fallback or error policy"
  sourceUnavailable: "Do not invent authoritative product data"
security:
  tenantScope: "Apply authorization independent of cache hit/miss"
monitoring:
  - "cache hit/miss rate"
  - "expired_keys rate"
  - "evicted_keys rate"
  - "used_memory / maxmemory"
  - "source DB load and latency"
  - "stale value incidents"
~~~

This is an **application specification template**, not an executable Redis config file. It underscores that TTL, eviction, invalidation, authoritative sources, and cache-miss handling are **distinct pieces of one unified lifecycle policy**.

## 23. Summary

To distinguish **data expiration** from **cache eviction**, keep these points in mind:

1. **Expiration is time-based.** TTL or deadlines govern when a value loses validity. Engines detect and sweep expired data passively on access or actively in the background depending on the DBMS.
2. **Eviction is resource- and policy-based.** Under memory pressure, caches select keys to drop **before their TTL expires**. Lacking a TTL does not protect a key from eviction if the policy targets all keys.
3. **A cache miss does not reveal its cause.** A key might never have been created, expired, been evicted, been invalidated, been deleted, or been lost in a failure. Applications should treat misses as normal for reconstructible cache data.
4. **TTL guarantees neither freshness nor residency until the deadline.** You need freshness/invalidation rules when the source changes, and reload strategies on misses.
5. **Cache eviction does not replace business deletion, retention, or security controls.** Primary sources, replicas, indexes, backups, and authorization rules follow their own lifecycles.
6. **Monitor both expiration and eviction.** Tracking `expired_keys`, `evicted_keys`, cache hits/misses, and source DB load distinguishes time-policy expiration from memory-pressure eviction.

**Design principle:** *TTL bounds time-based validity; eviction manages capacity; invalidation reflects source mutations.* Only by separating all three mechanisms and properly designing cache-miss handling can a NoSQL system achieve high performance while preserving accurate data lifecycles and semantics.
