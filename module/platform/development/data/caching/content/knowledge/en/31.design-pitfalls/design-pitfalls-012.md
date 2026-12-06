# Adding Multiple Cache Layers Before Solving Synchronization and Observability

> **Chapter:** Design Pitfalls  
> **Module:** `DATA_CACHING`

## 1. Scenario: Adding Caches to Cut Latency, Creating Harder-to-Explain Bugs

A product catalog API initially reads from PostgreSQL. As traffic grows, the team adds Redis cache-aside, cutting latency sharply. Later, each JVM adds Caffeine L1 to avoid Redis network round trips; ahead of the API sits a CDN/reverse proxy caching certain responses.

The architecture quickly becomes:

```mermaid
flowchart TD
    U[Client / Browser] --> E[CDN / HTTP cache]
    E --> A[API Gateway]
    A --> S[Spring Boot service]
    S --> L1[Caffeine L1 per JVM]
    L1 --> L2[Redis L2 shared]
    L2 --> DB[(PostgreSQL)]
    DB --> W[Write transaction]
    W --> E
    W --> L2
    W --> L1
```

In reality, the arrows from writes back to each cache do not wire themselves. Every tier has distinct storage, lifetimes, scopes, and invalidation mechanics. CDNs cache by HTTP headers; Caffeine caches objects inside each JVM's heap; Redis holds shared serialized values; the DB remains the authoritative source of truth.

A pricing bug appears: a user updates a price from 100 to 120, yet some requests still see 100. The team checks Redis, sees 120, and assumes caching is fine. Meanwhile, one JVM still returns the old object from Caffeine, and a CDN edge still serves an older response. Dashboards show only one line—"99% cache hit rate"—revealing neither which tier answered nor whether the version was right.

The team added another cache layer to "cut DB load" without knowing:

- Which cache tier actually served a given request?
- Did invalidation reach every single JVM?
- Did Redis update before or after DB commit?
- Can a slow loader overwrite a newer value with an older one?
- Is the CDN caching user- or tenant-scoped responses?
- Over which lookups and denominator is that 99% hit rate computed?
- When Redis fails, do L1 caches trigger a source stampede?
- How much stale data is served with zero detection metrics?

**Multiple cache tiers help only when backed by an explicit consistency model, freshness contract, and end-to-end observability across reads and writes.** Without those three, every new layer adds another data copy, another place to go stale, and another opaque failure mode.

In **DATA_CACHING**, the goal is reducing latency and source load while controlling correctness, freshness, and capacity. Cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache all work together as one system. This lesson focuses on a common pitfall: **stacking cache layers before solving synchronization and observability**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish cache hierarchy, cache replication, and multi-layer cache implementation.
2. Define consistency, freshness, invalidation, and source of truth cleanly.
3. Trace read/write paths across CDN, Caffeine, Redis, and databases.
4. Identify stale reads, stale resurrection, lost invalidations, and out-of-order events.
5. Choose cache-aside, write-through, versioned keys, or invalidation events by data class.
6. Design L1 propagation across multiple JVMs and understand Pub/Sub limits.
7. Set appropriate TTLs, hard freshness bounds, and stale-if-error policies.
8. Measure per-tier hits/misses/errors, logical request hit rates, source load, and invalidation lag.
9. Use bounded metric labels, controlled traces/logs, and stale-data tests.
10. Decide when to add a cache tier vs. when to optimize existing tiers.

## 2. Distinguish Key Concepts Before Adding Layers

### 2.1. Source of Truth

**Source of truth** is the authoritative store deciding the current business value. In our product example, PostgreSQL is the authority for committed prices; Redis and Caffeine hold derived read copies.

Not every system relies solely on a DB: some use event logs, authoritative services, or versioned object stores. What matters is stating explicitly what holds authority and what holds copies.

### 2.2. Cache Hierarchy

A hierarchy defines lookup order:

```text
L1 Caffeine -> L2 Redis -> Source DB
```

L1 is fastest yet process-local. L2 shares across processes at network latency cost. The source costs more and provides authoritative state.

Hierarchy answers **where to read first and where to fall back**. It does not answer how copies stay synchronized after writes.

### 2.3. Cache Replication

Replication maintains multiple cache copies—e.g., Redis primary/replicas or L1 caches across JVMs—each carrying its own lag, message loss, or failover semantics.

Keep two issues distinct:

- **Replication inside Redis:** Redis maintains node replicas per its topology.
- **Application-level L1 invalidation:** the service must tell peer JVMs that a local entry is stale.

Redis replication does not invalidate Caffeine L1.

### 2.4. Consistency and Freshness

**Consistency** governs ordering and visibility of versions across reads and writes. **Freshness** governs how old a value is relative to the authoritative source or business clock.

Example:

```text
DB committed version: v8
Redis value:          v8
Caffeine on pod A:    v7
Caffeine on pod B:    v8
CDN edge:             v6
```

Redis being right does not mean requests hitting Pod A or the CDN are right. Each tier can serve a different version.

### 2.5. Invalidation and Updates

- **Invalidation:** marking/removing cached entries so subsequent reads load new data.
- **Update / write-through:** writing new values to cache during or right after source updates.
- **Versioning:** distinguishing data generations by revision or generation numbers.
- **Expiration:** stopping entry usage automatically after a timeout.

Invalidation does not guarantee every reader sees the new value. It works only when messages reach the right cache, key, and version without getting overwritten by stale loaders afterward.

### 2.6. Observability

Observability must answer:

- Which tiers did a request traverse?
- Which tier returned the answer?
- Was the cache hit valid on version and freshness?
- Did misses reach the source?
- How many nodes received invalidation and how long did it take?
- Are Redis timeouts counted as errors or misses?
- Did source QPS spike due to cold starts, expiry waves, invalidations, or cache outages?

One aggregate hit-rate number answers none of these.

## 3. How Multi-Tier Caches Change Probability and Latency

Assume sequential lookups L1 → L2 → source. Let:

- `h_1`: probability of an L1 hit across all logical reads.
- `h_2`: probability of an L2 hit **conditioned on L1 having missed**.

Fraction of logical reads served without touching source:

\[
h_{\text{effective}}=h_1+(1-h_1)h_2
\]

Fraction of requests reaching source:

\[
m_{\text{source}}=(1-h_1)(1-h_2)
\]

Example:

```text
Logical reads:           10,000
L1 hits:                  7,000  (70%)
L1 misses:                3,000
Redis hits:               2,400  (80% of L1 misses)
Redis misses:               600
```

Thus:

\[
h_{\text{effective}}=0.70+(1-0.70)\times0.80=94\%
\]

Only 6% of logical reads hit the source, assuming no other bypasses.

**Never add 70% + 80% = 150%.** The two percentages use different denominators.

### 3.1. Expected Mean Latency Along the Read Path

If:

- L1 hit costs `t_1`.
- L1 miss adds L2 lookup `t_2`.
- L2 miss adds source load `t_s`.

Simplified mean latency:

\[
E[T]=h_1t_1+(1-h_1)\left[h_2(t_1+t_2)
+(1-h_2)(t_1+t_2+t_s)\right]
\]

This models **mean latency over sequential branches**, assuming fixed per-step latencies with zero concurrency queueing or retries. Never infer p99 from this formula.

### 3.2. Latency Example

```text
L1 lookup:             0.2 ms
Redis lookup:          2.0 ms
Source load:          35.0 ms
L1 hit:                70%
Redis conditional hit: 80%
```

Mean:

\[
E[T]=0.7(0.2)+0.3[0.8(2.2)+0.2(37.2)]
=2.90\text{ ms}
\]

This illustrates that L1 can lower mean latency, yet **a small fraction of source misses can still dominate p99**. Measure full distributions per branch.

### 3.3. Adding Tiers Raises Hit Rate — and Adds Cost

Every tier brings:

- Lookup CPU and latency.
- Network/serialization overhead for remote tiers.
- Memory and replication footprint.
- TTL, eviction, and invalidation policies.
- Metrics, logs, and failure modes.

A layer pays off only when **latency and source-load savings exceed operational costs and consistency risks**. Higher hit rate alone proves nothing.

## 4. When Do Multiple Cache Layers Make Sense?

Stacking tiers makes sense when each layer serves a clear role with well-defined semantics:

| Tier | Typical Goal | Risks to Manage |
| --- | --- | --- |
| Browser / HTTP cache | Cut client round trips | User scopes, `Cache-Control`, `Vary`, purging |
| CDN / reverse proxy | Serve public content near users | Purge propagation, cache keys, `Vary` |
| Caffeine L1 | Cut Redis network calls, keep hot objects | Per-JVM copies, invalidation fan-out |
| Redis L2 | Share caches across services/instances | Network, failovers, memory, replica lag |
| DB buffer / query cache | Cut disk I/O at source | Never replaces app-cache correctness |

### 4.1. Immutable or Versioned Data

Multi-tier caches are far easier when keys include content versions/hashes and values are immutable:

```text
product:tenantA:P42:v8:locale=vi
```

When v9 publishes, readers request v9; v8 ages out peacefully. Still, the current-version pointer itself requires consistent updates and can become a critical bottleneck.

