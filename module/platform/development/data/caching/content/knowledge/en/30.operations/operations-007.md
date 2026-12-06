# Deleting by Key Group Instead of Blanket Deletion by Habit

## Learning Objectives

After this lesson, you will be able to:

- Explain why `FLUSHALL`, `FLUSHDB`, overly broad wildcard deletion, or `@CacheEvict(allEntries = true)` should not be the default reflex when data changes.
- Determine the **blast radius** by environment, service, tenant, data type, namespace, generation, and target key group.
- Design keys/prefixes with clear ownership that support selective invalidation and avoid key collisions or cross-tenant data leakage.
- Compare **exact-key deletion**, **prefix deletion via SCAN + UNLINK/DEL**, **reverse index/tag**, **namespace generation**, and **TTL** in terms of cost, precision, and rollback capability.
- State accurate Redis `SCAN` semantics vs. `KEYS`; control batches, rate, memory, cursor handling, key limits, and Redis Cluster behavior.
- Coordinate Redis L2 deletion with multi-JVM Caffeine L1 and Spring Cache without assuming a single Redis command automatically invalidates all read tiers.
- Prevent stale refill, cache stampedes, and replica lag immediately after a key group is invalidated; determine when `sourceVersion`, generation, tombstones, or conditional updates are needed.
- Establish a runbook of **dry run → scope approval → throttled execution → observation → verification → rollback/recovery** for production cache deletion.
- Test permissions, concurrency, TTLs, partial failures, outages, performance, and monitoring before permitting bulk operations.

## 1. "Delete Everything to Be Safe" Is an Operational Risk

In the **DATA_CACHING** module, Caffeine, Redis, and Spring Cache are introduced to reduce latency, lower origin load, and optionally serve permitted stale data when the origin fails. When prices, catalogs, or projections change, operations teams sometimes choose:

```text
"Not sure which key is wrong, just clear the whole cache and reload it."
```

This approach may make a transient display bug disappear, yet at the same time it:

- Turns millions of **cache hits** into **misses** within a few seconds.
- Spikes QPS to the database, downstream APIs, or payment/order systems.
- Triggers a thundering herd/cache stampede, exhausting connection pools and spiking p99 and 5xx errors.
- Destroys metadata used for idempotency, throttling, sessions, or version floors if Redis is shared.
- Deletes data across unrelated tenants/services, causing widespread instability.
- Makes the system **harder to root-cause**, because cached value and TTL evidence have been wiped out.
- Can expose another incorrect state: an old loader writes a stale value back after the key group was deleted.

**Principle:** only delete the **smallest set of keys proven to require invalidation**, with pre-calculated origin query cost and blast radius. An operation that is "safe in terms of bytes deleted" is not necessarily safe for business correctness or availability.

## 2. Determine the Blast Radius Before Choosing a Command

A key group is a set of cache entries sharing **ownership and validity rules**; it is not merely a wildcard string.

| Scope Dimension | Examples | Questions to Answer |
| --- | --- | --- |
| Environment | `dev`, `staging`, `prod` | Is this the right cluster and environment? |
| Service/owner | `catalog`, `pricing`, `order-view` | Who is authorized to decide invalidation? |
| Tenant | `t9` | Is there authorization to operate on this tenant? |
| Cache namespace | `product-detail`, `query-result` | Which projection needs to be deleted? |
| Schema/key version | `v3` | Are old and new keys coexisting? |
| Resource group | `category:desk`, `product:42` | What set of records changed? |
| Data criticality | public catalog vs session/idempotency | Will deletion break in-flight workflows? |
| Cache tier | CDN, Caffeine, Redis | Which tier is deleted, and what happens to the rest? |
| Operation epoch | version/generation `g18` | Could an old loader write the key back after deletion? |

A description change for product `42` of tenant `t9` might only require invalidating:
- That product's detail across relevant locales.
- Certain lists/aggregations containing that product.
- HTTP/CDN responses if required by the freshness contract.

It does **not** mean deleting Redis `prod:*` or all user sessions.

### Scope by Domain Owner

Maintain an up-to-date ownership table:

| Data | Authoritative Source | Who Emits Events | Caches to Consider | Allowed Actions |
| --- | --- | --- | --- | --- |
| Product title/detail | Catalog | Catalog writer | product detail/list/search projection | Invalidate exact dependencies |
| Final price quote | Pricing | Pricing owner | price hint, quote view | Version/validUntil; never use cache to commit prices |
| Stock hint | Inventory | Inventory owner | stock read model | Evict/lower TTL; reserve at Inventory source |
| Order summary | Order | Order owner | per-tenant order-view | Invalidate exact order/version |
| Authorization | AuthZ owner | Policy/revoke event | entitlement/read projection | Never leave stale grants for sensitive permissions |
| Idempotency result | Command owner | Operation state machine | operation IDs | **Do not delete arbitrarily** while command is in flight |

Sharing a cache cluster does not mean every service has the right to flush it.

## 3. Choose the Smallest Possible Deletion Scope

The typical priority order is:

1. **A single exact key** if the changed resource and representation are known.
2. **A well-defined set of keys** computed from dependency mapping with bounded cardinality.
3. **A group with a dedicated key prefix** matching ownership/tenant/schema.
4. **Namespace generation bump** if logical invalidation of a large group is needed with protocol support.
5. **Throttled scheduled cleanup** if old keys are no longer used but still occupy RAM.
6. **Full namespace/DB flush** only with scope evidence, owner authorization, and a clear emergency runbook; never use as the default.

| Mechanism | Primary Cost | Advantages | Risks |
| --- | --- | --- | --- |
| `DEL exactKey` | O(number of keys) and data cleanup work | Precise, easy to audit | Must know all dependencies |
| `UNLINK exactKey` | Async memory reclamation where supported by Redis | Reduces blocking on large values | Memory reclamation is not instantaneous |
| `SCAN MATCH prefix` + batch `UNLINK` | Scan keyspace + delete in batches | Does not block server long like `KEYS` | Scan duplicates/mutations; rate and scope must be strict |
| Reverse index/tag | Maintain membership index | Accurate business-group deletion | Missing/stale membership, extra memory/transactions |
| Generation/keyspace version | Create new keys; old ones are no longer looked up | Fast logical cutover | Old keys still consume memory; consistent generation rollout needed |
| TTL/expiry | No immediate scan needed | Bounds lifetime | Does not satisfy immediate revocation requirements |
| `FLUSHDB/FLUSHALL` | Entire DB/instance/cluster per command scope | Only suitable for extreme, controlled incidents | Out-of-scope data loss, stampede/availability risk |

No single option is "always best." Start from the **data contract and cost of invalidation**, not from Redis syntax.

## 4. Design Cache Keys for Accurate Group Deletion

An illustrative convention:

```text
prod:catalog:v3:tenant:t9:product:42:locale:vi
prod:catalog:v3:tenant:t9:product:42:locale:en
prod:catalog:v3:tenant:t9:list:category:desk:page:1:sort:popular
prod:catalog:v3:tenant:t9:search:qhash:abc123
prod:pricing:v2:tenant:t9:quote:operation-789
prod:order-view:v4:tenant:t9:order:1001
```

Keys with clear prefixes keep an operation bounded:

```text
prod:catalog:v3:tenant:t9:product:42:
```

However, this prefix does not automatically include `list/search` entries containing product 42. **Prefix deletion only matches keys by syntax**, without knowing business-level dependencies.

### Key Design Checklist

- Put environment and owner first; never share a generic `cache:` prefix across all systems.
- Include the authenticated tenant scope in the key if the value is tenant-dependent.
- Include schema/generation when representations can evolve.
- Keep component ordering consistent for straightforward group identification.
- Never place raw tokens/passwords/emails/PII in keys; use appropriate hashes/canonical IDs when needed.
- Fields affecting the value—such as locale, currency, and policy scope—must appear in the key or projection.
- Document who emits invalidation events and which groups are affected.
- Use consistent delimiters/encoding so `tenant:t9` never accidentally matches `tenant:t90`.
- Never accept raw wildcards/prefixes from an unauthorized HTTP client.

