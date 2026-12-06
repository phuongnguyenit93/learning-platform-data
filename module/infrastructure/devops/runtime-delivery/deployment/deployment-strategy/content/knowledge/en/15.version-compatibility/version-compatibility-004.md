# Handling Cache Format Changes, Cache Keys, and Data Expiration

> **Chapter:** Version Compatibility  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practicing traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish application version, cache value format version, and cache key version.
2. Identify failures when old and new Pod versions concurrently read and write to a shared cache namespace.
3. Design cache keys with sufficient namespace, tenant, scope, and dimensions to prevent collisions or data leaks.
4. Select a format transition strategy: compatible readers, dual-read, controlled dual-write, new namespace, or cold-cache migration.
5. Determine TTL, max staleness, eviction, and safe timing to remove old formats and keys.
6. Plan invalidation, rollback, and cache stampede mitigation during rollout.
7. Test cache compatibility across Rolling Update, Blue-Green, and Canary deployments.

## 1. Why Can Cache Changes Break a Rollout?

Caches are often treated as temporary data, yet many systems rely on them to reduce database load, store sessions, hold computed results, prevent duplicates, or synchronize state across services. When an application changes value serialization, object structure, cache keys, or TTL, old and new versions may no longer understand the same data.

For example, a catalog API currently stores values as:

`catalog:product:42` → JSON with `id`, `name`, `price_cents`.

The new version changes this to:

`catalog:product:42` → JSON with `product_id`, `title`, `price`, `currency`.

During a Rolling Update, old and new Pods can read and write that same key concurrently. New Pods write the new structure; old Pods still attempt to read `name` and `price_cents`. Consequences can include:

- Deserialization errors or null values.
- Price units being misinterpreted.
- Cache entries being overwritten back and forth between formats.
- One version continuously missing the cache because keys changed.
- Invalidation failing to delete old keys.
- Stale data outliving the rollback window.
- Simultaneous cache misses overloading the database.

**The cache is a contract between running versions.** You must examine all three parts simultaneously: key, value format, and expiration policy. Changing the serializer without changing the key namespace lets two versions overwrite each other's data; changing the key without accounting for TTL leaves old data around longer than expected.

## 2. Distinguishing Three Types of Versions

### 2.1. Application Version

The application version identifies the running binary/image or release, such as `catalog-api:v2.8.0`. It changes whenever code or dependencies are released.

Application version alone does not tell you which format a cache value uses. Two different application versions can read the same cache schema; one application version can also support multiple schemas.

### 2.2. Cache Key Version

Key version is a namespace or prefix used to separate groups of keys with different semantics.

Example:

`catalog:v1:product:42`  
`catalog:v2:product:42`

Key versioning isolates old and new entries when key structure, meaning, or dimensions change. It prevents new code from misreading old values if value formats are incompatible.

### 2.3. Cache Value Schema Version

Value schema version describes the structure of data serialized inside an entry.

Example:

```json
{
  "schema_version": 2,
  "product_id": "42",
  "title": "Keyboard",
  "price": {
    "amount_minor": 1250000,
    "currency": "VND"
  }
}
```

The schema version can live in the payload, an envelope, or separate metadata. It tells the reader how to decode the data. However, a schema marker does not create compatibility on its own; code must still implement the corresponding decoders.

### 2.4. Why Manage Them Separately?

| Version Type | When Does It Change? | Question to Answer |
|---|---|---|
| Application version | Code/image is released | Which instance is running which code? |
| Cache key version | Key namespace or meaning changes | Are two versions writing to the same key? |
| Cache value schema version | Value structure/data type changes | Can readers decode the current payload? |

A release can keep the same key version while bumping the value schema if readers are backward-compatible and overwrites are safe. Conversely, you may need to bump the key version even when the JSON schema barely changes—for example, when key semantics add currency or tenant scope.

## 3. Designing Stable and Safe Cache Keys

### 3.1. Keys Must Include All Dimensions Affecting Output

A cache key must represent every input that can alter the result. For catalog data, dimensions may include:

- Tenant or organization.
- Product ID.
- Locale/language.
- Currency.
- Region or market.
- User permission/visibility scope if output depends on permissions.
- API/query version if semantics change.
- Feature variant if output depends on a feature flag.

Example key missing tenant:

`product:42`