### 4.2. Concrete Freshness Contracts

Example:

```text
Public catalog description:
  eventual freshness <= 60s

Displayed price:
  must revalidate before checkout/commit

Authorization / revocation:
  never serve stale ALLOW after revocation contract
```

Different data classes warrant different policies. Never apply one TTL across every region.

### 4.3. Measurable Per-Branch Telemetry

When you have:

- L1 hit/miss/error.
- L2 conditional hit/miss/error.
- Source calls.
- Stale/version rejections.
- Invalidation propagation lag.
- API p95/p99.

you can tell which layer helps and which hurts. With only an unsegmented `cache_hit_total`, adding L1 usually just muddies telemetry.

### 4.4. Clear Ownership and Runbooks per Tier

Every tier needs an owner, capacity budget, config, alerts, failure policy, TTL semantics, and purge/invalidation path. When one team runs CDN, another runs Redis, and services own Caffeine, establish a **shared contract** on keys, versions, and invalidation.

## 5. When Not to Add Another Cache Layer Yet

Hold off on adding a tier if:

- Existing tiers lack reliable hit/miss/latency/error metrics.
- You have not identified which source load causes the bottleneck.
- Cache keys still lack full scope or canonicalization.
- Invalidation is best-effort with unmeasured lag or drops.
- Data demands strict freshness without versioning or validation.
- The source cannot survive cold-start fallback loads.
- Loader-vs.-writer races remain untested.
- Redis is already memory/CPU/network-bound without per-shard analysis.
- Adding L1 multiplies heap footprints or makes invalidation fan-out unmanageable.
- The team lacks ownership and runbooks for the new tier.

**Optimize existing cache-aside first:** fix keys, tune TTLs, add admission limits, shrink payloads, tune SQL/indexes, add single-flight and bulkheads, and measure latencies. An optimized DB query often beats a new cache tier carrying heavy consistency costs.

## 6. Design Trap: Treating Every Cache as Arbitrarily Disposable

### 6.1. Redis Does Not Always Hold Only Rebuildable Data

A shared Redis instance may hold:

- Product view caches.
- Session state.
- Rate-limit counters.
- Distributed locks.
- Idempotency records.
- Temporary workflow state.

Running `FLUSHALL` or server-wide eviction can wipe non-rebuildable state. Separate Redis workloads by criticality and eviction semantics—never assume "Redis is a cache" means every key is disposable.

### 6.2. Never Equate Cache Invalidation With Database Transactions

DB commits are not atomic with Redis deletes, Caffeine invalidations, or CDN purges:

```text
BEGIN DB
UPDATE product
DELETE Redis key
COMMIT DB
```

Redis delete can succeed while DB rolls back, or the process can crash post-commit before invalidating. No automatic distributed transaction spans DB + Redis + all JVMs + CDN.

### 6.3. Never Assume Invalidation Events Deliver Exactly Once

Pub/Sub, brokers, and event consumers exhibit:

- At-most-once or at-least-once delivery.
- Duplicate events.
- Out-of-order arrivals.
- Consumer disconnects/downtime.
- Retries and poison messages.
- Partition/rebalance ownership shifts.

Keep consumers idempotent, and carry **entity identity + revision/generation** in events rather than versionless "delete this key" messages.

### 6.4. Never Treat TTL as an Instantaneous Sync Promise

TTL caps entry age per entry/provider; it does not propagate writes across tiers, and tiers with differing TTLs serve differing versions. If freshness demands 2 seconds, a 60-second TTL fails even when both Redis and Caffeine "have TTLs."

## 7. Race Condition: Invalidation Runs Properly Yet Old Data Resurrects

**Stale resurrection** happens when a loader begins reading an old version, a writer updates DB and deletes cache, and the older loader finishes and writes the old value back.

### 7.1. Sequence of Events

```mermaid
sequenceDiagram
    participant R as Reader / loader
    participant DB as Database
    participant W as Writer
    participant C as Redis cache
    R->>DB: SELECT product (v7, slow)
    W->>DB: UPDATE product -> v8
    DB-->>W: COMMIT v8
    W->>C: DEL product:P42
    C-->>W: deleted
    DB-->>R: old snapshot v7
    R->>C: SET product:P42 = v7
    Note over R,C: stale v7 resurrected after invalidation
```

Merely doing "commit DB then delete Redis" is insufficient: a read transaction started pre-commit can return v7 after deletion finished.

### 7.2. Fix: Versioning and Fencing

Attach monotonically increasing revisions to source and cache:

```text
DB product P42:
  revision = 8
  payload = ...

Cache envelope:
  revision = 8
  payload = ...

Invalidation event:
  entity = P42
  revision = 8
```

Loaders may publish only if their revision remains valid relative to the active generation. Mechanisms include:

- Versioned cache keys containing the revision.
- Per-entity generations/fencing tokens.
- Atomic compare-and-set / Redis Lua blocking writes older than the current generation.
- Re-checking authoritative revisions pre-publish where latency/consistency budgets permit.

**Storing `sourceVersion` inside JSON alone does not prevent races.** Unless writers/readers actually compare versions prior to writing or serving, it is passive metadata.

### 7.3. Versioned Keys

Instead of:

```text
productView:v4:tenantA:P42
```

use:

```text
productView:v4:tenantA:P42:revision=8
```

When the active revision pointer moves to 9, readers query v9. Old loaders writing v7/v8 never overwrite v9. Old keys still need TTLs/cleanup to bound memory.

Downside: managing the **current revision pointer**. If that pointer is cached locally in L1 and goes stale, readers keep picking old keys. Pointers may require authoritative lookups, tiny TTLs, event invalidation, or generation fencing.

### 7.4. Compare-and-Set Is a Full Contract, Not One Command

When using Redis Lua/transactions to accept only `revision >= current`, specify:

- Is revision an ordered integer sequence or an opaque UUID?
- Are equal-revision overwrites permitted?
- How much longer do revision pointers live than cached values?
- What happens if a pointer vanishes after failover?
- Can DB rollbacks or duplicate events ever decrement versions?
- Do JVM L1 caches enforce the exact same semantics as Redis?

CAS in Redis does not help if Caffeine L1 still accepts v7 unchecked.

### 7.5. Not Every Data Class Needs the Same Consistency

| Data Class | Example Policy |
| --- | --- |
| Public description | Eventual consistency with max age cap |
| Product display price | Eventual display; checkout must revalidate |
| Inventory reservation | Transactions require authoritative checks |
| Permissions / revocation | Never serve stale `ALLOW` past contract |
| Immutable reference data | Versioned keys with long retention work well |

Policies stem from business requirements. Never force heavy versioned machinery onto data that does not need it without checking hard freshness rules.

## 8. Write Strategies and Layer Synchronization Order

### 8.1. Cache-Aside

Read:

```text
GET cache
  HIT  -> return
  MISS -> read source -> populate cache -> return
```

Write:

```text
UPDATE source
COMMIT
INVALIDATE or UPDATE cache
```

Pros: simple, caches only accessed data. Cons: non-atomic source commit vs. invalidation, loader races, post-invalidation stampedes.

### 8.2. Write-Through

Application updates source and cache on the write path:

```text
validate request
commit authoritative data
write/update cache with committed revision
return
```

If DB commits while Redis fails, callers must handle the partial state accurately (DB changed, cache stale) rather than triggering non-idempotent client retries. Write-through cuts immediate post-write misses yet still needs L1 synchronization and partial-failure handling.

### 8.3. Write-Behind

Writes hit cache/queues first and flush asynchronously later. That shifts **temporary source of truth**, write ordering, durability, and crash recovery. Never choose it for prices, permissions, financial records, or inventory without durable logs, replay, idempotency, ordering, and explicit data-loss contracts.

### 8.4. Transactional Outbox

Commit both domain and outbox state in one DB transaction:

```text
UPDATE product SET price=120, revision=8 WHERE id='P42';
INSERT INTO outbox(event_type, entity_id, revision, payload)
VALUES ('ProductChanged', 'P42', 8, ...);
COMMIT;
```

Even if the process crashes right after commit, the relay finds and publishes the event. Retrying relays require idempotent consumers resilient to duplicates and out-of-order deliveries.

**Outbox ensures durable event capture with the source commit; it does not make caches converge instantly at commit time.** Propagation remains eventual across relay and consumer lag.

### 8.5. Limits of `@TransactionalEventListener(AFTER_COMMIT)`

Spring can fire local post-commit listeners to evict caches. Useful for best-effort/local invalidation, yet a crash between DB commit and listener completion loses the event—so it cannot replace a durable outbox when reliability is mandatory.

Verify Spring AOP advisor ordering between `@Transactional` and cache annotations; never assume `@CacheEvict` automatically waits until post-commit.

### 8.6. Suggested Update / Invalidation Ordering

Eventual-consistency flow:

1. Validate and commit DB alongside outbox revision N.
2. Relay publishes `EntityChanged(id, revision=N)`.
3. Redis consumer bumps generation or invalidates stale entries.
4. Consumer propagates invalidation to L1 instances.
5. CDN purges via surrogate key/tag if public responses are edge-cached.
6. Consumers record applied revisions and propagation lag.
7. Readers block revisions older than hard freshness contracts.

