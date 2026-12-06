# Verifying Behavior When Caches Lose Data or Become Unavailable

Caches reduce latency and load on primary data systems, yet they also introduce an architectural dependency. When a cache loses data, restarts, experiences a network partition, or becomes unreachable, the service may suddenly route all requests to the underlying database or origin API. Without limits, a minor cache outage can trigger a cache stampede, exhaust connection pools, and bring down the primary data source as well. Conversely, if an application relies on a cache as its sole datastore without recovery mechanisms, losing the cache becomes business data loss.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, teams must clearly prove what types of data the cache holds, where that data can be regenerated from, what staleness is tolerated, how the application behaves when the cache loses data or becomes unreachable, and how recovery proceeds without overloading origin data sources. ORR must verify actual behavior through tests, metrics, alerts, and runbooks. Simply configuring a TTL or running a multi-node cluster is insufficient to prove service readiness.

## 1. Identifying the Cache's Role and Data Owners

Before evaluating failure modes, distinguish whether the cache holds rebuildable copies or participates in storing primary-value state. This distinction directly dictates how cache loss is handled.

### Cache as a Rebuildable Copy

In the standard model, the database or primary data system is the source of truth, while the cache holds copies for fast reads. If the cache loses all entries, the application can reload from the primary source. However, reloading requires rate limits, concurrent cache-miss handling, and origin protection.

Example: Catalog API stores product names, descriptions, and images in Redis. Authoritative data resides in the product database. When Redis loses data, the application reads from the database and repopulates the cache. Here, the cache can be re-warmed from the authoritative source.

### Caches Holding Unpersisted State

Some systems use caches or in-memory stores for temporary writes, holding sessions, queues, idempotency records, workflow state, or asynchronously persisted updates. In those cases, losing the cache can lose information not stored anywhere else.

Example: an application uses Redis to store sessions or received jobs not yet flushed to a durable queue. If Redis is flushed or loses all nodes before data persists elsewhere, the application loses active sessions or queued work. Such data cannot be called "disposable cache" without backups or regeneration paths.

### Cache Data Classification Table

| Data type | Authoritative source | Impact of cache loss | Behavior to define |
|---|---|---|---|
| Catalog content, metadata | Database or content store | Increased latency and read load | Throttled reload, approved stale serving per policy |
| Aggregated query results | Database or compute service | Increased computation load | Recompute, cap concurrency, optionally serve stale within bounds |
| User sessions | Identity/session store or alternate auth mechanism | Users logged out or lose sessions | Require re-authentication; never forge sessions |
| Permission/authorization cache | Identity or policy service | Risk of improper access if stale | Define TTL, revocation behavior, fail-closed if unverifiable |
| Idempotency records | Database or durable store | Risk of duplicate transactions | Recover from durable source; never rely solely on cache for deduplication |
| Pending jobs or messages | Durable queue or database outbox | Lost work if unpersisted | Acknowledge acceptance only after durable persistence |
| Rate-limit counters | Distributed counters or gateway policies | Limits reset or temporarily relaxed | Pick fail-safe mode, fallback quotas, and sync method |
| Transactional/financial data | Ledger or authoritative database | Incorrect balances or lost integrity | Never use cache as write source of truth; reconcile and recover from origin |

For each keyspace or data group, record owner, authoritative source, regeneration method, maximum freshness, retention, and loss impact. If no authoritative source can be identified, that architectural gap must be resolved before treating the cache as rebuildable.

## 2. Cache Patterns and Dependency Paths

The cache access strategy determines how the application reacts to cache misses or cache unavailability.

### Cache-Aside (Lazy Loading)

The application reads the cache directly. If absent, it queries the primary source and writes the result into the cache. This is common because the application controls what is cached and when it loads.

~~~text
Client -> Application -> Cache
                         |
                    cache hit?
                      /   \
                    yes    no
                    |       |
                 return   Read source
                            |
                         Set cache
                            |
                          return
~~~

Strengths: only accessed data gets cached. Risks: concurrent misses on a key hit the source simultaneously; cached data turns stale if invalidation fails; and cache outages shift full read load onto the database.

### Read-Through

The application reads through a cache layer responsible for fetching from the origin on misses. This centralizes loading logic inside the cache provider or library, though concurrency, timeouts, retries, and origin error reporting still require verification.

### Write-Through

On writes, the application or cache layer updates the durable source and cache synchronously. Define write order, transaction boundaries, and behavior when one succeeds and the other fails. If the database commits while cache update fails, invalidate or repair the cache.

### Write-Behind / Write-Back

The application writes to the cache first, and a worker flushes changes to the durable source later. This lowers write latency, yet risks data loss if the cache holds the only copy during the delay. Use only with verified durability, replication, persistence, replay, and recovery. Without proving those guarantees, never confirm business success merely because data entered the cache.

