# Building Cache-Aside with Stampede Protection and Negative Caching

This hands-on exercise builds a product-reading service using the cache-aside pattern: read Redis first, and on a miss load from the source of truth and populate the cache. You will add a coordination mechanism when multiple requests miss concurrently and temporarily cache "not found" results to avoid repeating unnecessary source queries.

The goal is not merely seeing a cache hit. The program must distinguish a non-existent product from a database error, bound wait times, prevent a worker whose lease expired from overwriting a newer worker's result, and state consistency limitations relative to the data source.

Examples use Redis 7.2, Java 17, Jedis 5.1, and JSON as the baseline. Run on a controllable Redis and test data source, inside the exercise's dedicated namespace.

## 1. Acceptance Requirements

The service must satisfy:

1. Cache hits do not call the product source.
2. Concurrent requests missing the same key coordinate to reduce duplicate loads.
3. The coordination mechanism works across two application instances in the non-error case, not just within a local Map.
4. Valid non-existence is cached using an explicit state.
5. Source errors, timeouts, or access denials are not cached as "not found".
6. The fill lock has an expiration and owner token; an old worker does not delete a new worker's lock.
7. A worker that lost its fill lease cannot publish results to cache through the protected publish path.
8. Requests and retries/waits have finite deadlines.
9. Behavior when data is created/updated while stale cache entries remain is tested.

The baseline exercise uses cache with contractually acceptable staleness. It does not yet promise immediate consistency between the database and Redis or strictly a single source call under every failure model.

## 2. Stampede and Negative Caching Solve Two Different Problems

### Stampede

When a hot key misses or expires, many requests hit the source concurrently:

```text
100 requests -> Redis miss on same key
100 requests -> database/API concurrently loads one product
```

A single expiration can cause much higher source load than a warm cache state.

### Negative caching

A non-existent ID may be queried repeatedly. If every miss hits the database and stores nothing, the same ID continues causing wasted queries.

Negative caching stores an absent outcome with a short expiration. It does not replace rate limiting for many distinct random IDs and does not fix a failing data source.

TTL jitter reduces many keys expiring at the same instant, yet does not prevent many requests from piling onto a single key that just missed. An additional coordination mechanism is required.

## 3. Finalizing the Cache Contract Before Implementation

An illustrative configuration:

| Attribute | Exercise Value / Behavior |
|---|---|
| Source of truth | ProductSource can return found data, not found, or error |
| Positive value | Random TTL from 60 to 75 seconds |
| Negative value | Random TTL from 3 to 5 seconds |
| Fill lease | 3 seconds |
| Source budget | At most 1 second and not exceeding remaining deadline |
| Request budget | For example 2 seconds, must align with downstream layer timeouts |
| Waiter | Polls with sleep interval/jitter and deadline, no busy spin |
| Redis error | Baseline returns categorized error; does not fall back to source unboundedly |

These are practice values for easy observation, not a universal production configuration.

Entry TTL is measured from publish time. Business staleness bounds also depend on the race between loading and source updates; do not assume a five-second TTL entry means every database change is always visible within exactly five seconds.

Check end-user authorization before returning data according to the service's security model. If results vary by tenant, locale, or visibility scope, keys and contracts must distinguish those factors.

## 4. Separating Data Keys from Coordination Keys

Example:

```text
cache:{tenant-42|product-815}:value:v1
cache:{tenant-42|product-815}:fill-lock:v1
```

The data key holds a JSON envelope. The fill-lock key holds a random token per fill attempt.

Sharing a hash tag puts both keys in the same slot, supporting multi-key publish/unlock scripts in Redis Cluster. The key builder must normalize or restrict tenant/product IDs so input cannot break delimiters or hash tags.

Do not temporarily write ABSENT into the data key to indicate loading is in progress. Waiters could mistake that for a non-existent product before the source responds.

Do not put passwords, access tokens, or secret data into key names. Namespaces and versions must be managed alongside serializers.

## 5. Using an Envelope for Positive and Negative Results

Positive data example:

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "product": {
    "id": "815",
    "displayName": "Compact keyboard",
    "version": 7
  }
}
```

Negative data example:

```json
{
  "schemaVersion": 1,
  "state": "ABSENT",
  "product": null
}
```

The reader must validate:

- Supported schema version.
- State belongs to the defined set.
- FOUND has a valid product matching the ID/tenant scope.
- ABSENT does not carry a contradictory payload.

A non-existent key is a cache miss. A key existing with ABSENT is a negative hit. Undecodable JSON is a cache data error, not automatically a non-existent product.

Java representation:

```java
public record ProductView(String id, String displayName, long version) {
}