A keyspace can **avoid scanning altogether** if the app maintains an entity → cache entries mapping or uses key generations.

## 5. "By Group" Requires a Clear Ending Boundary

These two patterns are **not equivalent**:

```text
prod:catalog:v3:tenant:t9:
prod:catalog:v3:tenant:t9:product:42:
```

The first pattern can encompass the **tenant's entire catalog**; the second only matches detail keys starting with product 42. Even within the same tenant, the blast radius differs by orders of magnitude.

Illustrative scale examples:

| Scope | Estimated Entries | Affected Read QPS When Cold | Assessment |
| --- | ---: | ---: | --- |
| One locale of product 42 | 1 | 15/s | Safe for direct eviction |
| All locales of product 42 | 5 | 60/s | Narrow group |
| All lists for category desk | 3,000 | 900/s | Requires batching/throttling |
| Entire catalog of tenant t9 | 400,000 | 12,000/s | Origin surge risk |
| Entire shared Redis | 5,000,000+ | 100,000/s | Unacceptable as routine |

These numbers are for learning how to assess scope, not real environment measurements. Before deleting, use authorized analytics/estimates to determine *how many keys*, *how many bytes*, *how much hot traffic*, and *maximum downstream loads*.

## 6. Distinguish Key Deletion from Source Data Deletion

```mermaid
flowchart LR
    W[Writer] -->|Commit| DB[(Authoritative database)]
    DB -.post-commit event.-> I[Invalidation handler]
    I -->|DEL/UNLINK/generation| RC[Redis L2]
    I -.fan-out/TTL.-> L1[Multi-JVM Caffeine L1]
    U[Reader] --> L1
    L1 --> RC
    RC -->|MISS| DB
```

Deleting a Redis key:

- **Does not delete** the database record.
- **Does not automatically delete** Caffeine L1 entries in other JVMs.
- **Does not guarantee** browser/CDN HTTP caches have been purged.
- **Does not prevent** an old loader that read the origin before commit from writing the stale value back.
- **Does not automatically synchronize** query-result caches holding indirect dependencies.
- **Does not turn** cache deletion into an atomic transaction with the DB commit.

Conversely, a transactional write command must have invariants checked by the authoritative source regardless of whether caches were deleted or not.

## 7. Be Careful with FLUSHDB and FLUSHALL

Two commands frequently misused in operations:

- `FLUSHDB`: removes keys in the current Redis logical database according to server/command scope; it is not "only my service's namespace."
- `FLUSHALL`: removes keys across all logical databases of the Redis server/instance per deployment semantics; on Redis Cluster, never assume issuing the command on one node automatically handles all nodes.
- Depending on Redis/version/config, commands may support an `ASYNC` mode, which **does not reduce blast radius**: nonblocking memory reclamation does not imply business safety.
- On managed Redis/proxy/Redis-compatible offerings, command scope and permissions may be restricted; check version/provider documentation.

```text
ANTI-PATTERN:
  Writer commits product category change.
  Operator: "FLUSHALL to make sure it's clean."
  Consequence: product, session, idempotency, rate-limit,
               and all other services go cold-cache simultaneously.
```

**Never put `FLUSHALL` into scheduled scripts or deploy hooks** without completely isolated ownership design, an approval process, and clear operational goals. In shared production environments, the default must be **selective, authorized, and rate-limited**.

## 8. Redis KEYS Is Not the Way to Traverse Production Keys

`KEYS pattern` returns matching keys via a keyspace scan that can stall the server when key counts are large. Although convenient in small test Redis instances, running `KEYS *` or broad patterns in production can trigger latency spikes and consume bandwidth/memory for large result sets.

Use **incremental `SCAN`** when you genuinely need to find keys by prefix:

```redis
SCAN 0 MATCH prod:catalog:v3:tenant:t9:product:42:* COUNT 200
```

Each `SCAN` returns a **new cursor + a batch of keys**; iterate until cursor `0` to finish the scan cycle. However:

- `COUNT` is a **hint** for work per call, not a guarantee of exactly 200 keys.
- `MATCH` is a filter; the server may still have to traverse many non-matching keys.
- A batch may be empty even when the cursor is **not yet 0**.
- `SCAN` can return **the same key multiple times**; deletion must be idempotent.
- When the keyspace mutates during scanning, **newly added/deleted keys** may not be observed as expected.
- `SCAN` **does not provide a consistent snapshot**; it does not prove all matching keys are gone if writers keep writing.
- Across Redis Cluster, node/shard routing must be handled; `SCAN` on one node does not scan all primaries.

### SCAN Still Has Operational Cost

A `SCAN` filtering a very narrow prefix on a Redis instance with tens of millions of keys can still require many iterations. Never assume "zero origin impact" just because `SCAN` is used; measure elapsed time, CPU, traffic, key count, and bound the job.

## 9. UNLINK and DEL: Different Memory Reclamation Behavior

`DEL key` removes the key and handles value deallocation per Redis semantics, which can take significant synchronous time for large values/complex collections.

`UNLINK key` unlinks the key from the keyspace so subsequent lookups no longer see it, while memory is reclaimed **asynchronously** on a background freeing thread (in Redis implementations that support it).

| Property | DEL | UNLINK |
| --- | --- | --- |
| Key stops being found after successful command | Yes | Yes |
| Memory reclaimed immediately during operation | Cleanup work typically runs inline in command | Most reclamation can run in background |
| Suitable for large collections | Consider latency impact | Usually reduces blocking |
| Implies cross-DB transactional deletion | No | No |
| Deletes Caffeine/browser copies | No | No |
| Automatically stops loaders from re-putting | No | No |

**Caveat:** `UNLINK` does not make bytes vanish instantaneously from physical memory; after bulk deletion, `used_memory`/allocator/replicas may reflect changes with lag. Monitor memory reclaim backlog and peak RAM during batch deletion; never assume `UNLINK` immediately frees capacity to reload an entire namespace.

## 10. When Should You Avoid Scan-and-Delete?

`SCAN MATCH` + `UNLINK` is an operational tool, **not the sole invalidation protocol**.

Avoid scan-and-delete when:

- The key set can be determined precisely from entity IDs.
- Business requirements forbid serving stale versions after commit; scanning can take time and miss newly written keys during the scan.
- The namespace can switch generations atomically at a logical routing layer with a reliable protocol.
- Redis is already overloaded and scanning the keyspace adds pressure on the origin/network.
- There is no authorization to delete other tenants' keys, yet the supplied pattern is overly broad.
- Concurrent writers/loaders keep writing old keys during the scan.
- Scanning a single cluster node is mistakenly assumed to have cleared the entire Cluster.

Group deletion used for **operational cleanup** should sit behind a dedicated invalidation correctness protocol. Never use `SCAN` to promise an atomic cutover.

## 11. Two-Phase Design: Scope First, Controlled Deletion Second

A solid runbook does not execute deletion commands the moment an operator enters a prefix. It splits into two phases:

```text
PLAN (read-only)
  - Receive namespace/scope request with ownership.
  - Normalize tenant, environment, prefix, key version.
  - Check approvals and maximum keys/bytes rules.
  - Estimate keys, size, hot traffic, and expected miss load on origin.
  - Return operationId + time-bounded plan.

EXECUTE (authorized)
  - Re-verify exact target/cluster/approval.
  - Record audit event and start bounded batches.
  - Incremental SCAN / exact-key deletes / generation switch.
  - Rate limit, bounded retries, detect partial outcomes.
  - Monitor Redis/origin QPS/p99, stop when guardrails trigger.
  - Verify appropriately; do not claim atomicity.
```

