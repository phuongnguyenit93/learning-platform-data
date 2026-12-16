# Recovering Cache Without Retaining Incorrect Data

Caches reduce latency and load on primary data systems by storing frequently accessed values in a faster storage layer. However, caches are usually copies that can expire or be evicted; they are not authoritative data sources. After an incident, restart, failover, or cache repopulation, the system can inadvertently restore outdated values, incomplete data, payloads from a different schema version, or another user's data. Therefore, cache recovery is not just about getting cache hits back—it is about ensuring every served value remains valid under the primary source's rules.

In reliability testing, verify that the cache can be cleared, rebuilt, or shifted to another node without exposing incorrect data. Tests must cover consistency with the source of truth, update and invalidation order, TTLs, versioning, cache stampedes, negative caching, access permissions, and reconciliation evidence. If the system cannot verify whether a cached value is still valid, it must follow a defined safe behavior, such as re-reading the primary source or temporarily declining to serve that value.

## 1. Cache Is a Copy; the Source of Truth Is Authoritative

Caches typically store read results, computed objects, sessions, metadata, or aggregated data. The source of truth can be a database, a business service, or a durable store. When the two diverge, the system needs clear rules determining which value to trust.

Foundational principles:

- A cache miss does not mean data does not exist; the application must read the primary source or handle per contract.
- A cache hit does not automatically prove data is fresh; the value may have been updated or deleted at the primary source.
- Never restore an old cache dump and assume every entry is valid.
- Cached data must be bound to keys, tenant/user scopes, data versions, or schemas as needed.
- Unverifiable values must be discarded or bypassed per policy; never turn data of unknown provenance into business outcomes.

For example, a cached customer profile might still hold an old address after the database was updated. If cache is restored from a pre-incident snapshot, the application could return the old address even though the database already holds the new one. A product cache might retain an old price after a price update; a permissions cache might retain revoked rights. The impact affects not only freshness, but also security and transaction correctness.

## 2. Faulty Cache States Possible After an Incident

After a restart or failover, the cache may end up in one of these states:

| State | Risk | Handling to Define |
| --- | --- | --- |
| Empty cache | Rising cache misses, load surge to primary source | Controlled repopulation, concurrency limits, and primary protection |
| Stale entry | Value already updated or deleted at primary source | Verify version/TTL or re-read source of truth |
| Partially written entry | Incomplete value from interrupted write | Do not serve; check completion markers or checksums |
| Outdated cache snapshot | Many entries may roll back to a pre-incident point | Compare epochs/versions and drop invalid data |
| Wrong-schema entry | New application fails to parse old payload | Check schema version, migrate safely, or delete and reload |
| Cross-tenant mixed entry | Keys or namespaces lack isolation | Isolate namespaces, verify ownership, and drop out-of-scope entries |
| Stale negative cache | "Not found" cached after object was created | Use short TTL, versioning, or event-driven invalidation |
| Divergent metadata | Indexes, tags, or pointers reference nonexistent entries | Rebuild metadata from authoritative source |

Never assume a healthy cache server status means every entry inside is accurate. A process can be alive and returning data whose contents are stale, incomplete, or incompatible with the current application version.

## 3. Recovery Strategy: Clear, Reload, or Verify Per Entry

No single strategy fits all cache types. Choices depend on reconstructibility, primary read cost, freshness requirements, and the impact of serving stale data.

### Clear Cache and Rebuild on Demand

Suitable when the cache holds only reconstructible copies and the source of truth has capacity. After an incident, the application drops the old namespace or generation and populates entries on incoming requests.

The advantage is minimizing the risk of restoring bad data from old snapshots. The main risk is surging cache misses hitting the database or origin service. Bound concurrent loads per key, protect the primary source, and monitor latency.

### Controlled Warm-Up

Suitable when critical keys are known in advance or cold-start latency must be reduced. Warm-up reads from the primary source, verifies, and writes to cache in batches with bounded rate and concurrency. Do not load the entire dataset in one huge burst if doing so overloads the primary source.

### Per-Entry Verification

Suitable when the cache stores data expensive to rebuild or verifiable via versions/sequences. An entry is served only if metadata proves it remains compatible and uninvalidated. If unverifiable, discard the entry and re-read the primary source.

### Combining Strategies by Data Type

A system can flush its access-control cache to avoid retaining revoked permissions, warm up the product catalog from the primary source, and recompute aggregated analytics on demand. Policies must map to data types and risk rather than applying uniform behavior to all keys.

## 4. Write Rules to Avoid Restoring Wrong Data

Cache update strategies determine ordering between the primary source and copies. Common patterns carry distinct properties:

| Pattern | Core Sequence | Risks to Control |
| --- | --- | --- |
| Cache-aside | Read cache; on miss, read primary source then write cache | Data can change between reading source and writing cache |
| Write-through | Write primary source and cache via a coordinated mechanism | Both sides may drift out of sync if one step fails |
| Write-behind | Write cache first; primary source updated asynchronously | Cache can lose unflushed data during failures |
| Read-through | Cache layer fetches from origin on miss | Ensure loader returns fresh data and handles errors properly |
| Invalidate-on-write | After updating primary source, delete related entry | Invalidation events can be delayed, lost, or out of order |

With cache-aside, a common workflow commits the primary source first and deletes the cache afterward. Deleting the cache before committing the database lets concurrent requests read old values from the primary source and write them back to cache. Committing the database while failing the cache delete leaves stale entries behind. Retry invalidations, outboxes, or version checks are needed to close that gap.

With write-through, do not assume the database and cache share an atomic distributed transaction. If the database succeeds while the cache write fails, define how the request responds and how the cache gets repaired. With write-behind, a durable log or queue must protect unflushed changes; volatile cache alone cannot be the sole repository for confirmed data.

## 5. Versions, Generations, and Fencing Old Entries

One way to block pre-incident entries from being reused is attaching versions or generations. Upon starting recovery, the system can bump the cache namespace generation. New requests only read/write keys under the active generation; old-generation entries become unreachable via the new namespace.

Example:

    cache namespace: product:v17
    source revision: 8421
    entry key: product:v17:sku-123

After detecting a stale snapshot or format change, the system switches the namespace to `product:v18`. New requests use generation 18 only. This isolates outdated data without deleting every key immediately; old-generation cleanup can happen later.

Generations must be managed with adequate reliability. If each instance bumps its own generation locally, instances can diverge across different namespaces and fragment cache state. Use a coordinated revision/epoch or a rollout mechanism ensuring every instance agrees on the active generation.

For data carrying primary-source versions, write to cache only if the result's version is no older than the existing one. Use compare-and-set or conditional writes so slow reads never overwrite newer values.

### Preventing Stale Refills After Invalidation

A common race condition:

1. Request A encounters a cache miss and starts reading an old value from the database.
2. Request B updates the database to a new version and deletes the cache.
3. Slow Request A finishes and writes the old result into cache after invalidation ran.
4. Subsequent requests receive the old value from cache.

Prevent this via version/fencing tokens, conditional cache writes, or checking source revisions before committing entries. Relying on TTL alone does not fully prevent this race once an old entry is rewritten with a fresh TTL.

## 6. TTL, Negative Caching, and Deleted Data

TTL bounds how long an entry is kept, yet TTL itself does not prove data remained valid throughout that period. If business logic requires updates to take effect immediately, use invalidation or version checks instead of waiting on TTL.

Points to define:

- Whether TTL starts at origin read, cache write, or refresh.
- Minimum and maximum TTLs per data type.
- Behavior on refresh failure: keep old value within limits or evict immediately.
- Jitter to prevent many keys from expiring simultaneously.
- Stale-while-revalidate rules if stale data may be served during refreshes.
- Dedicated TTL and creation-triggered invalidation for negative caching.

Negative caching stores "not found" outcomes, such as "no user with this ID." If the object is later created while the negative entry lingers, the application can keep reporting nonexistence. When testing, create the object after caching a negative result and verify the entry is deleted or expires within required bounds.

For deleted data, tombstones or deletion versions may be needed to stop in-flight old reads from restoring deleted entries. Simply deleting the cache key while a slow request still holds the old value allows that request to refill the cache. Tombstones/versions explicitly record that the object was deleted at a specific revision.

## 7. Cache Stampede and Load Surges on the Source of Truth

When the cache is empty or many keys expire together, concurrent requests can read the same data from the primary source simultaneously. This is a cache stampede. If multiple instances warm up or refill together, database load can spike right as the cache recovers.

Controls:

- Single-flight or request coalescing so only one loader reads a given key at a time within the appropriate scope.
- Concurrency and rate limits on warm-up.
- TTL jitter to stagger expiration times.
- Short-TTL negative caching for nonexistent results if business-appropriate.
- Backpressure and timeouts for requests waiting on data.
- Circuit breakers / rate limits protecting the source of truth.
- Prioritized batch warm-ups while monitoring primary-source load.

Single-flight must have a well-defined scope. In-process locks coalesce requests only on one instance; multiple instances can still refill concurrently. If distributed coordination is needed, verify leases, timeouts, fencing, and recovery if the loader owner dies. Never let a stuck distributed lock block all requests indefinitely.