public record CacheEntry(
        int schemaVersion,
        String state,
        ProductView product) {

    public static CacheEntry found(ProductView product) {
        return new CacheEntry(1, "FOUND", product);
    }

    public static CacheEntry absent() {
        return new CacheEntry(1, "ABSENT", null);
    }
}
```

ObjectMapper/serializer must be configured explicitly. Generic types or class names do not automatically create a version-compatible JSON contract.

## 6. Overall Algorithm

```text
Read cache
    if FOUND: return product
    if ABSENT: return not-found result
    if miss:
        try acquiring fill-lock with unique token and finite lease

If lock not acquired:
    wait briefly with jitter within deadline
    read cache again
    continue within limits

If lock acquired:
    read cache again
    if entry already present: use that entry
    if still miss:
        load source within budget and concurrency limit
        build FOUND or ABSENT from valid result
        publish if still holding matching token
        return result per publish status
    clean up lock via compare-and-delete in cleanup path
```

Double-checking after acquiring the lock is necessary: another request may have just published between the initial miss and when you obtained the lease.

Do not hold a Jedis borrowed from the pool across the entire database call or sleep wait. Each Redis operation should have a short resource scope unless per-connection state is genuinely required.

## 7. Acquiring the Lock with One Command Using NX and Expiration

With Jedis:

```java
import java.util.UUID;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

String token = UUID.randomUUID().toString();
boolean acquired;
try (Jedis jedis = pool.getResource()) {
    String reply = jedis.set(
            lockKey,
            token,
            SetParams.setParams().nx().px(3000));
    acquired = "OK".equals(reply);
}
```

NX and PX must be in the same atomic operation. If SETNX is followed by EXPIRE in two commands, the process can crash after creating the lock without attaching an expiration.

The token must be unique per ownership attempt. A fixed instance name is insufficient to distinguish lease generations from the same instance.

A lease does not automatically stop a loader that paused and woke back up. After the lock expires, a new loader can take ownership while the old loader is still working. Therefore, publish and unlock must verify the token on the Redis side.

## 8. Publishing Only While Still the Owner

The script receives:

```text
KEYS[1]: fill-lock
KEYS[2]: data key
ARGV[1]: owner token
ARGV[2]: encoded/validated JSON
ARGV[3]: data TTL in milliseconds
```

```lua
local ttl = tonumber(ARGV[3])
if ttl == nil
    or ttl < 1
    or ttl > 120000
    or ttl ~= math.floor(ttl) then
    return redis.error_reply('INVALID_CACHE_TTL')
end

if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0
end

redis.call('SET', KEYS[2], ARGV[2],
           'PX', string.format('%.0f', ttl))