### Required Plan Fields

| Field | Example |
| --- | --- |
| `operationId` | `evict-2026-042` |
| `environment / cluster` | `prod / catalog-redis` |
| `owner / namespace` | `Catalog / product-detail:v3` |
| `tenantScope` | Approved `t9` |
| `keyPrefix` | `prod:catalog:v3:tenant:t9:product:42:` |
| `reason` | `Product42TitleChanged` |
| `sourceCommitVersion` | `118` |
| `estimatedKeys / estimatedBytes` | `5 / 20 KiB` |
| `maxCandidates / maxDeletes` | `100 / 100` |
| `maxDeleteOpsPerSecond` | `20` |
| `expectedMissQps / sourceBudget` | `60/s / 200/s` |
| `dryRun / approvals` | `true / approved by Catalog owner` |
| `stopConditions` | `DB p99, Redis CPU, error rate` |
| `createdAt / expiresAt` | Plan expiration timestamps |

Never reuse an old plan after topology/ownership/key version changes. Above all, never mix **free-form user prefix input** with the list of approved cache namespaces.

## 12. Example Bounded Redis SCAN + UNLINK Algorithm

If a group lacks a reverse index and Redis must be scanned, the code needs to **bound scope, candidate count, batch size, and QPS**, rather than calling `SCAN` and deleting everything blindly.

Pseudocode:

```text
function scopedPurge(approvedScope, dryRun, maxCandidates, batchSize):
    assert approvedScope.owner == "catalog"
    assert approvedScope.environment == expectedEnvironment
    assert approvedScope.tenant is authorized
    assert approvedScope.prefix ends with delimiter ":"
    assert maxCandidates <= safetyPolicy.maxCandidates
    assert 0 < batchSize <= safetyPolicy.maxBatch
    assert target is exact approved Redis endpoint

    cursor = 0
    seen = 0
    deleted = 0
    complete = false

    do:
        (cursor, keys) = SCAN(cursor, MATCH approvedPrefix + "*", COUNT hint)
        for key in keys:
            if not keyStartsWithExactApprovedPrefix(key):
                abort("unexpected key")
            seen += 1
            if seen > maxCandidates:
                abortWithPartialReport("limit reached")
            if not dryRun:
                add key to bounded batch
                if batch is full:
                    acquire tokens for delete cost
                    UNLINK(batch)
                    record attempted/removed/error
                    clear batch
    while cursor != 0 and not aborted

    if not dryRun and not aborted and batch not empty:
        acquire tokens
        UNLINK(batch)

    complete = (cursor == 0 and not aborted)
    return {seen, deleted, complete, errors, operationId}
```

**This is an illustrative algorithm, not a complete production tool.** Production still needs plan TTL, cancellation, idempotent retries, node/cluster traversal, bytes budgets, auditing, concurrent writers, key encoding, escaping glob metacharacters, origin protection, and post-job verification policies.

### Why Re-check the Prefix After SCAN?

`MATCH` uses glob syntax, not pure string prefix matching. If a caller can inject `*`, `?`, or character classes `[...]` into a "prefix," the match scope can expand beyond expectations. Use a **predefined set of namespaces** and canonicalize/escape inputs, then verify the actual raw key begins with the approved prefix. For key names with arbitrary byte encodings, compare raw bytes under the designed encoding rather than converting blindly to arbitrary Unicode.

### Stopping Mid-Run Does Not Mean Rolling Everything Back

If 60/100 keys have been UNLINKed and the job stops due to DB p99, report:
- **60 keys removed** per confirmed command outcomes.
- **partial execution**; remaining keys have not been processed.
- Keys that loaders may have recreated while running.
- Idempotent re-run capability with guards once the origin stabilizes.

Never mark `complete=true` just because a `SCAN` loop on **one node** finished when multiple cluster primaries exist.

## 13. Redis Java/Spring Data: Example Scan on an Authorized Single Node

In deployments verified to use a **single Redis node** where a prefix must be deleted for business reasons, an illustrative wrapper looks like:

```java
public record PurgeResult(
    long candidates,
    long removed,
    boolean scanCompleted
) {}

public final class ScopedKeyPurger {
    private final RedisConnectionFactory connections;
    private final String approvedPrefix;

    public ScopedKeyPurger(
            RedisConnectionFactory connections,
            String approvedPrefix) {
        // Fixed/authorized single group in this example.
        // Production: resolve from scope allowlist and signed plan.
        if (!approvedPrefix.equals(
                "prod:catalog:v3:tenant:t9:product:42:")) {
            throw new IllegalArgumentException("Unapproved key scope");
        }
        this.connections = connections;
        this.approvedPrefix = approvedPrefix;
    }

    public PurgeResult purge(
            int maxCandidates, boolean dryRun) {
        if (maxCandidates <= 0 || maxCandidates > 1000) {
            throw new IllegalArgumentException("Unsafe limit");
        }
        ScanOptions options = ScanOptions.scanOptions()
            .match(approvedPrefix + "*")
            .count(100)
            .build();

        long observed = 0;
        long removed = 0;
        boolean completed = true;

        try (RedisConnection connection = connections.getConnection();
             Cursor<byte[]> cursor = connection.scan(options)) {
            while (cursor.hasNext()) {
                byte[] key = cursor.next();
                // Production: compare exact bytes/prefix encoding.
                String decoded = new String(
                    key, StandardCharsets.UTF_8);
                if (!decoded.startsWith(approvedPrefix)) {
                    throw new IllegalStateException("Scope mismatch");
                }
                if (observed >= maxCandidates) {
                    completed = false;
                    break;
                }
                observed++;
                if (!dryRun) {
                    Long count = connection.unlink(key);
                    removed += count == null ? 0 : count;
                    // Production: rate limit and bounded batched UNLINK.
                }
            }
        }
        return new PurgeResult(observed, removed, completed);
    }
}
```

The sample above deliberately **caps at 1,000 candidates** and simplifies to single-key deletion to emphasize correctness. It is **not a production-ready tool**: it lacks rate limiters, batch pipelining, approvals, cursor resumption, cluster traversal, and network timeout handling (`UNLINK` may have succeeded even if the client missed the ACK). In Redis Cluster, `RedisConnection.scan` on a single connection is not guaranteed to scan all primaries; use node-by-node/cluster-aware mechanisms appropriate for your Redis driver and provider.

Additionally:
- **Never take `approvedPrefix` from a raw request** or allow users to pass arbitrary prefixes like `prod:`.
- Use a Redis ACL identity permitting `UNLINK` only on the target namespace; never use an admin user.
- If key names contain non-UTF-8 byte sequences, check the prefix directly on raw bytes.
- Retry operations should be keyed by `operationId` and verified keys; `UNLINK` on a non-existent key may return 0 removed, which is not inherently an error.
- Rate limiting must cover both `SCAN` and `UNLINK`, not just deletion.
- Without proof that all candidate keys fall inside the approved scope, **do not run** the operation.

## 14. Do Not Confuse "Group by Prefix" with "Group by Dependency"

A `list:category:desk` entry contains product 42, yet its key does not contain `product:42`. When Product 42 changes its name, deleting only the detail key will not invalidate list/search projections.

Three ways to manage dependencies:

1. **Deterministic keys:** know the relevant list variants ahead of time (e.g., category + locale + sort key), compute keys, and `DEL` them explicitly.
2. **Reverse index/tag membership:** when writing a projection, record `product42 → cacheKeys[]`; when the origin updates the product, fetch member keys and invalidate them.
3. **Data-group generation:** each list/search namespace uses a generation bumped when changes affect many query keys; readers only look up the new generation.

### Illustrative Reverse Index

```text
Key: prod:catalog:v3:tenant:t9:idx:product:42
Value: SET of members:
  prod:catalog:v3:tenant:t9:list:category:desk:page:1
  prod:catalog:v3:tenant:t9:search:qhash:abc123
  prod:catalog:v3:tenant:t9:list:featured:vi
```