If product IDs are unique only within a tenant, this key can serve tenant A's data to tenant B. A more complete key:

`catalog:v2:tenant:acme:product:42:locale:vi-VN:currency:VND`

Do not dump arbitrary query strings into a key without canonicalization. Different query parameter ordering can create multiple keys for the same result; conversely, omitting an important dimension causes logical collisions.

### 3.2. Canonicalization

Before hashing or concatenating dimensions, normalize inputs:

- Normalize casing per semantics.
- Sort query parameters if order is insignificant.
- Normalize numbers, units, timezones, and locales.
- Distinguish missing values from default values.
- Normalize null/empty if they have different meanings.
- Include only fields that actually affect output.

Example two requests:

`?sort=price&region=vn`  
`?region=vn&sort=price`

If order has no meaning, they should produce the same cache key after canonicalization.

### 3.3. Do Not Expose Sensitive Data in Keys

Avoid placing emails, phone numbers, access tokens, or personal information directly in cache keys unless strictly necessary. Key logging can inadvertently leak data.

If you need identity differentiation, use internal IDs or controlled hashes. Hashing is not encryption and can still be brute-forced over small input domains; never use it to replace access control.

### 3.4. Namespace by Environment and Service

Dev, staging, and production environments must never accidentally share a cache namespace. Use prefixes:

`prod:catalog:v2:tenant:...`  
`staging:catalog:v2:tenant:...`

When multiple services share a cache, add a service/domain prefix to avoid collisions:

`prod:catalog-api:v2:product:42`  
`prod:pricing:v1:product:42`

Do not rely on environment names as the sole security boundary. Network isolation, separate credentials, and ACLs remain necessary.

### 3.5. Bump Key Version When Semantics Change

Change the key version when:

- The value format is incompatible with old readers.
- The key adds new dimensions such as tenant, currency, or permission scope.
- The same key previously represented semantically different data.
- Result calculation logic changes so old entries are no longer valid.
- Canary cohorts must be separated from stable to avoid cache contamination.
- You want a gradual cutover to a new namespace without overwriting the old namespace.

Do not bump the key version on every deploy. Key versions reflect the cache contract, not build numbers.

## 4. Designing Evolvable Value Formats

### 4.1. Prefer Compatible Changes

An evolvable format should favor:

- Adding optional fields with explicit defaults.
- Readers ignoring unknown fields when the serialization format allows.
- Keeping the meaning and units of existing fields unchanged.
- Never reusing old field names for new meanings.
- Avoiding abrupt data type changes.
- Including schema/version markers when multiple formats coexist.
- Maintaining decoders for all versions still within the support window.

For example, adding `currency` can be compatible if old readers ignore it and `price_cents` keeps its meaning. Renaming `price_cents` to `price` while switching from minor units to decimal currency is a semantic change; it requires a migration or a new namespace.

### 4.2. Using an Envelope for Cache Values

Payloads can be wrapped with metadata:

```json
{
  "schema_version": 2,
  "created_at": "2026-11-30T10:15:00Z",
  "source_version": "catalog-api-2.8.0",
  "payload": {
    "product_id": "42",
    "title": "Keyboard",
    "price": {
      "amount_minor": 1250000,
      "currency": "VND"
    }
  }
}
```

An envelope makes version, creation time, and data source observable. You do not need to put every metadata field into every entry if overhead is large; pick what is necessary for debugging and migration.

Timestamps in payloads do not replace the cache engine's TTL. TTL controls when the storage layer expires/evicts entries; `created_at` is merely application metadata to judge data age or freshness.

### 4.3. Deserialization Must Check Version

Readers should:

1. Parse the envelope.
2. Inspect the schema version.
3. Select the matching decoder.
4. Validate required fields, bounds, and units.
5. Reject invalid payloads.
6. Emit metrics/logs by decode failure reason.
7. Handle cache miss/rebuild according to policy.

Do not catch all exceptions and return an empty object as though the cache hit were valid. That hides incompatibilities and injects bad data into business logic.

### 4.4. Compression and Serializers Are Also Part of the Format

Cache format changes go beyond JSON fields. Account for:

- JSON, MessagePack, Protobuf, Avro, or custom serializers.
- Compression algorithms and headers.
- Character encoding.
- Endianness/numeric representation in binary formats.
- Encryption envelopes and key rotation.
- Null handling, enum encoding, and timestamp precision.