### Write-Around

Writes go directly to the origin, bypassing the cache; the cache populates on subsequent reads. This avoids caching infrequently read writes, though it can cause misses immediately after writes. Invalidate old keys to avoid returning pre-update values.

### Strategy Comparison

| Strategy | Reads | Writes | Risk on cache data loss |
|---|---|---|---|
| Cache-aside | App reads cache, loads origin on miss | Usually writes origin then invalidates/updates cache | Miss spikes and load flooding the origin |
| Read-through | Cache loads on miss | Implementation-dependent | Cache layer may generate concurrent load unless coalesced |
| Write-through | Reads cache | Updates origin and cache in write flow | Must handle partial failure when one side succeeds and the other fails |
| Write-behind | Reads cache | Writes cache first, origin later | Unflushed writes can be lost if durability is insufficient |
| Write-around | Reads cache, loads origin on miss | Writes straight to origin, usually invalidates cache | Post-write misses and stale data if invalidation fails |

ORR must know which pattern each data flow uses. One system may use cache-aside for catalogs, write-through for config, and write-behind for telemetry. Never assume all keys share identical semantics.

## 3. Failure Modes to Evaluate

"Cache down" is not a single scenario. A cache may still respond while losing partial keys, serving stale values, rejecting writes, splitting across network partitions, or restarting empty.

| Failure mode | Symptoms | Potential consequences |
|---|---|---|
| Total data loss (flush/eviction/restart) | Cache misses surge, hit ratio plunges | Read load floods origin, latency spikes |
| Partial data loss | Some keys vanish or a shard goes down | Uneven errors, hot keys create localized load |
| Cache unreachable | Timeouts, connection refused, DNS/TLS/network errors | Requests stall, fall back, or fail fast |
| Read-only cache | GET succeeds while SET/DEL fails | Prolonged staleness, incomplete invalidation |
| Write-only cache | SET succeeds while GET fails or returns unreadable data | App cannot read fresh writes, indeterminate state |
| Corrupt/wrong cache data | Deserialization errors, schema mismatch, bad checksums | Request failures or invalid data usage |
| Synchronized TTL expiry | Many keys expire simultaneously | Thundering herd on the origin |
| Cold start | New node or cluster lacks hot keys | Latency and load rise during warm-up |
| Network partition | Clients observe divergent cache states | Inconsistency, split-brain, or repeated failovers |
| Hot key / overloaded node | One key or shard sees excessive traffic | Latency climbs while overall cache appears healthy |
| Unexpected eviction | Keys evicted due to memory pressure | Abnormal misses and premature data loss |
| Replication lag / failover | Lagging replica promoted | Stale reads or lost recent writes |

For each failure mode, define detection, blast radius, application behavior, load limits, and recovery criteria. Never rely on a TCP port health check alone to declare a cache ready; connectability does not prove reads, writes, replication, or persistence work.

## 4. Distinguishing Cache Miss, Cache Unavailable, and Cache Data Loss

These three states require distinct handling:

- **Cache miss:** Key does not exist or expired. This may be normal; the application reads the origin and can repopulate.
- **Cache unavailable:** The application cannot execute cache operations due to timeouts, connection errors, overload, or auth errors. It cannot tell whether the key exists.
- **Cache data loss:** Previously stored data disappeared due to flush, eviction, node failure, replication issues, or operator error. It may be regenerated from the origin, but completeness and accuracy must be checked.

Never silently turn all cache errors into cache misses. When the cache is unavailable, the application may try reading the origin, yet fallbacks must be metered and capped. If the cache returns corrupt data, isolate affected keys or namespaces and raise an incident rather than serving unverified content.

### State-Based Handling Model

| State | Recommended behavior | Limits |
|---|---|---|
| Valid hit | Return cached entry | Verify schema, version, and freshness per policy |
| Normal miss | Read origin, then populate cache | Coalesce same key, apply timeouts and rate limits |
| Mass misses after flush | Controlled reload | Prioritized warm-up, cap concurrency |
| Cache timeout/unavailable | Bypass cache or serve degraded response per policy | Bulkheads, deadlines, circuit breakers, origin load caps |
| Read-only cache | Read valid data if allowed | Do not assume invalidation/refresh succeeds; monitor stale age |
| Corrupt cache data | Isolate key, read origin if safe | Do not deserialize/serve invalid data; log and alert |
| Origin unreachable | Serve stale data only inside approved freshness window or reject | Never exceed maximum staleness; never use stale data for sensitive transactions |

## 5. Cache Miss Storms and Protecting the Data Source

When a cache loses data, traffic normally absorbed by the cache shifts to the database or origin service. If the origin is not sized for full load, cascading failure follows: database slows, requests queue, pools saturate, retries multiply, and load spirals.