A Product42 update:

```text
1. Catalog COMMIT product v118.
2. Invalidation event (tenant t9, product 42, version 118).
3. Consumer reads index within authorized scope.
4. Batch UNLINK members after checking prefix/tenant.
5. Invalidate detail keys and Caffeine copies.
6. Clean up/reconcile membership as needed.
```

**Risk:** an index can miss a member if the app crashes between cache put and `SADD`, or hold stale members after eviction. If strong correctness is required, membership updates must be atomic in Redis within the same slot/version protocol, or else use generations rather than assuming reverse indexes are always complete. Reverse indexes also consume RAM/CPU and can create hot keys.

Never treat an index entry added by another app as pre-authorized for deletion: validate that each target key belongs to the owner's namespace.

## 15. Keyspace Generation: Logical Invalidation First, Physical Cleanup Later

When a group of query keys is too large to delete quickly, switch **generation**:

```text
Before:
  prod:catalog:v3:tenant:t9:list:g17:category:desk:page:1
  prod:catalog:v3:tenant:t9:list:g17:category:desk:page:2
  ...

After source update and generation advance:
  Active generation = g18
  Future readers compute list:g18:...
  Old g17 keys are no longer selected by correct readers.
```

Benefits:
- Avoids `SCAN`ning hundreds of thousands of keys on the critical path.
- In-flight loaders attempting to write `g17` cannot pollute namespace `g18`.
- `g17` can be expired/deleted off-hours under a quota.
- Clear bump scope by tenant/list domain.

However, generation is only safe if:
- The **generation source is monotonic** and updated after the corresponding commit.
- All readers (including Caffeine L1 and scheduled workers) agree consistently on generation selection or check origin freshness when required.
- Redis failover cannot roll the generation marker backward and silently reactivate `g17`.
- APIs requiring read-your-writes/current version are not pinned to `g17` by a JVM that missed the event.
- Generation keys do not expire before old writer/reader windows close under the protocol.
- Old generations do not accumulate RAM indefinitely; enforce retention/cleanup.
- Do not bump an entire tenant for a tiny change if cold-cache risk is too high.

**Generations do not make Redis delete old bytes automatically.** They perform a **logical namespace cutover**; physical cleanup remains a separate job.

### Preventing Writes Back to Old Generations

Readers that started before the bump may still return data within allowed stale policies; if business rules demand a current-version guarantee, enforce `minimumGeneration`/`minimumSourceVersion` at the read boundary. Never rely on indefinitely cached per-JVM generations to claim "cluster-wide invalidation complete."

## 16. Spring Cache: Exact-Key @CacheEvict vs. allEntries

A method can evict a single key using Spring Cache logic:

```java
@Service
public class CatalogCacheInvalidator {
    private final CacheManager cacheManager;

    public CatalogCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void invalidateDetail(String tenantId, long productId) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache != null) {
            cache.evict(tenantId + ":" + productId);
        }
    }
}
```

If real cache keys also include locale/currency/schema, the method above is **insufficient**: enumerate valid variants or use generation/reverse indexing. Naming a cache `productDetails` **does not** mean it holds only one key per product.

Annotation:

```java
@CacheEvict(
    cacheNames = "productDetails",
    key = "#tenantId + ':' + #productId",
    beforeInvocation = false
)
public void evictOne(String tenantId, long productId) {
    // Spring cache advice runs per the proxy/operation contract.
}
```

`beforeInvocation=false` means eviction runs after successful method completion under cache interceptor semantics, **which does not automatically guarantee execution after database COMMIT**. Especially inside `@Transactional` methods, test advice ordering/transaction-aware caches and rollback behavior.

Compare:

```java
@CacheEvict(cacheNames = "productDetails", allEntries = true)
public void clearNamedCache() {}
```

`allEntries=true` typically clears the **entire contents of that named cache** per the `CacheManager` implementation, not "only the products that just changed." With `RedisCacheManager`, clearing may use key-prefix scanning/deletion depending on `RedisCacheWriter`/configuration and version; some setups risk `KEYS`-based strategies on large keyspaces, while `SCAN` support/compatibility varies by provider. **Never assume annotations are safe regarding scope or load; inspect the implementation and real Redis commands in a test environment.**

### Spring Proxies and Multi-Tier Caches

- `this.evictOne(...)` self-invocation in standard Spring AOP proxy mode can bypass the annotation.
- A cache manager may be Redis-only or Caffeine-only; `@CacheEvict` on a Redis manager **does not automatically evict** Caffeine managers in other JVMs.
- If a composite/multi-level cache wrapper is used, understand exactly how each `evict` fans out.
- Cache namespaces shared across services can be wiped more broadly than teams realize if key prefixes are disabled or collide.
- Never place full-named-cache clearing inside public endpoints; restrict to operator roles and scopes.

## 17. Tie Invalidation to Origin Transactions

For cache-aside updates, a minimal flow:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Source DB
    participant O as Outbox
    participant E as Event consumer
    participant R as Redis
    participant L as Caffeine L1
    W->>DB: BEGIN; update product v118
    W->>O: Insert ProductChanged(v118) in same transaction
    DB-->>W: COMMIT
    O-->>E: Deliver event at least once
    E->>R: Invalidate/generation/version guard
    E->>L: Fan-out local invalidations
```

- **Before commit:** deleting cache early lets readers miss, load uncommitted or old replica data, and re-cache it.
- **After commit:** invalidation can fail even though DB committed. An outbox/retry/repair mechanism is mandatory when durability of intent is required.
- `@TransactionalEventListener(phase=AFTER_COMMIT)` suits some in-process flows, but a crash between DB commit and listener execution can lose events; an outbox is more durable when reliability is required.
- Events may duplicate or arrive out of order; consumers need idempotency/monotonic version guards.
- An outbox **does not** create an atomic transaction across DB–Redis–Caffeine–CDN; propagation lag still exists.
- When immediate revocation is needed, never wait on a slow batch `SCAN` to decide whether a user still has access.

### Query-Dependent Key Groups

A Catalog change can emit an event carrying `tenantId, productId, sourceVersion, categoryId, affectedFields`. Invalidation policies use this metadata to compute a **bounded key group**, avoiding forcing every consumer to wipe the entire named cache for lack of context.

## 18. Stale Refill: Deleted, Yet the Old Value Comes Back

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as Source
    participant W as Writer
    participant R as Redis
    A->>R: GET product42 -> MISS
    A->>DB: SELECT product42
    DB-->>A: v117
    Note over A: Pause/slow response
    W->>DB: COMMIT v118
    W->>R: DEL product42
    A->>R: SET product42 v117
    Note over R: Old value reappears
```

**`DEL` cannot prevent a late `PUT`.** For key groups with strict freshness invariants, consider:
- Source-issued monotonically increasing `sourceVersion`.
- Version floors/tombstones or generations at the cache sink.
- Atomic compare-and-put in Redis on the appropriate key/slot—never trust separate `GET`–`SET` pairs.
- Invalidation events carrying the origin version, rather than incrementing local counters by arrival order.
- Per-JVM Caffeine L1 invalidation/version checks as well.
- Redis failover may roll markers/entries back per replication; reconcile or fail closed if strong guarantees are needed.

Never treat a Redis distributed lock as a correctness guarantee: locks have TTLs/leases, and a paused worker can still write after its lock expires. Locks help curb stampedes, whereas version guards at the write sink actually stop stale refills.

## 19. Redis Cluster: A Prefix Does Not Give a Cluster-Wide Scan

Redis Cluster distributes keys across hash slots and primary nodes. Keep in mind:

- `SCAN` sent to a **specific node** normally scans only that node's keyspace.
- Cluster-aware clients/proxies may abstract some traversal, but never assume `SCAN 0` on a seed node covers all shards.
- Multi-key `UNLINK k1 k2 ...` in Cluster can fail with `CROSSSLOT` if keys span slots and the driver does not split commands; partition by slot/node or issue rate-limited single-key commands.
- Hash tags `{...}` control slot co-location in Redis Cluster; useful for single-slot atomic scripts, yet forcing every key of a tenant into one slot can create a hot shard.
- Resharding/failover mid-scan can shift key sets; reconcile/verify rather than claiming atomicity.
- Operator ACLs/namespaces must align across nodes and providers. Never use an admin identity just to scan faster.

### Example Bounded Hash Tag

```text
prod:catalog:{t9:product:42}:detail:vi
prod:catalog:{t9:product:42}:detail:en
prod:catalog:{t9:product:42}:version-floor
```

These keys can share a hash slot, enabling atomic per-product-42 operations as long as the key is not excessively hot. However, reverse indexes for millions of products or tenant-wide generation keys may require different topology choices; never pick a hash tag just for scanning convenience. Remember that **a prefix string is not a partition key guarantee**; hash slots follow Redis Cluster rules.

## 20. Caffeine L1 and Redis L2 Need Separate Runbooks

An application with 12 Spring instances:

```text
App A: Caffeine L1 v117
App B: Caffeine L1 v117
App C: Caffeine L1 v118
      |  |  |
      v  v  v
    Redis L2 v118
       |
    Database v118
```

If an operator runs `UNLINK` on Redis, A/B can still return v117 if allowed by TTL/`requiredVersion` policies. Deleting from Redis L2 does not automatically notify Caffeine L1:

- Use versioned invalidation events/broadcasts; Pub/Sub can drop messages if subscribers are offline.
- Use durable outbox/streams when replay is required, plus reconciliation on instance reconnect.
- Size L1 TTLs shorter than the contract or verify version floors when freshness is required.
- Track `l1_l2_version_gap` and `invalidation_lag` metrics.
- In critical cases, route sensitive requests to **bypass cache**/hit authority instead of wiping every L1 and hoping for sync.

**Operational condition:** If a runbook declares "cache purge succeeded," it must specify **which tier was purged** and what verified that remaining tiers are no longer serving expired data.

## 21. Estimate Cold-Cache Surge Before Deleting a Large Group

A cache serving **20,000 reads/second** with a **95%** valid hit rate before deletion:

\[
R_{\mathrm{origin,before}}
=20{,}000(1-0.95)=1{,}000\ \mathrm{reads/s}.
\]

If all keys are deleted and requests miss to the origin over a short window, origin read attempts **can surge up to 20,000 reads/s** (before retries, refreshes, and multi-query loads)—**20x** the previous 1,000/s.

If only a group representing **3% of traffic** is invalidated while other groups maintain their prior hit rate, a simplified model estimates initial maximum extra reads at roughly:

\[
R_{\mathrm{extra}}
=20{,}000 \times 0.03 \times 0.95
=570\ \mathrm{reads/s}.
\]

Total initial origin attempts are roughly **1,570/s** instead of 20,000/s, assuming remaining groups keep a 95% hit rate, one source read per request, no refresh/retry amplification, and no cascading misses across query dependencies.

| Metric | Before Deletion | Delete 3% Hot Traffic (Est.) | Delete 100% |
| --- | ---: | ---: | ---: |
| API read QPS | 20,000 | 20,000 | 20,000 |
| Effective cache hit | 95% | ~92.15% | ~0% while cold |
| Origin read attempts/s | 1,000 | ~1,570 | up to 20,000 |
| Relative to baseline | 1x | 1.57x | 20x |

### Cache Warm-Up Is Not Automatically Instantaneous

Not every deleted key is read immediately, so real impact depends on hot-key distribution and refill duration. With load coalescing, many misses collapse into fewer origin queries; with retries, origin attempts can exceed projections. When sizing, measure:
- `cache_valid_hit_rate` by namespace, tier, and time window.
- `misses_per_second`, `origin_load_started`, and `origin_load_coalesced`.
- DB/owner QPS, p95/p99, CPU/IO, connection pool wait.
- Size distribution and Redis `used_memory`/eviction after refill.

Never equate "deleting 3% of **keys**" with "deleting 3% of **requests**." A single hot key can carry the majority of traffic. Budgets must be based on **traffic-weighted impact**, not raw key counts.

## 22. Mitigate Stampedes and Cap Origin Load During Purge

A safe group-deletion plan can combine:

1. **Rolling invalidation:** delete small batches by approved rate/tenant/partition instead of wiping all hot keys at once.
2. **Per-key single-flight:** a hot miss triggers only one active loader within controlled bounds; across 12 JVMs, centralized origin protection is still needed.
3. **Bulkhead/concurrency cap:** cap concurrent connections/queries to the authoritative source.
4. **Timeout + bounded retries:** keep failure storms from multiplying origin call counters indefinitely.
5. **Jitter for refresh/expiry:** prevent aligned expiration across keys.
6. **Rate-limited prewarming:** prewarm only genuinely hot keys; avoid full-keyspace prewarms.
7. **Cache admission/capacity:** avoid admitting one-hit-wonder query keys that evict hot keys.
8. **Circuit breaker/backpressure:** pause or throttle purging when the origin crosses limits; endpoints can fail/defer if no valid stale fallback exists.

### Ordered Prewarming

```text
Before purge:
    Top 100 hot product detail keys identified.
    Source capacity = 2,000 reads/s, user traffic = 1,200 reads/s.
    Safe reserve for prewarm ≈ 200 reads/s after headroom.

Plan:
    Invalidate group A, prewarm top hot keys of A at ≤200/s.
    Verify source error/p99; if stable, proceed group B.
    Stop if owner p99 or DB CPU exceeds predefined threshold.
```

This is a capacity planning example, not a default rate. Never prewarm **revoked keys** or keys lacking valid data; each prewarm must query the right origin scope, check versions, and respect TTLs.

### When the Real Origin Is Unavailable

Deleting a cache set serving as a **valid stale fallback** during an outage can wipe out the API's degraded serving capability. During origin incidents, do not purge by reflex; assess:
- Are there negative/revoke signals from the origin requiring immediate eviction?
- Which entries remain **validly servable stale within hard deadlines**?
- Is the origin healthy enough to refill?
- For critical data, is fail-closed safer than serving stale?

Cache operations must never trade correctness for availability; equally, do not destroy still-valid copies just to "clean up" while the origin is down.

## 23. Accounts, Authentication, and Deletion Scope Permissions

In Redis, read permissions differ from delete permissions. A service using `GET` does not automatically need `DEL`/`UNLINK`, let alone `FLUSHDB`, `FLUSHALL`, or `+@all`.

| Identity | Purpose | Recommended Least Privilege |
| --- | --- | --- |
| Catalog reader | Read product/detail | GET/MGET on Catalog namespace |
| Catalog loader | Fill cache on miss | Read/write/TTL within assigned prefix |
| Catalog invalidator | Delete Catalog-owned keys | Scoped DEL/UNLINK and related metadata |
| Cache maintenance job | Approved batch operations | Read scan + bounded unlink on namespace |
| Redis administrator | Config/server maintenance | Separate admin role, audited/controlled mode |

**Redis ACL key patterns** can restrict namespaces, yet Redis does not inherently know whether "tenant t9 was approved for this operator." Tooling must validate tenant/owner/approval before invoking the Redis identity. If an account can write across all of Catalog, separate the operation plan, approval, audit, and network policy.

### Controlling Request Origins

- Authenticate operators/workloads over secure channels; never expose purge on public HTTP endpoints.
- Enforce AuthZ by tenant, namespace, and operation type with an audit trail.
- Prefer explicit allowlists over allowing callers to submit raw globs.
- Never log Redis passwords, tokens, private keys, or full keys containing PII.
- Enable TLS with server certificate/hostname verification for production Redis.
- Require two-person review for operations projected to delete hundreds of thousands of hot keys.
- Require an idempotency/audit ID and kill switch per operation.
- Test denied ACL and wrong-prefix behavior in test environments.