If new code cannot decode old payloads, retain the old decoder as long as needed or separate namespaces.

## 5. Cache Format Transition Strategies

No single strategy fits every case. Choose based on compatibility, cache size, rebuild cost, and how critical cache hit rate is.

### 5.1. New Readers Read Both Old and New Formats

This is usually the least disruptive transition when compatibility can be maintained.

Sequence:

1. Release readers able to decode both v1 and v2.
2. Keep writers on v1 while the new reader rolls out across instances.
3. Confirm all required instances support both formats.
4. Switch writers to v2.
5. Monitor decode errors and cache hit rate.
6. Remove the v1 decoder only after no v1 entries remain and the rollback window has closed.

The benefit is avoiding an immediate cache wipe. The trade-off is maintaining multiple decoders in code for a period of time.

### 5.2. Dual-Read: Read New First, Fall Back to Old

When key namespaces change, readers can prioritize the new key and fall back to the old key:

```text
value = cache.get(new_key)

if value is missing:
    legacy_value = cache.get(old_key)
    if legacy_value is valid:
        value = convert_legacy_to_new(legacy_value)
        cache.set(new_key, value, ttl = new_ttl)

if value is missing:
    value = load_from_source_of_truth()
    cache.set(new_key, encode_v2(value), ttl = new_ttl)
```

Watch out for:

- Fall back to the old key only if the old format is still understood and semantics remain valid.
- Do not populate the new key from a legacy value if conversion is incomplete or missing dimensions.
- Set the new key's TTL based on source freshness rather than indefinitely extending old data's lifetime.
- Track hit rates for new keys, old-key fallbacks, and rebuilds.
- Plan to stop reading the old key once migration is complete.

### 5.3. Dual-Write: Write Both Old and New Keys

Dual-write may be needed when old and new application instances run together during a Rolling Update:

- New writers write the new format for new readers.
- Simultaneously maintain old keys/formats so old readers keep working.

However, dual-write carries risks:

- Two writes are non-atomic; one may succeed while the other fails.
- The two formats can hold divergent values.
- Invalidation may delete only one namespace.
- Increases write amplification and cache cost.
- Old writers can overwrite newer data with stale data after a new writer writes.
- Retries can invert update order.

Use dual-write only when you have rules for source of truth, write ordering, partial-failure handling, and idempotency. If the cache is purely rebuildable derived data, you can usually avoid dual-write by using compatible readers and a new namespace.

### 5.4. New Namespace and Cold Cache

If the new format is incompatible and conversion is unreliable, create a new key namespace:

`catalog:v1:product:42`  
`catalog:v2:product:42`

New code reads/writes only v2; old code continues using v1 during coexistence. The v2 cache starts cold, so you must:

- Estimate database capacity for cache misses.
- Warm up in rate-limited batches.
- Jitter TTLs to prevent simultaneous expirations.
- Monitor hit ratios, source latency, and queue backlogs.
- Avoid deleting v1 until no old readers remain and the rollback window closes.

A new namespace reduces the risk of misreading formats, but does not by itself prevent cold-cache overload.

### 5.5. Choosing a Strategy

| Condition | Suitable Strategy | Primary Risk |
|---|---|---|
| New format is backward-compatible | New readers support v1/v2; switch writers later | Maintaining multiple decoders |
| Keys change, conversion is well-defined | Dual-read and backfill on read | Extra latency on fallback reads |
| Old readers still need data during rollout | Controlled dual-write or keep old namespace | Partial writes and stale overwrites |
| Format cannot be converted safely | New namespace, cold cache | Cache misses and source load |
| Cache can rebuild quickly | Planned namespace switch/cleanup | Stampede and increased database load |
| Cache holds session or workflow state | Compatible migration, never flush arbitrarily | Loss of sessions or business state |

## 6. TTL, Freshness, and Format Support Windows

### 6.1. TTL Is Not Just a Number to Save Space

TTL (time to live) is how long the cache engine allows an entry to persist before expiring. TTL affects:

- Data freshness.
- Cache hit rate.
- Load on the database or upstream.
- How long old-format entries remain alive.
- How long old decoders must be maintained.
- Rollback feasibility.

TTL does not guarantee second-level precision. Entries may be removed early by eviction, or live longer than expected if the application refreshes TTL on every read.

