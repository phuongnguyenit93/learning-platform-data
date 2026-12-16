# Stale Data, TTL, and When Results Can Still Be Used

Caches reduce latency and dependency load, yet a stored result may no longer reflect the latest state of the data source. A cached value may already be stale when written, exceed its freshness limit, or remain usable temporarily during an outage. Reliability testing must therefore answer two separate questions: how old is the data, and under what conditions is the system still permitted to use it?

TTL (Time To Live) usually bounds how long a copy is retained or considered fresh. However, TTL expiration does not automatically imply data must be deleted immediately, nor does an unexpired TTL guarantee business freshness. A cache may fetch an already stale record from a replica, attach a fresh TTL to it, and keep serving stale data longer than expected. Conversely, an expired record may still be used temporarily if the contract allows stale-if-error and its age remains within safe limits.

This lesson explains how to separate freshness from cache retention duration, determine data age, choose TTLs by business requirement, handle stale data when refreshes or dependencies fail, and test time boundaries. It focuses on when a result can be used, how to measure end-to-end data age, cache-to-source consistency, and the evidence required to evaluate reliability.

## 1. Stale Data and Freshness

Stale data is data that no longer reflects the source state at the time of use according to the freshness level required by business logic. Freshness is not an intrinsic property of a record; it depends on data type, decision impact, and acceptable delay limits.

Examples:

- Display names or avatars may tolerate being stale for minutes or hours.
- Inventory counts may require faster updates when making sales decisions.
- Payment status or access permissions must not be served from a stale cache if doing so triggers incorrect actions.
- Aggregated analytics data may accept delays matching published refresh schedules.
- Routing configurations or security keys require dedicated invalidation rules and lifetimes because stale copies can have wide impact.

A result is considered usable only when its data age and source state comply with the policy for that data type. You cannot assign a single TTL across all system keys and treat it as proof of freshness.

### 1.1. Timestamps to Distinguish

| Timestamp | Meaning |
|---|---|
| Source updated at | Time when the data source recorded the change |
| Source observed at | Time when the service read or observed the source |
| Cache written at | Time when the value was written to the cache |
| Cache expires at | Time when the cache TTL ends per policy |
| Response generated at | Time when the response returned to the caller is built |
| Response consumed at | Time when the caller actually uses the result |

Business data age must generally be measured from when the source was updated or reliably observed, not merely from when the cache wrote its copy. If data from a replica was already 40 seconds behind and then cached with a 60-second TTL, the copy can be roughly 100 seconds stale when TTL expires.

### 1.2. Freshness Differs from Availability

A cache can respond fast and maintain high availability while returning stale data. A dependency can be available yet return results with replication lag. Therefore, read-path availability and result freshness must be measured separately.

An HTTP 200 or cache hit does not prove a result is fresh. Verify version, source timestamp, age, or sequence against the data contract.

## 2. What Does TTL Actually Bound?

TTL can mean one of several things:

- How long an entry is kept in cache before expiring.
- Maximum duration an entry is considered fresh.
- How long a negative result is cached before rechecking.
- How long a lease or copy is permitted for use.
- How long an intermediate layer (browser, CDN, proxy) reuses a copy.

These meanings are not equivalent. One cache may retain an entry past TTL while marking it stale; another system may delete the entry on TTL expiration. A CDN may serve stale data during revalidation; an internal API may reject stale data for sensitive operations.

### 2.1. When Does TTL Start?

Define whether TTL begins when:

- The source updates the record.
- The service reads the record from the source.
- The cache receives and writes the copy.
- The copy is refreshed successfully.
- An intermediate layer receives the response.

If every re-read sets a new TTL without preserving the source timestamp, stale data can have its lifetime artificially renewed. Propagate source update time or data version across layers.

### 2.2. Fixed TTL vs. Data-Driven TTL

Fixed TTLs are easy to operate but may not suit every key type. Data-driven TTLs can depend on record type, mutation frequency, business deadlines, or metadata from the origin. Regardless of approach, enforce a maximum bound and a clear policy when TTL metadata is missing or invalid.

### 2.3. TTL Is Not a Refresh Schedule