Never "fix `NOPERM`" by dropping a shared admin password into a purge script. Fix permissions to match ownership and exact needed commands.

## 24. Pre-Execution Runbook: Mandatory Preflight

Operators should never start with `SCAN` or `UNLINK`. Preflight checklist:

| Step | Action | Required Evidence |
| --- | --- | --- |
| 1 | Verify environment, cluster, endpoint, and certificate | Exact prod/staging target |
| 2 | Confirm data owner and reason | Traceable commit/event/ticket |
| 3 | Approve tenant, namespace, key version, prefix | Exact scope, no manually typed wildcards |
| 4 | Identify cache tiers and key classes | Caffeine/Redis/CDN, clear ownership |
| 5 | Inspect dependency mappings | Detail/list/search/derived views |
| 6 | Choose exact keys/index/generation/scan | Justification if not choosing lower-risk option |
| 7 | Dry-run with maxCandidates/bytes/time | Bounded estimate and confidence limits |
| 8 | Measure origin/Redis load baselines | DB p99, QPS, CPU, pool waits, memory |
| 9 | Define stop conditions | Error/latency/memory/origin QPS thresholds |
| 10 | Define verification and recovery methods | Owner, read-only evidence, rate-limited repair |

### Dry-Run Is Not a Promise of "Exact Total Keys"

Because `SCAN` takes no snapshot and key sets can mutate, a dry run is only an **estimate at observation time**. Report:

```text
Operation ID: purge-prod-catalog-t9-product42-001
Namespace: prod:catalog:v3:tenant:t9:product:42:
Dry run: true
Scanned keys observed: 5 (duplicates possible)
Estimated bytes: 20 KiB (sampled)
Expected incremental origin QPS: +60
Unknown: concurrent new keys, other tiers, dependent query caches
Approved max candidates: 100
Approved max wall time: 30s
Decision: eligible for staged operation
```

If scope cannot be bounded due to high key cardinality/expensive scanning, use a **protocol-backed generation cutover** or safer option rather than blind deletion.

## 25. Execution Runbook: Throttle, Observe, Controlled Stop

```mermaid
flowchart TD
    A[Approved purge plan] --> B[Canary / small first batch]
    B --> C{Guardrails healthy?}
    C -->|No| X[Pause / stop / incident review]
    C -->|Yes| D[Delete scoped next batch]
    D --> E[Collect metrics + audit]
    E --> F{More scope?}
    F -->|Yes| C
    F -->|No| G[Verify domain and tier state]
    G --> H[Close with partial/full report]
```

Recommended operating steps:

1. Open an audit record noting authorized principal/job and plan version.
2. Run a small canary: e.g., delete 5 keys inside the approved group; never test using real production names outside scope.
3. Verify valid origin responses, Redis latency, API p99, error rate, and pool utilization.
4. Acquire budget tokens before each `SCAN`/`UNLINK` batch; cap in-flight/pipeline size.
5. On post-send timeout, **do not assume deletion failed**; record unknown outcome and re-check or idempotently retry.
6. During Redis failover/reshard, pause per runbook; never assume cursor continuity semantics hold unchanged.
7. After each batch, inspect cold-cache QPS, memory eviction, and heap pressure.
8. When a stop condition trips, halt **the next batch**—do not reset progress or trigger a larger wipe.
9. Final summary records attempted/candidate/matched/removed/skipped/errors, tiers, remaining risks, and recovery owner.

### Stopping Does Not Mean Undo

`UNLINK` has no instant rollback button. Recovery requires **rate-limited reloading from the authoritative source** according to version/business policy. Never attempt to restore unverified old cache bytes, as they may no longer be valid after commit.

If a generation bumped, "rolling back generation" to `g17` is usually **unsafe**: `g17` can contain stale, revoked, or old-loader-written values. Recovery prefers advancing to a **new generation** or authoritative origin under an owner-approved plan.

## 26. Post-Delete Verification: "Key Not Found" Is Not Enough

A Redis key disappearing proves state **at one instant on one node/tier**, not end-to-end correctness across the system.

Verify across three layers:

**Layer 1 — Physical operation**

- `UNLINK/DEL` returned results; spot-check `GET`/`PTTL` on deleted keys.
- In Cluster, verify across relevant primary nodes, not just a seed node.
- For scans, record whether rounds completed/truncated and whether concurrent writers existed.
- If memory has not dropped after `UNLINK`, account for async reclaim/allocator behavior instead of deleting more.
- Audit ACL/scope to ensure no out-of-scope keys were touched.

**Layer 2 — Real read path**

- Issue probe requests through the Spring service and Caffeine L1 across multiple instances.
- Verify responses carry `sourceVersion`/business freshness meeting requirements.
- If CDN/browser caching exists, verify HTTP `Cache-Control`, purge, and revalidation behavior.
- Measure origin QPS, errors, and p99 during refill.
- For hot keys, confirm no stale refill occurred post-commit.

**Layer 3 — Business correctness**

- Unpublished products no longer appear on endpoints with immediate revocation contracts.
- Orders/prices/quotas are confirmed by the origin owner rather than cached hints.
- Zero cross-tenant data leakage.
- Event backlog and reconciliation lag return to normal.
- Compare cache vs. origin via **budget-bounded sampling** to avoid overloading DB during verification.

### When Is the Operation Complete?

Report distinct statuses:

```text
COMPLETED_PHYSICAL_SCOPE
    Full scan over defined scope; delete commands ACKed.

PARTIAL_EXECUTION
    Subset of keys deleted; remainder unexecuted/unknown.

LOGICALLY_INVALIDATED
    Readers switched generation/version per contract.

VERIFIED_READ_BEHAVIOR
    Tested read paths meet freshness/version/scope.

NOT_GUARANTEED
    Offline Caffeine L1, client browser caches,
    concurrent writers, incomplete cluster scans...
```

A technical report should state **evidence and boundaries** rather than simply writing "cache cleared 100%."

## 27. Metrics and Alerts Before, During, and After Purge

| Metric/Trace Field | Question |
| --- | --- |
| `cache_purge_operations_total{status}` | How many jobs started/completed/partial/failed? |
| `cache_purge_candidate_keys_total` | How many keys did SCAN return? |
| `cache_purge_removed_keys_total` | How many keys did Redis confirm deleted? |
| `cache_purge_rejected_scope_total` | How many out-of-namespace requests did the tool reject? |
| `cache_purge_scan_duration_seconds` | Are scans running abnormally long? |
| `cache_purge_batch_duration_seconds` | Is batch deletion slow? |
| `cache_purge_limited_total{reason}` | Which QPS/CPU/error budget triggered throttling? |
| `cache_purge_paused_total` | Did guardrails force a pause? |
| `redis_used_memory_bytes` | Did RAM change; are evictions rising? |
| `redis_command_latency_p99` | Is Redis tail latency spiking? |
| `redis_lazyfree_pending_objects` | Are many UNLINKed objects queued for reclaim? |
| `cache_valid_hit_ratio` | Did valid hits drop by namespace/tier? |
| `cache_origin_loads_total` | How many origin loads occurred post-purge? |
| `cache_origin_load_coalesced_total` | Did single-flight dampen the stampede? |
| `source_read_qps` / `db_cpu` | Is origin load exceeding budget? |
| `source_connection_wait_p99` | Is the DB connection pool bottlenecked? |
| `api_response_latency_p99` / `5xx_rate` | Are users impacted? |
| `cache_stale_refill_rejected_total` | Did version gates block old loaders? |
| `cache_invalidation_lag_seconds` | How long after commit did tiers learn the version? |
| `cache_l1_l2_version_gap` | Is Caffeine still lagging Redis? |
| `outbox_oldest_pending_age_seconds` | Is the event backlog growing? |