### 6.2. Distinguishing TTL, Freshness, and Max Staleness

- **TTL:** duration the cache engine keeps an entry.
- **Freshness window:** duration for which the application considers data fresh enough to use.
- **Max staleness:** maximum acceptable age of stale data before it must be refreshed or rejected.
- **Refresh interval:** how frequently the application proactively refreshes entries.
- **Retention window:** duration a version/schema/namespace must be retained so readers or rollbacks remain supported.

These concepts are related but not interchangeable. For instance, a 1-hour cache TTL does not mean the business accepts 1-hour-old data; the application may need to refresh sooner.

### 6.3. Absolute TTL vs. Sliding Expiration

| Type | How It Works | When Appropriate | Risk |
|---|---|---|---|
| Absolute TTL | Expires fixed time after write | Data requiring bounded freshness | Hot keys still expire and need rebuild |
| Sliding TTL | Each access can extend expiration | Sessions or active-only data | Hot keys can live indefinitely |
| Data-type-specific TTL | Each entry group has its own duration | Different needs for catalog, pricing, profile, session | Requires policy governance |
| No TTL | Entries persist until deleted/evicted | Only with explicit invalidation/retention | Easily traps old formats or corrupt data forever |

Avoid sliding TTL for data that must expire after a fixed business deadline if reads can unintentionally prolong its validity.

### 6.4. TTL and Rollback Windows

Suppose:

- Cache format v1 has a maximum TTL of 24 hours.
- The v2 rollout takes 2 hours.
- Rollback takes another 30 minutes to complete.
- In-flight requests/workers may still trigger late cache refreshes.

Do not remove the v1 decoder right after 100% of traffic moves to v2. Wait at least as long as v1 entries can stay alive, plus propagation/processing margin and the defined rollback window. If the old namespace uses sliding TTL, entries may not expire on schedule.

Rule of thumb: drop support for an old format only after proving no old writers/readers remain, no entries need reading, and rollback to old code is no longer planned.

### 6.5. TTL Jitter and Expiration Storms

If millions of keys are populated together with an exact 1-hour TTL, they can expire almost simultaneously, causing a cache miss spike and overloading the database.

Add jitter:

```text
effective_ttl = base_ttl + random(0, jitter_window)
cache.set(key, value, ttl = effective_ttl)
```

Apply jitter only when semantics permit variable lifetimes. Never extend data past max staleness or security expirations.

## 7. Invalidation When Keys or Formats Change

### 7.1. Invalidation Must Know About Every Namespace

If a product's price changes, the system may need to invalidate:

- `catalog:v1:product:42`
- `catalog:v2:product:42`
- Locale/currency/tenant-scoped keys.
- Aggregate/list/search caches containing that product.
- Caches in CDNs, application memory, or other services.

Deleting only the new key leaves old Pods reading stale data. Deleting only the old key leaves new Pods serving stale entries from the new namespace.

### 7.2. Event-Driven Invalidation

A common pattern:

1. Transaction updates the source of truth.
2. Write an invalidation event to an outbox in the same transaction.
3. Consumers receive the event and delete/mark stale all relevant keys.
4. Consumers act idempotently so duplicate events are harmless.
5. Retries/DLQs handle failures, backed by periodic reconciliation.

Do not emit an invalidation event before the source-of-truth transaction commits if the event could cause the cache to be cleared and refilled with old data.

### 7.3. Versioned Namespaces Instead of Mass Deletion

For major semantic changes, incrementing the namespace key version can be simpler than locating and deleting individual keys:

- Old apps read `catalog:v1:*`.
- New apps read `catalog:v2:*`.
- After cutover and the retention window end, clean up `v1`.

However, a new namespace does not automatically invalidate dependent caches. Map your cache graph and handle downstream/CDN/application caches accordingly.

### 7.4. Safely Deleting Keys in Redis

On large Redis instances, avoid synchronous full-scan commands like `KEYS pattern` in production as they can block the server. Use batched `SCAN` and `UNLINK` where appropriate for asynchronous freeing; still rate-limit and monitor load.

Illustrative example:

```bash
redis-cli --scan --pattern 'prod:catalog:v1:*' | head -n 100
redis-cli UNLINK 'prod:catalog:v1:product:42'
```