TTL expiration may merely stop an entry from being served as fresh; refresh may occur on the next request, via background refresh, or on a separate schedule. Without a refresh mechanism, the cache can turn cold upon expiration and generate a load burst on the origin.

## 3. Measuring Data Age Accurately

A simple definition of data age at the time of use:

\[
\text{Data age} = T_{\text{use}} - T_{\text{source update}}
\]

If the source update timestamp is unreliable, source observed timestamp or version sequence may be used, provided measurement limitations are explicitly stated.

Example:

- Source updates inventory at 10:00:00.
- Service reads replica at 10:00:35.
- Cache writes at 10:00:36 with a 60-second TTL.
- Caller uses the result at 10:01:20.

Data age measured from source update is 80 seconds, even though the entry has only been in the cache for 44 seconds. Measuring only from cache write under-reports actual staleness.

### 3.1. Source Timestamps and Clock Skew

If the source and service use different clocks, timestamps can skew. A source clock running ahead can produce negative data age; a lagging clock can underestimate age. Synchronize clocks, record timestamp origins, and handle out-of-bounds skew.

For cross-system delay measurements, use synchronized clocks or sequence/commit versions where appropriate. Monotonic clocks suit measuring durations within one process; wall clocks are needed for cross-system timestamp comparison but are subject to clock adjustments.

### 3.2. Using Versions or Sequences When Possible

Monotonically increasing versions, log sequences, or revision IDs can detect version regressions even when timestamps are imprecise. A response carrying an older version than one the caller previously observed may violate monotonic reads.

Versions alone do not indicate age in seconds without time metadata, but provide solid evidence of ordering and relative recency.

## 4. Defining When Results Remain Usable

A result usage policy must specify at least:

1. Data type and business decisions relying on the data.
2. Maximum freshness budget.
3. Behavior when an entry is fresh.
4. Behavior when an entry is stale while the source is healthy.
5. Behavior when refresh fails.
6. Behavior when the source is unreachable.
7. Conditions requiring a mandatory source read or operation rejection.
8. How callers determine whether a result is fresh, stale, or indeterminate.

| Data State | Applicable Behavior |
|---|---|
| Fresh and source normal | Usable per contract |
| Fresh while source failing | Can continue using up to configured freshness limit |
| Stale, refresh succeeded | Use new copy after verification |
| Stale, refresh in progress | Can serve stale if policy allows |
| Stale, refresh failed | Serve stale only within stale-if-error budget if allowed |
| Beyond stale limit | Read source via safe path or return unavailable state |
| Version regression or invalid data | Do not use; investigate consistency and data source |

There is no universal rule that stale data must always be rejected or can always be used. Decisions must be based on the consequences of acting on outdated data.

## 5. Fresh, Stale, Expired, and Invalid Are Distinct States

A useful model distinguishes:

- **Fresh:** data age is within the freshness budget and the entry meets contract.
- **Stale:** past the fresh threshold, yet still within the stale window allowed for certain situations.
- **Expired:** past the lifetime allowed for retention or serving under cache policy.
- **Invalid:** unusable due to wrong version, wrong schema, revocation, corruption, or invariant violation.

Expired does not necessarily mean invalid. A TTL-expired entry may remain physically in the cache and be served temporarily if stale policy permits. Conversely, an entry still within TTL that holds revoked access permissions must be invalidated immediately upon a reliable revocation signal.

Represent freshness and validity as two separate axes:

| | Valid | Invalid |
|---|---|---|
| Fresh | Usable if business-appropriate | Do not use despite being recent |
| Stale | Use only within defined stale policy | Do not use |

## 6. TTL, Stale-While-Revalidate, and Stale-If-Error

Some cache policies allow serving stale data during refreshes:

### 6.1. Stale-While-Revalidate

Right after an entry passes its freshness TTL, the system can return the stale copy for a short window while refreshing in the background. Callers avoid waiting on the refresh, and the cache gradually updates with fresh data.

Conditions to define:

- Maximum stale window.
- Single refresh vs. concurrent refreshes.
- Whether callers receive metadata indicating a stale response.
- Separate deadlines and retry budgets for refreshes.
- Up to what point stale data may be used if refresh fails.