Adjust exact stages for your message broker, source topology, and consistency requirements.

### 8.7. Avoid Pre-Commit Cache Deletes Without Recovery

Deleting before commit lets an aborted transaction trigger reloads of old data—or worse under mixed snapshot isolation and write paths. Favor post-commit + durable events/versioning unless using a proven specialized protocol.

## 9. Synchronizing Caffeine L1 Across Multiple JVMs

Suppose 12 pods each hold Caffeine L1. Redis updates to v8, yet pods retain local copies:

```text
Pod A: L1 P42 v7
Pod B: L1 P42 v7
Pod C: L1 P42 v8
...
Pod L: L1 P42 v7
```

Deleting Redis updates L2 only, leaving 11 local copies intact.

### 9.1. Pub/Sub Invalidation

A Redis Pub/Sub channel can broadcast:

```text
channel: cache-invalidation
message:
  region: productViews
  entityId: P42
  revision: 8
```

Pods subscribe and evict local entries. Pros: simple, low latency. Cons: Pub/Sub is not a durable log; disconnected subscribers drop messages without persistent replay.

### 9.2. Pub/Sub Needs Safety Nets

Pair Pub/Sub with:

- Short hard L1 TTLs matched to data class.
- Version/generation checks prior to serving sensitive data.
- Reconnect reconciliation or periodic version/epoch refreshes.
- Durable streams/outboxes for replay when consistency demands it.
- Alerts on consumer lag, disconnects, and event delivery.

TTLs cap stale age; **they never turn Pub/Sub into reliable delivery**.

### 9.3. Duplicate and Out-of-Order Invalidations

Keep consumers idempotent:

- Revision 8 arriving twice causes zero harm.
- Revision 7 arriving after revision 8 never lowers generation back to 7.
- Invalidate local entries only when stored revision <= event revision per contract.

Versionless `DELETE key` events risk evicting brand-new values freshly populated by concurrent requests, causing unnecessary load spikes.

### 9.4. Clean Local Cache Invalidation APIs

Define explicit abstractions:

```java
public interface LocalCacheInvalidator {
    void invalidateProduct(String tenantId, String productId,
                           long committedRevision);
}
```

Map resource identity deterministically to actual keys. Never scatter ad-hoc string concatenation across services—key mismatches between writers and readers silently break invalidation.

### 9.5. Targeted Invalidation vs. `invalidateAll`

Calling `invalidateAll()` on a region causes mass cold starts. One tenant editing one product must not wipe `productViews` across all 12 pods and slam the source. Prefer targeted keys or generation namespaces, with rate/size caps on bulk invalidations.

### 9.6. Scale-Out Readiness: Subscribe Before Taking Traffic

New pods must not serve HTTP traffic while subscriptions are inactive or warm state is missing. Readiness sequence:

1. Initialize clients and subscriptions.
2. Confirm subscriber/consumer readiness.
3. Sync generation snapshots or start with cold L1 guarded by source rate limits.
4. Enter the load balancer pool.

Never assume HTTP readiness implies the invalidation channel is ready.

## 10. HTTP/CDN Caching Is a Different Tier With Different Semantics

CDNs and browsers do not share Caffeine/Redis APIs—they obey HTTP caching headers, URLs, `Vary`, authorization, surrogate keys, and purge APIs.

### 10.1. Public vs. Private Responses

- `Cache-Control: public`: allows shared caches to store responses where eligible.
- `private`: restricts caching to private user-agent caches, excluding shared proxies/CDNs.
- `no-store`: forbids caching the response under HTTP semantics.
- `no-cache`: permits storage yet mandates revalidation before reuse (does *not* mean "do not store").
- `s-maxage`: overrides shared-cache freshness lifetimes.

Verify real gateway/CDN behavior and never cache user- or tenant-specific data under a public URL-only key.

### 10.2. `Vary` and Cache Keys

Whenever responses depend on `Accept-Language`, encoding, or headers, configure `Vary`/cache keys accordingly. Dropping `Vary: Accept-Language` mixes locales; adding too many headers explodes cardinality and drops hit rates.

Handle `Vary: Cookie`/`Authorization` carefully; shared CDNs usually should not cache personalized responses without explicit policy.

### 10.3. Purge Propagation

CDN purges propagate asynchronously across edge POPs. Invalidating Redis does not purge the CDN. Use:

- Surrogate keys/tags or versioned URLs.
- Purge acknowledgement and propagation tracking.
- Short TTLs for rapidly changing public data.
- Revalidation via ETag/version checks.
- Hard contract enforcement against stale serving.

### 10.4. Stale-While-Revalidate and Stale-if-Error

HTTP/CDNs support stale directives; enable them strictly when business approves:

```text
Public article thumbnail:
  stale for a short window may be acceptable

Price before checkout:
  revalidate against authoritative source

Authorization / access grant:
  do not reuse stale ALLOW after revocation
```

Stale serving is a product/correctness choice, not merely a performance toggle.

### 10.5. ETag and Conditional Requests

ETags/Last-Modified let clients/CDNs revalidate without transferring full bodies. Ensure ETags cover all component versions/content (and distinguish weak vs. strong validators). Never emit an aggregate ETag ignoring volatile sub-components.

### 10.6. Server Cannot Purge Browser Caches Directly

Responses cached in user browsers persist until expiry; servers lack a direct remote delete channel. For rapidly revocable data, tune TTLs/revalidation and server-side checks, keeping user secrets out of public cacheable responses.

## 11. Observability: Measure Every Tier and Full Logical Requests

Multi-layer systems need **two observation levels**:

1. **Provider-level:** how Caffeine, Redis, or CDN handled individual lookups.
2. **Logical request-level:** which tier fulfilled the API request, whether the source was hit, and whether freshness/correctness held.

Never mix counters from the two levels under the same denominator.

### 11.1. Minimum Per-Tier Metrics

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  outcome="hit|miss|error"
}

cache_lookup_total{
  cache_name="productViews",
  tier="redis",
  outcome="hit|miss|error"
}

cache_source_calls_total{
  dependency="catalog-db",
  reason="on_demand|refresh|warmup",
  result="success|error"
}

cache_stale_reject_total{
  cache_name="productViews",
  reason="revision|age|scope"
}

cache_invalidation_total{
  cache_name="productViews",
  result="processed|duplicate|rejected"
}
```

Illustrative metric schema, not fixed Micrometer/Prometheus names. Keep `cache_name`, `tier`, `outcome`, and `reason` bounded—never embed raw cache keys, user IDs, tenant IDs, queries, or exception strings in labels.

### 11.2. Logical Request Outcomes

One API request might produce:

```text
1 L1 lookup -> MISS
1 Redis lookup -> HIT
0 source calls
1 HTTP response -> SUCCESS
```

Emit a bounded logical path metric or trace attribute distinguishing:

- `l1_hit`
- `l2_hit`
- `source_load`
- `stale_rejected`
- `cache_error_fallback`

Because a request can perform multiple lookups, `sum(L1 hits + Redis hits) / API requests` is not a valid hit rate.

### 11.3. Computing Effective Source Avoidance

Given:

```text
Logical reads: 10,000
L1 hits:        7,000
L1 misses:      3,000
Redis hits:     2,400
Redis misses:     600
```

Effective source avoidance:

\[
\frac{7{,}000+2{,}400}{10{,}000}=94\%
\]

Also track **actual source calls/s**, since single-flight, batching, refreshes, retries, and loader fan-out shift physical source counts away from logical misses.

### 11.4. Separate Misses From Errors

Redis `GET` returning nil is a miss. Timeouts, resets, and auth errors are errors. Folding errors into misses:

- Lowers dashboard hit rates without revealing the outage.
- Drives unbounded DB fallback per request.
- Spikes origin QPS and masks the root cause.

Keep `hit|miss|error` distinct and tag source fallbacks with explicit reasons.

### 11.5. Measuring Invalidation Lag

With revisioned/timestamped events:

```text
outbox_created_at
event_published_at
consumer_received_at
redis_generation_updated_at
l1_invalidated_at per consumer instance (sampled/aggregated)
```

Measure:

\[
L_{\text{propagation}}=
t_{\text{consumer processed}}-t_{\text{source commit}}
\]

Document start/end points, clock sync assumptions, and sampling. Without per-pod ACKs, use consumer offsets/heartbeats or bounded status metrics to spot lagging nodes.

### 11.6. Measure Stale Served Separately From Stale Rejected

Measuring only rejected stale entries hides stale responses actually returned. Use tests/telemetry distinguishing:

- Revision below authoritative revision.
- Entry past hard age.
- Invalid tenant/scope.
- Rejected pre-response.
- Stale actually served under stale-if-error policies.

For sensitive data classes, `stale_served` targets zero per contract. Never log raw payloads or IDs as proof.

## 12. Metric Cardinality and Tracing in Multi-Layer Caches

### 12.1. Keep Labels Operational and Bounded

Good:

```text
cache_name = productViews | referenceData | searchSummary
tier       = l1 | redis | http
operation  = get | put | invalidate
outcome    = hit | miss | error
reason     = on_demand | refresh | warmup
```

Avoid:

```text
cache_key = productView:tenantA:P42
tenant_id = tenant-12345
user_id = user-998877
request_id = ...
trace_id = ...
query = full user search text
exception_message = ...
```

Dynamic values explode TSDB series, spike memory/storage costs, and leak metadata. 1-to-1 hashed keys still preserve full keyspace cardinality.

### 12.2. Trace Requests Across Tiers

A clear trace breakdown:

```text
HTTP GET /products/{id}
  ├─ authorization check
  ├─ caffeine.lookup
  ├─ redis.get
  ├─ source.load (only if required)
  ├─ cache.populate
  └─ response.serialize