These commands only illustrate operating on a sample of keys; do not pipe an entire namespace into an uncontrolled deletion. In production, use a script/job with batch size, rate limits, checkpoints, and verified exact patterns.

## 8. Rollout When Old and New Pods Run Concurrently

### 8.1. Compatibility Matrix

Before deploying, build a matrix:

| Writer | Old Reader | New Reader | Safe? |
|---|---|---|---|
| Writer v1 | Format v1 | Format v1 | Baseline |
| Writer v1 | Reads v1 | Reads v1 | Yes if new decoder supports it |
| Writer v2 | Cannot understand v2 | Reads v2 | Unsafe while old Pods read the same key |
| Writer v2 dual-write | Reads v1 | Reads v2 | Safe only if dual-writes are consistent |
| Separate v2 namespace | Old Pods read v1 | New Pods read v2 | Reduces collisions; requires cold-cache control |

Populate the matrix based on actual implementation. Never treat two writers as compatible just because both payloads are JSON.

### 8.2. Rolling Update

During a Rolling Update, old and new Pods typically coexist. Safe sequence:

1. Release new readers that understand both old and new cache formats.
2. Wait until all necessary Pods run compatible readers.
3. Switch writers to the new format or new namespace.
4. Monitor decode errors, hit ratios, source load, and stale reads.
5. Wait for old entries to pass TTL/retention and for the rollback window to close.
6. Release cleanup to remove old decoders/keys afterward.

If the new format cannot be read by old code, never let old and new writers share a key namespace during coexistence.

### 8.3. Blue-Green

Blue and Green may run concurrently against the same cache cluster. Thus Blue-Green does not automatically isolate caches.

Options:

- Use separate v1/v2 namespaces to prevent collisions.
- Let Green read v1 and write v2 during verification.
- Shift traffic after smoke tests and cache warm-up succeed.
- Keep Blue rollback-ready while data remains compatible.
- Do not delete v1 until Blue is no longer needed and the rollback window closes.

If Blue and Green share a session cache, ensure the session schema is compatible or run a dedicated migration.

### 8.4. Canary

Canary receives a slice of traffic while stable handles the majority. Decide:

- Does Canary use the same key namespace or a separate one?
- Can stable read values written by Canary?
- Will Canary cache writes affect stable?
- Are cache hits/misses tagged by version/cohort?
- Will rollback need to delete keys created by Canary?

If Canary writes an incompatible new format to a shared key that stable cannot understand, even 1% traffic can break stable requests. A small Canary percentage does not limit blast radius when a shared cache is polluted with incompatible data.

## 9. Cache Stampedes, Cold Cache, and Source-of-Truth Load

### 9.1. Cache Stampede

When many requests miss a hot key simultaneously, they can concurrently query the database/upstream to rebuild it. During a new-namespace migration, this is likely because the v2 cache starts empty.

Mitigations:

- Per-key single-flight / request coalescing.
- Distributed locks with timeouts and fencing tokens if needed.
- Stale-while-revalidate for data that tolerates bounded staleness.
- Rate-limited batch warm-up.
- TTL jitter.
- Concurrency limits and rebuild queues.
- Circuit breakers and controlled fallbacks.

Distributed locks do not guarantee correctness if a lock expires while the old owner is still running. Design leases, fencing tokens, or accept duplicate rebuilds when computation is idempotent.

### 9.2. Stale-While-Revalidate

For data where bounded staleness is acceptable:

1. Return the stale entry if it has not exceeded max staleness.
2. Trigger a single background refresh.
3. Write the new entry after reading from the source of truth.
4. If refresh fails, continue serving stale within limits.
5. Once max staleness is exceeded, apply degraded behavior or reject.

Never use stale-while-revalidate for access control, account balances, inventory counts, or checkout prices if business rules require strict freshness without an alternative validation step.

### 9.3. Controlled Warm-Up

Before shifting heavy traffic to a new namespace:

- Select hot keys from metrics rather than arbitrarily scanning all data.
- Warm up in rate-limited batches.
- Prevent multiple Pods from duplicating warm-up work.
- Monitor database CPU, query latency, connection pools, and cache evictions.
- Pause warm-up if the source of truth becomes overloaded.
- Compare hit ratios and latencies before and after promotion.

## 10. Example Implementation: Migrating Cache v1 to v2