### 6.2. Stale-If-Error

When the origin or dependency fails, the system may use the latest stale copy within a bounded limit to preserve functionality. This helps for low-sensitivity data, but is dangerous for data where wrong decisions carry high impact.

For example, a product page can briefly display an older description; payment confirmations or access control decisions should not rely on stale copies if policy requires current state.

### 6.3. Do Not Merge the Two Windows into One

Freshness TTL and stale-if-error window should be configured, measured, and reported separately. An entry might be fresh for 60 seconds, served stale for up to 120 additional seconds when refreshes fail, and then rejected. These numbers are illustrative and must be defined by business needs.

## 7. Cache Invalidation and Origin Changes

TTL limits copy age, but is not the sole way to keep data accurate. When the source changes, the system can:

- Invalidate keys immediately after commit.
- Emit events for cache subscribers to delete or update copies.
- Increment versions/epochs so old cache keys are no longer queried.
- Use write-through to update cache along the write path.
- Use read-through or cache-aside to reload on demand.
- Accept eventual consistency within a defined window.

Invalidations can be lost, delayed, or processed out of order. Thus, testing must verify both the event path and the TTL fallback mechanism.

### 7.1. Invalidate Before or After Commit?

Deleting the cache before the source transaction commits allows concurrent requests to read old values from the source and write them back into the cache. Invalidating after commit risks lost events leaving stale data until TTL expires. Design ordering, transactions/outboxes, and versions to handle race conditions.

### 7.2. Versioned Keys

One way to avoid reusing stale entries is embedding versions or generations in cache keys. When the source changes, a new generation is published; new requests query the new key. This reduces reliance on synchronously deleting every entry, though generation storage and old-key expiration must be managed.

### 7.3. Negative Caching

Caching "not found" results can also create stale data. A newly created record can still be reported as nonexistent if a negative cache remains active. Negative result TTLs typically require separate consideration and invalidation upon creation.

## 8. Staleness in Multi-Layer Systems

A result can pass through multiple caches:

1. Database replica.
2. In-service cache.
3. Distributed cache.
4. API gateway or reverse proxy.
5. CDN.
6. Browser or client app.

If each layer has its own TTL, total data age does not necessarily equal the TTL of the layer closest to the origin. A layer can re-cache an already stale response and start a new TTL. Therefore, propagate source timestamps/versions or age metadata across all layers.

### 8.1. Cumulative Data Age

If a service receives a 30-second-old copy, internal cache holds it 60 seconds more, and a CDN holds it 90 seconds more, the end caller may see data around 180 seconds old or older depending on refresh behavior and `Age` metadata. Do not blindly sum TTLs if cache layers revalidate; measure end-to-end.

### 8.2. HTTP Caching and Age

With HTTP caching, headers such as `Cache-Control`, `Age`, `Date`, `ETag`, and `Last-Modified` express lifetimes and revalidation. Understand the semantics of each proxy/CDN and shared/private cache configurations. Do not configure `max-age` across multiple layers without verifying how `Age` is updated.

### 8.3. Client Cache

Mobile apps or browsers may keep copies after the server invalidates. For freshness-sensitive data, apply versioning, push invalidation, or client-side revalidation. The server cannot assume clearing its own cache removes copies on user devices.

## 9. Replication Lag and Caches Can Compound Staleness

Caches often read from a replica to offload the primary. If the replica lags, data is already stale before being cached. TTL then measures only time since cache write, not time since source commit.

Tests must:

- Perform a write with a known transaction ID or version.
- Measure time until the replica sees that version.
- Read through the cache and record the source version.
- Compare source commit, replica apply, and cache write timestamps.
- Verify the cache does not refresh TTL for a version older than one already observed.

For read-your-writes requirements, systems may need to read from the primary, pass consistency tokens, or wait for the replica to reach a minimum sequence. A stale cache hit must not bypass consistency requirements just because its TTL has not expired.

## 10. Clocks, TTL, and Time Boundaries

Time-based TTLs can drift when system clocks change, nodes suffer clock skew, or processes restart. Verify whether implementations use wall clocks, monotonic clocks, or expiration timestamps from a shared source.

