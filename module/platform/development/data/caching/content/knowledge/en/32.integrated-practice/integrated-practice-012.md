# Finalizing Design Documentation, Load Testing, and Operational Runbooks

> **Chapter:** Integrated Practice  
> **Module:** DATA_CACHING

A team building a catalog service has agreed that caching can cut read latency and database load. Yet to ship safely, the team must answer three questions: **what design documentation lets others review and maintain it; has the system been tested under normal load, peak load, and cache failures; and what will operations detect and do when metrics drift off target?**

An architecture diagram with Caffeine and Redis boxes is not ready for handover. A benchmark report boasting a 99% hit rate does not prove the system survives cold caches. A runbook saying "restart Redis on errors" can make things worse when the real bottleneck is the database overloading under fallback. You must tie **business requirements, architecture, cache contracts, capacity models, load tests, observability, deployment, and operations** into one coherent package.

The lesson **"Finalizing Design Documentation, Load Testing, and Operational Runbooks"** belongs to the **Integrated Practice** chapter of the **DATA_CACHING** module. The module aims to design caches that reduce latency and data source load while controlling **correctness, freshness, and capacity**—practicing cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, Spring Cache, and operational measurement.

This lesson follows a single running scenario: a multi-instance Spring Boot catalog service using Caffeine L1, Redis L2, and authoritative PostgreSQL. Figures, SLOs, topologies, and code are **pedagogical assumptions** illustrating documentation practices; replace them with verified workloads, capacities, freshness contracts, and infrastructure details from your real system.

## 1. Deliverables Expected at Handover

By the end, your documentation package must enable:

1. Product owners to confirm which data is cacheable and maximum tolerable staleness.
2. Developers to understand key/value contracts, read/write paths, invalidation, error policies, and debugging.
3. Reviewers to weigh local, shared, or hybrid trade-offs from real data.
4. QA to reproduce correctness, load, failover, cold-cache, and race-condition tests.
5. SRE/operations to know SLOs, dashboards, alerts, capacity bounds, runbooks, rollouts, and rollbacks.
6. Future maintainers to know owners, dependencies, configs, migrations, and review triggers.

A practical package usually covers:

| Artifact | Contents | Primary Audience |
| --- | --- | --- |
| Design brief | Problem, scope, non-goals, SLOs | Product/engineering |
| ADR | Architecture choices and alternatives | Architects/reviewers |
| Cache contract | Keys, values, TTLs, versions, errors | Developers |
| Capacity model | QPS, memory, source budgets, headroom | Backend/SRE |
| Test plan/report | Workloads, scenarios, thresholds, evidence | QA/performance |
| Observability spec | Metrics, traces, dashboards, alerts | SRE/developers |
| Runbook | Triage, mitigation, recovery, escalation | On-call |
| Rollout/rollback plan | Canaries, guardrails, stop conditions | Release owners |

Not every artifact needs a separate file; a single design document can hold matching sections. What matters is that every decision has an **owner, evidence, and acceptance criteria**.

## 2. Scenario and Design Assumptions

`catalog-api` serves product details and summaries to web/mobile clients. PostgreSQL is the source of truth. The application runs 8 Spring Boot instances, each with a local Caffeine cache. Redis provides shared L2 so instances reuse popular reads.

### Assumed Workload

~~~text
Normal read traffic:            4,000 requests/s
Peak read traffic:              7,000 requests/s
Application instances:          8 (autoscale 4..12)
Hot product IDs:                 20,000
Long-tail product IDs:           2,000,000
Product update rate:             150 updates/s
Median cached value:             2 KiB
p99 cached value:                20 KiB
Source DB safe read budget:      1,500 loader executions/s
Public catalog freshness:        <= 15 seconds
Read-your-writes for update API: must return committed version
~~~

These are not default sizing constants. Before locking the design, confirm how long peaks last, key skew distribution, how source budgets were measured, and how much DB load background jobs consume.

### Scope

- Cache product read models for the public catalog.
- Cache-aside using Caffeine L1 and Redis L2.
- PostgreSQL remains authoritative for product data.
- Write paths commit the DB first, then emit invalidation/version events.
- Requests requiring read-your-writes must honor source versions.

### Non-Goals

- Never turn Redis into durable primary storage for product records.
- Never cache payment authorization or permission decisions alongside public catalogs.
- Never claim strong consistency solely from TTLs, Pub/Sub, or shared Redis.
- Never prewarm the entire long-tail keyspace without proven reuse.

## 3. Writing Testable Requirements and SLOs

"Cache to make it faster" is not an acceptance criterion. Separate **latency, availability, freshness, correctness, and capacity**.

| Property | Assumed Target | Verification Method |
| --- | --- | --- |
| Normal API latency | p95 ≤ 120 ms, p99 ≤ 250 ms | Load tests and production dashboards |
| Peak API latency | p99 ≤ 400 ms in peak window | Peak load tests |
| Source budget | ≤ 1,500 loader executions/s cluster-wide | Source counters + DB metrics |
| Catalog freshness | Stale ≤ 15 s | Version/`loadedAt` assertions |
| Read-your-writes | Update response returns committed version | Integration tests |
| Cross-tenant isolation | Zero cross-tenant cache hits | Security/data correctness tests |
| Redis outage | Bounded fallback; DB stays inside budget | Fault injection |
| Recovery | API/source metrics return to SLO post-recovery | Recovery observation window |
| Memory | Caffeine/Redis stay inside budgeted headroom | Heap/Redis telemetry |

### Concrete Definition of Freshness

"Stale no more than 15 seconds" must answer:

- Measured from database commit time or cache load time?
- When invalidation events lag, which requests may read stale?
- If a source replica lags 20 seconds, may the cache load from it?
- When promoting a Redis L2 HIT into Caffeine L1, is entry age preserved?
- When requests require a newer version, do they wait, read primary, or return a temporary error?

Proposed public catalog contract:

1. Entries carry `sourceVersion`, `loadedAt`, and `hardDeadline`.
2. L1/L2 never extend `hardDeadline` on promotion or access.
3. Invalidation events clear early; TTL acts as a safety net.
4. Requests specifying `minVersion` never accept entries below that version.
5. Whenever required freshness cannot be verified, never return stale pretending it is fresh.

## 4. Architecture and Data Flow Diagram

~~~mermaid
flowchart TB
    Client[Web / Mobile] --> Gateway[API Gateway]
    Gateway --> AppA[Catalog API A]
    Gateway --> AppB[Catalog API B]
    subgraph JVMs[Application fleet]
        AppA --> L1A[Caffeine L1 A]
        AppB --> L1B[Caffeine L1 B]
    end
    L1A -->|L1 MISS| L2[(Redis shared L2)]
    L1B -->|L1 MISS| L2
    L2 -->|L2 MISS| Source[Product repository]
    Source --> DB[(PostgreSQL primary/read path)]
    Source -->|FOUND + version| L2
    L2 -->|valid HIT| L1A
    L2 -->|valid HIT| L1B
    Writer[Catalog write service] --> DB
    DB -->|commit + outbox| Events[Outbox relay / event stream]
    Events --> L2
    Events --> L1A
    Events --> L1B
    AppA --> Telemetry[Metrics / traces / logs]
    AppB --> Telemetry
    L2 --> Telemetry
    DB --> Telemetry
~~~

Simplified diagram capturing the concept. In production, each application instance owns its L1; event consumers may run as separate threads/processes; Redis follows an explicit topology (standalone, Sentinel, or Cluster); and DB read/write routing must be documented. Never treat an event arrow as proof every pod actually receives invalidation.

### Read Path

1. Authenticate request, tenant, and required policies.
2. Construct canonical cache key.
3. Check Caffeine L1; return HIT only if version/freshness remain valid.
4. L1 MISS/stale → check Redis L2.
5. L2 HIT → validate schema/version/hard deadline, promote to L1 keeping original metadata.
6. L2 MISS → source loader within source budget and deadline.
7. Source FOUND → write L2/L1 per policy, return result.
8. Source ABSENT → return domain not-found; negative-cache only if permitted.
9. Distinguish cache ERROR and source ERROR from MISS/ABSENT.

### Write Path