### 10.1. Context

Catalog API currently runs v1 with:

- Key: `catalog:v1:product:{id}`
- Value: JSON with `id`, `name`, `price_cents`
- TTL: 30 minutes

Release v2 changes to:

- Key: `catalog:v2:tenant:{tenant}:product:{id}:currency:{currency}`
- Value: JSON with `product_id`, `title`, `price.amount_minor`, `price.currency`
- TTL: 20 minutes

The new key adds `tenant` and `currency` because output can vary by customer scope and currency. This is a change in key semantics, not merely naming.

### 10.2. Phase 0 — Preparation

- Verify the data source has enough tenant/currency data to rebuild.
- Identify all active v1 readers and writers.
- Test the v2 decoder and format.
- Define invalidation policies for both v1 and v2.
- Measure database load if the v2 namespace starts cold.
- Document max staleness and the rollback window.

### 10.3. Phase 1 — Compatible Readers

Release an intermediate version that:

- Reads v2 if present.
- On v2 miss, reads v1 only if v1 data contains enough dimensions to convert accurately.
- If conversion cannot determine tenant/currency, ignores v1 and rebuilds from the source of truth.
- Writes v2 after validation.
- Does not delete v1 yet.

Never infer a default currency or tenant without proof; corrupt cached data can cause incorrect pricing.

### 10.4. Phase 2 — Switch Writers

Once compatible readers are deployed across sufficient instances:

- New writers write only to the v2 namespace.
- While old writers still exist, preserve v1 behavior until old instances are gone or tested dual-write is used.
- Measure v2 hit ratio, v1 fallback rate, rebuild rate, and database latency.
- Compare v1/v2 outputs on matching cases.

### 10.5. Phase 3 — Clean Up Old Namespace

Clean up v1 only when:

- No v1 writers remain.
- No readers require v1.
- Rollback to code that only understands v1 is no longer active.
- v1 TTL/retention has expired or full migration/invalidation has finished.
- No critical session/workflow state remains in v1.
- Metrics confirm zero v1 fallback reads over the observation window.

Clean up in batches while monitoring evictions, memory, and latency. Never flush the entire cache just to finish a migration if the cache serves other data.

### 10.6. Rollback

If v2 fails before v1 is cleaned up:

1. Route traffic back to stable / compatible readers.
2. Restore v1 writers if the old version can still read the source/cache.
3. Keep the v2 namespace for investigation or delete it in a controlled manner.
4. Reconcile data created under v2.
5. Verify v1 has sufficient dimensions/semantics to serve current requests.

If v2 has written business data that v1 cannot read, application rollback may be unsafe. A forward fix or adapter is needed; the cache is not the only layer to check.

## 11. Testing Cache Compatibility

### 11.1. Test Matrix

| Test | How to Execute | Expected Result |
|---|---|---|
| New reader reads old value | Seed v1 payload, run new decoder | Decodes cleanly or executes intentional fallback |
| Old reader encounters new value | Run old code against v2 payload | Must not occur if incompatible; must be isolated |
| Key dimensions | Vary tenant/locale/currency | Never returns the wrong entry |
| TTL | Inspect PTTL/expiry per policy | Entries expire within bounds |
| Invalidation | Update source then emit event | All related namespaces invalidated |
| Partial dual-write | Simulate one write failing | Two namespaces not assumed synchronized |
| Cold cache | Clear test namespace and apply load | Source does not suffer a stampede |
| Stale cache | Make refresh fail | Stale served only within max staleness |
| Rollback | Revert to old code | Old code sees only formats it supports |
| Multi-version coexistence | Run old and new Pods together | No writer breaks any reader |
| Cache outage | Disconnect cache | Fallback/source behavior works properly |
| Serialization edge cases | Nulls, missing fields, new enums, large numbers | Decodes/validates properly or rejects cleanly |

### 11.2. Contract Tests for Cache

Store schema fixtures such as:

- `product-v1-valid.json`
- `product-v1-missing-optional.json`
- `product-v2-valid.json`
- `product-v2-unknown-field.json`
- `product-v2-invalid-currency.json`

New readers must be tested against every format in the compatibility window. New writers need golden fixtures to prevent accidentally changing semantics without bumping schema/key versions.

### 11.3. Testing in a Multi-Version Environment

Simulate:

- A stable Pod running v1 reader/writer.
- A candidate Pod running v2 reader/writer.
- Shared cache backend or separate namespaces as planned.
- Traffic split by cohort.
- Invalidation events arriving while both versions operate.
- A Pod restarting and losing local cache.
- Rollback after candidate has written entries.

Inspect logs, metrics, and actual payloads to verify the compatibility matrix rather than relying solely on serializer unit tests.

## 12. Observability and Alerting

Track at least:

| Metric | Meaning |
|---|---|
| Cache hit/miss by key version | Tracks adoption of the new namespace |
| Decode/deserialization errors by schema version | Detects readers unable to understand payloads |
| Fallback reads from old namespace | Measures dependency on the old format |
| Rebuild rate and source latency | Detects cold-cache load |
| Entry age / stale serve count | Measures freshness |
| TTL distribution / eviction rate | Detects expiry spikes or memory pressure |
| Invalidation lag | Time from source update to cache invalidation |
| Dual-write partial failures | Detects divergence between two namespaces |
| Stampede/lock contention | Detects many requests rebuilding the same key |
| Key cardinality and memory | Detects key dimension explosion |

Attach `app_version`, `cache_key_version`, and `value_schema_version` to logs/traces or cardinality-bounded metric labels. Never put raw keys, user IDs, or tenant IDs into metric labels if cardinality is high or data is sensitive.

Alerts should use baseline-relative thresholds:

- Decode errors spike after rollout.
- New namespace hit ratio is lower than expected.
- Database latency spikes due to rebuilds.
- Old namespace still receives writes past migration deadline.
- Invalidation lag exceeds freshness SLO.
- Stale serves exceed max staleness.
- Cache memory/evictions surge unexpectedly.

## 13. Runbook When a Cache Migration Fails

### Step 1 — Identify Scope

- Which application versions are running?
- Which key versions and value schema versions are being written?
- Are stable and canary Pods sharing a namespace?
- Is the failure in decoding, key lookup, TTL, or invalidation?
- Are cache misses overloading the database/upstream?

### Step 2 — Stabilize to a Safe State

- Halt candidate traffic expansion.
- Do not mass-delete the cache without understanding data and dependencies.
- If the new format is incompatible with old readers, stop new writers or isolate the namespace.
- Preserve sufficient capacity on the source of truth.
- Limit tasks that generate more incompatible data.

### Step 3 — Restore the Read Path

- Use readers supporting both formats if tested.
- If rolling back, confirm old readers touch only compatible namespaces/values.
- If needed, route back to stable while keeping candidate cache for analysis.
- Do not alter TTLs to mask decode or invalidation bugs.

### Step 4 — Reconcile and Recover

- Rebuild keys from the source of truth if cache is purely derived data.
- For session/workflow state, check for lost state and recover from durable storage.
- Resolve dual-write partial failures and invalidation backlogs.
- Compare v1/v2 outputs for identical inputs.
- Confirm hit ratio, latency, and data correctness return to normal.

### Step 5 — Resume Migration

- Fix compatibility or introduce a new namespace version.
- Re-run contract tests and mixed-version tests.
- Re-evaluate TTL/retention and rollback windows.
- Resume promotion only when metrics and business checks meet guardrails.

## 14. Common Design Mistakes

1. **Sharing a key for incompatible value formats.** New Pods write payloads old Pods fail to decode; Pods overwrite one another. Version keys or deploy compatible readers first.
2. **Treating application version as cache schema version.** Code versions do not tell you payload format; record schema versions explicitly.
3. **Omitting tenant/locale/currency from keys.** One scope's data can leak to another; list every dimension affecting output.
4. **Changing keys while forgetting old invalidation.** Old Pods keep reading stale entries; handle all namespaces and downstream caches.
5. **Dual-writing without consistency rules.** Two writes can diverge or overwrite out of order; define ownership, ordering, retries, and partial failures.
6. **Deleting the old namespace right after promotion.** Rollbacks or lingering old Pods can lose data; wait out compatibility/retention windows.
7. **Misusing sliding TTL.** Hot keys persist indefinitely, keeping old formats alive too long; use absolute TTL when bounded age is required.
8. **Flushing the entire cache to migrate.** Triggers stampedes and source overload; use new namespaces, warm-up, and batched cleanup.
9. **Running `KEYS` on production Redis.** Synchronous scans can stall the server; use batched `SCAN` and controlled `UNLINK`.
10. **Omitting TTL jitter.** Many keys expire simultaneously; spread expiration within freshness bounds.
11. **Serving stale cache for sensitive data.** Pricing, inventory, or permissions can be wrong; define max staleness per business rules.
12. **Skipping mixed-version tests.** Serializer unit tests miss collisions between old writers and new readers; run old and new together on the same topology.
13. **Not measuring cache misses/rebuilds.** Migrations can overload the database even without API decode errors; monitor source load and hit ratios.
14. **Treating cache as source of truth.** Rebuilds can wipe sessions or workflow state; separate cache-derived data from state requiring durable storage.