### 10.1. Monotonic Time vs. Wall Clock

Monotonic clocks suit measuring intervals within a single process because they do not jump backward when system clocks adjust. Wall clocks are useful for cross-system timestamps, but can drift or be adjusted.

If a cache stores absolute expiration timestamps, nodes must have adequately synchronized clocks or rules to handle skew. If relative TTLs are used on a cache server, verify when TTL starts counting and which server tracks it.

### 10.2. Testing Exact Boundaries

For a 60-second TTL, verify:

- Before TTL expiration.
- Right near TTL expiration.
- Immediately after TTL expiration.
- After the stale window ends.
- Under permissible clock skew.
- Across node restarts or cache failovers.

Do not use long sleeps and expect millisecond precision when schedulers and clocks do not guarantee it. Use controllable clocks or test hooks where possible; verify elapsed intervals and actual state rather than assuming test threads wake at exact boundaries.

## 11. Cache Stampede When Many Entries Expire

If many keys hit TTL expiration together, concurrent requests may call the origin to refresh. This is a cache stampede. An origin just recovering from overload can be struck by a wave of refreshes and overload again.

Common mitigations:

- Request coalescing/single-flight: one refresh per key while other requests wait or use stale data if allowed.
- TTL jitter: scatter expiration times.
- Concurrency-bounded background refresh.
- Bounded refresh queues and retry budgets.
- Appropriately timed negative caching.
- Small-batch warm-up instead of loading all keys simultaneously.

Tests must expire many keys together and observe origin call counts, concurrency, queues, and latency. Verify refresh failures do not cause every caller to launch a new origin request.

## 12. Rules for Using Stale Data by Risk Level

A stale policy should classify data by the consequences of staleness:

| Data Type | Examples | Rules to Consider |
|---|---|---|
| Low-sensitivity content | Descriptions, images, help articles | May permit stale-while-revalidate within limits |
| Reference data | Catalogs, display configurations | Short stale window if version and scope are valid |
| Operational data | Inventory, processing status | Tight age limit; verify before write decisions |
| Transaction state | Payments, orders, refunds | Read consistent source or query transaction when outcomes matter |
| Permissions and security | Roles, access rights, token revocation | Do not serve stale past freshness/revocation budget |
| Aggregated data | Reports, dashboards | Delay acceptable if update timestamp is disclosed |

Do not treat this table as a standard TTL specification. Product teams and data owners must define concrete freshness budgets, origin-error behavior, and stale-state signaling.

### 12.1. Degraded Responses

When using stale data, responses can include metadata such as `dataAge`, `sourceVersion`, `stale`, or `asOf`. Callers can display when data was updated or avoid executing unsafe operations.

Do not leave freshness metadata only in internal logs if callers need it to decide whether to use the result. Also avoid leaking sensitive internal details via metadata.

## 13. Freshness and TTL Test Scenarios

Each scenario needs data type, source version, update time, TTL, stale budget, expected behavior, and reconciliation method.

| Scenario | How to Trigger | What to Verify |
|---|---|---|
| Fresh hit | Read entry within freshness TTL | Cache hit returns exact version and age |
| TTL boundary | Read just before and after expiry | Fresh/stale/expired states match contract |
| Stale-while-revalidate | Fresh TTL expires while origin healthy | Caller receives stale per policy; refresh runs boundedly |
| Stale-if-error | TTL expires then fail origin | Stale used only within stale budget |
| Overly stale | Keep origin failed until stale budget expires | Reject or return degraded response per contract |
| Replica lag | Delay replica behind primary | Cache does not hide stale version |
| Invalidation race | Write source concurrently with read requests | Old entry not written back after invalidation |
| Negative cache | Cache not-found then create record | Not-found entry invalidated properly |
| Cache stampede | Expire TTL on many keys concurrently | Refresh concurrency and upstream load are bounded |
| Clock skew | Skew node clock within test limits | TTL and age not miscalculated outside policy |
| Cache failover | Switch to new node/cache | Freshness metadata and versions preserved |
| Multi-layer cache | Cache at service and proxy/CDN | End-to-end age does not exceed freshness budget |