1. Writer updates product inside a DB transaction.
2. Same transaction writes an outbox event with entity ID and new version.
3. Database commits.
4. Relay sends invalidation/version event to cache layers/consumers.
5. Redis entry is deleted or generation advances.
6. JVMs update L1/invalidation watermarks; offline consumers reconcile on return.
7. Request `minVersion` guards against stale values when events lag.

## 5. Architecture Decision Record (ADR)

A concise, useful ADR covers context, decision, alternatives, consequences, and review triggers.

### ADR-001: Use Caffeine L1 + Redis L2 for the Public Product Read Model

**Context:** 8 application instances read overlapping hot product IDs; the source database has a finite budget; the public catalog allows up to a 15-second freshness window.

**Decision:** use local Caffeine for hot keys per JVM and shared Redis for cross-instance reuse. PostgreSQL remains source of truth. Both caches store identical version/freshness envelopes. Source fallbacks enforce a global budget.

**Alternatives considered:**

| Option | Benefits | Costs / Risks |
| --- | --- | --- |
| Source-only | Simple, clear consistency | DB bears 100% of reads |
| Caffeine-only | Very fast HITs, minimal infra | Per-pod duplicated cache, local invalidation |
| Redis-only | Shared entries, no heap duplication | Network/Redis dependency, serialization |
| Caffeine + Redis | Local HITs + cross-pod reuse | Invalidation, memory, operational complexity |

**Consequences:** requires an L1/L2 adapter, event/version handling, per-tier dashboards, two-JVM tests, and Redis fault/cold testing. If L1 gains fail to justify added complexity, L1 can be removed while keeping Redis.

**Review triggers:** source query profile changes; traffic/key distributions shift; Redis memory/latency breaches budgets; stale reads or invalidation lag rise; freshness requirements tighten; or source-only performance improves enough to drop caching.

## 6. Cache Contract: Keys, Values, Namespaces, and Versions

### Key Contract

Keys must reflect every input that alters the result:

~~~text
catalog:product:v3:{tenant}:{productId}:{locale}:{currency}
~~~

If currency does not change the product view, omit it; if displayed prices depend on currency/pricing policy, include those fields or cache pricing separately. Use versioned canonical encoding avoiding delimiter collisions. Never put tokens/emails/raw PII in keys.

### Value Contract

~~~java
public record ProductCacheEnvelope(
    ProductView value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardDeadline,
    int schemaVersion
) {}
~~~

Envelopes let adapters check age and source version. Never reset `loadedAt`/`hardDeadline` when promoting L2 to L1. `schemaVersion` rejects incompatible bytes across rolling deploys; never turn deserialization failures into empty/not-found results.

### Namespace and Ownership

| Component | Example | Rule |
| --- | --- | --- |
| Service prefix | `catalog` | Never share arbitrarily across services |
| Data type | `product` | Each cache region owns an explicit contract |
| Schema version | `v3` | Bump on incompatible format/semantics |
| Tenant | `tenant-a` | Mandatory for tenant-scoped data |
| Entity key | `productId` | Canonical type/encoding |
| Locale/currency | `vi`/`VND` | Include only when altering outputs |

Every key family needs an owner, TTL policy, invalidation mapping, and cleanup plan when schemas/namespaces roll forward.

## 7. Configuring Caffeine L1

Illustrative Spring Boot configuration:

~~~java
@Configuration
public class CatalogLocalCacheConfig {
    @Bean
    Cache<String, ProductCacheEnvelope> productL1() {
        return Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, ProductCacheEnvelope value) ->
                estimateWeight(value))
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }

    private int estimateWeight(ProductCacheEnvelope value) {
        // Replace with a measured/validated estimator for this DTO.
        return Math.max(1, value.value().estimatedPayloadBytes());
    }
}
~~~

Skeleton: requires imports, DTO weight estimator, and dependency wiring. Weight is an **estimate**, not exact heap size. `maximumWeight` needs a consistent weigher; never size solely from JSON bytes while ignoring object graphs/GC. Verify API compatibility with your exact Caffeine version.

### Configuration Details to Document

- Maximum size/weight and estimation rationale.
- Expiration policy: after-write, after-access, or custom per-entry expiry.
- TTL/jitter and hard freshness deadlines.
- Stats enabled and metric exports.
- Cache region names and key schema versions.
- Loader failure handling and same-key coalescing behavior.

### Per-JVM Capacity

If each pod holds up to 64 MiB L1 across 8 pods, aggregate footprint reaches ~512 MiB before object overhead, cache metadata, temporary allocations, and GC headroom. Scaling to 12 pods multiplies aggregate footprint further. Explicitly mark quotas as **per instance**, not global.

## 8. Configuring Redis L2

Spring Data Redis can use `RedisCacheManager` for Spring Cache abstraction or a dedicated adapter when version/freshness validation is needed:

~~~java
@Configuration
@EnableCaching
public class CatalogRedisCacheConfig {
    @Bean
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues()
                .computePrefixWith(name -> "catalog:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .transactionAware()
            .build();
    }
}
~~~

Example shows prefixes/TTLs; production requires serializers, key encoding, connect/command timeouts, pool/client tuning, TLS/ACLs, and Redis topology config. `transactionAware()` does not merge Redis and PostgreSQL into an atomic distributed transaction; it does not replace outbox or version gates.

### Redis Configuration Details to Document Alongside Design

| Property | What to Finalize |
| --- | --- |
| Topology | Standalone, Sentinel, or Cluster |
| Endpoint/discovery | Service DNS, Sentinel discovery, or cluster-aware client |
| Security | TLS, ACLs, secret rotation, network policies |
| Memory | `maxmemory`, eviction policy, reserved headroom |
| Persistence | Enabled/disabled and durability expectations; cache stays regenerable |
| Replication | Replica count, lag visibility, failover contract |
| Timeouts | Connect/command/deadlines, bounded retries |
| Namespace | Prefix, schema version, owner, cleanup |
| Serialization | Format, compatibility, size and decode errors |
| Observability | Command latency, errors, memory, evictions, role |

Never commit passwords/secrets into Markdown docs, logs, or command examples. Point to secret managers/config references under proper access control.

## 9. L1/L2 Adapter Semantics Must Be Explicit

`CompositeCacheManager` selects one cache from a list of managers; it does not execute Caffeine MISS → Redis HIT → promote L1 automatically. Hybrid setups need an explicit adapter implementing:

~~~text
get(key, requestContext):
  validate tenant and authorization context
  value = L1.get(key)
  if value exists and satisfies version/freshness:
      return L1_HIT(value)

  value = L2.get(key)
  if value exists:
      validate schema, sourceVersion, loadedAt, hardDeadline
      if valid:
          L1.put(key, value, remaining freshness only)
          return L2_HIT(value)
      else:
          reject/invalidate stale value

  acquire bounded source permit
  load authoritative source with request deadline
  if FOUND:
      create envelope with sourceVersion and hardDeadline
      publish using version-safe rule
      write L2 and L1 according to policy
      return SOURCE(value)
  if ABSENT:
      apply explicit negative-cache policy, if allowed
      return NOT_FOUND
  if ERROR:
      return bounded error; never cache as ABSENT
~~~

Contract pseudocode, not a copy-pasteable class. Decide source fallbacks, retries, loader coalescing, distributed leases if used, write failures, and consistency gates. When promoting an L2 HIT to L1, cap remaining TTL to original `hardDeadline` rather than granting a full fresh TTL.

### Cache Error Policy

| Operation | Error | Remediation |
| --- | --- | --- |
| L1 GET | Runtime/cache error | Record metric; handle per local policy |
| L2 GET | Timeout/network | `CACHE_ERROR`; fall back with source permit or 503 |
| L2 GET | Deserialization/schema | Reject entry; quarantine/reload per policy |
| L2 PUT | Timeout/OOM | May return source result; metric/bounded retry |
| L2 EVICT | Timeout | Staleness risk; outbox retry/version barrier |
| L1 invalidation | Missed event | Reconcile/generation gate/hard deadline |

## 10. TTL, Refresh, and Invalidation Contracts

Illustrative catalog policy:

| Data | L1 Policy | L2 Policy | Freshness Contract |
| --- | --- | --- | --- |
| Product description | 30 s max | 60 s max | ≤15 s stale via version gate/event |
| Category metadata | 60 s | 5 min | Longer staleness if product owner agrees |
| Inventory | Do not share policy | Do not share policy | Requires stricter business rules |
| Payment/authz | Exclude from public catalog cache | Exclude from public catalog cache | Authoritative checks |