## 8. Recovering Cache Across Schema or Application Version Changes

Cached payloads can be written by an older application version and read by a newer one. If schemas change, deserialization can fail—or worse, misinterpret fields silently.

Embed schema versions or versioned namespaces. When an application does not support an entry's version, discard the entry and reload from the source of truth. Never force-parse or auto-fill defaults if doing so alters business meaning.

During rolling deployments, two application versions run concurrently. Determine:

- Can the new version read payloads written by the old version?
- Can the old version read entries written by the new version?
- When do we switch namespaces or start writing the new schema?
- Is a dual-read/dual-write or migration phase required?
- On application rollback, does the new cache schema remain compatible?

If compatibility cannot be guaranteed, use separate generation namespaces or clear/rebuild the cache during cutover windows. Account for clearing impact in warm-up load and primary-source capacity.

## 9. Key Scope, Tenants, and Sensitive Data

Cache keys must capture the full data scope. If a key omits tenant, locale, permissions, or result-altering attributes, an entry can be wrongly served to someone else.

During recovery or warm-up:

- Verify active namespaces and key formats.
- Ensure tenant/user scope is embedded in keys or checked before returning entries.
- Do not put sensitive data in shared caches without proper isolation and access controls.
- Verify cache serialization/deserialization does not strip authorization fields.
- Drop entries created under revoked configurations or policies.
- Never log secrets or sensitive contents in diagnostic logs.

An out-of-scope cache hit is an integrity bug and potentially an access-control breach. Tests should use at least two tenants or two permission groups sharing identical local object identifiers to verify data never mixes.

## 10. Cache Recovery Testing Procedure

General test flow:

1. Populate the source of truth with reconcilable test data including created, updated, and deleted items.
2. Populate the cache and record keys, versions, TTLs, generations, schemas, and checksums if any.
3. Generate representative read/write traffic; capture baseline hit rate, miss rate, latency, and primary-source load.
4. Induce cache failure: node restart, failover, namespace flush, old snapshot restore, or interrupted invalidation.
5. Recover cache using the tested strategy: empty rebuild, warm-up, or entry verification.
6. Send read requests through the application; compare returned values against the source of truth and expected revisions.
7. Update/delete objects mid-refill to verify stale-refill protection and tombstones.
8. Send concurrent reads for missed keys to measure cache stampedes and primary-source load bounds.
9. Test tenants, permissions, schema versions, negative caches, and expired keys.
10. Monitor cache hits/misses, refills, invalidations, errors, and SLIs until stabilized.
11. Perform final data reconciliation and confirm no incorrect entries remain served.

Never verify only that the cache server accepted a flush command or a warm-up job finished. Send requests through the actual application and verify returned data from the caller's perspective.

## 11. Test Scenario Matrix

| Scenario | How to Trigger | Expected Outcome |
| --- | --- | --- |
| Empty cache restart | Restart node without persisting entries | Misses handled cleanly; data reloaded from primary source |
| Old snapshot restored | Load cache dump from prior revision | Old generations/versions dropped or verified before serving |
| Partially written entry | Interrupt process during serialization or write | Incomplete entry rejected and reloaded |
| Lost invalidation | Update database while dropping cache delete events | Versioning/TTL/reconciliation detects and repairs stale entries |
| Stale refill race | Run slow read before update and finish after invalidation | Old result does not overwrite newer revision |
| Stale negative cache | Cache "not found", then create object | Negative entry deleted or expired within bounds |
| Schema change | Write old-version payload then run new app | Incompatible payloads migrated safely or discarded |
| Two tenants with same ID | Load distinct values across two tenants | No cross-tenant data leakage |
| Cache stampede | Flush hot key then send concurrent requests | Loaders coalesced/bounded; primary source does not overload |
| Cache failover | Shift to another node/cluster | Namespaces, versions, and invalidation state preserved or rebuilt |
| Deleted data | Delete at primary source while old read is active | Tombstones/versions stop deleted entries from reappearing |
| Mid-flight warm-up failure | Stop job after partial load | Only verified entries served; job safely resumable |

Every scenario requires test data, load limits, stop conditions, and environment restoration steps. Perform flush or snapshot-restore tests only inside controlled namespaces/environments.

## 12. Measuring Post-Recovery Correctness and Stability

Metrics to monitor:

- Cache hit/miss rates and latency by key type.
- Counts of entries reloaded, verified, evicted, and invalidated.
- Deserialization, schema-mismatch, checksum-mismatch, and version-conflict errors.
- Warm-up duration and refill rate.
- Concurrent loaders, coalesced requests, and cache-miss wait times.
- Cache cluster CPU, memory, evictions, connections, and replication lag.
- Source-of-truth throughput, latency, and error rates.
- Detected stale entries and time from source update to effective invalidation.
- Negative cache hits after objects already exist.
- Tenant/permission isolation errors and reconciliation results.