### Thundering Herd

A thundering herd occurs when many concurrent requests notice the same key missing and query the origin together. For instance, a homepage key receiving thousands of requests per second hits TTL expiry, triggering thousands of simultaneous database queries.

Herd mitigations:

- **Request coalescing / single-flight:** Only one request fetches the key; others await the shared result within a bound.
- **Per-key lock with TTL:** Short lock preventing multiple workers from refreshing together; handle dead lock owners and timeouts.
- **TTL jitter:** Random offsets so keys do not expire in lockstep.
- **Refresh-ahead:** Refresh hot keys prior to expiry while origin is healthy.
- **Probabilistic early refresh:** Selected requests refresh slightly early under controlled probability.
- **Stale-while-revalidate:** Serve valid stale copies while one worker refreshes.
- **Prioritized warm-up:** Load critical keys first instead of scanning the whole database at once.

Request coalescing requires waiter timeouts and waiter limits. If the loader fails, never hold locks indefinitely or leave all requests hanging forever.

### Protecting the Primary Source

When cache misses climb, control origin load:

1. Cap concurrency per dependency and query type.
2. Set timeouts shorter than overall request deadlines.
3. Apply rate limits or admission control to non-essential queries.
4. Prioritize critical journeys; shed deferrable requests early.
5. Use bulkheads so cache fallback cannot exhaust entire connection pools.
6. Cap retries and avoid stacked multi-layer retries.
7. Place circuit breakers on the primary source if it saturates.
8. Warm up in rate-limited batches while monitoring load.

Never permit uncapped database fallback merely because the cache is considered secondary. A cache outage can multiply origin traffic manyfold; test origin capacity under full cache-miss scenarios.

### Example Load Calculation After Cache Loss

Suppose a service handles 4,000 requests/second; normally cache hit ratio is 95%, so the primary sees around 200 reads/second for this flow. When the cache empties, if every request hits the origin, read load jumps from ~200 to 4,000 reads/second—roughly a 20x surge. This is illustrative only; real load depends on coalescing, key distribution, query shape, cache tiers, and write traffic.

ORR must compare origin capacity against controlled fallback load, not just normal cached traffic.

## 6. Defining Freshness, TTL, and Stale-While-Revalidate

TTL (time to live) sets how long an entry remains valid before expiring. TTL alone does not guarantee correctness or freshness. Origin data can mutate before TTL expires; conversely, entries can vanish before TTL due to eviction or restarts.

### Setting TTL by Data Semantics

| Data | TTL considerations |
|---|---|
| Infrequently changing static content | Longer TTL, invalidate on publish |
| Catalog/metadata | TTL matched to mutation rate and staleness impact |
| Search results | Short TTL or cache by canonicalized query |
| Pricing/promotions | TTL aligned with effective windows and business rules |
| Inventory | Tight freshness if used to commit orders; display-only caching optional |
| Permissions/sessions | TTL, revocation, and token validity must align |
| Rate-limit counters | Counting windows, accuracy, and reset behavior |
| Transactional data | Never treat cache as authoritative; query authoritative system when accuracy is required |

### TTL vs. Maximum Staleness

TTL typically governs when a cache entry expires. Maximum staleness is the business cap for serving an outdated copy, including during stale fallback. These two values can differ.

For example, an entry has a 60-second TTL; during a transient origin outage, the app may serve stale product descriptions for up to 3 extra minutes. Past that limit, stop serving stale data or return unavailable. For account balances, stale fallback may be prohibited completely.

### Stale-While-Revalidate

Stale-while-revalidate allows returning stale data inside a freshness window while refreshing in the background. Define:

- Which data types permit stale serving.
- Maximum stale age and maximum degraded duration.
- Maximum concurrent refreshes per key.
- Backoff and alerts when refreshes fail.
- Whether stale data still satisfies current access permissions.
- Whether the app rejects or falls back differently past expiry.

Never use stale-while-revalidate for data needing immediate permission checks or strict correctness without adequate verification. A cached object may remain valid in content while violating revoked roles.

## 7. Consistency and Invalidation

Because caches create extra copies of data, teams must define how copies update or invalidate when the primary source changes.

### Cache Invalidation

When data changes, the application can:

- Invalidate keys so the next read reloads.
- Update the cache right after primary commit.
- Emit events for consumers to update or purge keys.
- Use versions/generations so stale keys are no longer read.

Asynchronous invalidation can suffer lag or lost events. Define retries, dead-letters, replay, and consumer lag detection. If invalidation events vanish, stale data can persist beyond intended TTLs.

### Race Condition Between Write and Cache Fill

A common sequence:

1. Request A reads an old value from the database.
2. Request B updates the database and deletes the cache entry.
3. Request A finishes late and writes the old value into the cache.