```

Keep attributes bounded (`cache.tier`, `cache.name`, `cache.outcome`, `data.class`). Tie specific resources via sampled, access-controlled logs or trace attributes per privacy policy rather than metric labels.

### 12.3. Budget Tracing Overhead

Sample by request, error, or slow latency to control trace volume. Record sampling rates and remember sampled traces **do not accurately reflect** overall hot-key or frequency distributions.

### 12.4. Do Not Double-Bind Provider and Application Metrics

Micrometer/Actuator may auto-bind Caffeine stats while custom wrappers measure the same lookups. Summing both double-counts hits. Separate clearly:

- Provider lookup counters.
- Application logical path counters.
- Actual source calls.

Inspect actual exporter metrics/versions before writing alert queries.

### 12.5. Dashboards Covering Tiers and Impact

Include panels for:

| Panel | Question Answered |
| --- | --- |
| L1 hit/miss/error | Is pod-local caching helping? |
| Redis conditional hit/miss/error | Is L2 absorbing L1 misses? |
| Source calls/s by reason | Are caches cutting source load or adding warm/retry load? |
| API p95/p99/errors | Are users affected? |
| Invalidation lag / consumer health | Are replicas keeping up with writes? |
| Stale served/rejected | Are freshness contracts holding? |
| Entries/bytes/evictions | Are cache capacities sized right? |
| Series count / scrape health | Is telemetry healthy and bounded? |

### 12.6. Alert on Behavior, Not Raw Hit Rate

Compound alert example:

```text
API p99 above target
AND origin calls/s above sustainable budget
AND Redis error rate or L1 cold misses increasing
AND traffic above minimum observation threshold
```

Derive thresholds from service SLOs and load tests. Low-traffic hit dips are rarely incidents; high hit rates with rising `stale_served` can be critical incidents.

## 13. Failure Modes When a Cache Tier Fails

### 13.1. Redis Timeout Is Not a Miss

On a Redis timeout, the app does not know whether the key exists. Treating timeouts as misses sends traffic straight to DB:

```mermaid
flowchart TD
    R[Request] --> L1{Caffeine hit?}
    L1 -->|Yes| OK[Return valid value]
    L1 -->|No| L2{Redis available?}
    L2 -->|Yes| HIT{Redis hit?}
    HIT -->|Yes| FILL[Fill L1 and return]
    HIT -->|No| SRC[Controlled source load]
    L2 -->|No| CB[Circuit breaker / bulkhead]
    CB --> STALE{Stale permitted?}
    STALE -->|Yes| S[Serve within hard age]
    STALE -->|No| D[Controlled degraded response]