Names are **design suggestions**—not every metric comes built into Redis/Caffeine/Micrometer. For Redis and Caffeine, distinguish **physical hits** from **valid hits** under TTL, version, and business authorization rules.

### Never Hide Group Impact Behind an Aggregate Hit Ratio

Overall system hit rate might stay at 97% while a newly purged Catalog namespace suffers 90% misses and 3s DB p99. Drill down by namespace, environment, tier, endpoint class, and resource-group class (without exploding cardinality via raw keys).

Metric labels must never contain secrets, emails, unauthorized raw tenant/user IDs, or per-key/per-operation labels. Store forensic details in access-controlled audit logs with proper retention and redaction.

## 28. Test Pyramid: Unit, Integration, Load, and Failure Scenarios

A group-deletion test strategy should verify **scope accuracy** before speed.

| Test Level | Goal | Approach |
| --- | --- | --- |
| Unit key policy | Exact prefix, tenant/schema, delimiters | Fixtures with very similar namespaces |
| Unit plan validator | Allowlist, max keys, approval, environment | Fake plans, reject broad wildcards/scopes |
| Unit scan cursor | Empty batches, duplicates, cursor continuation | Fake SCAN returning multi-round lists |
| Unit version guard | Loader v117 puts after writer v118 | Controlled event ordering |
| Spring component | `@CacheEvict` and real `CacheManager` | AOP proxy, multiple cache names/key variants |
| Redis integration | `SCAN`/`UNLINK` and TTL semantics | Dedicated test Redis with multi-prefix keys |
| Redis Cluster integration | Routing, hash slots, node-by-node scan | Multi-primary Cluster test |
| DB/outbox integration | Invalidation only after COMMIT | Rollback/commit/crash recovery |
| Multi-JVM test | L1 invalidation, offline instance | Two Spring instances/Caffeine caches |
| Load/chaos | Purge under hot traffic | QPS cap, DB p99, failover, queue backpressure |

### Test 1 — Do Not Delete Adjacent Tenants Sharing Similar Prefixes

```text
Initial:
  prod:catalog:v3:tenant:t9:product:42:locale:vi
  prod:catalog:v3:tenant:t9:product:420:locale:vi
  prod:catalog:v3:tenant:t90:product:42:locale:vi
  prod:catalog:v3:tenant:t9:list:category:desk:page:1
  prod:pricing:v2:tenant:t9:quote:q1

Approved prefix:
  prod:catalog:v3:tenant:t9:product:42:

After scoped purge:
  product:42:locale:vi => absent
  product:420:*       => unchanged
  tenant:t90:*        => unchanged
  tenant:t9:list:*    => unchanged
  pricing:*           => unchanged
```

This test is mandatory for any dynamic prefix builder. Do not merely assert "at least one key deleted"; assert **every out-of-scope key remains untouched**.

### Test 2 — SCAN Returns Duplicates or Empty Batches

Fake SCAN:

```text
cursor=0  => next=12, keys=[A, B, B]
cursor=12 => next=25, keys=[]
cursor=25 => next=0,  keys=[C]
```

Expectations:
- Do not stop on empty batches when cursor is not yet `0`.
- Delete A/B/C within scope; handle duplicate B idempotently.
- `candidateKeysObserved` may differ from `distinctKeysRemoved`.
- If `maxCandidates` is reached before cursor returns to 0, report `PARTIAL_EXECUTION`.
- Metrics calculation does not divide by zero when zero keys match.

### Test 3 — Origin Rollback Must Not Emit Spurious Invalidation

```text
BEGIN UPDATE product v118
  write pending...
ROLLBACK

Expected:
  Source remains v117.
  No committed outbox event for v118.
  Redis/Caffeine are not purged merely because a transaction started.
```

Use real test transactions or controllable fake transaction boundaries. If the application invalidates before commit, the test should catch that a cold miss could load v117 and leave bad data after commit.

### Test 4 — Deleted, Then Reader Puts Late

```text
Reader A GET miss → source loads v117.
Pause reader A before SET.
Writer COMMIT v118 + invalidate/bump floor.
Resume reader A → try SET v117.
Expected: version sink rejects v117.
```

Use `CountDownLatch`/manual executors instead of `Thread.sleep` to control ordering. With Redis, test atomic sink guards under Cluster/hash slots and potential failover. A local in-memory map unit test **does not prove** cluster-wide safety.

## 29. Failure Matrix for Group Deletion

| Scenario | Common Mistake | PASS Behavior |
| --- | --- | --- |
| Raw prefix `prod:*` entered | Overly broad wipe | Reject before scanning |
| Wrong tenant `t90` | Pattern matches t9/t90 | Leave out-of-scope tenant keys untouched |
| Redis ACL allows GET only | Tool tries UNLINK as reader | Record `NOPERM`, do not escalate to admin |
| Scan returns duplicate key | Incorrect deletion count | Idempotent; report attempts vs. removed |
| Empty scan batch, cursor ≠ 0 | Stops early | Continue scanning |
| Scan hits newly created keys | Claims "100% clean" | Report concurrent-mutation limitations |
| SCAN `maxCandidates` hit | Raises quota endlessly | Stop and return partial status |
| UNLINK times out missing ACK | Retries assuming not deleted | Recheck/retry idempotently, record unknown |
| Redis Cluster 3 masters | Scans one node only | Node-aware traversal, partial reporting |
| Multi-key UNLINK CROSSSLOT | Batch mixes slots | Split by slot/node or single-key |
| Redis failover mid-purge | Loses cursor/state | Stop/reconcile per runbook |
| Redis UNLINK large collection | Expects immediate RAM drop | Monitor `lazyfree` pending and memory |
| Caffeine L1 misses invalidation | Redis deleted, GET still stale | L1 fan-out/reconcile/version guard |
| CDN still holds response | Deletes Redis only | Handle HTTP caching separately per contract |
| Origin rollback | Pre-commit cache delete | No invalidation without committed event |
| Duplicate outbox event | Repeated deletion/reloads | Idempotent handler by `sourceVersion` |
| Loader v117 puts after v118 | Stale refill | CAS/generation rejects |
| SCAN 1M keys at peak | Redis/origin p99 spikes | Stop condition, reduce batch/switch strategy |
| Cache purged during origin outage | Destroys stale fallback | Only delete with policy/evidence; fail/defer |
| Key contains PII | Logs raw keys in runbook | Redaction and audit access controls |
| Prefix group too large | Cold-cache surge | Quota plan, staged rollout/prewarm |
| Reverse index misses member | Some projections stay stale | Reconciliation and generation/TTL fallback |
| Generation rolled back after failover | Old `g17` reactivates | Reliable markers, reconcile/fail closed |
| Old plan reused after key v4 deploy | Wrong/missed deletions | Plan expiration, owner/schema revalidation |
| Batch executor stops halfway | Reports COMPLETED | Report partial + resume/recovery |

Not every scenario above can be tested at the unit level. Redis Cluster failover, multi-service outbox, and CDN require integration/chaos tests in an isolated environment matching real topology, permissions, and data classification.

## 30. Practice Exercise: Purge One Catalog Group Without Freezing the System

An e-commerce platform includes:

- **12 Spring instances**, each JVM with Caffeine L1.
- Shared Redis L2 for **Catalog**, **Pricing**, **Order Projection**, and some operational metadata.
- Separate PostgreSQL Catalog, Pricing, and Inventory sources with distinct ownership.
- A CDN caching public product pages.
- Read traffic = **20,000 requests/s**, valid hit rate across the full read path = **95%**.
- Catalog source only has **800 reads/s** of headroom for additional load before p99 breaches SLO.
- Product 42 of tenant `t9` updates its title; event `ProductChanged(version=118)` is written to the outbox in the same transaction.
- Group `product:42` accounts for 3% of traffic; detail has 5 locale variants.
- 3,000 list/search keys may depend on product 42; some rely on a reverse index not guaranteed atomic.
- An operator proposes `FLUSHALL` or `@CacheEvict(allEntries=true)` because it is "fast."
- An old loader v117 already read the database before commit but has not yet written Redis.
- Redis Cluster has **3 primary shards**, and one JVM is currently offline missing Pub/Sub.
- Origin latency temporarily rises during an ongoing sale.