The cache now holds stale data after invalidation. Reduce risk via versioning, compare-and-set, fencing tokens, write ordering, or populating caches only from confirmed commits. Exact mechanisms depend on the cache engine and transaction model.

### Versioned Keys

Embedding version/generation into keys reduces reliance on deletions. When data updates, increment the active version; old keys go unreferenced and expire naturally. This requires a reliable version source and preventing instances from seeing divergent generations for too long.

### Eventual Consistency

If caches update asynchronously, a consistency delay window exists. Define maximum tolerable lag, consumer lag observability, and breach behavior. For journeys requiring read-your-writes, users who just updated data may need primary reads or version tokens ensuring they see their own write.

Never declare a cache "consistent" merely because it uses a TTL. TTL bounds entry lifetime, but does not resolve races, lost invalidation events, or lagging replica reads.

## 8. Eviction, Memory Pressure, and Memory Limit Policies

Caches typically operate with memory caps. When limits are hit, engines evict entries via LRU, LFU, TTL, or custom policies. Eviction is normal behavior, yet surging eviction rates cut hit ratios and drive up origin load.

Questions to answer:

- What load baseline determines memory limits and headroom?
- What is the eviction policy and which keys get retention priority?
- Are TTL-bound keys separated from non-TTL keys?
- Do oversized or hot keys consume disproportionate memory?
- When eviction spikes, does the app protect the primary source?
- Are limits isolated per tenant or namespace so one group cannot starve memory?
- Do alerts fire before reaching memory-pressure thresholds?

Never use a cache for durable state if eviction policies can drop keys without backups. If a cache stores sessions or counters requiring durability, evaluate persistence, replication, backups, and data-loss behavior separately.

## 9. Cache Clusters, Replication, and Failover

Distributed caches may use primary/replica topologies, sharding, cluster modes, or independent nodes, each with distinct data loss and consistency properties.

### Replication Does Not Mean Zero Data Loss

Asynchronous replication introduces replication lag. If a primary fails before replicas receive recent writes, failover promotes a replica missing those writes. For rebuildable caches, this creates extra misses; for sessions, idempotency records, or write-behind buffers, it loses critical state.

Define:

- Is replication synchronous or asynchronous?
- How is replica lag measured and alerted?
- What are replica promotion criteria?
- How many writes can be lost during failover?
- Can clients read from stale replicas?
- Post-failover, is the keyspace re-warmed?
- Is there risk of split-brain or clients writing to the old primary?

### Failover and Client Behavior

Clients must discover new endpoints, refresh connection pools, and handle in-flight requests. DNS failover or service discovery may cache records and take time to converge. Rapid connection retries across every instance can hammer a cluster while electing a new primary or recovering.

Use timeouts, backoff/jitter, and reconnect limits. Post-failover, never assume all keys remain intact; monitor hit ratios, memory, replication health, and origin load.

### Multi-Tier Caching

Some architectures combine L1 in-process caches with L2 distributed caches. If L2 fails, L1 can still serve partial data, though instances may hold diverging versions. Define:

- TTLs and maximum staleness per tier.
- Cross-instance invalidation mechanisms.
- Behavior when L1 hits while L2 is unavailable.
- How to prevent every instance from loading the same key from the origin simultaneously.
- How sensitive data is purged from local caches upon revocation.

L1 caches reduce load during L2 outages, yet never assume every node holds identical content or identical freshness.

## 10. Cold Starts and Warm-Up Procedures

A cold start occurs when a cache is newly provisioned, restarts, or loses most hot keys. Hit ratios drop and the origin absorbs extra traffic. Warm-up preloads critical data to soften the impact.

### Selecting Data to Warm Up

Avoid scanning the entire database to preload everything if most data goes unread. Choose keys based on:

- Critical journeys needing immediate service.
- Measured access frequency and hot keys.
- Entry size and loading cost.
- Required freshness.
- Data sensitivity and access permissions.
- Origin capacity to absorb warm-up load.

Warm up in batches prioritizing critical keys via snapshots or background jobs. Cap concurrency and rate, pausing automatically if origin latency or error rates climb.

### Warm-Up Must Not Create a New Load Spike

If every instance boots simultaneously and loads the same key list, warm-up itself creates a thundering herd. Stagger timing, use small batches, add jitter, and coordinate loaders. For hot keys, use single-flight or precompute once and share.

### When Not to Warm Up

Never pre-warm user-specific access-controlled keys unless you know those users are active. Never dump all sensitive data into caches merely to boost hit ratios. For personal or tenant-isolated data, warm-up must preserve partitioning and access policies.

## 11. Protecting Data and Access Rights in Caches

Caches hold sensitive data only briefly, yet remain data stores requiring protection. Evaluate:

- Encryption in transit and at rest as required.
- Authentication, ACLs, network isolation, and least privilege.
- Namespace/keyspace separation across environments or tenants when needed.
- Avoiding predictable keys that could expose another tenant's data.
- Never logging sensitive keys/values in debug or slow logs.
- Aligning TTLs and purges with user/session revocation.
- Protecting backups, snapshots, and dumps like origin data.
- Never sharing caches across incompatible environments or permission scopes.

### Cache Keys Must Include Appropriate Permission Context

If responses vary by tenant, user, role, locale, or policy, keys must distinguish every context affecting output. If two users with different privileges share a key, one user's response leaks to the other.

For instance, a document list cache key may require tenant ID and applicable policy/version. Keying solely by URL path fails whenever output depends on identity or permissions.

### Permission Revocation and Cached Data

When permissions are revoked, cached permissions or responses may stay valid until TTL expires. Define maximum revocation lag, proactive invalidation mechanisms, and behavior when the identity provider is unreachable. For sensitive permissions, never rely on stale caches to authorize actions if policy mandates live verification.

## 12. Designing Fallbacks for Cache Data Loss or Unavailability

Select fallbacks based on data type, authoritative source, and load level. No single fallback policy suits all caches.

### Options

| Option | Suitable when | Risks and limits |
|---|---|---|
| Bypass cache, read origin | Origin has capacity and accuracy is required | Cap concurrency/rate; risks miss storms |
| Return stale data | Stale data allowed inside freshness window | Maximum staleness, display timestamp, check permissions |
| Disable cache-dependent feature | Feature can be suspended temporarily | Communicate clearly and protect critical path |
| Read-only / degraded mode | Reads are safe while writes/refreshes cannot be guaranteed | Avoid fake success; preserve integrity |
| Fail fast / reject early | No safe fallback exists or origin is overloaded | Clear error codes, appropriate retry-after, prevent retry storms |
| Switch to alternate cache replica/region | Replica holds valid data and capacity | Replication lag, consistency, failover, keyspace compatibility |

### Rules for Selecting Fallbacks

1. Identify whether the cache is a copy or holds unpersisted state.
2. Identify the authoritative source and regeneration path.
3. Define freshness and consistency needs per journey.
4. Assess origin capacity under full cache misses.
5. Pick fallbacks per request type; never serve stale data for every operation.
6. Set timeouts, concurrency, rates, degraded duration caps, and exit criteria.
7. Define metrics/alerts, owners, and runbooks.
8. Test both cache loss and cache recovery.

### Fail-Open and Fail-Closed in Caching

For descriptive data caches, applications can fail open by reading the origin or returning approved stale data. For permission caches, authorization caches, or transaction-deciding data, fail-closed may be required if correctness cannot be verified. Never use a cache outage to bypass authentication, authorization, or mandatory controls.

If the origin is also unavailable, transition to defined behavior: bounded stale, read-only, pending, or reject. Never retry endlessly and never return success before durable persistence.

## 13. Recovering a Cache After Data Loss

Cache recovery must be orchestrated to avoid overloading the origin or reintroducing wrong data. The sequence depends on whether the cache is a rebuildable copy or holds unpersisted writes.

### Reference Recovery Procedure

1. **Confirm incident:** determine whether cache is unavailable, missing partial keys, fully flushed, or failed over to a replica.
2. **Contain scope:** identify affected shards, nodes, namespaces, tenants, and key groups.
3. **Protect origin:** cap fallbacks, shed non-essential load, and watch database capacity.
4. **Verify integrity:** for rebuildable data, confirm origin freshness; for temporary writes, locate remaining backups, replicas, or outboxes.
5. **Restore cluster:** fix connectivity, fail over, or rebuild nodes per runbook; verify replication and persistence.
6. **Controlled warm-up:** load priority keys in batches, cap concurrency, and monitor the origin.
7. **Reopen traffic:** monitor hit ratio, latency, evictions, memory, and deserialization errors.
8. **Reconcile:** verify write-behind, sessions, idempotency, or workflow state if applicable.
9. **Exit degraded mode:** disable fallbacks only once cache and origin stabilize and data meets freshness targets.
10. **Document and improve:** record timeline, lost data, impact, recovery time, and recurrence prevention actions.

Never restore cache snapshots automatically if snapshots could hold data older than the origin. For cache-aside, rebuilding from the source of truth is usually safer. For sessions or unpersisted writes, follow a dedicated recovery workflow.

### Is a Cache Snapshot a Backup?

Cache snapshots or persistence can speed recovery, yet do not automatically equal business data backups. Verify:

- At what point in time is the snapshot consistent?
- How many writes can replication/persistence lose?
- Are snapshots encrypted and access-controlled?
- Have restores been tested on compatible cache versions?
- How is stale data detected post-restore?
- Which source holds authority when snapshot and database disagree?