redis.call('DEL', KEYS[1])
return 1
```

Returning 1 means the script took the contracted publish branch; returning 0 means the token no longer matched and the worker could not write data through this branch.

The two-minute TTL limit is a fixture constraint to catch invalid values, not a Redis limit. The payload must still be validated for schema and size by Java before calling.

The script executes atomically relative to other clients within Redis's scope, but has no general rollback for all runtime errors. Credentials, key types, and command permissions must be tested. Nor does it cover an external database transaction.

## 9. Unlocking via Compare-and-Delete

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Do not call unconditional DEL on the lock in `finally`.

Scenario to avoid:

```text
A acquires token A
A pauses until lease expires
B acquires token B
A wakes up and runs DEL lock
B loses its lock even though B is the valid owner
```

Compare-and-delete prevents A from deleting token B. A successful publish already deleted A's lock, so subsequent cleanup returning 0 is normal.

If Redis cleanup fails, record appropriate metrics/logs and rely on the finite lease for recovery; do not mask the primary source error with an unhandled cleanup exception. Do not treat a cleanup failure as data being ABSENT.

## 10. Java Service Skeleton to Implement

A logical skeleton using helper abstractions defined for the exercise:

```java
Optional<ProductView> find(ProductKey key, Deadline deadline) {
    while (deadline.hasTimeLeft()) {
        Optional<CacheEntry> cached = entries.readAndValidate(key);
        if (cached.isPresent()) {
            return decodeLookupResult(cached.get());
        }

        String token = UUID.randomUUID().toString();
        if (!locks.tryAcquire(key.lockKey(), token, leaseMillis)) {
            waits.pauseWithinDeadlineWithJitter(deadline);
            continue;
        }

        try {
            cached = entries.readAndValidate(key);
            if (cached.isPresent()) {
                return decodeLookupResult(cached.get());
            }

            Optional<ProductView> loaded = source.findWithinBudget(
                    key.tenant(), key.productId(),
                    deadline.remainingCappedAt(sourceBudget));

            CacheEntry entry = loaded
                    .map(CacheEntry::found)
                    .orElseGet(CacheEntry::absent);
            String json = codec.encodeAndValidate(entry);
            long ttlMillis = ttlPolicy.choose(entry);

            boolean published = locks.publishIfOwner(
                    key, token, json, ttlMillis);
            if (published) {
                return loaded;
            }
            // Lease lost: re-read within deadline, do not late-publish.
        } finally {
            locks.releaseIfOwnerWithObservedCleanup(key.lockKey(), token);
        }
    }
    throw new CacheLoadDeadlineExceededException();
}
```

This is skeleton code, not built-in Redis/Spring APIs. Learners must implement the helpers and define errors, budgets, metrics, serializers, and pool lifecycle.

`findWithinBudget` must actually enforce timeout and load bounds at the source, not merely accept a Duration and ignore it. A caller-side timeout does not necessarily cancel underlying work immediately.

In a synchronous service, waiting on a bounded waiter can block a thread per the chosen model. Do not drop `Thread.sleep` into a reactive thread's event loop. A reactive version must compose publishers and delay using appropriate non-blocking APIs.

## 11. Negative Caching Only from Valid Absent Outcomes

Policy table:

| Source Outcome | Write to Cache? |
|---|---|
| Valid ProductView present | FOUND with positive TTL |
| Source returns not found per contract | ABSENT with short negative TTL |
| Database timeout | Do not write ABSENT |
| HTTP 5xx or connection loss | Do not write ABSENT |
| Source auth/authorization error | Do not turn into not found |
| Source payload fails schema check | Report error per policy, do not fake absence |

Multiple requests for a genuinely non-existent ID will hit the negative cache for a few seconds. However, many distinct random IDs can still cause many misses and many separate locks. Rate limits, ID validation, or service-wide source protection are needed if that is a realistic pattern.

If non-existence depends on the viewer, keys and security design must match. A shared negative entry must not unintentionally leak or hide data across different user scopes.

## 12. Stampede Protection Does Not Mean Only One Loader Under Every Failure

In the non-error case where the loader finishes within the lease, one key miss can require only one source call while waiters use the published result.

If A pauses past its lease, B can acquire ownership and call the source. Two source calls can overlap. The token limits wrong-generation publishing/unlocking; it does not automatically cancel old work or prove only one external side effect occurred outside Redis.

If the source is an expensive read, overall concurrency limits are still necessary. If the source also has side effects, separate idempotency and business boundaries are required.

The lease should have headroom over valid load/encode/publish duration, yet not be so long that a dead loader makes all requests wait beyond SLO. Tests must cover both normal execution and lease loss.

## 13. Source Updates and Invalidation Still Have a Race

When a product is updated or created, one option is to evict the entry after the source transaction commits. This forces the next read to reload, including clearing a negative entry when an ID was just created.

However, there is a race:

```text
A is loading stale data or a not-found result
B commits new data and evicts the cache
A publishes the result it read earlier
```

A can still hold the valid fill token, so the publish script does not prevent races with the database. The token coordinates loaders under that lock; it is not a version from the source of truth.

The baseline exercise must clearly state acceptable staleness. An advanced exercise can add versions/generations, ordered invalidation workflows, and durable reconciliation. Even then, both database commit boundaries and invalidation emission must be tested; do not claim all races vanish just by adding a version number into JSON.

A negative entry with up to five seconds TTL from write time can still be populated after a source update in the race above. Evaluating business staleness must account for both the load window and invalidation policy.

## 14. Practice A: Normal Cache Hit and Miss

Prepare a controllable ProductSource with a query counter and fixed data.

1. Pick a fresh product key fixture.
2. Source has ProductView version 1.
3. Call the service once, verify it returns the right view and source call count equals 1.
4. Call multiple more times before TTL expires; source call count does not increase.
5. Read Redis to verify FOUND JSON, TTL, and that the lock is released in the final state.

Do not use a mock source that fakes cache hits instead of Redis in the integration exercise. Real clients, serializers, and scripts must be used to verify the storage path.

## 15. Practice B: Concurrent Misses Across Two Instances

Run two service instances with separate Java resources sharing the same Redis and source fixture.

Procedure:

1. Ensure the data and lock keys for the run do not exist yet.
2. Use a start gate to fire a finite batch of requests, for example 50 requests on each instance.
3. Make the source slow by a controlled amount smaller than the budget/lease.
4. Wait for all requests within the deadline.
5. Verify correct data, no unbounded queue, and source call count matching the non-error case.

In a non-error fixture where the lease does not expire and all waiters have sufficient deadline, the target can be a single source load for the key. State those conditions explicitly when evaluating the count.

A local ConcurrentHashMap single-flight inside one instance does not prove cross-instance coordination. It can be an added optimization layer to reduce local Redis polling, but does not replace a multi-logical-process test.

## 16. Practice C: Negative Caching and Creation

With a non-existent ID:

1. Call the first time; source returns valid absence.
2. Verify ABSENT JSON and short TTL.
3. Call repeatedly within TTL; do not repeatedly hit the source per contract.
4. Poll with a deadline until the entry expires, then verify the source can be loaded again.

Then test product creation:

```text
ABSENT already exists
commit new product in source
evict data key per workflow
read again -> can see new FOUND when no load/update race occurs
```

Add a case deliberately orchestrating the race from the previous section to expose the baseline version's limitation. Do not test only the favorable ordering and conclude creation is always visible immediately.

## 17. Practice D: Source Errors Do Not Poison the Negative Cache

Trigger source failures one by one:

- Timeout.
- Connection error.
- Business error other than "not found".
- Invalid payload.

For each case, verify:

1. The service does not return a fake not-found result.
2. The data key does not contain ABSENT from that error.
3. The lock is cleaned up by token or expires per the chosen deadline.
4. The error is observed in the right category.
5. Retrying after the source recovers can produce a valid FOUND.

Do not write `catch (Exception) { return Optional.empty(); }` in the source adapter. That makes the negative cache hold system failures as business data.

## 18. Practice E: Old Owner Loses Lease

Use a fixture coordination point between load and publish:

```text
A acquires token A, finishes loading, then pauses
lease A expires
B acquires token B, loads, and publishes new version
A resumes and tries to publish with token A
```

Expectations:

- A's publish must not overwrite data through the protected script.
- A's cleanup must not delete the lock belonging to token B if B still holds it.
- Data published by B remains intact per fixture state.
- A re-reads or terminates at deadline; no infinite loop.

This tests lease-generation publish/unlock. It is not proof that the source is only called once across arbitrary pauses or failovers.

## 19. Practice F: Redis Errors and Indeterminate Outcomes

Inject failures at specific points:

| Failure Point | What to Check |
|---|---|
| GET cache | Does not fall back unboundedly and overwhelm source |
| SET lock | Does not treat timeout as guaranteed lock absence |
| Publish | May need re-read/reconciliation since reply was lost after write |
| Unlock | Does not delete another token; cleanup errors have metrics |
| Connection loss after source load | Request has deadline and does not turn error into ABSENT |

The baseline version can return categorized errors when Redis is unavailable. If adding direct source fallback, concurrency/rate limits and explicit policies are required. A Redis outage must not automatically shift all traffic for every key to the database without protection.

Lock/publish operations use scripts or meaningful conditions. Do not retry the whole workflow in a catch-all loop that repeatedly calls the source without bounds.

## 20. Metrics and Acceptance Checklist

Track:

- Positive hits, negative hits, and misses.
- Lock acquired, lock contended, and lost publish ownership.
- Waiting callers, wait duration, and deadline exceeded.
- Source calls, source latency, and result types.
- Cache decode, publish, and cleanup errors.
- Global source concurrency, not just loaders per single key.

Metric labels must be bounded; specific keys/operation IDs belong in logs/traces with sensitive data filtered.

| Criterion | Required Evidence |
|---|---|
| Proper cache-aside | Hits skip source, misses create valid envelope |
| Scoped stampede protection | Non-error two-instance case bounds source loads as designed |
| Meaningful negative caching | Only valid absence creates ABSENT |
| Explicit TTLs | Positive/negative within chosen ranges, no eternal negative entries |
| Safe lease ownership | Old token cannot publish or delete new lock |
| Bounded resources | Waits, source, and pool have deadlines/limits |
| Categorized failures | Timeouts, source errors, and decode errors are not faked as not found |
| Consistency stated accurately | Creation/update test and explanation of uneliminated races |
| Scoped cleanup | Only owned fixture keys cleaned up, no shared namespace deletion |

Cache-aside with coordinated loading and negative caching protects the source during repeated misses or spikes. The value of the exercise lies in keeping every state, deadline, and consistency boundary clear so load optimization does not become wrong data or masked system failures.