Correctness must be checked by comparing cached values against the source of truth at the same revision or under defined consistency rules. When data mutates continuously, comparison snapshots need explicit reference points; never compare two reads separated in time without accounting for valid updates in between.

Define "cache recovered" as the point when essential keys serve accurately per criteria, misses/refills stay within bounds, the primary source is not overloaded, and zero wrong entries are returned. Never use high hit rate as the sole criterion: a cache can achieve a 100% hit rate while serving entirely stale data.

## 13. Example: Product Cache Recovery After Failover

An e-commerce service stores prices and inventory status in cache. The primary database updated prices and reduced stock, while the cache cluster suffered an outage. Operations restores a pre-incident cache snapshot to raise the hit rate quickly.

If the old snapshot is served immediately, users might see old prices or buy out-of-stock items. A safer procedure:

1. Mark the old snapshot generation as unservable.
2. Determine the latest product data revisions from the database.
3. Warm up priority product keys from the source of truth, tagged with versions.
4. Publish the new generation only after batches pass structural checks and reconciliation.
5. For keys not yet warmed up, fall back on cache misses to bounded primary reads.
6. As the database updates prices/stock, invalidation or version checks block old refills from overwriting.
7. Execute test purchase requests and verify prices, inventory, orders, and post-transaction data.

If a key's version cannot be verified, the application must skip caching for that key or return an appropriate business state. Raising hit rate must never take priority over price and inventory correctness.

## 14. Observability and Evidence

A cache recovery report must capture:

- Cache cluster/node, namespace, generation, and incident timestamp.
- Snapshot or recovery strategy used, along with source revision.
- Schema version, key format, and TTL policy.
- Counts of entries retained, evicted, warmed up, verified, or failed.
- Checksums/manifests and read/deserialization outcomes if applicable.
- Timeline of invalidations, source updates, refills, and read requests.
- Sample keys/objects with source revisions and returned values.
- Hits/misses, latency, loader concurrency, evictions, and primary-source load.
- Verification results for tenants, permissions, negative caches, and deleted data.
- Final reconciliation results and remaining limitations.

Metrics should use bounded-cardinality labels such as cache cluster, data-type namespace, outcome, and operation. Avoid putting specific keys, user IDs, or high-cardinality tenant IDs into metric labels. Logs can retain correlation IDs or properly masked/anonymized keys for investigation.

## 15. Common Mistakes

- Treating "cache restored" or high hit rate as proof of accurate data.
- Restoring old snapshots without verifying source-of-truth revisions.
- Deleting cache before committing the primary source, letting old reads refill stale data.
- Allowing slow reads to overwrite newer entries after invalidation.
- Relying on TTL alone for data requiring immediate updates.
- Failing to distinguish negative caches from truly nonexistent data.
- Skipping payload versioning when schemas change.
- Warming up the entire cache simultaneously, overloading the database.
- Letting multiple instances load the same key and trigger stampedes.
- Omitting tenant or permission scopes in keys, causing data leaks.
- Ignoring tombstones, allowing deleted data to reappear.
- Checking only the cache server without verifying responses through the application.

## 16. Cache Recovery Verification Checklist

- [ ] Source of truth and rules for determining authoritative data are explicit.
- [ ] Recovery strategy (flush, warm-up, or per-entry verification) suits each data type.
- [ ] Outdated snapshots/generations are blocked from serving if no longer valid.
- [ ] Entries are checked for version, schema, key scope, and checksums as needed.
- [ ] Invalidations and source updates do not create stale refill races.
- [ ] TTL, negative caching, and tombstones handle updates/deletes properly.
- [ ] Warm-up/refill enforces concurrency limits, backoff, and stampede protection.
- [ ] Tenants, users, and access permissions are isolated across keys and responses.
- [ ] Cache misses/failures do not overload the source of truth.
- [ ] Requests through the application return data matching the source of truth per criteria.
- [ ] Hit rate, latency, invalidation, and primary-source load return within acceptable bounds.
- [ ] Evidence suffices to determine generations, revisions, and when cache recovered.

Reliable cache recovery is not about putting every old entry back into memory. It is the discipline of allowing only data with valid provenance and versions to be served, while repopulating boundedly and stopping old requests from overwriting newer state. By testing entry correctness, update/invalidation ordering, and warm-up load together, teams can restore performance without sacrificing data integrity.