If the cache is merely a rebuildable copy, snapshots optimize warm-up time. If the cache holds unflushed writes, unverified snapshots may fail RPO.

## 14. Cache Observability and Alerting

Never monitor hit ratio alone. High hit ratios can still serve wrong or stale data; dropping hit ratios can be normal post-deploy. Combine cache, origin, and user-journey signals.

| Group | Suggested metrics | What to detect |
|---|---|---|
| Cache effectiveness | Hit ratio, miss rate, bypass rate | Is cache offloading traffic as expected? |
| Availability | Connection errors, timeouts, command latency, operation success | Can the application reach the cache? |
| Resources | Memory, CPU, network, connection count, evictions | Is cache near limits or hitting hot keys? |
| Data | Entry age, remaining TTL, invalidation lag, schema errors | Is data too stale or incompatible? |
| Replication | Replica lag, failover count, persistence status | Is there write loss or stale read risk? |
| Primary source | DB QPS, connection pool, query latency, saturation | Are cache misses overloading the origin? |
| Warm-up | Warm-up progress, batch rate, loader concurrency | Is reloading controlled? |
| Application | Fallback active, stale response ratio, rejected requests | Which degraded behavior are users experiencing? |

### Actionable Alerts

- Cache connection errors or timeouts exceeding thresholds.
- Sudden hit ratio drop coinciding with rising DB QPS/latency.
- Evictions or memory pressure exceeding forecasts.
- Rising replica lag or persistence failures.
- Stale response age approaching freshness window limits.
- Rising invalidation consumer lag or dead-letter counts.
- Warm-up driving up DB saturation.
- Cache unavailable without triggered fallbacks or assigned owners.

Alerts should link dashboards, dependency owners, and runbooks. Avoid alerting on individual cache misses—misses are normal in cache-aside. Alert on rates, trends, impact, and required actions.

## 15. Testing Cache Data-Loss Behavior

Testing must prove both the application and origin handle empty or unavailable caches. Restarting an idle cache proves nothing about readiness.

### Test Matrix

| Scenario | How to simulate | What to verify |
|---|---|---|
| Completely empty cache | Fresh test namespace/cluster or flush test data | Misses surge without overloading DB; warm-up is bounded |
| Partial key loss | Selectively delete or evict test keys | Application reloads properly without returning bad data |
| Cache unavailable | Block connections or stop test nodes | Timeouts/fallbacks/fail-fast work; requests do not hang forever |
| Read-only cache | Reject write commands in test environment | Invalidation/refresh errors detected; stale behavior follows policy |
| Synchronized TTL | Expire a group of keys simultaneously | Jitter, coalescing, and rate limits curb thundering herd |
| Hot key | Concentrate load onto a single key | Cache and origin stay protected; no pool exhaustion |
| Cold start | Spin up new cluster without hot keys | Batched warm-up keeps latency and DB load within bounds |
| Replica failover | Simulate primary loss | Clients reconnect with backoff; data loss quantified |
| Corrupt data / schema mismatch | Inject wrong-version or malformed test entries | Bad entries isolated; invalid data never served |
| Lost/delayed invalidation event | Pause consumer or delay test events | Lag alerted, stale age bounded, replay works |
| Origin unavailable during miss | Simulate both failing simultaneously in test | Explicit stale/deny behavior; no false success |
| Post-outage recovery | Restore cache then ramp traffic in steps | Warm-up, hit ratio, origin, and data stabilize |

### Success Criteria

For each test, record:

- Application/cache versions and active configuration.
- Baseline load, request profile, and key distribution.
- Fault injection and start/end timestamps.
- Hits/misses, cache latency, DB QPS, pool usage, and request latency.
- Error, timeout, fallback, and stale response rates.
- Whether returned data matches authoritative source and freshness bounds.
- Whether on-call engineers receive alerts and execute the runbook.
- Whether the origin breaches limits or suffers cascading degradation.
- Recovery duration and reconciliation results.

Pass tests only when predefined criteria are met. If the application still returns responses while the database overloads or staleness breaches limits, the test fails.

### Safe Testing Practices

Run flushes, network blocks, failovers, or load tests in isolated environments first. In production, execute only with defined scope, approvals, monitoring, blast-radius caps, and abort triggers. Never flush a production cache "just to test" without origin protection and recovery plans.

## 16. Runbook for Cache Data Loss or Unavailability

Runbooks must help on-call staff distinguish normal misses from cache outages, identify affected data types, and prevent fallback load from overwhelming the origin.

### On Detection