## 14. How to Run a Reproducible Stale-Data Test

Reference workflow:

1. Create a record with a unique ID and initial version.
2. Record source updated timestamp or commit sequence.
3. Read through the cache path and confirm the version is cached.
4. Update the source to a new version.
5. Trigger invalidation or let TTL run per scenario.
6. Read at predefined checkpoints.
7. Record version, age, cache status, and source status on every read.
8. Slow down or disconnect dependencies if the scenario requires.
9. Verify stale policy, caller behavior, and time bounds.
10. Restore dependencies, refresh, and reconcile versions.

Use controllable clocks or test APIs to control time. If real waiting is required, use deadlines with safety margins and record actual timestamps; avoid assuming test threads wake at exact TTL boundaries.

### 14.1. Verifying No Artificial TTL Resets

Generate data from a lagging replica, write to cache, and observe the source timestamp. Then read repeatedly from cache. Confirm age continues increasing from the source update timestamp rather than resetting to zero on every cache hit.

### 14.2. Verifying Delayed Invalidation

Commit a new version and delay the invalidation event. During that window, check whether the cache serves the old version, whether responses indicate staleness, and whether write actions are blocked if strict freshness is required.

### 14.3. Verifying Stale-If-Error

Let an entry exceed its fresh TTL, then fail the origin. Verify the system serves stale data only within the permitted window, records actual age, and transitions to unavailable or backup source once the stale budget expires.

## 15. Pass Criteria

Criteria must follow the data contract. A test can specify:

- Source timestamps or versions are preserved across the cache path.
- Data age is measured from the appropriate source reference point.
- Cache does not reset data age simply upon re-reading entries.
- Fresh, stale, expired, and invalid are clearly distinguished.
- TTLs and stale windows are enforced correctly at each layer.
- Stale data is served only for permitted data types and conditions.
- Data beyond its freshness budget is not used for sensitive decisions.
- Invalidation and versioning prevent version regressions beyond policy.
- Refreshes enforce concurrency limits, deadlines, and retries.
- Cache stampedes do not overload dependencies.
- Clock skew and missing metadata are handled per rules.
- Callers receive sufficient metadata to know result timing/version when needed.
- Latency/availability SLIs and data correctness both meet criteria.
- Evidence allows computing age and reproducing stale-usage decisions.

A fast cache hit returning data stale beyond limits must fail freshness requirements despite good latency. Conversely, a stale response within approved bounds can be valid degraded-mode behavior when the origin fails.

## 16. Example: Inventory and Order Acceptance Decisions

Suppose a product page displays inventory cached for 30 seconds. A transaction just sold out the product at the primary source, but the invalidation event is delayed.

### 16.1. Separating Display from Write Decisions

The product page can show the latest inventory alongside an update timestamp, while order placement must check inventory at a sufficiently consistent source or use an atomic reservation mechanism. Never treat numbers displayed from cache as a guarantee of holding stock.

### 16.2. Test Scenario

1. Write inventory version 41 with quantity 1.
2. Load version 41 into cache.
3. Sell/reserve the item at origin, creating version 42 with quantity 0.
4. Delay invalidation for version 42.
5. Read the product page during the freshness/stale window.
6. Attempt to place an order via the write API.
7. Restore invalidation and re-read the cache.

### 16.3. Pass Criteria

- Display responses carry source version/age per contract.
- Order placement API does not accept a second transaction solely based on stale cache.
- Delayed invalidation causes no overselling.
- Once the stale budget expires, the system stops presenting the data as fresh.
- Logs and transaction evidence link version 41, version 42, and order decisions.

## 17. Example: Stale Cache When Dependency Is Unavailable

A user profile service fetches data from an interrupted dependency. The cache holds a copy updated 90 seconds ago; freshness TTL is 60 seconds and stale-if-error window is 120 seconds.

Under this illustrative policy, data may be served as stale within the allowed age window while the dependency is failing. Responses must mark the update time so callers know. Once age exceeds the stale-if-error limit, the service must switch to defined behavior such as returning unavailable or asking the caller to retry later.

Do not apply the same policy to access permissions or transaction states where the cost of acting on stale data is higher. Freshness budgets and stale budgets must be approved per data type.