**Tasks:**

1. Explain why `FLUSHALL` is wrong when the cluster holds Pricing/Order/operational metadata.
2. Name **three key types** potentially affected: detail, list/search dependencies, and HTTP layers if cached.
3. Design a cache key prefix with tenant/schema/delimiter so product 42 never matches product 420.
4. For the 5 known locale keys, choose exact-key `UNLINK` or `SCAN`, and explain why.
5. For the 3,000 partially unknown query keys, compare reverse index, quota-bounded `SCAN`, and generation bump.
6. Why can an incomplete reverse index leave stale projections behind?
7. Compute origin reads/s before purge at a 95% valid hit rate.
8. Compute maximum origin attempts/s in a full cold-cache model; compare with baseline.
9. For the 3% traffic group, estimate initial incremental origin QPS assuming other groups stay constant.
10. Check whether that number fits within the 800 reads/s headroom; what conditions are needed to validate in practice?
11. Design a preflight/dry-run report with `operationId`, owner, prefix, `maxCandidates`, `maxDuration`, expected origin impact, and stop conditions.
12. If using `SCAN`, explain why `COUNT 200` does not guarantee 200 keys per batch.
13. A `SCAN` on the first primary shard completes. What does that prove, and what does it not prove?
14. For a multi-key `UNLINK` batch, explain `CROSSSLOT` and splitting strategies.
15. When origin commits v118 while loader v117 writes late, propose version floor/generation/CAS and concrete tests.
16. When the Redis key is gone but Caffeine L1 on an offline JVM holds v117, how can `GET` return wrong results?
17. If the operation stops after 40% of keys, what status must be reported and can it be "rolled back" directly?
18. During an origin outage when caches serve valid public stale data, why shouldn't you bulk-purge immediately?
19. If a product is unpublished with an immediate-revocation requirement, what check must be enforced at the authoritative owner or read boundary?
20. Design pre/post-purge metrics: hit ratio by namespace, origin QPS, source p99, Redis latency, lazyfree pending, invalidation lag, and stale refill rejects.
21. Classify which checks belong in unit/component/integration/chaos tests.
22. Draft a runbook for 5-key canary → staged batches → verification → partial/complete report.

### Quantitative Solution Hints

\[
R_{\mathrm{before}}=20{,}000(1-0.95)
=1{,}000\ \mathrm{reads/s}.
\]

In the model where all requests temporarily miss:

\[
R_{\mathrm{full\ cold}}\approx20{,}000\ \mathrm{reads/s},
\]

which is 20x baseline, **before counting retries or multiple SQL queries per request**.

For the 3% traffic group (assuming a 95% hit rate for that group):

\[
R_{\mathrm{incremental}}
=20{,}000 \times0.03\times0.95
=570\ \mathrm{reads/s}.
\]

The 570/s figure is **below** the 800/s headroom under the simplified model, yet it is **not a guarantee of safety**: dependent query groups may affect a larger share of traffic; misses may refresh concurrently; prewarming and cache/JVM tiers can add extra load; if a single miss executes multiple SQL statements, real load can exceed headroom. You still need canarying, origin concurrency caps, timeouts, and stop conditions.

**Correctness hints:** exact-key eviction for the 5 detail variants; handle list/search dependencies via proven mappings or appropriate generations; post-commit/outbox events; per-key version guards; Caffeine fan-out/reconciliation; never touch unrelated Pricing/Order/operational metadata.

## 31. Pre-Flight Checklist for Production Cache Deletion

- [ ] Clear business reason, origin owner, and change/incident ticket.
- [ ] Correct environment, Redis Cluster, node/proxy, namespace, and schema verified.
- [ ] Never use `FLUSHALL`/`FLUSHDB` as a routine cache-deletion operation.
- [ ] Prefix/group allowlisted with authenticated tenant scope; no raw caller wildcards.
- [ ] Key delimiters verified so product42/product420 and t9/t90 never collide.
- [ ] Exact known keys deleted directly before considering scanning.
- [ ] List/search/query dependencies outside the product-detail prefix accounted for.
- [ ] Choice among exact keys, reverse index, generation, or `SCAN` justified.
- [ ] If using reverse indexes, reconciliation exists for missing/stale members.
- [ ] If using generations, all readers honor the new generation threshold and old keys have TTL cleanup.
- [ ] Blast radius calculated by **traffic QPS/bytes**, not key count alone.
- [ ] Dry-run report, `maxKeys`, batch size, max duration, and estimated origin surge prepared.
- [ ] Operator authenticated/authorized and Redis ACL scoped strictly to assigned namespace.
- [ ] Redis TLS/host verification and secrets policy enforced; no shared admin credentials.
- [ ] Never run `KEYS *` on large keyspaces; `SCAN` understood as non-consistent cursor iteration.
- [ ] Empty batches with non-zero cursors do not terminate the job prematurely.
- [ ] Duplicate keys, concurrent writers, partial scans, and keyspace mutations accounted for.
- [ ] Redis Cluster node traversal/hash slot handling implemented and tested.
- [ ] `UNLINK` not mistaken for instantaneous physical memory reclamation.
- [ ] Each batch bounded by QPS cap, concurrency cap, timeout, and retry budget.
- [ ] Canary, stop conditions, and kill switch configured if origin p99/5xx rises.
- [ ] Impact of deleting valid stale fallbacks during an origin outage evaluated.
- [ ] Deleting Redis L2 not assumed to clear Caffeine L1/CDN.
- [ ] Caffeine fan-out/reconnect/reconciliation backed by version guards/TTLs.
- [ ] Invalidations emitted after commit or via reliable outbox when needed.
- [ ] Tombstones/`sourceVersion`/generation/CAS protect against stale refills after `DEL`.
- [ ] Redis failover/replica lag cannot downgrade `minimumVersion` on strict reads.
- [ ] Cached stock/price/roles never trusted to authorize critical commands.
- [ ] Mid-run stops reported as `PARTIAL` with idempotent recovery/retry.
- [ ] Final report states tier/scope/removed/remaining/unknown and verification limits.
- [ ] Dashboards track valid hits, origin loads, QPS/p99, Redis memory, outbox/invalidation lag.
- [ ] Logs/metrics omit tokens, raw PII, and per-key high-cardinality labels.
- [ ] Tests for wrong prefix/tenant, `SCAN` duplicates, Cluster, permission denied, concurrency, and recovery pass.
- [ ] Designated owner monitors post-purge and holds a controlled stop/refill plan.

## Conclusion

**Deleting by key group is not merely replacing `FLUSHALL` with `SCAN`; it is designing scope, ownership, and operational safety starting from the cache key itself.** In DATA_CACHING across Caffeine, Redis, and Spring Cache, prefer exact-key or known dependency-group deletion, use generation switching when logically cutting over a large namespace, and reserve quota-bounded `SCAN + UNLINK` batches for when scanning is truly unavoidable. Redis `DEL` neither clears Caffeine/CDN nor prevents old loaders from writing stale values back; combine post-commit events, outboxes, `sourceVersion`/generation guards, and reconciliation. Before running in production, prepare preflight checks, dry runs, traffic-weighted blast radius estimates, canaries, throttling, and stop conditions; afterward, verify every tier and business freshness rather than staring only at deleted key counts. **The ultimate goal is to invalidate only the data that actually changed at minimal cost without causing outages or breaking correctness.**