1. Check cache availability, command latency, connection errors, memory, and replication.
2. Correlate hit ratio/miss rate with DB QPS, connection pools, and query latency.
3. Determine whether cache is completely empty, missing a shard, read-only, or network-unreachable.
4. Identify affected keyspaces and business journeys.
5. Check whether cached data is rebuildable or contains unpersisted writes/sessions/jobs.

### During Degradation

- Cap concurrency and request rate reading the origin.
- Engage circuit breakers or cache bypass per approved runbook.
- Disable or degrade non-essential features.
- Serve stale data strictly inside approved freshness windows.
- Monitor DB saturation, queues, retries, and fallback duration.
- Escalate to cache owner, database owner, and service owner.
- Notify support/business owners if user-facing behavior changes.

### During Recovery

- Confirm cache nodes/cluster stability and verify clients reconnect to the right endpoints.
- Check replication, persistence, and eviction policies.
- Batch-warm critical keys.
- Ramp traffic gradually while monitoring DB load and hit ratios.
- Verify invalidation and refresh pipelines work.
- Reconcile sessions, jobs, idempotency records, or write-behind state if caches held unpersisted data.
- Disable fallback once recovery criteria pass.
- Document timestamps, impact, data loss, and follow-up actions.

Runbooks must specify who is authorized to flush, fail over, adjust TTLs, toggle bypasses, or raise limits. Actions risking data loss or database overload require proper permissions and approvals.

## 17. Real-World Example: Catalog Cache Flushed During Peak Hours

An online store serves 4,000 requests/second on catalog pages. Redis provides cache-aside for product details and category metadata. The database handles ~700 reads/second within target latency; normally cache hits run around 95%, leaving average database read load near 200 reads/second for these endpoints.

During peak traffic, an operational command accidentally flushes the catalog keyspace. Cache misses jump near 100%, database load exceeds capacity, query latency climbs, and Catalog API connection pools begin saturating. Client retries amplify the load.

**Required behavior:** Catalog API detects the miss storm, applies request coalescing for hot keys, caps concurrent loaders, and rate-limits non-essential queries. If the origin breaches thresholds, the system serves stale data within approved freshness windows or sheds partial load. Stale cache is not used for prices/promotions past effective deadlines.

**Recovery:** The team confirms database stability, restores the cache cluster, warms frequently accessed keys in batches, and ramps traffic gradually. They monitor hit ratio, DB QPS, pool usage, p95/p99, and stale age. Once stable, they investigate the flush command, operational permissions, and keyspace safeguards.

**ORR evidence:** Cache flush test proves the origin does not overload; dashboards display miss rates, DB saturation, and fallbacks; alerts reach the right team; runbooks specify warm-up caps; flush permissions are restricted; and stale responses stay within approved limits.

These exact numbers do not apply universally. Database capacity, traffic, query cost, and key distribution must be measured in a representative environment.

## 18. Sample Cache Failure Policy

The YAML sample below documents data sources, fallbacks, and limits. Bracketed placeholders must be determined from SLOs, actual load, and business approvals.

~~~yaml
cache_read_policy:
  service: "Catalog API"
  cache:
    name: "product-detail-cache"
    pattern: "cache-aside"
    source_of_truth: "product-database"
    owner: "Catalog platform team"
  data:
    category: "product-description"
    maximum_staleness: "[approved freshness window]"
    sensitive: false
  normal:
    on_hit: "return_cached_value"
    on_miss: "coalesced_source_read_then_cache"
  cache_unavailable:
    behavior: "bounded_source_fallback"
    limits:
      source_read_concurrency: "[tested limit]"
      source_read_rate: "[tested rate]"
      request_deadline: "[approved duration]"
      fallback_max_duration: "[approved duration]"
    overload_action: "serve_approved_stale_or_reject"
  cache_data_loss:
    warmup:
      enabled: true
      strategy: "priority_batch"
      batch_concurrency: "[tested limit]"
      stop_when_source_saturated: true
  observability:
    metrics:
      - "cache_hit_ratio"
      - "cache_miss_rate"
      - "cache_operation_latency"
      - "source_read_qps"
      - "source_connection_pool_usage"
      - "stale_response_age"
      - "warmup_progress"
    alert_owner: "Catalog on-call"
  recovery:
    verify_source_freshness: true
    ramp_up_traffic: true
    reconciliation_required: false
~~~

This is a structural example, not a ready-to-apply config for every cache engine. Sessions, permissions, idempotency, or write-behind data require separate policies covering durability, consistency, revocation, and reconciliation.

## 19. Evidence Required in Operational Readiness Review

ORR must confirm the cache is either a controlled optimization or a state store with proven durability. Reviewers should trace from data to authoritative sources, failure modes, application behavior, and recovery plans.