TTLs in this table are illustrative settings. With a 15-second hard freshness limit, a 60-second TTL is valid only when version gates/events or serving policies block stale values past 15s; the 60-second TTL itself does not enforce 15s.

### Post-Commit Invalidation

Write transactions update the product and insert an outbox event atomically:

~~~text
BEGIN
  UPDATE products
     SET ..., version = 19
   WHERE tenant_id = ? AND product_id = ?;
  INSERT INTO cache_outbox(entity_type, entity_id, version, event_id)
  VALUES ('product', 42, 19, 'evt-...');
COMMIT
~~~

Relays deliver at-least-once; consumers are idempotent on event ID/version. Out-of-order event v18 must never drop the watermark from v19 to v18. If Redis Pub/Sub fans out L1 invalidations, pair it with replay/reconciliation for offline pods.

### Stale Loader Race

A loader reading P18 before a writer commits P19 can finish after invalidation and write P18 back. Solve with generations/fencing or immutable versioned keys/conditional publishing. Client-side "GET generation then SET" is non-atomic; use primitives matched to Redis topology and verify stale writers with barrier tests.

## 11. Cache and Source Capacity Model

Capacity models must account for **request traffic, conditional hit rates, source fan-out, memory, networking, concurrency, and headroom**.

### Source Load

For hybrid:

\[
Q_{\mathrm{L2}} = Q(1-h_1)
\]

\[
Q_{\mathrm{source}} \approx Q(1-h_1)(1-h_2)m
\]

where \(h_2\) is the Redis hit rate across requests that missed L1, and \(m\) is average source loader executions per L2 miss. If one loader runs multiple SQL statements, multiply DB query count by that fan-out separately.

Example:

~~~text
Q = 4,000 requests/s
h1 = 0.75
h2 = 0.80
m = 1
Redis lookups = 1,000/s
Source loads = 200/s
~~~

When Redis goes cold while L1 stays at 75% hit, source loads climb to ~1,000/s. When both L1 and L2 go cold, potential demand nears 4,000/s before single-flight/limits. With a 1,500/s source safe budget, global source admission must cap load rather than relying on warm caches.

### Splitting Global Budgets Across Instances

With a 1,500 loads/s safe budget and max 12 autoscaled pods, a conservative per-pod hard cap starts around 125 loads/s/pod. Static per-pod splits are simple, though skewed traffic can starve one pod while another leaves quota idle. Global token controllers are more flexible, yet still need local fallback caps when coordination is unavailable.

Never set 1,500 loads/s **per pod**, which allows up to 18,000/s across 12 pods.

### Redis Memory

Rough estimate:

\[
M_{\mathrm{payload}} \approx N_{\mathrm{keys}}\times
(\mathrm{avg\ value\ bytes}+\mathrm{avg\ key\ bytes})
\]

Add Redis object/allocator overhead, replication, persistence buffers, fragmentation, and headroom. For example, 100,000 entries × (2 KiB value + 100 B key) ≈ 210 MB of raw payload/key bytes—**not** total Redis memory sizing. Confirm with Redis memory stats and value size distributions.

### Caffeine Heap

Local L1 must budget Java object graphs, cache metadata, temporary copies during deserialization/promotion, GC headroom, and max pod count. Never treat JSON byte lengths as exact heap size. Set `maximumWeight` using a profiled estimator, then verify heap/GC under peak load.

### Headroom and Failure Budgets

Never size capacity to 100% utilization:

- Redis memory needs headroom for fragmentation, replication, rollouts, and key churn.
- DB needs headroom for background jobs, writes, retries, and cold caches.
- App heap needs headroom for request allocations, serialization, and GC.
- Networks need headroom for failovers, reconnects, and retry bursts.
- Source concurrency must be capped whenever Redis/L1 are unavailable.

## 12. Load Test Plan

A rigorous load test plan defines **questions answered, workload, topology, cache state, data source, duration, stop thresholds, and evidence**. "Send 10,000 requests" is not a test plan.

### Test Objectives

1. Confirm API meets latency SLOs under normal and peak traffic.
2. Measure source QPS and DB resources when L1/L2 are warm.
3. Confirm cold caches never exceed the source safe budget.
4. Measure costs of L1 HITs, L2 HITs, and source MISSes separately.
5. Detect hot-key stampedes and wide-key miss storms.
6. Confirm updates/invalidations never serve stale versions past contract.
7. Measure recovery across Redis restarts/failovers and rolling app restarts.
8. Verify memory/evictions/GC/network over runs long enough to expose churn.

### Minimum Test Topology

- 2 independent app JVMs to test local L1 and shared L2.
- Test Redis matching production topology.
- Synthetic DB dataset matching production scale/skew.
- External load generator hosts when measuring real capacity.
- Synchronized clocks across app, Redis, and DB metrics/tracing.
- Network fault proxy for injecting latency, resets, and partial outages.

Standalone Redis tests do not prove Sentinel/Cluster failover. A multi-threaded test inside one Spring JVM does not prove two independent Caffeine caches. Document test fidelity and gaps explicitly.

## 13. Workload Profile

Sample profile:

| Request Group | Assumed Share | Key Pattern | Purpose |
| --- | ---: | --- | --- |
| Hot product detail | 55% | Top 2,000 IDs | L1/L2 reuse |
| Warm catalog | 25% | Top 20,000 IDs | Shared reuse |
| Long tail | 15% | Unique/rare IDs | Source admission |
| Empty/negative | 3% | Non-existent IDs | Negative-cache semantics |
| Large payloads | 2% | Field-heavy products | Serialization/memory |

Derive shares from PII-scrubbed access logs/analytics or deliberate synthetic distributions. Never test 100% on one key, which hides cardinality, invalidation, and eviction.

### Concurrency and Ramp

~~~text
Warm-up:  2 minutes at 10% target
Step 1:   1,000 req/s for 3 minutes
Step 2:   2,500 req/s for 5 minutes
Step 3:   4,000 req/s for 10 minutes
Peak:     7,000 req/s for 5 minutes
Soak:     4,000 req/s for 30-60 minutes
Cool-down: gradual return to idle
~~~

Example schedule; tune durations to observe TTL/eviction cycles safely within test environment capacity. Define stop conditions upfront (e.g., DB CPU/pool pending, Redis memory, or error rates crossing safe caps). Never load-test production without explicit approval and traffic isolation.

## 14. Mandatory Test Matrix

| Scenario | L1 | L2 | Fault / Workload | Outcome to Prove |
| --- | --- | --- | --- | --- |
| Baseline source-only | Off | Off | Normal traffic | Source latency/QPS baseline |
| Local warm | Warm | Off | Hot keys | Caffeine HITs, heap cost |
| Redis warm | Off | Warm | Multi-pod traffic | Cross-pod reuse |
| Hybrid warm | Warm | Warm | Normal/peak | L1/L2/source path metrics |
| L1 cold | Cold | Warm | Restart one pod | L2 HITs, bounded source |
| L2 cold | Warm | Cold | Delete test namespace | Remaining L1 HITs, source budget |
| Full cold | Cold | Cold | Cold-start burst | Global source admission |
| Hot-key expiry | Expire same key | Expire same key | Concurrent callers | Single-flight / duplicate cap |
| Wide-key miss | Cold | Cold | Many distinct keys | Global QPS/concurrency cap |
| Redis latency | Warm/Cold | Slow | Network delay | Deadline/error behavior |
| Redis unavailable | Warm/Cold | Down | Connection reset | Bounded fallback/503 |
| Invalidation race | Warm | Warm | Loader P18 after commit P19 | Zero stale republishes |
| Event consumer offline | Warm | Shared updated | One pod misses event | Reconciliation/version gate |
| TTL wave | Warm batch | Warm batch | Synchronized expiry | No secondary load storm |
| Schema rollout | Old/new | Old/new | Rolling deploy | Incompatible values rejected |
| Redis failover | Mixed | Topology fault | Sentinel/Cluster matching prod | Redis recovery and source safety |

### Separate Correctness from Performance Testing

A test passing latency while returning the wrong version is a correctness failure. A test returning accurate data while breaching DB budgets is a resilience/performance failure. Report separately:

- Correctness: values, tenants, versions, authorization, negative-result semantics.
- Performance: latency/throughput/error rates.
- Capacity: DB QPS, concurrency, memory, network.
- Recoverability: time to reconnect and time to stabilize SLOs.

## 15. Example k6 Load Script

Illustrative request-mix script; align endpoints, headers, and thresholds with your test API:

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const apiErrors = new Rate("catalog_api_errors");
const catalogLatency = new Trend("catalog_api_latency");

export const options = {
  scenarios: {
    catalog_read: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 1500,
      stages: [
        { target: 1000, duration: "2m" },
        { target: 2500, duration: "3m" },
        { target: 4000, duration: "5m" },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<120", "p(99)<250"],
    catalog_api_errors: ["rate<0.01"],
  },
};

const baseUrl = __ENV.BASE_URL;
const token = __ENV.TEST_TOKEN;

export default function () {
  const productId = selectProductId();
  const response = http.get(
    baseUrl + "/api/catalog/products/" + productId,
    {
      headers: {
        Authorization: "Bearer " + token,
        "X-Test-Tenant": "tenant-a",
      },
      tags: { endpoint: "product_detail" },
    }
  );

  const ok = check(response, {
    "status is 200": (r) => r.status === 200,
    "body has product id": (r) => r.json("productId") === productId,
  });
  apiErrors.add(!ok);
  catalogLatency.add(response.timings.duration);
  sleep(0.01);
}

function selectProductId() {
  // Replace with a seeded, deterministic hot/long-tail distribution.
  return 1000 + Math.floor(Math.random() * 20000);
}
~~~

Skeleton requiring a seeded `selectProductId()` distribution; pass test tokens securely via environment variables, never commit them. Thresholds reflect example SLOs above, not universal defaults. Arrival-rate executors need sufficient VUs to avoid dropped iterations; report dropped iterations explicitly rather than misreading an underpowered generator as passing SLOs.

### Why Not Use Closed-Loop VUs Alone?

Under closed-loop execution, each VU waits for a response before sending the next request. When the system slows down, request rate drops automatically, masking overload (coordinated omission). Arrival-rate models hold offered load steady, provided the generator has capacity and dropped iterations are checked.

## 16. Verifying the Load Test Actually Delivered Target Workload

Before trusting numbers:

1. Cross-check request counts across load generator, gateway, and app.
2. Confirm requests distribute across all app instances.
3. Verify hot/long-tail/negative/large-payload shares.
4. Check per-tier cache HIT/MISS counts and Redis GET rates.
5. Count source loader calls and SQL statements.
6. Confirm DB datasets, indexes, and table statistics were properly seeded.
7. Check dropped iterations, generator CPU/network, and timeouts.
8. Check whether gateway rate limiters/quotas blocked test traffic unexpectedly.
9. Record warm/cold states and exact measurement start times.
10. Save config hashes, build versions, and seeds for reproducibility.

If the generator delivered only 2,000 req/s against a 4,000 target, clean p99s do not prove 4,000 req/s readiness.

## 17. Load Test Acceptance Criteria

Example criteria:

| Group | Assumed Pass Condition |
| --- | --- |
| Normal warm | p95 ≤ 120 ms, p99 ≤ 250 ms, error < 1% |
| Peak warm | p99 ≤ 400 ms in peak window |
| Source | Loader executions ≤ 1,500/s cluster-wide |
| DB | CPU/pool/IO within DBA/SRE-approved limits |
| Redis | Command p99, memory, and evictions within budget |
| Caffeine | Heap/GC/evictions within JVM SLOs |
| Freshness | Zero stale versions served past hard deadline/`minVersion` |
| Isolation | Zero cross-tenant HITs |
| Cold cache | Source load capped; zero cascading failures |
| Recovery | SLO holds steady across defined observation window |

Never gate solely on HTTP 200s; assert versions and tenant isolation too. Never enforce "hit rate > 95%" as a standalone rule if legitimate long-tail traffic keeps hit rates lower.

## 18. Observability: Tracking Which Tier Handled Each Request

A stack combining Caffeine, Redis, and a database needs per-tier telemetry. One `cache_hit_total` metric cannot tell L1 from L2 hits, and a cache miss does not tell whether the source loader succeeded.

### Recommended Metrics

| Metric | Controlled Labels | Question Answered |
| --- | --- | --- |
| `cache_requests_total` | `cache`, `tier`, `outcome` | HIT/MISS/ERROR per tier |
| `cache_lookup_duration_seconds` | `cache`, `tier`, `outcome` | L1/L2 lookup latency |
| `cache_loads_total` | `cache`, `result` | Miss-triggered source loads |
| `cache_load_duration_seconds` | `cache`, `result` | Loader duration |
| `cache_put_errors_total` | `cache`, `provider` | Write failures |
| `cache_evict_errors_total` | `cache`, `provider` | Invalidation risks |
| `cache_entries` | `cache`, `instance_class` | Entry count |
| `cache_evictions_total` | `cache`, `reason` | Capacity/expiry churn |
| `cache_value_bytes` | `cache`, `value_class` | Payload size distribution |
| `source_requests_total` | `source`, `outcome` | Source QPS/errors |
| `source_inflight` | `source` | Current source concurrency |
| `source_admission_rejected_total` | `source`, `reason` | Load shedding |
| `db_pool_pending` | `pool` | Connection queuing |
| `db_pool_acquire_duration_seconds` | `pool` | Pool wait |
| `db_query_duration_seconds` | `query_shape`, `outcome` | SQL latency |
| `invalidation_lag_seconds` | `consumer_group` | Event delay |
| `cache_version_rejects_total` | `cache`, `reason` | Rejected stale cache entries |
| `cache_warmup_loads_total` | `job`, `outcome` | Recovery warm-up |

Illustrative metric names; exact instrumentation follows Micrometer/provider/exporter conventions. Never attach raw cache keys, product IDs, tenant IDs, user IDs, emails, or request IDs to metric labels due to high cardinality and sensitive data exposure.

### Hit Rate Denominators

\[
h_1=\frac{L1Hits}{L1Lookups}
\qquad
h_2=\frac{L2Hits}{L2Lookups}
\]

In L1→L2, L2 lookups include only requests that missed L1 and did not bypass L2. Thus L2 hit rate is a **conditional hit rate**. Never add both percentages or treat Redis `keyspace_hits` as end-to-end cache hit rate.

### Trace Attributes

Record non-sensitive attributes on product-read traces:

~~~text
cache.l1.outcome = HIT | MISS | ERROR
cache.l2.outcome = HIT | MISS | ERROR | BYPASS
cache.source.outcome = FOUND | ABSENT | ERROR | NOT_CALLED
cache.source_version = 19
cache.value_age_ms = 420
cache.schema_version = 3
cache.loader_coalesced = true | false
cache.fallback_reason = none | redis_timeout | l2_miss
~~~

Omit raw cache keys/tenants from default traces. Where fine-grained correlation is required, use opaque hashes governed by sampling, retention, and access policies.

## 19. Dashboards for Developers and On-Call

Organize dashboards into five sections:

### A. User Experience

- Request rate and p50/p95/p99 by endpoint.
- HTTP 5xx/timeouts/429 and dropped requests.
- Latency split by L1 HIT, L2 HIT, source MISS, and fallback.
- Payload sizes and serialization duration.

### B. Cache Tiers

- Caffeine hit/miss/eviction/size/estimated weight per pod.
- Redis hit/miss/error/command latency/memory/evictions.
- Conditional L2 hit rate and L1 hit rate.
- Value age, stale rejects, and schema/deserialization errors.

### C. Source/Database

- Source loader calls/s and in-flight count.
- SQL statements/s and query p95/p99 by query shape.
- DB CPU/IO/buffer reads/lock waits.
- Pool active/idle/pending/acquisition p99.
- Source admission rejections and queue waits.

### D. Invalidation and Recovery

- Outbox backlog and oldest event age.
- Consumer lag, last successful checkpoint, and failed retries.
- Current source generation/version vs. cached generation.
- Warm-up progress, loads/s, bytes, and failures.
- Redis primary/role/replication/cluster health by topology.

### E. JVM and Redis Capacity

- Heap used/committed, GC pauses/allocations, CPU, thread pools.
- Redis used memory, fragmentation, connected clients, command latency.
- Evicted/expired/rejected writes and replication buffers.
- Network throughput, connection resets, and pending commands.

Dashboards must support drilling down from **API p99 → tier outcome → source/pool/query** without exposing PII or raw keys.

## 20. Alert Design

Alerts should signal user impact or capacity risk, not fire on every MISS. Sample rules:

| Alert | Illustrative Condition | First Action |
| --- | --- | --- |
| Catalog API latency | p99 breaches SLO for 5m | Split HIT/MISS/source/pool |
| Source budget near limit | Source loads >80% budget for 5m | Check misses, retries, warm jobs |
| Source overload | Inflight/queue/pool past safe threshold | Load shed; protect DB |
| Redis command errors | Error ratio above baseline/threshold | Check network, topology, client |
| Redis memory pressure | Headroom below reserved limit | Inspect evictions/churn/large values |
| L1 eviction spike | Evictions climb alongside source QPS | Inspect heap/capacity/value size |
| Invalidation lag | Oldest event age > freshness budget | Inspect outbox/consumers/retries |
| Stale version reject spike | Rejects climb abnormally | Inspect replica lag/events/late loaders |
| Cache schema errors | Deserialize failures >0 post-rollout | Halt rollout; check schema compatibility |
| Warm-up overload | Source budget/DB p99 hits stop threshold | Pause/throttle warm-up |

Pull numeric thresholds from approved SLOs, baselines, and safe capacity. Use multi-window alerts to avoid paging on transient blips, while paging swiftly on correctness/security violations. Every alert needs an owner, severity, dashboard link, and runbook.

## 21. Logging and Tracing During Incidents

Logs should link individual requests to cache/source outcomes:

~~~json
{
  "event": "catalog_read",
  "requestTraceId": "opaque-trace-id",
  "instance": "catalog-api-7",
  "cacheL1": "MISS",
  "cacheL2": "HIT",
  "sourceCalled": false,
  "sourceVersion": 19,
  "valueAgeMs": 420,
  "durationMs": 4.8
}
~~~

Illustrative JSON. Never log raw customer/product payloads, access tokens, emails, or full Redis keys. Sample logs to control volume; include error class/cause, retry count, and correlation ID on failures.

### Tracing Does Not Replace Metrics

Traces diagnose individual requests; metrics capture fleet trends and drive alerts. Never put trace IDs into metric labels. When source loaders coalesce, one request awaits another's future; record `loader_coalesced` or span links if supported so waiter spans aren't misread as direct source work.

## 22. Runbook: Slow or Timing-Out Redis

**Symptoms:** Redis command p99/errors climb, L2 MISS/ERROR climb, API p99 or source QPS begins rising.

### Triage

1. Check API p99/errors and whether L1 HITs remain healthy.
2. Separate Redis timeouts/resets from Redis returning NIL (MISS).
3. Check client connections, pending commands, connection pools, and timeouts/retries.
4. Check Redis CPU, memory, command latency, network, and role/topology.
5. Check database source QPS/pool before allowing broader fallbacks.

### Mitigation

1. Engage source bulkheads/rate limits and bounded queues.
2. Pause non-essential warm jobs and retries.
3. Serve L1 HITs only when values pass hard deadlines/versions.
4. Return controlled 503/429 per API contract for traffic over source budget.
5. Never raise timeouts unboundedly or retry all requests simultaneously.

### Recovery

1. Verify Redis command success/latency stabilized and clients reconnected.
2. Measure source QPS and pool pending; never rely on `PING` alone.
3. If L2 is cold, warm hot keys within budgets/priorities.
4. Monitor p99, errors, memory, hit rates, and source load across an observation window.
5. Document timeline, root cause, impact, and follow-up actions.

## 23. Runbook: Cold Cache Overloading the Database

**Symptoms:** cache misses spike after deploys/restarts/evictions; source loaders, DB pool pending, and API p99 climb together.

### Actions

1. Identify which tier is cold: one L1, all L1s, Redis L2, or both.
2. Check cluster-wide source loader rate/concurrency and query fan-out.
3. Pause bulk warm-ups, backfills, and non-critical jobs.
4. Enforce source admission budgets; throttle or shed load by priority.
5. Serve stale only if data class and hard freshness contracts permit.
6. Never clear more caches or rolling-restart pods simultaneously.
7. Once the source stabilizes, warm top hot keys in priority order under rate limits.
8. Close the incident only when DB pools/latency, API SLOs, and cache recovery stabilize.

### What Never to Do

- Restart all application pods together.
- Flush all of Redis without isolating namespaces/scopes.
- Enlarge source connection pools unboundedly.
- Warm the entire keyspace while the DB is already overloaded.
- Treat a single HTTP 200 or Redis `PONG` as recovery proof.

## 24. Runbook: Stale Data or Invalidation Lag

**Symptoms:** requests return `sourceVersion` lower than current source version, stale rejects climb, or consumer lag breaches freshness budgets.

### Triage

1. Capture value `sourceVersion`, `loadedAt`, `hardDeadline`, and request `minVersion`.
2. Identify whether the value came from L1, L2, or a source replica.
3. Inspect DB commits, outbox event IDs/versions, and relay status.
4. Check consumer checkpoints/lag across each app instance.
5. Check event ordering, duplicate deliveries, and late-loader publishes.

### Mitigation

1. For requests requiring newer versions, bypass stale caches and read the authoritative source if budget remains.
2. If unverified, return temporary errors per contract instead of faking fresh data.
3. Invalidate exact namespaces/entity scopes once blast radius is known.
4. Replay/reconcile outbox events safely, idempotently, and in version order.
5. Never use global flushes as a first resort.

### Recovery

1. Confirm all consumers reached target watermarks/generations.
2. Verify no old loaders are overwriting current values.
3. Run read-after-write checks with a test entity/version.
4. Watch stale rejects and invalidation lag return to baseline.
5. Record root cause and steps preventing future event loss/races.

## 25. Runbook: Caffeine Heap Pressure or Eviction Spikes

**Symptoms:** JVM heap/GC pauses rise, Caffeine evictions spike, L1 hits drop, and source load climbs on one or more pods.

### Triage

1. Compare heap used/committed, allocation rates, GC pauses, and cache weight per pod.
2. Distinguish capacity evictions from expirations; check value sizes/cardinality.
3. Compare per-pod traffic/key distributions for autoscaling or load-balancing skew.
4. Check whether cached entries retain oversized object graphs or mutable collections.
5. Measure source QPS and pool wait to see if evictions are amplifying source load.

### Mitigation

1. Never bump `maximumWeight` blindly if heap is already near limits.
2. Temporarily restrict admission for long-tail/high-cardinality keys.
3. Trim unused cache weights/namespaces per release plan.
4. Scale app pods only if DB/source capacity and Redis/network have headroom.
5. Watch GC and source load after every change.

Profile retained heap/JFR or heap dumps per security procedures; avoid triggering unguarded heap dumps when disk or PII exposure risks are high. Recalibrate weighers, TTLs, and max weights from measurements, then re-verify under peak and cold workloads.

## 26. Runbook: Redis Memory Pressure or Eviction Spikes

**Symptoms:** Redis memory headroom drops, `evicted_keys` rises, cache misses jump, or `SET` fails.

1. Inspect `used_memory`, fragmentation, replica buffers, persistence buffers, and `maxmemory`.
2. Identify key namespaces/value classes driving memory growth.
3. Inspect TTL distributions, write rates, high-cardinality keys, and oversized payloads.
4. Never raise `maxmemory` without physical node/cluster headroom.
5. Pause non-essential cache warming/admission.
6. Reduce value sizes, tighten namespace/TTL bounds, and refine admission policies.
7. When cleaning up, delete only owner-confirmed namespaces/test data; avoid unbounded pattern scans/deletes.
8. Watch source budgets since evictions spike MISSes and DB load.

Redis evictions are not automatically data-loss incidents when caches are regenerable, yet they become availability incidents if the source cannot absorb the resulting miss burst.

## 27. Rollout Plan

Roll out caching incrementally so each step can be measured and halted:

### Phase 0 — Instrumentation Only

- Add metrics/tracing to source loaders, DB pools, and SQL query counts.
- Baseline source-only performance under controlled workloads.
- Document source safe budgets and freshness requirements.
- Keep production-wide caching disabled at this stage.

### Phase 1 — Source Optimization

- Fix proven query-plan, index, N+1, or pool/lock bottlenecks.
- Run regression tests and uncached benchmarks.
- Confirm the database absorbs bounded fallback cleanly.

### Phase 2 — Redis L2 Canary

- Enable a dedicated versioned cache namespace for a small cohort.
- Cache only data classes with signed-off TTL/version contracts.
- Monitor Redis GET/PUT/errors, source QPS, stale reads, and memory.
- Keep source fallbacks rate-limited.

### Phase 3 — Caffeine L1 Canary

- Enable L1 on a subset of pods.
- Monitor local hits, heap/GC, L1 invalidation, and source reduction.
- Compare the L1-enabled cohort against a Redis-only cohort under comparable traffic.

### Phase 4 — Gradual Expansion

- Expand traffic in planned steps.
- Observe each step long enough to see TTL, eviction, and invalidation cycles.
- Never expand cohorts while alerts or correctness guardrails fire.

### Phase 5 — Operational Handover

- Dashboards, alerts, runbooks, and on-call owners ready.
- Load/failure test evidence archived.
- Rollback rehearsed in staging.
- ADR and configuration ownership updated.

## 28. Stop Conditions and Rollback

Define stop criteria before deploying:

| Stop Condition | Action |
| --- | --- |
| API p99 persistently breaches SLO | Pause expansion; split HIT/MISS/pool |
| Source loads exceed budget | Keep/tighten load shedding; pause warm-up |
| Stale/version violation | Halt rollout immediately; bypass/reject stale per contract |
| Cross-tenant value | Security incident; disable affected path and investigate |
| Redis memory below headroom | Halt admission/rollout; shrink footprint |
| Caffeine GC/heap breaches JVM guardrails | Disable/shrink L1 per cohort |
| Deserialization/schema errors | Halt deploy; preserve old namespace; check compatibility |
| Invalidation lag breaches freshness | Pause expansion; reconcile/replay events |

### Rollbacks Must Not Trigger an All-MISS Storm

Disabling Caffeine L1 leaves Redis L2 serving. Disabling Redis L2 leaves valid local L1 serving while raising source load. Disabling both risks overflowing source fallback budgets.

Rollbacks must follow an ordered plan:

1. Throttle traffic/cohorts and pause warm jobs.
2. Retain whichever tier can safely continue serving valid entries.
3. Enforce source rate limits/bulkheads before disabling caches broadly.
4. Bypass caches selectively by namespace/cohort.
5. Watch DB pool/QPS/p99; return 503 for excess load if required.
6. Once the source stabilizes, investigate and re-enable only after guardrails pass.

Never use global flushes as a default rollback step.

## 29. Security and Access Control in Documentation

Caches create extra data copies, so design docs must record:

- Redis network isolation, TLS, ACL/user permissions, and secret rotation.
- Banning raw access tokens, passwords, emails, and unnecessary PII from cache keys.
- Including tenant IDs in keys for tenant-scoped data, paired with boundary authorization.
- Keeping sensitive payloads out of Redis logs/metrics/traces.
- Access/retention policies for Redis backups/snapshots if enabled.
- Handling data deletion/privacy requests across L1/L2 copies and replicas per contract.
- Never caching authorization `ALLOW` longer than policy epoch/revocation windows.
- Testing cross-tenant collisions and stale permissions under fault modes.

Caches never replace access control. Sharing a Redis keyspace never authorizes every app/service to read every namespace.

## 30. Configuration Ownership and Change Management

Every setting needs an owner and change-review trigger:

| Setting | Owner | Changes Requiring Review |
| --- | --- | --- |
| L1 max weight/TTL | Catalog backend | Heap/GC/cold source load |
| L2 TTL/prefix/serializer | Backend + platform | Freshness/schema compatibility |
| Redis `maxmemory`/eviction | Platform/SRE | Memory headroom/fallback |
| Source QPS/concurrency cap | Backend + DBA/SRE | DB capacity and workloads |
| Outbox retry/consumer | Data/platform | Delivery lag/duplicate handling |
| SLO/alert thresholds | Service owner/SRE | User impact and on-call load |
| Cache namespace version | Service owner | Rolling deploys/rollbacks |

Never tweak TTLs or source rate limits via undocumented hotfixes. Configurations belong under version control, review, validation, and audit trails. Never commit secret values into repositories.

## 31. Operational Ownership and Escalation

Handover documents must assign roles:

| Role | Responsibility |
| --- | --- |
| Catalog service owner | Data contract, cache keys, application behavior |
| Backend on-call | API/source triage, release rollbacks |
| Platform/SRE | Redis topology, capacity, networking, monitoring |
| DBA | Database safe budgets, query plans, lock/IO diagnosis |
| Product owner | Freshness/stale tolerance and business impact |
| Security/privacy | Access policies, sensitive data, retention |

Escalation follows impact: stale/cross-tenant/security incidents take high severity; Redis latency while L1/source stay healthy can follow performance triage; source overloads engage DBA/SRE together. Record real team/on-call rotations and escalation channels inside internal docs without hardcoding personal details into shared templates.

## 32. Post-Incident Review

After any cache incident, record:

1. User impact and duration.
2. Timeline: first symptom, detection, mitigation, recovery.
3. Which layer failed: L1, L2, invalidation, source, network, or DB.
4. Source QPS/DB pool/Redis memory/API p99 before, during, and after.
5. Data correctness: stale versions, tenant/auth violations, false not-founds.
6. Verified trigger and root cause.
7. Preventive action items with owners and due dates.
8. Updates required for runbooks, alerts, and tests.

Never blame "Redis broke" just because API p99 jumped; the root cause could be DB pool waits or query plan regressions. Use traces, metrics, and timelines to separate them.

## 33. Handover Design Document Template

Below is a structured outline for teams to complete and review. Trim inapplicable sections while stating explicit reasons:

~~~text
# Cache Design: <service / data class>

## 1. Ownership
- Service owner:
- Technical owner:
- On-call:
- Review date:
- Related ADR/config version:

## 2. Problem and scope
- User problem:
- Read/write paths:
- Data classes included:
- Explicitly excluded data:
- Source of truth:
- Non-goals:

## 3. Workload and SLO
- Normal / peak request rate:
- Key cardinality and hot-key distribution:
- Value size distribution:
- Update rate:
- API p95 / p99:
- Source QPS and concurrency budget:
- Freshness / read-your-writes:
- Availability and recovery objective:

## 4. Architecture decision
- Selected topology: local / shared / hybrid
- Alternatives considered:
- Decision rationale:
- Consequences and risks:
- Review triggers:

## 5. Cache contract
- Key schema and namespace:
- Value schema/version:
- Tenant / authorization scope:
- TTL / hard deadline:
- Negative cache policy:
- Eviction / capacity:
- Invalidation / outbox:
- Error and fallback semantics:

## 6. Capacity
- L1 memory per instance and max replicas:
- L2 memory and reserved headroom:
- Expected L1/L2 hit rates:
- Source load model:
- Global source rate/concurrency limit:
- Cold-cache scenario:

## 7. Test evidence
- Unit/integration tests:
- Multi-instance tests:
- Load test workload and results:
- Cold/failure/failover results:
- Correctness and freshness assertions:
- Known gaps:

## 8. Operations
- Dashboards:
- Alerts:
- Runbooks:
- Rollout/rollback:
- Escalation:
- Data deletion/retention:

## 9. Open risks and actions
- Risk / severity:
- Owner:
- Due date:
- Acceptance evidence:
~~~

### Mandatory Review Questions

- Are source of truth and owners clear?
- Does each data class define freshness, negative-cache, and error contracts?
- Do keys include all needed tenant/filter/version scopes?
- Is the cold-cache source budget backed by proof?
- Were two separate JVMs tested if production runs multiple instances?
- How are lost invalidation events and late-loader races handled?
- Who is on-call when Redis, the DB, or consumers lag?
- Can rollbacks execute without causing an overload?

## 34. Load Test Report Template

Never archive only dashboard screenshots. Reports must preserve reproducible inputs and outcomes:

~~~text
Test ID:
Build / config hash:
Environment / topology:
Redis mode and version:
Application replicas:
Database version and dataset seed:
Load generator version and host:
Run date/time:

Workload:
- Request rate and ramp:
- Concurrency:
- Hot / warm / long-tail distribution:
- Value size distribution:
- Read/write mix:
- Cache state at start:

Results:
- Throughput / dropped iterations:
- API p50 / p95 / p99:
- HTTP error rate:
- L1 hit / miss / error:
- L2 conditional hit / miss / error:
- Source loader executions/s:
- SQL statements/s and query p95/p99:
- DB CPU / IO / pool wait / locks:
- Caffeine heap / GC / evictions:
- Redis memory / command latency / evictions:
- Invalidation lag / stale rejects:

Faults:
- Fault injected and scope:
- Fault verification evidence:
- Degraded-mode behavior:
- Recovery time to reconnect:
- Recovery time to stable SLO:

Correctness:
- Version assertions:
- Tenant isolation:
- Negative-result semantics:
- Read-your-writes:

Conclusion:
- Pass / fail per acceptance criterion:
- Known limitations:
- Follow-up owner and due date:
~~~

If a scenario was skipped due to missing topology or environment limits, mark **NOT RUN** with the reason. Never report "unmeasured" as PASS.

## 35. Capacity Worksheet Template

A worksheet tracks these inputs:

| Input | Symbol | Assumed Example | Unit |
| --- | --- | ---: | --- |
| Normal request rate | `Q` | 4,000 | req/s |
| Peak request rate | `Qpeak` | 7,000 | req/s |
| L1 hit rate | `h1` | 0.75 | ratio |
| Conditional L2 hit rate | `h2` | 0.80 | ratio |
| Source loader executions/miss | `m` | 1.0 | loads |
| Maximum app replicas | `N` | 12 | pods |
| Source safe budget | `B` | 1,500 | loads/s |
| Average value size | `V` | 2,048 | bytes |
| Number of L2 keys | `K` | 100,000 | keys |

### Core Formulas

\[
Q_{\mathrm{L2}}=Q(1-h_1)
\]

\[
Q_{\mathrm{source}}=Q(1-h_1)(1-h_2)m
\]

\[
Q_{\mathrm{source,cold\ L2}}=Q(1-h_1)m
\]

\[
Q_{\mathrm{source,all\ cold}}=Qm
\]

\[
M_{\mathrm{payload}}\approx K(V+\overline{KeyBytes})
\]

These formulas assume all requests hit the cacheable path with zero retries, bypasses, or other fan-out. Track mandatory uncached traffic, retries, background jobs, batch reads, and SQL statements per loader on a separate worksheet.

### Outputs to Review

- Normal/peak source loads vs. budget.
- Cold-Redis and all-cold source loads vs. budget.
- Per-pod local limiters at max autoscaled replicas.
- Redis payload estimate plus overhead/headroom.
- L1 heap estimate plus object overhead/GC headroom.
- Network GET/SET bytes and command rates.
- Update/invalidation event rates and consumer capacity.

If the worksheet passes only when caches stay warm, the design lacks recovery capacity.

## 36. On-Call Runbook Card Template

A runbook front page must give fast answers:

~~~text
SERVICE:
  catalog-api
DATA CLASS:
  public product read model
SOURCE OF TRUTH:
  PostgreSQL
CACHE:
  Caffeine L1 per JVM + Redis L2
FRESHNESS:
  <= 15 seconds by version/hard-deadline contract
SOURCE BUDGET:
  1,500 loader executions/s cluster-wide (example only)

FIRST CHECKS:
  1. API p99/errors
  2. L1/L2 HIT/MISS/ERROR
  3. Source loader QPS/inflight
  4. DB pool pending and query latency
  5. Redis latency/memory/role
  6. Invalidation consumer lag

DO NOT:
  - FLUSHALL shared Redis
  - restart all app pods simultaneously
  - disable all cache without source admission
  - serve stale below minVersion/hard deadline

ESCALATE:
  backend on-call / platform-SRE / DBA / service owner
~~~

Source budgets and escalation contacts in production runbooks must come from service owners rather than copying illustrative numbers.

## 37. Case Study: From Benchmark to Decision

Suppose identical-workload measurements yield:

| Configuration | Warm API p99 | Source Loads/s | Notes |
| --- | ---: | ---: | --- |
| Source-only | 420 ms | 4,000 | DB exceeds budget |
| Caffeine-only | 180 ms | 1,000 | Each pod warms independently |
| Redis-only | 220 ms | 800 | Cross-pod reuse, remote hits |
| Hybrid | 95 ms | 200 | Requires L1 invalidation |

Numbers are hypothetical examples, not real benchmarks. Given a 1,500 loads/s DB safe budget, all three cache configs fit when warm; yet when Redis is cold, hybrid at 75% L1 hit jumps to 1,000/s source load, and all-cold hits 4,000/s. Load shedding or global source budgets are needed to protect the source.

### Factoring Correctness and Cost into the Decision

Suppose hybrid brings:

- L1 heap footprint: 64 MiB/pod × 12 pods = 768 MiB configured capacity before overhead.
- Redis shared payload: 210 MB before Redis overhead/replication/headroom.
- Invalidation events: 150 updates/s plus derived view dependencies.
- Hard freshness limit: 15 seconds.

If L1 invalidation lag p99 hits 25 seconds, hybrid **fails the freshness contract** despite 95 ms API p99. If GC pauses spike or Redis lacks memory headroom, latency gains may not justify the cost.

### Final Decisions Must State Conditions

Approve hybrid only when:

1. L1/L2 hit rates are measured with accurate denominators and hold under representative workloads.
2. Invalidation/version gates enforce freshness.
3. Cold/failure source loads stay within budget via admission/load shedding.
4. Heap/Redis memory retain headroom at max replicas.
5. Runbooks and on-call owners formally accept handover.

Otherwise revert to Redis-only or Caffeine-only, narrow cache scope, or optimize the source. Architecture choices are conditional decisions with review triggers, not permanent vows.

## 38. Integrated Practice Exercises

### Exercise A — Write Verifiable SLOs

A requirement says only "the catalog must be faster." Write at least one concrete target each for latency, source budget, freshness, and correctness.

**Hint:** p95/p99 under workload; cluster-wide source loads/s; freshness hard deadline; `sourceVersion`/`minVersion` and tenant isolation assertions.

### Exercise B — Identify Missing Handover Artifacts

A developer says they already have an architecture diagram and a benchmark screenshot. What is still missing for SRE operations?

**Hint:** metrics/dashboards/alerts, capacity limits, runbooks, rollout/rollback plans, ownership/escalation, and reproducible test evidence.

### Exercise C — Calculate Source Load

Q=4,000 req/s, L1 hit 75%, conditional L2 hit 80%, m=1. Roughly how many source loads/s?

**Hint:** 4,000 × 0.25 × 0.20 = 200 loads/s.

### Exercise D — Cold Redis

With the same Q and 75% L1 hit, Redis L2 goes cold. Roughly how many source loads/s?

**Hint:** 4,000 × 0.25 = 1,000 loads/s before coalescing/retries.

### Exercise E — Global Source Budget

Source budget is 1,500/s with max 12 autoscaled pods. Is setting a 1,500/s local cap per pod safe?

**Hint:** no; cluster potential becomes 18,000/s. Split quotas conservatively or use a global controller with local fallback caps.

### Exercise F — Redis Memory

100,000 keys, 2 KiB average value, 100 bytes average key. Roughly how many payload/key bytes, and is that full Redis sizing?

**Hint:** ~210 MB decimal before overhead, allocator fragmentation, replication, buffers, and headroom; not full sizing yet.

### Exercise G — Local Cache Capacity

64 MiB L1 per pod across 12 pods. What is total configured capacity before overhead?

**Hint:** 768 MiB; add object graph/metadata/GC headroom.

### Exercise H — Read-Your-Writes

Writer commits version 19; the next request hits pod B and reads L1 version 18 still within TTL. Which contract stops the stale read?

**Hint:** `minVersion`/source watermark or invalidation/version gate; never TTL alone.

### Exercise I — Offline Pub/Sub

Pod B disconnects while an invalidation event fires. On reconnect, B still holds stale L1. What mechanism is required?

**Hint:** durable events/checkpoints/replay or reconciliation/generation gates; Pub/Sub does not replay missed messages.

### Exercise J — Cache GET Timeout

An adapter maps Redis timeouts to null and calls the source unboundedly. Name two risks.

**Hint:** misclassifying ERROR as MISS; source fallback can flood the database. Use error categories, source permits, and deadlines.

### Exercise K — Load Test Falling Short of Offered Rate

k6 targets 4,000 req/s yet drops iterations while generator CPU hits 100%. Can you conclude the API meets p99?

**Hint:** no. The generator failed to sustain load; scale generator capacity/VUs and report dropped iterations.

### Exercise L — Warm-Only Testing

A 100% hot-key test yields a 99.9% hit rate. Why isn't it representative of production?

**Hint:** omits long-tail/cardinality, tenant skew, payload sizes, and cold behavior.

### Exercise M — Fast API Failing Freshness

Hybrid p99 is 95 ms, yet invalidation lag p99 is 25s against a 15s hard freshness target. Pass or fail?

**Hint:** fails correctness/freshness despite meeting latency.

### Exercise N — Redis PING

Redis `PING` returns `PONG`, yet source QPS stays over budget and API p99 stays high. Has recovery finished?

**Hint:** no. Reconnecting differs from stable application recovery; DB/source/API metrics must stabilize across an observation window.

### Exercise O — Cache Rollback

Turning off L1 and L2 together while the DB safe budget is tight. What is the risk?

**Hint:** all-MISS storm and source overload. Engage admission/load shedding first, disabling by tier/cohort.

### Exercise P — Alert Design

Should on-call get paged on every Redis MISS?

**Hint:** no. MISS is normal operation; alert on user impact, source budgets, errors, freshness lag, and capacity risks.

### Exercise Q — Metric Cardinality

Adding `productId` and `tenantId` as labels on every cache metric. What breaks?

**Hint:** high cardinality, telemetry cost spikes, and PII risk; use bounded labels plus policy-controlled sampled traces/logs.

### Exercise R — Post-Incident Review

API p99 jumped, Redis command latency stayed normal, and DB pool pending climbed. Can you blame Redis as root cause?

**Hint:** no. Separate source queries, pool waits, concurrency, and application spans first.

### Exercise S — Design Review

An ADR states "use hybrid because it's fastest" with no alternatives, source budget, or invalidation owner. What must be added?

**Hint:** workload/SLOs, trade-offs, capacity, freshness/versioning, event ownership, test evidence, runbooks, and review triggers.

### Exercise T — Go/No-Go

Warm load tests pass, cold tests breach source budget, stale version tests pass. Should it ship production-wide?

**Hint:** no. Add source admission/load shedding or fix capacity/source first; warm-only passes are insufficient.

## 39. Checklist for Finalizing Design Documentation

### Requirements and Ownership

- [ ] Problem, scope, non-goals, and source of truth stated clearly.
- [ ] Product owner confirmed freshness/stale tolerances per data class.
- [ ] API SLOs, source QPS/concurrency budgets, and recovery objectives defined.
- [ ] Service owner, technical owner, on-call, and reviewers assigned.
- [ ] Assumed/synthetic figures distinguished from production evidence.

### Architecture and Cache Contract

- [ ] Read/write path diagrams show L1/L2/source/events.
- [ ] ADR records alternatives, rationale, consequences, and review triggers.
- [ ] Canonical cache keys carry required tenant/filter/locale/version scopes.
- [ ] Value envelopes carry schema/source versions/`loadedAt`/hard deadlines where needed.
- [ ] TTL, eviction, negative caching, and stale policies defined per data class.
- [ ] Redis topology, serializer, namespace, and security configs documented.
- [ ] L1/L2 adapter semantics actually implemented and tested.
- [ ] Post-commit invalidation, outbox, event ordering, and reconciliation clear.
- [ ] Late-loader publish races guarded via versions/fencing.

### Capacity and Performance

- [ ] Source QPS calculated with conditional hit rates and exact denominators.
- [ ] Cold L1, cold L2, and all-cold scenarios calculated.
- [ ] Global source budget holds even at max autoscaled replicas.
- [ ] Caffeine heap/GC and Redis memory/replication/headroom measured.
- [ ] Value sizes, key cardinality, and TTL churn monitored.
- [ ] Load tests include ramps, peaks, soaks, workload mixes, and stop conditions.
- [ ] Load generator hit offered rate; dropped iterations recorded.
- [ ] Source-only baseline and local/shared/hybrid comparisons run under identical conditions.
- [ ] p50/p95/p99, source loads, DB pool/CPU/IO, and cache metrics archived.

### Correctness and Resilience

- [ ] HIT/MISS/ERROR/ABSENT separated cleanly.
- [ ] Cross-tenant isolation and authorization verified.
- [ ] Read-your-writes/`minVersion` and hard stale deadlines tested.
- [ ] Hot-key stampedes and wide-key miss storms tested.
- [ ] Redis timeouts/evictions/restarts/failovers tested per topology.
- [ ] Pod restarts and missed invalidation events tested.
- [ ] Warm-ups enforce QPS/bytes/concurrency/deadline budgets.
- [ ] Source fallbacks enforce bounded queues, deadlines, and load shedding.

### Operations and Release

- [ ] Dashboards include API/cache/source/DB/invalidation/JVM/Redis panels.
- [ ] Alerts define thresholds, owners, severities, dashboards, and runbooks.
- [ ] Runbooks written for Redis timeouts, cold caches, stale data, and heap/memory pressure.
- [ ] Rollout uses cohorts/canaries with explicit stop conditions.
- [ ] Rollbacks avoid all-MISS storms.
- [ ] Security/TLS/ACL/secrets/data-deletion policies defined.
- [ ] Escalation and post-incident review owners clear.
- [ ] Test evidence, ADR, config versions, and known gaps archived.

## 40. Handover Checklist

Before declaring documentation handed over:

1. **Developers** can run local/integration tests and understand key/value/error contracts.
2. **QA** holds workload profiles, seed fixtures, scenario matrices, acceptance thresholds, and test report templates.
3. **SRE** has dashboards, alerts, capacity budgets, and runbooks.
4. **DBA** signed off on source safe budgets and DB query/capacity assumptions.
5. **Product owners** signed off on freshness and degraded-mode behaviors.
6. **Release owners** signed off on canary/rollback plans and stop conditions.
7. **Service owners** accepted open risks, action items, review triggers, and ownership.

### Open Issues Must Have Owners

A document can ship with open risks, never with hidden ones:

| Open Issue | Owner | Due Date | Exit Evidence |
| --- | --- | --- | --- |
| Global source limiter behavior | Backend/platform | TBD | Multi-pod cold test |
| L1 invalidation reconciliation | Backend/data | TBD | Offline-consumer test |
| Redis failover RTO | Platform/SRE | TBD | Topology drill |
| Memory estimator accuracy | Backend/SRE | TBD | Heap/Redis profile |

Owners and dates above are template placeholders; production packages must use real teams/roles and agreed deadlines.

## 41. Summary

A cache design is truly ready for handover only when **design documentation, load-test evidence, and operational runbooks speak the exact same contract**. Design briefs define problems/SLOs; ADRs record choices and alternatives; cache contracts specify keys/values/versions/TTLs/invalidation/errors; capacity models calculate source, memory, networking, and headroom. Load tests must run identical workloads across source-only, Caffeine, Redis, and hybrid while testing warm, cold, failover, invalidation races, and wide-key miss storms.

Observability turns contracts into visibility: L1/L2 hit/miss/error, source loader QPS, DB pools/queries, memory/GC, Redis latency/evictions, invalidation lag, and stale version rejections. Runbooks turn those signals into safe actions: classifying errors, guarding source budgets, pausing warm-ups, bounding fallbacks, recovering safely, and verifying SLOs post-incident. Rollouts/rollbacks must avoid all-MISS storms and never sacrifice correctness just to hold HTTP 200.

In the catalog scenario, Caffeine L1 delivers fast local HITs; Redis L2 shares entries across pods; hybrid cuts both Redis lookups and source loads. Yet every tier adds memory, network/serialization, invalidation, and failure modes. Hit rates never replace freshness, source budgets, or p99; Redis `PONG` never replaces application recovery; warm benchmarks never replace cold/failure tests.

**Final principle:** handing over a cache is not handing over a TTL number. It is handing over **an evidence-backed decision, a testable data contract, a reproducible test suite, and an owned operational playbook**. When those four align, the next team can evolve or scale the cache without guessing how the system behaves.