```

Permit stale responses strictly when data class and contract allow. Authorization, revocations, financial decisions, and inventory commits must never serve unapproved stale `ALLOW`s.

### 13.2. Warm L1 Can Mask Redis Outages Briefly

While Caffeine is warm, a Redis outage may stay invisible on hot keys. Once L1 entries expire or evict, requests hit the failing Redis path or fallback en masse—making API-p99-only alerts fire too late.

Monitor Redis connectivity and latency independently of logical API hit rates.

### 13.3. Unbounded DB Fallbacks

If 12 pods each permit 500 fallback loads/s, aggregate DB load hits 6,000/s. Individual pods cannot judge cluster-wide source headroom. Enforce **global or replica-allocated** source budgets, bounded queues, and retry caps.

### 13.4. Retry Amplification

One Redis timeout can multiply across layers:

```text
HTTP client retry
× API gateway retry
× application Redis retry
× source client retry
```

Layered retries multiply attempts. Use end-to-end deadlines, retry budgets, jitter/backoff, and avoid retrying simultaneously at every layer. Never retry non-idempotent operations without idempotency keys.

### 13.5. Circuit Breakers Do Not Enforce Cache Correctness

Circuit breakers stop hammering failing dependencies, yet:

- They do not know which cached values are stale.
- They do not guarantee source capacity.
- They do not invalidate L1.
- They do not replay missed events.

Pair circuit breakers with freshness checks, bulkheads, source admission, and telemetry.

### 13.6. Negative Caching

Negative caching cuts repeated `NOT_FOUND` lookups when distinguishing:

```text
authoritative NOT_FOUND
source timeout
permission denied
serialization error
dependency unavailable
```

Never cache timeouts/`500`s as `NOT_FOUND`. Use dedicated negative TTLs and invalidate upon resource creation.

### 13.7. Post-Invalidation Cache Stampedes

Bulk invalidations wipe millions of L1 entries at once. Mitigate via:

- Targeted resource/region invalidations.
- Staggered TTLs/jitter inside hard freshness bounds.
- Per-key single-flight.
- Global source concurrency/rate budgets.
- Bounded background warm-ups.
- Priority-based admission and load shedding.

Per-JVM single-flight never coalesces across pods.

### 13.8. Recovery Is Also a Workload

When Redis returns, never warm the entire keyspace at once. Ramp within budget:

```text
Phase 1: serve foreground traffic with source gate
Phase 2: warm top hot set under low concurrency
Phase 3: observe source and Redis p99
Phase 4: increase warm budget gradually
Phase 5: stop when benefit is low or source headroom shrinks
```

Give every phase stop criteria, an owner, and rollback steps.

## 14. Choose Consistency Models per Data Class

Not every cache needs strong consistency, yet every cache needs **explicit sync latency caps and breach behavior**.

### 14.1. Sample Policy Matrix

| Data Class | Tolerance | Reference Strategy | On Cache / Sync Failure |
| --- | --- | --- | --- |
| Public description | Brief staleness ok | Versioned keys + event invalidation + TTL cap | Serve stale inside hard age |
| Search results | Eventual per query/data version | Short TTL + selective admission | Rebuild within budget |
| Product display price | Brief display staleness ok | Version/events + freshness metadata | Checkout revalidates |
| Checkout price | Zero wrong price at commit | Authoritative validation inside transaction | Fail closed / controlled error |
| Inventory reservation | Strong business guard | Authoritative DB reservation operation | Never commit from stale cache |
| Permissions / revocation | Strict revocation deadline | Authoritative/version checks or bounded invalidation | Never serve stale `ALLOW` |
| Immutable reference data | Rarely changes | Versioned namespaces, long retention | Serve active version |
| User preferences | Private scope, product-defined freshness | Tenant/user keys + invalidation + TTL | Stale only if contract permits |

Illustrative matrix. Domain/product/security owners must sign off on freshness, revocation, and stale-serving contracts.

### 14.2. Bound Eventual Consistency

"Eventually consistent" is not a deadline. Specify:

```text
Normal propagation target: p99 <= 2s
Hard maximum stale age:    10s
If event lag > 2s:         alert
If age > 10s:              reject / authoritative revalidate
```

Illustrative bounds only. If the system cannot measure age/revisions or reject stale entries, it cannot claim hard stale bounds.

### 14.3. Read-Your-Writes

Users updating a price and reading immediately afterward often expect to see the new version:

- Write responses return committed revision.
- Subsequent reads carry expected revision/token.
- Caches return values only with `revision >= expected`.
- If caches lag behind, query source or wait within deadline.

Never rely on load-balancer sticky sessions routing reads back to the writer pod.

### 14.4. Monotonic Reads

Users should not observe v8 and then regress to v7 where monotonic reads are required. Track minimum observed revisions in request/session context or query versioned sources if state/scope overhead is justified. Never put session tokens in metric labels.

### 14.5. Never Claim Strong Consistency From Tiny TTLs

Even a 1-second TTL permits stale windows, cleanup lag, and loader/event races. Strong consistency comes from authoritative read/write protocols, not shrinking TTLs to tiny numbers.

## 15. Code Pattern: Outbox and Idempotent Consumers

Illustrative **design shape**; adapt entities, repositories, transaction managers, and broker APIs to your stack.

### 15.1. Write Source and Outbox Atomically

```java
@Service
public class ProductWriter {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriter(ProductRepository products,
                         OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public long changePrice(String productId, BigDecimal newPrice) {
        Product product = products.findByIdForUpdate(productId)
            .orElseThrow();

        product.changePrice(newPrice);
        long revision = product.nextRevision();
        products.save(product);

        outbox.save(OutboxEvent.productChanged(
            productId, revision, Instant.now()));

        return revision;
    }
}
```

`@Transactional` covers both updates **only when both repositories share the same transaction manager and database transaction**. If the outbox sits in a separate DB, atomicity disappears.

### 15.2. Relays Must Handle Retries and Duplicates

Relays read unpublished outbox rows, publish events, and mark them published:

```text
publish event succeeded
process crashed before marking row published
relay restarts
same event is published again
```

Consumers must therefore be idempotent by event ID/revision. Avoid designs assuming end-to-end "exactly-once" across DB, broker, and cache without a shared transaction.

### 15.3. Consumers Must Never Roll Back Revisions

Pseudocode:

```java
public void onProductChanged(ProductChanged event) {
    generationStore.advanceIfGreater(
        event.productId(), event.revision());

    localCaches.invalidateIfRevisionAtMost(
        event.productId(), event.revision());
}
```

`generationStore` and `localCaches` are application abstractions. Implementations must update generations atomically per key and ensure local invalidation never deletes values newer than the event.

### 15.4. Versioned Event Schemas

```json
{
  "eventId": "opaque-event-id",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "entityType": "Product",
  "entityId": "P42",
  "revision": 8,
  "occurredAt": "2026-12-05T04:00:00Z"
}
```

Uses a synthetic ID. Production events need partition/ordering keys, tenant scope if applicable, schema evolution rules, and privacy controls—omit full sensitive payloads if consumers only need identity and revision to invalidate.

### 15.5. Do Not Retain All Invalidation Metadata Forever

Generation metadata creates extra keys scaling with entity count. Define retention lifecycles:

- Generations must outlive any lingering stale values or old loaders.
- Expiring generations before old loaders finish allows stale resurrection.
- Never expiring metadata grows keyspaces across all historical entities.
- Consider durable authoritative versions or bounded namespace/version strategies instead of unbounded pointers.

Benchmark and review this tradeoff against consistency targets; there is no universal generation TTL.

## 16. Spring Cache: What Annotations Do Not Solve Automatically

### 16.1. `@Cacheable` Is an Abstraction, Not a Distributed Coherence Protocol

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductView getProduct(
        String tenantId, String productId, String locale) {
    return repository.loadView(tenantId, productId, locale);
}
```

Annotations intercept method invocations. They do not automatically:

- Construct L1 → L2 hierarchies.
- Broadcast invalidations across JVMs.
- Prevent stale resurrection.
- Enforce post-commit transaction ordering.
- Re-evaluate authorization on cache hits.
- Measure logical request source avoidance.

### 16.2. Self-Invocation Bypasses Proxies

Spring Cache annotations normally execute via AOP proxies. Calling a `@Cacheable` method directly within the same class skips the proxy and disables caching silently. Test through external bean proxies in integration tests.

### 16.3. `sync=true` Does Not Sync Across Instances

`@Cacheable(sync = true)` synchronizes same-key loads per provider capabilities, not as a cluster-wide distributed lock across JVMs. Verify exact Redis-backed provider semantics and failure handling.

### 16.4. `@CacheEvict` Timing Does Not Replace Outbox

`@CacheEvict` supports pre/post-invocation timing, yet transaction advice ordering decides whether it runs pre- or post-commit. Local evictions also do not purge Redis, CDNs, or peer L1s. Use transactional outbox events for durable cross-tier invalidation.

### 16.5. Dynamic Cache Names Risk Capacity Explosions

Creating regions dynamically per tenant or request:

```text
cacheName = "productViews:" + tenantId
```

multiplies native cache objects, metric series, and lifecycle state with tenant count. Keep region names fixed and put scopes inside keys.

### 16.6. Multi-Cache Annotations Do Not Build Hierarchies

Stacking multiple cache names on one method does not implement a full L1-then-L2 coherence hierarchy. Behavior depends on the Spring Cache abstraction/provider; inspect real behavior or write an explicit cache orchestrator.

### 16.7. Authorize Before Touching Cached Bodies

If authorization lives inside a `@Cacheable` method, cache hits skip it. Place authorization at request boundaries executing unconditionally, using verified principal context rather than spoofable caller tenant/user headers.

## 17. Designing Bounded-Label Observability With Micrometer

Pre-register finite counters:

```java
enum CacheTier {
    L1("l1"), REDIS("redis");
    final String label;
    CacheTier(String label) { this.label = label; }
}

enum CacheOutcome {
    HIT("hit"), MISS("miss"), ERROR("error");
    final String label;
    CacheOutcome(String label) { this.label = label; }
}
```

Register bounded combinations upfront:

```java
Counter counter = Counter.builder("cache.lookup")
    .tag("cache_name", "productViews")
    .tag("tier", tier.label)
    .tag("outcome", outcome.label)
    .register(registry);
```

Increment pre-registered counters on requests. **Never** do:

```java
Counter.builder("cache.lookup")
    .tag("cache_key", cacheKey)
    .tag("tenant_id", tenantId)
    .register(registry)
    .increment();
```

Every unique label tuple spawns a new time series; one million keys must never create one million metric series.

### 17.1. Invalidation Metrics

Candidate families:

```text
cache_invalidation_events_total{cache_name,result}
cache_invalidation_lag_seconds{cache_name}
cache_consumer_last_processed_revision{cache_name}
cache_stale_reject_total{cache_name,reason}
cache_generation_mismatch_total{cache_name}
```

Revision gauges work only when revisions are ordered numbers with bounded labels—never add dynamic entity IDs or revisions as labels.

### 17.2. Illustrative PromQL

L1 hit rate:

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="l1",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name) (
    rate(cache_lookup_total{tier="l1",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

Redis conditional hit rate:

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="redis",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name) (
    rate(cache_lookup_total{tier="redis",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

These measure per-tier lookup efficiency, where Redis's denominator covers only lookups reaching Redis. Track error rates and logical source avoidance separately, and handle zero-traffic denominators cleanly.

### 17.3. Invalidation Lag Histograms

Record Timers/Histograms from source commit to consumer completion. Clarify:

- Are clocks synchronized across hosts?
- Does lag stop at Redis updates or the final L1 invalidation?
- Do consumer ACKs guarantee local caches evicted?
- Without per-pod ACKs, which population does the metric represent?

Never attach pod IDs or entity IDs to every metric just to track individual nodes/keys; use consumer health/offsets and bounded labels.

## 18. Testing Correctness in Multi-Layer Caches

A benchmark measuring only RPS and p99 proves nothing about cross-tier synchronization. Write deterministic race tests and multi-instance propagation tests.

### 18.1. Barrier-Driven Stale Resurrection Test

Steps:

1. Seed DB/cache at revision 7.
2. Start a reader loading v7 and pause before cache publication.
3. Writer commits v8 and emits invalidation revision 8.
4. Confirm Redis/L1 generation moved to 8.
5. Release the old reader to attempt publishing v7.
6. Assert the cache rejects v7 and new reads never return v7.

Pseudocode:

```java
CountDownLatch oldReadCompleted = new CountDownLatch(1);
CountDownLatch allowOldLoaderToPublish = new CountDownLatch(1);

// Fake source returns snapshot v7 and stalls before cache.put().
Future<Void> oldLoad = executor.submit(() -> {
    ProductView stale = source.loadSnapshot("P42"); // v7
    oldReadCompleted.countDown();
    allowOldLoaderToPublish.await();
    cacheWriter.putIfCurrentRevision("P42", stale);
    return null;
});

oldReadCompleted.await();
writer.commitRevision("P42", 8);
invalidation.handle(new ProductChanged("P42", 8));
allowOldLoaderToPublish.countDown();
oldLoad.get();

assertEquals(8, cacheReader.get("P42").revision());
```

This is a **test skeleton** requiring fixture/abstractions, `throws Exception`, and imports (`CountDownLatch`, `Future`/`ExecutorService`). Locking exact interleaving keeps tests deterministic instead of trusting thread scheduling luck.

### 18.2. Duplicate and Out-of-Order Event Test

Input:

```text
event P42 revision 8
event P42 revision 8 (duplicate)
event P42 revision 7 (late)
event P42 revision 9
```

Expected:

```text
generation: 8 -> 8 -> 8 -> 9
never moves backward
consumer processing is idempotent
L1 v9 is not removed by stale event v7
```

### 18.3. Missed Pub/Sub Event Test

1. Boot two application instances A and B.
2. Subscribe A cleanly; temporarily disconnect B's subscription.
3. Writer commits v8 and publishes invalidation.
4. A applies event; B misses it.
5. Reconnect B.
6. Run reconciliation/version refresh.
7. Assert B never serves v7 past hard freshness bounds.

If your design lacks replay/reconciliation and relies solely on TTL as a safety net, verify **stale age stays within bounds** under those assumptions.

### 18.4. Write Transaction Rollback Test

Simulate:

```text
UPDATE source v7 -> v8
INSERT outbox event
transaction rollback
```

Expected: DB remains v7 and the outbox event never relays as committed. Pre-rollback evictions cause harmless misses, yet tests must confirm no phantom "v8" event ever emits.

### 18.5. Post-Commit Process Crash Test

Commit DB + outbox, kill the process before the relay publishes, restart, and assert the relay picks up and publishes the pending event—proving outbox durability.

### 18.6. Event Consumer Crash/Retry Test

Consumer receives event, bumps generation, and crashes pre-ACK. On redelivery:

- Generation updates stay idempotent.
- Revisions never roll back.
- No unsafe duplicate side effects trigger.
- Lag and failed attempts remain observable.

### 18.7. Cross-Tier Authorization Test

Seed identical resource IDs across two tenants:

```text
tenant A / P42 -> price=100 / revision=8
tenant B / P42 -> price=200 / revision=3
```

Read via:

- Caffeine hits.
- Redis hits.
- Source fallbacks.
- CDN/HTTP caches where shared caching applies.

Assert zero responses serve Tenant A's value to Tenant B. Revoke access while L1/CDN are warm and verify no stale `ALLOW` leaks past policy.

## 19. Integration Test and Fault Matrix

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| L1 hit | Warm Caffeine | Skips Redis/source; auth still runs |
| L1 miss / L2 hit | Evict L1, keep Redis | L1 refills right revision |
| L1/L2 miss | Cold test namespace | Source load bounded |
| Redis timeout | Inject network timeout | Error separated from miss; source gate holds |
| Redis failover | Controlled failover | Client reconnects, replica lag observed |
| L1 Pub/Sub disconnect | Drop subscriber on one pod | Reconciliation / hard TTL bounds work |
| Duplicate event | Re-publish event | Consumer idempotent |
| Out-of-order event | Send revision 8 then 7 | Generation never drops |
| Stale loader | Pause v7 loader, commit v8 | Zero stale resurrection |
| DB rollback | Roll back source/outbox txn | Zero wrong revision invalidations |
| Post-commit crash | Kill relay post-commit | Outbox publishes post-restart |
| Consumer crash pre-ACK | Retry event | Zero duplicate side effects |
| Bulk invalidation | Controlled region invalidation | Source load stays inside budget |
| TTL expiry wave | Synchronize expirations | Miss rate & source p99 stay in envelope |
| Cold pod scale-out | Add new JVM | Redis/source QPS do not explode |
| CDN stale | Keep edge object, purge | Propagation/age obey contract |
| `Vary` mismatch | Varying locale/headers | Never serves wrong representation |
| Private response | Personalized/auth body | Shared caches never leak data |
| Negative cache | `NOT_FOUND` then create resource | New resource visible within freshness SLA |
| Source outage | DB timeout | Timeouts never cached as `NOT_FOUND` |
| Metrics cardinality | Many keys/tenants | Series count stays bounded |
| Telemetry loss | Break scrape/collector | Telemetry health alerts fire independently |

### 19.1. Test Across Multiple JVMs, Not Unit Tests Alone

Tests using `SimpleMeterRegistry` or in-memory maps miss Redis networking, Pub/Sub reconnects, process restarts, and CDN purges. Run at least two separate app instances to verify **cross-instance invalidation**.

### 19.2. Never Run Destructive Fault Injection on Shared Production

Redis failovers, DB pauses, bulk invalidations, and cache purges impact neighboring services. Execute them in dedicated staging/canary setups with explicit blast radius, owners, rate caps, stop conditions, and rollback steps.

### 19.3. Define Explicit Consistency SLOs

Examples:

```text
For public product descriptions:
  p99 invalidation propagation <= 2s
  max stale age <= 10s

For permission revocation:
  no stale ALLOW after authoritative revoke acknowledgement

For checkout price:
  commit uses authoritative revision/price
```

Illustrative contract formats rather than universal targets. Measure exact semantics per data class.

## 20. Add Tiers Using Decision Records, Not Trends

Before adding a cache layer, write a concise decision record:

```text
Problem:
  Which source workload or latency is above target?

Evidence:
  API p99, source calls/s, cache hit by tier, DB pool wait

Candidate:
  optimize current cache / add L1 / add CDN / optimize source

Consistency:
  freshness, invalidation, version, read-your-writes

Observability:
  metrics, traces, invalidation lag, stale served/rejected

Failure:
  Redis down, L1 cold, event lost, source overloaded

Capacity:
  heap copies, Redis bytes, network, source headroom

Validation:
  race tests, multi-JVM integration, load/failover test

Owner and rollback:
  ...
```

### 20.1. Comparing Options

| Option | Benefit | Cost / Risk |
| --- | --- | --- |
| Optimize SQL/indexes | Cuts source latency/load | DB schema/query tuning |
| Shrink payloads | Cuts network/memory/serialization | API DTO/version migration |
| Improve existing Redis | Fewer tiers, shared state | Network hop remains |
| Add Caffeine L1 | Fast local hits | Heap copies, invalidation fan-out |
| Add CDN | Cuts origin traffic near clients | HTTP scope/purge/headers |
| Versioned immutable objects | Simpler synchronization | Pointer/retention management |
| Event invalidation | Fast propagation | Delivery/ordering/replay overhead |

### 20.2. Calculate Net Benefit

Estimate:

\[
\text{Net benefit}=
\text{source cost saved}+\text{latency value}
-\text{memory/network/CPU cost}
-\text{operations/consistency risk}
\]

Not every term converts cleanly into dollars. Express SLO/error-budget gains, capacity headroom, and complexity explicitly instead of inventing fake ROI figures.

### 20.3. When L1 Is Worth Adding

L1 makes sense when:

- Redis p95/p99 accounts for a significant slice of API latency.
- The hot working set is bounded with high reuse.
- Heap has headroom after accounting for object graphs and GC.
- An invalidation/revision contract covers all instances.
- Cold-start source budgets are verified.
- Metrics confirm L1 substantially reduces Redis calls.

### 20.4. When CDN Is Worth Adding

CDNs suit public, cacheable content with clear URL/version/header semantics. Never put a shared CDN in front of personalized responses solely to cut origin traffic unless keys and authorization are isolated cleanly.

### 20.5. When to Stay With One Layer

If Redis alone meets p99 and source budgets, Caffeine adds negligible A/B gains, or invalidation costs outweigh savings, sticking to one tier is often smarter. **Fewer layers is not an end in itself—correctness and total operational cost decide.**

## 21. Roll Out New Cache Layers Step by Step

Never ship L1, Redis invalidation protocols, and a CDN simultaneously. Changing too many layers at once makes diagnosing stale data nearly impossible.

### 21.1. Phase 0: Baseline and Contracts

Before writing cache code:

- Define source of truth, revisions, and data classes.
- Document freshness and stale-serving contracts.
- Define logical key schemas and tenant/locale/auth scopes.
- Capture baseline API p95/p99, source calls, Redis latency, and hit rates.
- Verify sustainable source capacity when caches go cold.
- Write stale-resurrection and duplicate/out-of-order event tests.
- Assign invalidation owners and runbooks.

### 21.2. Phase 1: Fix Consistency on Existing Tiers

Before adding L1:

1. Ensure Redis keys/values carry clear schemas and versions.
2. Embed source revisions inside cache envelopes.
3. Put invalidation events in a transactional outbox where durability is needed.
4. Make consumers idempotent and monotonic against out-of-order revisions.
5. Measure propagation lag.
6. Confirm Redis cache-aside closes loader-vs.-writer races.

If Redis is inconsistent today, adding Caffeine multiplies stale copies.

### 21.3. Phase 2: Deploy L1 Dark (Not Serving Traffic)

Deploy L1 instrumentation behind feature flags first:

```text
L1 read disabled
L1 write disabled or shadow populate
invalidation subscriber active
metrics and traces enabled
```

Verify subscriptions, event ordering, memory budgets, cache names, and telemetry. If using shadow mode, ensure it never pushes source loads past budget.

### 21.4. Phase 3: Canary L1 Reads

For a small traffic slice:

- Enable L1 reads for a canary cohort.
- Verify authorization runs on cache hits.
- Shadow-compare response revisions against Redis/source samples.
- Track actual drop in Redis QPS.
- Measure L1 hit rate, p99, heap/GC, and invalidation lag.
- Observe source misses when canary pods restart.

Never use raw user IDs as cohort metric labels; use bounded cohort or routing flags.

### 21.5. Phase 4: Ramp Traffic With Stop Criteria

Ramp gradually only while:

```text
API p99 and errors within SLO
L1 stale served = 0 for strict data classes
invalidation propagation within contract
Redis/source load improves as expected
JVM heap/GC remains within budget
no cross-tenant or authorization mismatch
```

If any correctness criterion fails, halt immediately even if p99 looks faster.

### 21.6. Phase 5: Add CDN After HTTP Contracts Stabilize

Cache only eligible public responses. Verify:

- `Cache-Control`, `Vary`, ETag/`Last-Modified`.
- Canonicalized URLs/versions/cache keys.
- Public vs. private response classification.
- Purge propagation and stale policies.
- Zero authenticated/personalized responses leaking into shared caches.

Roll out CDN after L1/Redis settle so root causes remain clear.

### 21.7. Rollbacks Must Not Chill Every Tier Simultaneously

If L1 misbehaves:

- Toggle L1 reads off via feature flags or gradually drain canary traffic.
- Keep Redis L2 running if it remains healthy.
- Cap Redis/source fallbacks to avoid stampedes.
- Never wipe Redis keyspaces or restart all pods together.
- Clear/validate stale L1 values before re-enabling.

Rolling back code does not mean wiping all caches; maintain version compatibility and invalidation contracts.

## 22. Runbook: Stale Data or Invalidation Failing to Reach All Tiers

**Step 1 — Confirm data class and impact.** Display price, checkout, inventory, permissions, or public description? Did staleness breach hard bounds or create security exposure?

**Step 2 — Find the authoritative revision.** Inspect committed DB/source version, timestamp, and transaction ID via approved audit tools.

**Step 3 — Identify which tier served the response.** Trace the request through CDN, Caffeine, Redis, or source—never assume Redis holding new data means the client saw it.

**Step 4 — Compare revisions and ages.** Compare the suspect tier's value version against source commit time without dumping sensitive payloads.

**Step 5 — Inspect the outbox.** Did the event commit with the transaction? Did relays publish? Are retries or DLQs backing up?

**Step 6 — Inspect event consumers.** Check consumer lag, disconnects, duplicates, out-of-order arrivals, rejected events, and decode errors.

**Step 7 — Inspect Redis generations and values.** Are generations monotonic? Did late loaders write older revisions post-invalidation?

**Step 8 — Inspect L1 instances.** Are any pods unsubscribed or unreconciled? Did new pods pass readiness before subscribing? Were events dropped during reconnects?

**Step 9 — Inspect CDN/browser layers.** Check HTTP cache headers, `Vary`, ETags, surrogate keys, and purge status.

**Step 10 — Enforce response policies per data class.** Reject stale entries, revalidate authoritatively, or return controlled errors per contract; never stale-`ALLOW` sensitive data.

**Step 11 — Remediate boundedly.** Run targeted invalidations, version bumps, or resource purges rather than `invalidateAll()` or full CDN wipes unnecessarily.

**Step 12 — Protect the source.** Enforce single-flight, global source bulkheads, bounded queues, and warm-up quotas so pods do not reload simultaneously.

**Step 13 — Verify propagation.** Watch revisions/generations, consumer lag, L1 stale rejects, and source QPS until all tiers converge.

**Step 14 — Document root cause.** Was it a lost event, ordering bug, stale loader, key mismatch, TTL mismatch, CDN header, or auth bypass?

**Step 15 — Add regression tests and update contracts.** Build deterministic race/event-loss tests and tighter alerts to catch regressions sooner.

### 22.1. Stale `ALLOW` After Revocation

Treat as a correctness/security incident. Halt stale authorization grants immediately per policy, route through authoritative checks/denials, and follow security incident procedures—never dismiss as a cache latency issue.

### 22.2. Invalidation Lag Rising Without Stale Served Yet

Inspect event backlogs, consumer health, and hard-age guards. Before age breaches contracts, proactively reject/revalidate affected groups or throttle writes/warm-ups per policy rather than waiting for customer bug reports.

### 22.3. Source QPS Spiking After Bulk Invalidation

Pause background warm-ups, enforce global source budgets, isolate the hot set, and refill staggeredly. Never crank up retries or pre-warm the whole keyspace to force hit rate back up.

### 22.4. Telemetry Drops to Zero

Check the telemetry pipeline independently: scrape errors, exporters, cardinality caps, and collectors. **Never conclude "no stale metrics means no stale data"** when metrics are broken.

## 23. Checklist Before Approving a Multi-Layer Cache Architecture

### 23.1. Data Contracts

- [ ] Source of truth documented per data class.
- [ ] Hard freshness and stale-serving policies signed off by domain owners.
- [ ] Tenant, user, locale, permissions, and versions properly scoped in keys/envelopes.
- [ ] Source revisions/generations enforced where stale resurrection must be blocked.
- [ ] Negative caches separate authoritative `NOT_FOUND` from dependency errors.
- [ ] Read-your-writes / monotonic reads specified if required by business rules.

### 23.2. Writes and Invalidation

- [ ] DB commits and invalidation events meet durability needs.
- [ ] Events carry identity, revision, and schema version.
- [ ] Consumers are idempotent and resilient to duplicate/out-of-order events.
- [ ] L1 instances receive or reconcile events cleanly.
- [ ] Old loaders blocked from publishing revisions below active generation.
- [ ] CDN/browser policies carry explicit purge/revalidation/TTL contracts.
- [ ] Event lag and stale served/rejected tracked.

### 23.3. Failures and Capacity

- [ ] Redis timeouts separated from cache misses.
- [ ] Global source bulkheads and rate budgets bounded.
- [ ] Per-key single-flight never mistaken for cluster-wide protection.
- [ ] Retry/deadline policies avoid multiplicative amplification across tiers.
- [ ] Cold starts, rolling restarts, and Redis failovers tested.
- [ ] Bulk invalidations and recovery warm-ups enforce quotas.
- [ ] Caffeine heap, Redis memory, replicas, and network budgeted.

### 23.4. Observability

- [ ] Hits, misses, and errors measured per tier.
- [ ] Logical request paths and physical source calls cleanly defined.
- [ ] L1 and conditional L2 hit rates track separate denominators.
- [ ] Invalidation propagation lag explicitly defined.
- [ ] Metric labels bounded with zero raw keys, user IDs, or tenant IDs.
- [ ] Provider auto-bindings do not double-count custom metrics.
- [ ] Dashboards and alerts cover API SLOs, source load, staleness, and telemetry health.

### 23.5. Rollout and Ownership

- [ ] Pre-change baselines archived.
- [ ] L1 and CDN rolled out independently via canaries.
- [ ] Feature flags and non-flushing rollbacks ready.
- [ ] Owners assigned per tier and invalidation pipeline.
- [ ] Runbooks include stop criteria and escalation paths.
- [ ] Integration tests run across at least two app instances.
- [ ] Regression suites cover stale resurrection, event loss, and auth scopes.

Never trade away an unmet correctness/security item for a prettier hit rate or p99.

## 24. Common Mistakes

**Mistake 1: "Adding L1 always makes the system faster."** L1 cuts Redis round trips yet adds heap copies, invalidation fan-out, and cold-start loads.

**Mistake 2: "If Redis is right, every request sees right data."** Local Caffeine or CDNs may still hold older revisions.

**Mistake 3: "Matching TTLs across two tiers keeps them synchronized."** TTL bounds per-tier age only—it guarantees neither instant propagation nor matching versions.

**Mistake 4: "A 99% total hit rate proves caching works."** Without tier, denominator, source avoidance, and stale correctness, it proves little.

**Mistake 5: "You can add L1 hit % and Redis hit %."** Redis hit % normally divides by L1 misses; compute avoidance over logical requests.

**Mistake 6: "Redis `keyspace_hits` equals app logical hit rate."** It spans mixed clients/commands and ignores Caffeine.

**Mistake 7: "A Redis timeout is just a miss."** Timeouts are errors; unbounded DB fallbacks overload the source.

**Mistake 8: "Deleting cache post-commit always eliminates stale data."** In-flight loaders reading old snapshots can still write back post-invalidation.

**Mistake 9: "Putting `sourceVersion` in JSON stops stale resurrection."** Code must compare revisions/generations before writing or serving.

**Mistake 10: "Pub/Sub guarantees every JVM gets invalidations."** Disconnected subscribers drop broadcasts; add reconciliation, replay, or hard TTL safety nets.

**Mistake 11: "Pub/Sub is a durable event log."** Pub/Sub does not buffer events for offline consumers by default.

**Mistake 12: "Exactly-once delivery eliminates duplicate concerns."** DB, broker, and cache lack a shared end-to-end transaction; consumers still need idempotency.

**Mistake 13: "Late old-revision events should just delete the cache."** Out-of-order events can evict newer data or roll back generations.

**Mistake 14: "Invalidation events need only an entity ID."** Revisions/generations block out-of-order regressions and stale fills.

**Mistake 15: "Publishing to outbox means all caches synced."** Outbox makes event capture durable; consumers still incur propagation lag.

**Mistake 16: "Local `AFTER_COMMIT` listeners replace outbox."** Crashes right after commit lose local callbacks/events.

**Mistake 17: "Writing Redis before DB commit is safe."** Transaction rollbacks leave uncommitted values cached without strict write protocols/fencing.

**Mistake 18: "Write-through is automatically atomic with DB."** DB and Redis are separate systems requiring partial-failure handling.

**Mistake 19: "Write-behind fits all data because it's fast."** It shifts durability, ordering, and source-of-truth semantics—risky for transactional data.

**Mistake 20: "Evicting Caffeine on the writer pod is enough."** Peer JVMs keep their own local entries.

**Mistake 21: "`invalidateAll` is the surest way to fix one key."** It triggers cold-cache stampedes and source QPS spikes.

**Mistake 22: "`sync=true` creates distributed single-flight."** Scope depends on provider/instance; never assume cross-JVM coordination.

**Mistake 23: "Spring Cache annotations build L1→L2 automatically."** Abstractions/configs do not supply coherence hierarchies by themselves.

**Mistake 24: "Self-invocation goes through Spring Cache proxies."** Internal intra-class calls often bypass proxies.

**Mistake 25: "Authorization inside `@Cacheable` methods still runs on hits."** Hits skip the method body; authorize at unconditional boundaries.

**Mistake 26: "Keys need only product ID."** Missing tenant, locale, or auth scopes cross-contaminate callers.

**Mistake 27: "CDNs key only by URL so scope isn't an issue."** Headers, cookies, authorization, and `Vary` shape cache keys and eligibility.

**Mistake 28: "`private` and `no-cache` mean the same thing."** Directives have distinct HTTP storage and revalidation semantics.

**Mistake 29: "CDN purges clear every edge and browser instantly."** Edge purges propagate asynchronously and servers cannot directly purge browser caches.

**Mistake 30: "Stale-while-revalidate is safe for every data class."** Stale permissions, checkout prices, or inventory break business/security rules.

**Mistake 31: "A 1-second TTL means strong consistency."** Short TTLs still leave stale windows, cleanup delays, and loader/event races.

**Mistake 32: "Cache timeouts as `NOT_FOUND` to boost negative hits."** Dependency faults are never authoritative absence.

**Mistake 33: "Every cached value can be wiped anytime."** Redis can hold sessions, locks, counters, and idempotency state that cannot safely rebuild.

**Mistake 34: "`FLUSHALL` clears only the product cache."** It wipes every app/namespace sharing that Redis instance.

**Mistake 35: "One `cache_hit_total` metric suffices for multi-tier caches."** Track per-tier outcomes, logical request paths, source calls, and freshness/invalidation metrics.

**Mistake 36: "Put `cache_key` in metrics to spot hot keys."** High-cardinality labels explode series and leak identifiers.

**Mistake 37: "Hashing keys keeps metric cardinality low."** 1-to-1 hashes still create one series per key.

**Mistake 38: "Sum provider counters and app counters together."** Actuator auto-bindings plus custom wrappers double-count the same lookups.

**Mistake 39: "No stale metrics means no stale data."** Telemetry scrapers/collectors can fail; monitor telemetry health separately.

**Mistake 40: "Add cache layers first, figure out measurement later."** Without baselines and per-tier observability, you cannot tell whether a layer helped or broke things.

## 25. Self-Check Questions

**Q1.** What question does a cache hierarchy answer?

*Suggested answer:* Lookup and fallback order across L1, L2, and source; it does not solve write/invalidation synchronization.

**Q2.** Does Redis primary/replica replication automatically invalidate Caffeine across JVMs?

*Suggested answer:* No; application-level L1 invalidation needs dedicated events, propagation, or reconciliation.

**Q3.** Distinguish consistency from freshness.

*Suggested answer:* Consistency describes relationships across reads, writes, and versions; freshness measures value age relative to the source or business clock.

**Q4.** With 70% L1 hit and 80% conditional Redis hit, what is effective source avoidance?

*Suggested answer:* 70% + 30%×80% = 94%; never add percentages directly.

**Q5.** With L1=0.2ms, Redis=2ms, source=35ms, and hit rates from Q4, what is the simplified mean latency?

*Suggested answer:* About 2.90ms in the fixed-branch model, excluding queues, serialization, and extra network factors.

**Q6.** Why does the mean-latency formula fail to tell you p99?

*Suggested answer:* p99 depends on tail distributions, queueing, retries, GC, and variance; measure histograms and traces.

**Q7.** What is stale resurrection?

*Suggested answer:* A loader starts reading v7, a writer commits v8 and invalidates cache, and the older loader writes v7 back post-invalidation.

**Q8.** Why is storing `sourceVersion` inside a cache envelope insufficient by itself?

*Suggested answer:* Code must compare revisions/generations before writing or serving; passive metadata alone stops no stale writes.

**Q9.** What do versioned keys help with, and what risks remain?

*Suggested answer:* Revisioned keys prevent old loaders from overwriting newer versions; current-version pointers can still go stale and old keys need cleanup.

**Q10.** What problem does a transactional outbox solve?

*Suggested answer:* Committing source updates and events in one DB transaction so post-commit crashes never drop publish intent; consumers remain eventual and need idempotency.

**Q11.** Why are local `AFTER_COMMIT` listeners not always enough?

*Suggested answer:* Process crashes post-commit before listener execution drop events; outbox persists events durably.

**Q12.** Does Redis Pub/Sub guarantee offline subscribers receive missed invalidations?

*Suggested answer:* No; pair with durable replay/reconciliation or TTL/version safety nets.

**Q13.** What must a consumer do when receiving revision 8 followed by revision 7?

*Suggested answer:* Never lower generation; process idempotently without evicting newer values on stale events.

**Q14.** Why can bulk invalidations trigger stampedes?

*Suggested answer:* Many L1 entries clear simultaneously, driving pods to miss and hit Redis/source together.

**Q15.** Does per-key single-flight protect the source from 10,000 distinct misses?

*Suggested answer:* No; add global bulkheads, rate budgets, and bounded queues.

**Q16.** Why must Redis timeouts stay separate from cache misses?

*Suggested answer:* Timeouts leave key existence unknown; treating them as misses triggers unbounded DB fallbacks.

**Q17.** What happens if an outbox relay publishes successfully then crashes before marking the row published?

*Suggested answer:* The event can re-publish on restart; consumers must be idempotent by event ID/revision.

**Q18.** How can read-your-writes hold across multiple pods?

*Suggested answer:* Writes return committed revisions; reads pass expected revisions and reject stale caches, reading source or revalidating instead.

**Q19.** Why are Spring Cache annotations not a coherence protocol?

*Suggested answer:* They intercept method caching without providing distributed invalidation, version fencing, L1/L2 hierarchies, or transaction ordering.

**Q20.** Why can self-invocation skip caching?

*Suggested answer:* Spring caching relies on proxies; intra-class calls often bypass the proxy.

**Q21.** Does `sync=true` create a distributed lock across all JVMs by default?

*Suggested answer:* No; behavior depends on provider and cache instance and must be verified.

**Q22.** Why must authorization run on every cache hit?

*Suggested answer:* Cache hits can bypass method bodies; permissions may be revoked or caller scopes may differ.

**Q23.** How do `private` and `no-cache` differ in HTTP caching?

*Suggested answer:* `private` blocks shared cache storage; `no-cache` allows storage yet mandates revalidation before reuse.

**Q24.** How does `Vary` help CDNs and browsers?

*Suggested answer:* It separates representations by request headers like `Accept-Language`, avoiding wrong-locale or wrong-encoding responses.

**Q25.** Why are browser caches harder to purge than Redis?

*Suggested answer:* Servers usually lack a control plane to wipe client caches remotely; use freshness/revalidation and avoid caching secrets.

**Q26.** Which metrics monitor invalidation health?

*Suggested answer:* Event counts/outcomes, propagation lag, consumer health/offsets, generation mismatches, and stale served/rejected counts.

**Q27.** Why never put `cache_key` in a Prometheus label?

*Suggested answer:* Every key creates a new time series, exploding cardinality and leaking identifiers.

**Q28.** Why separate provider hit rates from logical request hit rates?

*Suggested answer:* One request can touch multiple tiers; per-tier denominators differ from logical request denominators.

**Q29.** When Redis fails while L1 stays warm, why can you not conclude the system is safe?

*Suggested answer:* As L1 entries expire/evict or pods restart, traffic hits Redis errors and source fallbacks; verify failure/recovery and source headroom.

**Q30.** When should you add a cache layer?

*Suggested answer:* When backed by bottleneck evidence, clear latency/source savings, consistency/freshness protocols, observability, capacity/failure budgets, and verified tests—never just to chase a higher hit rate.

## Key Takeaways

**Every new cache layer adds another data copy and another path capable of returning stale results.** Caffeine L1, Redis L2, CDNs/browsers, and databases carry distinct scopes, lifecycles, TTLs, replication, and failure semantics. Updating Redis does not clear local Caffeine; DB commits are not atomic with Redis deletes, Pub/Sub, or CDN purges; stale loaders can resurrect old revisions post-invalidation. Safe multi-tier caching requires **an explicit source of truth, versions/generations, recoverable event delivery, idempotent consumers, and hard freshness contracts per data class**.

**Measure the entire read/write path instead of one aggregate hit rate.** Separate per-tier provider hits/misses/errors from logical request paths and physical source calls; measure invalidation propagation lag, stale served/rejected, API p95/p99, capacity, and consumer health. Keep metric labels bounded, trace spans controlled, and raw cache keys/user/tenant IDs out of time series. Redis timeouts are errors, not misses; Pub/Sub drops events for offline subscribers; Spring Cache does not auto-build distributed coherence.

In **DATA_CACHING**, fix cache keys, freshness, write ordering, invalidation, and source protection on existing layers before adding L1 or CDNs. When adding layers, roll out via canary, test stale resurrection, duplicate/out-of-order/missed events, multi-JVM invalidation, authorization, and failure recovery. Maintain source bulkheads, bounded warm-ups, and rollbacks that never flush entire caches. **Multiple layers earn their keep only when they cut latency and source load while preserving accurate data, bounded freshness, and observable, recoverable failure behavior.**