| Topic | Evidence to inspect | Review question |
|---|---|---|
| Data ownership | Keyspace inventory, data owners, source of truth | If cache is lost, where is data rebuilt from? |
| Cache pattern | Design for cache-aside/read-through/write-through/write-behind | At what point is a write confirmed successful? |
| Freshness | TTLs, maximum staleness, invalidation, versioning | How long can stale data be used? |
| Failure behavior | Code/config, timeouts, bypasses, stale/fail-closed policies | Are cache miss, unavailable, and data loss distinguished? |
| Source protection | Capacity tests, rate limits, bulkheads, coalescing | Can the database survive cache loss or miss storms? |
| Cluster/recovery | Replication, persistence, failover, snapshot/restore tests | Can node/cluster loss destroy non-rebuildable data? |
| Warm-up | Priority key lists, batches, rates, stop conditions | Does cache reload without overloading origins? |
| Security | ACLs, network, tenant keying, encryption, retention | Can cache leak data or mix tenants? |
| Observability | Hit/miss, latency, evictions, DB load, stale age, alerts | Can the team detect cache loss impact? |
| Runbook | Operator permissions, bypass, warm-up, failover, reconciliation | Can on-call respond without data loss or overload? |
| Testing | Flush, unavailable, cold start, hot key, failover, recovery | Was behavior verified on the right version? |

### Minimum Readiness Criteria

Before service handover, demonstrate:

- Every cached data group has an owner and authoritative source.
- Cache-only state is identified with matching durability/recovery mechanisms.
- Cache miss, cache unavailable, data loss, and data corruption have distinct handling.
- TTLs, freshness windows, and invalidation satisfy business requirements.
- Cache loss does not overload the primary source under tested profiles.
- Coalescing, rate limits, bulkheads, or equivalent safeguards are verified.
- Warm-up and reconnection are bounded, stoppable, and metered.
- Replication/failover data loss limits are clearly understood.
- Cache keys and access controls isolate data per tenant/user.
- Dashboards, alerts, and runbooks are handed over to the right owners.
- Cache loss and recovery scenarios have been tested per risk level.

If a cache holds sessions, jobs, idempotency records, or write-behind data without a reliable recovery source, never classify it as a rebuildable cache. Document the risk, owner, and remediation decision before ORR concludes.

## 20. Common Pitfalls

**Assuming caches can always be wiped.** Caches may hold unpersisted state. Classify every keyspace and identify authoritative sources.

**Turning all cache errors into misses.** Unavailability differs from missing keys. Without differentiation, applications flood databases uncontrollably.

**Not testing cache flushes.** Graceful restarts do not simulate total key loss or cold starts. Test empty caches under representative traffic while monitoring origins.

**Uncapped fallback traffic.** Unbounded cache bypasses overload databases. Configure concurrency, rates, deadlines, circuit breakers, and overload actions.

**Warming all data simultaneously.** Uncapped warm-up generates traffic spikes worse than normal load. Load priority keys in batches and halt if origins saturate.

**Using TTL as a substitute for consistency design.** TTLs do not solve races, lost invalidation events, or recently revoked permissions. Use versioning, invalidation, and freshness policies.

**Treating replicas as exact copies.** Replication lag can drop recent writes on failover. Quantify RPO and test promotion.

**Sharing cache keys across tenants or users.** Keys missing authorization context serve one user's data to another. Key by tenant/policy and test isolation.

**Not reconciling write-behind data.** Cache loss drops unflushed writes. Use durable queues/outboxes or verified persistence.

**Monitoring hit ratio alone.** Hit ratio fails to show origin saturation, staleness, or wrong responses. Monitor application, cache, and origin together.

## 21. Review Closure Checklist

Before ORR signs off on cache behavior, verify:

- Cache roles and authoritative sources are defined for every data type.
- Cache miss, cache unavailable, data loss, and corruption are distinguished.
- Read/write strategies and transaction confirmation timing are explicit.
- TTL, maximum staleness, invalidation, and versioning fit data semantics.
- Cache loss/cold starts do not trigger miss storms exceeding origin capacity.
- Coalescing, jitter, warm-up, rate limits, and bulkheads have been tested.
- Read-only, stale fallback, bypass, and fail-closed behaviors have concrete limits.
- Replication, persistence, failover, and snapshot RPOs are well understood.
- Cache keys preserve tenant/user/authorization context.
- Dashboards and alerts track hit/miss, evictions, latency, DB load, stale age, and warm-up.
- Runbooks cover operator permissions, origin protection, recovery, and reconciliation.
- Empty cache, disconnect, hot key, failover, and recovery scenarios have been exercised.
- Residual risks have owners, deadlines, and authorized risk acceptance.

Caches improve performance only when the system remains controlled when the cache disappears. When data has authoritative sources, fallbacks are bounded, origins are protected, and warm-up/reconciliation are verified, cache outages can be handled as predictable degraded modes rather than cascading incidents.