## 15. Checklist Before Changing Cache Format, Keys, or TTL

| Item | Question | Required Evidence |
|---|---|---|
| Data semantics | What data does the value represent and what inputs affect it? | Data contract |
| Key dimensions | Are tenant, locale, currency, and scope included? | Key specification |
| Key namespace | Are version/environment/service isolated where needed? | Prefix/version convention |
| Value schema | Are schema markers and compatible decoders in place? | Schema/fixture tests |
| Mixed versions | Can old/new readers and writers coexist? | Compatibility matrix |
| Migration | Dual-read/write, new namespace, or rebuild? | Migration plan |
| TTL | Absolute/sliding, freshness, and max staleness? | TTL policy |
| Retention | When can old keys/schemas be deleted? | Removal criteria |
| Invalidation | Are all namespaces and cache layers handled? | Invalidation tests |
| Capacity | Will a cold cache overload the source? | Load/warm-up test |
| Rollback | Can old code read current data? | Rollback rehearsal |
| Observability | Are metrics segmented by key/schema/app version? | Dashboards and alerts |
| Ownership | Who approves promotion and cleanup? | Owner and release record |

## 16. Self-Check Questions

**Question 1.** Why should you avoid changing JSON structure under the same cache key while old and new Pods run concurrently?

*Answer hint:* New writers can write payloads old readers cannot parse; Pods can overwrite each other. You need compatible readers or a separate versioned namespace.

**Question 2.** When must a cache key include the tenant ID?

*Answer hint:* When IDs or outputs are unique only per tenant, or output/permissions/data scope depend on tenant. Missing the tenant dimension can leak data across customers.

**Question 3.** How do cache key version and value schema version differ?

*Answer hint:* Key version isolates entry namespaces/semantics; value schema version describes payload structure. You may need to bump one or both.

**Question 4.** How does dual-read help when changing namespaces?

*Answer hint:* Readers check the new key first, fall back to the old key if old data is still valid, and convert/rebuild into the new key. Measure fallbacks and plan to remove the old read path.

**Question 5.** Why can dual-write be dangerous?

*Answer hint:* Two writes are non-atomic and prone to partial failures, reordering, or stale overwrites. It requires consistency rules, retries/idempotency, and partial-write handling.

**Question 6.** Does a 30-minute TTL mean every cache entry vanishes in exactly 30 minutes?

*Answer hint:* No. Cache engines have specific expiration/eviction semantics; TTL can be extended under sliding expiration, and entries can be evicted early. Measure and understand the policy.

**Question 7.** When can the v1 namespace be deleted?

*Answer hint:* When no writers/readers need v1, old entries have passed retention or migrated, the rollback window has closed, and metrics confirm zero v1 fallback reads.

**Question 8.** Why can a 1% Canary still cause widespread errors via a shared cache?

*Answer hint:* Candidate Pods can write incompatible formats to shared keys; stable Pods can misread those entries even though most requests do not hit Canary.

## Conclusion

Safe cache changes require managing **key namespace, value schema, and data expiration** together. Keys must carry every dimension affecting output; values need explicit contracts/decoders; and TTL and retention must align with freshness, coexistence duration, and rollback windows.

When old and new Pods run together, deploy compatible readers before new writers, or isolate namespaces if formats cannot coexist. Use dual-read/dual-write only after addressing partial failures and invalidation; monitor cache hits, decode errors, stale age, rebuild load, and TTL. Clean up old keys/formats only after readers, writers, entry retention, and rollback windows end. Cache misses are recoverable for derived data, whereas sessions or workflow state require durable storage and dedicated migration procedures.