## 18. Observability and Evidence to Retain

To prove a result was used at a valid time, collect:

- Appropriately protected keys or record IDs.
- Source version, source updated timestamp, or commit sequence.
- Replica observed/applied version if applicable.
- Cache write time, expiry time, and cache status.
- Response generated time and age at return time.
- Caller operation ID and consumption time.
- Active TTL, stale window, and policy version.
- Invalidation event ID, publish/consume times, and processing outcomes.
- Refresh attempts, latency, errors, and concurrency.
- Cache hits/misses, stale hits, expired rejects, and fallback counts.
- Clock offsets or relevant time-synchronization status.
- Latency SLIs, error rates, and dependency health.

Do not log sensitive payloads or tokens solely to prove freshness. Use IDs, versions, and timestamps sufficient for reconciliation. Ensure timestamps have explicit timezones and distinguish event time from ingestion time.

### 18.1. Useful Metrics

- Data age histogram by data class.
- Stale response count and stale response age.
- Cache hit/miss/expired/invalid counts.
- Refresh success/failure and refresh duration.
- Invalidation lag and invalidation failures.
- Replica lag or version gap.
- Stampede/coalesced request count.
- Upstream QPS from cache refreshes.
- Share of responses exceeding the freshness budget.

Avoid attaching individual record IDs as metric labels if that creates high cardinality. Use bounded data classes or cache namespaces; keep per-record details in controlled traces/logs.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating TTL as data age | Cache entry may already be stale when written | Preserve source timestamp/version |
| Resetting TTL on every cache hit | Stale data retained indefinitely | Separate cache retention from source freshness |
| Treating expired TTL as requiring immediate deletion in all cases | Misses valid stale-if-error | Define fresh, stale, and expired separately |
| Using stale for all data types | Sensitive decisions rely on old state | Classify by business risk |
| Failing to pass Age/version across layers | Callers do not know how old data is | Track freshness end-to-end |
| Reading lagging replica then caching with new TTL | Extends stale data unexpectedly | Check version and source update time |
| Relying solely on invalidation events | Lost or delayed events leave cache stale | Combine version, TTL, and reconciliation |
| Refreshing all keys concurrently | Cache stampede overloads origin | Single-flight, jitter, and concurrency limits |
| Using wall clock without accounting for skew | TTL and age wrong across nodes | Sync clocks or use sequences/monotonic durations |
| Measuring cache hit ratio only | Cache is fast yet data may be stale | Measure data age and stale responses |
| Not testing negative caches | New records still reported nonexistent | Dedicated TTL and invalidation on creation |

## 20. Pre-Conclusion Checklist

- [ ] Classified data by freshness requirement and stale-usage risk.
- [ ] Identified source update time, observed time, and cache write time.
- [ ] TTL has unambiguous semantics and starting point.
- [ ] Data age is measured from the appropriate source reference point.
- [ ] Fresh, stale, expired, and invalid are distinct states.
- [ ] Stale-while-revalidate and stale-if-error have separate bounds.
- [ ] Invalidation, versioning, and replication lag have been tested.
- [ ] Multi-layer caches do not artificially reset data age.
- [ ] Clock skew, counter/version regressions, and missing timestamps are handled.
- [ ] Cache stampedes are bounded via coalescing, jitter, or concurrency control.
- [ ] Callers receive freshness metadata when needed to decide usage.
- [ ] Data exceeding freshness/stale budgets is not used improperly.
- [ ] Latency/availability SLIs are evaluated alongside data correctness.
- [ ] Scenarios cover TTL boundaries, dependency failures, invalidation races, and cache failovers.
- [ ] Evidence of versions, timestamps, policies, and responses is saved for reproducibility.

TTL is only one part of a freshness policy. To know whether a result is still usable, the system must preserve data origin and version, measure age from an appropriate reference point, distinguish stale from invalid, and enforce stale policies by business risk. Testing must cross TTL boundaries, invalidation, replica lag, multi-layer caches, and dependency failures. Only when responses can be reconciled via version, timestamp, policy, and caller state can a team prove stale data is used strictly within accepted limits.
