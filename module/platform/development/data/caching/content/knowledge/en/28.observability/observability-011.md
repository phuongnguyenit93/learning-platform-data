# Building Dashboards for Steady State, Cold Cache, and Incidents

## 1. Why Does a Cache Need a Dashboard Separating Three States?

In the **Observability** chapter of the **DATA_CACHING** module, caching aims to reduce latency and data-source load while preserving **correctness, freshness, and capacity**. A single `cache hit ratio = 98%` figure cannot tell whether users are receiving accurate data, whether the database is overloading, or whether a Redis failover is forcing the entire application cluster to fall back to the source simultaneously.

A useful dashboard must let operators answer three distinct groups of questions:

1. **Steady state:** Is the cache genuinely reducing latency and source load, staying within its freshness budget, avoiding memory pressure, and serving accurate results?
2. **Cold cache / warm-up:** After a deploy, restart, scale-out, TTL wave, or purge, how long does the system take to stabilize? How high does source load climb? Is a stampede happening?
3. **Incident / degraded mode:** How do Redis timeouts, Caffeine evictions, slow invalidation events, DB source failures, or stale data manifest? Which layer should be isolated, and what gets handled first?

A dashboard that only looks good in steady state without revealing **transitions between states** slows down incident detection and triage. Conversely, alerting solely on cache misses triggers numerous false alarms during legitimate rolling deployments.

### 1.1. Running Example System

A Spring Boot catalog API running across 8 pods has:

- **Caffeine L1** on each pod caching `ProductCard` and `QueryPage`.
- **Redis L2** shared across pods; Redis may run as standalone, Sentinel, or Cluster depending on deployment.
- **PostgreSQL** or a search index acting as the source of truth for reads.
- Domain events / transactional outbox for invalidation after business changes.
- Public endpoints with browser/CDN HTTP caching in front of the application.

Clients may call:

~~~http
GET /api/products/P123
GET /api/products?category=ssd&sort=price_asc&page=1
~~~

Example read path:

~~~mermaid
flowchart TD
    U["Client / CDN"] --> A["Spring Boot API"]
    A --> L1{"Caffeine L1"}
    L1 -->|Hit, scope/freshness OK| R["Response"]
    L1 -->|Miss/expired| L2{"Redis L2"}
    L2 -->|Hit, valid| L1
    L2 -->|Miss| SRC["Source load: DB/search"]
    L2 -->|Error/timeout| F["Bounded fallback / safe error"]
    SRC --> PUT["Validate version/scope, write L2/L1"]
    PUT --> R
    F --> SRC
    F --> R
~~~

The arrow `F → SRC` **falls back only when policy and source budgets permit**—not every failure should query the DB. Where permissions, checkout pricing, or inventory must be verified against an authoritative source, the cache is merely a hint rather than an authority.

### 1.2. Who Should the Dashboard Serve?

| Role | Decisions to Make | Signals Needed |
| --- | --- | --- |
| Backend engineer | Tune keys, TTLs, serialization, query loaders | Hit/miss by region, load p95, key cardinality, GC |
| SRE / on-call | Isolate incidents, shrink blast radius | API SLO, Redis state/timeouts, DB overload, failover, fallback rate |
| Product owner | Are wrong prices or missing products being served? | Freshness age, domain mismatches, wrong-order/visibility probes |
| Database owner | Is the cache relieving DB load or causing bursts? | DB QPS, concurrency, pool saturation, batch size, retry load |
| Security owner | Are there scope leaks or stale authorizations? | Tenant/role scope mismatches, revoked-value probes, incident evidence |

A single shared board easily loses focus. We design **one overview page plus three mode-specific dashboards** linked for drill-down.

### 1.3. What Not to Assume

- Redis `keyspace_hits` is not the application's dedicated hit rate: it is usually a counter across the Redis instance, which multiple workloads may share.
- Caffeine L1 hit ratio is the rate across **actual lookups reaching L1**, not necessarily across all HTTP requests.
- A cache hit may still return a value that exceeds the stale budget, belongs to the wrong tenant, or has stale query membership.
- Redis key eviction/expiration can happen independently of Spring Cache `@CacheEvict`.
- One HTTP request can look up multiple cache keys, trigger cache stampede retries, or issue batch DB calls, so never assume `one request = one lookup = one source query`.

## 2. Setting the Right SLIs/SLOs: Users, Source, Freshness, and Capacity

Before building panels, define **Service Level Indicators (SLIs)** and targets suited to your use case. The example numbers below are **hypothetical lab assumptions** and must be calibrated by system owners to real contracts.

| Area | Proposed SLI | Illustrative Target | Notes |
| --- | --- | --- | --- |
| API latency | Ratio of successful requests with latency ≤ 150 ms | ≥ 99% over a defined long window | Prefer success-rate thresholds for error-budget alerts |
| API p95/p99 | p95/p99 by route and traffic class | p95 ≤ 80 ms; p99 ≤ 200 ms | Requires valid histograms or distributions |
| API availability | Ratio of valid requests served per contract | ≥ 99.9%/month | Requires proper 4xx/timeout classification |
| Freshness | Ratio of responses exceeding `freshUntil` or stale budget | 0 for hard-contract routes | Probe/guard on the serve path |
| Invalidation lag | Time from source commit until affected consumers apply event | p99 ≤ owner-approved budget | Measure from domain event; watch clock skew |
| Source protection | DB load attempts/s and active concurrency | Within source capacity envelope | Goal is preventing overload when Redis fails |
| Resource safety | Redis used memory, evictions, JVM heap/GC | Headroom left for bursts/replication | No single universal threshold |
| Correctness | Wrong tenant/authorization/projection, query membership | 0 security-critical events | Never turn errors into "valid" stale responses |

### 2.1. SLIs vs KPIs and Root Causes

- **User SLIs:** response latency and valid-response ratio. These are outcomes.
- **Cache KPIs:** hit ratio, cache admission, load rate, mean value size. These are mechanisms that help improve SLIs.
- **Causal infrastructure:** Redis CPU/memory/network, Caffeine evictions/GC, DB pool. These are where you investigate.
- **Correctness guards:** stale deadline violations, scope mismatches, invalidation lag. These are safety boundaries you must never trade away blindly for higher hit rates.

If a dashboard only shows cache KPIs, it can stay "green" while the cache rapidly serves **wrong data**.

### 2.2. Defining Request Types and Denominators

Classify API traffic:

~~~text
eligible cache read:
    endpoint has a cache policy and goes through cache lookup

bypass:
    authentication/checkout/strong-consistency source read

not-cacheable:
    POST writes, private responses, highly dynamic queries

batch:
    one request looking up 20 product keys
~~~

Never use HTTP request count as the denominator for hit ratio when a single request issues multiple logical cache lookups. Measure **per lookup** alongside **per request end-to-end**; the two perspectives answer different questions.

### 2.3. Alert Policies Must Have Intent

For instance, `L1 hit ratio < 60%` only matters if normal baseline is 90%, traffic is meaningful, and the hit drop causes impact. On a newly deployed pod, low hit ratio is a **cold-cache characteristic**, not necessarily an incident.

Conversely, even a single `cache_scope_mismatch_total > 0` event for sensitive data can warrant immediate alerting regardless of hit ratio, because it affects confidentiality/integrity. The dashboard must separate **symptom SLIs** from **causal health signals**.

## 3. Instrument Along the Path: Metric Taxonomy Before Drawing Graphs

A unified metric set lets you read steady-state, cold-cache, and incident dashboards without changing definitions across modes.

### 3.1. Essential Labels

| Label | Example | Purpose |
| --- | --- | --- |
| `service` | `catalog-api` | Compare services |
| `region` | `product_card`, `query_page` | Separate caches with distinct patterns |
| `tier` | `l1`, `l2` | Distinguish Caffeine from Redis |
| `result` | `hit`, `miss`, `error`, `rejected_stale` | Avoid lumping errors into misses |
| `operation` | `get`, `put`, `invalidate` | Classify paths |
| `route` | `/api/products/{id}` | Understand endpoint impact |
| `pod`/`instance` | Bounded pod/instance identity | Use only when drill-down is needed |
| `cause` | `ttl`, `capacity`, `domain_event`, `manual_purge` | Identify invalidation causes |
| `policy_version` | `v4` | Detect rollout differences |

**Avoid** labels like `productId`, user ID, request ID, full query text, raw cache keys, tokens, arbitrary tenant IDs, or URLs with query strings: they cause **high cardinality** and can leak sensitive data. Put route templates, regions, and classes/tiers in metrics, and keep sampled trace IDs in tracing tools rather than metric labels.

### 3.2. Proposed Logical Metric Set

These are **custom application instrumentation contracts**; they do not appear automatically simply by enabling Spring Boot Actuator:

~~~text
cache_access_total{service,region,tier,result}
cache_operation_duration_seconds_bucket{region,tier,operation,le}
cache_loader_total{region,result,source}
cache_loader_duration_seconds_bucket{region,source,le}
cache_invalidation_total{region,cause,result}
cache_invalidation_lag_seconds_bucket{region,le}
cache_source_age_seconds_bucket{region,serve_class,le}
cache_freshness_violation_total{region,policy_version}
cache_scope_mismatch_total{region}
cache_version_regression_total{region}
cache_singleflight_wait_total{region}
cache_fallback_total{region,cause,result}
cache_stale_grace_total{region,cause}
cache_key_admission_total{region,result}
cache_value_bytes_bucket{region,le}
~~~

`*_bucket` only exists if the metric is recorded as a **histogram** and the Prometheus exporter emits buckets. Never manually create a gauge named `_bucket`. Underscores and units must follow your exporter's conventions; the schema above illustrates the series needed for queries.

### 3.3. "Who Measures What" by Layer

| Layer | Evidence | How to Instrument |
| --- | --- | --- |
| Browser / CDN | Edge HIT/MISS/STALE, `Age`, PoP, origin requests | CDN metrics/logs, synthetic probes, Real User Monitoring if available |
| Spring MVC / API | HTTP latency/status/route | Micrometer/Actuator/OpenTelemetry |
| Caffeine L1 | Hits/misses/loads/evictions/estimated size | Caffeine `recordStats()` + Micrometer binder |
| Redis L2 | App-measured GET latency, timeouts, per-region hit/miss | Redis client instrumentation + custom cache region metrics |
| Redis server | keyspace hits/misses, used memory, evictions, CPU, replication, connections | `INFO` / exporter / server monitoring |
| Loader / DB / search | Load count, batch count, duration, errors, QPS | Repository timers + DB driver/pool/exporter |
| Invalidation | Event commit-to-apply lag, missed replays, L1 fanout | Application event consumer/traces |
| Correctness | Stale serves, scope mismatches, source revision gaps | Serve-path validation + controlled probes |

Looking only at Redis `INFO stats` is **insufficient** when multiple apps share a server, and looking only at Caffeine stats hides a Redis outage for requests hitting L1.

## 4. Computing Multi-Tier Hit Ratios Properly and Conditional Interpretation

Assume each API request needs exactly **one** logical cache lookup, with no source prefetch, retries, or background refreshes. Notation:

- `R`: total eligible cache reads/s.
- `H_1`: L1 hit ratio across **all L1 lookups**.
- `H_2`: L2 hit ratio **only across L1 misses that actually query L2**.
- `E`: fraction of L1 misses encountering L2 errors/bypasses instead of clean hits/misses, measured separately.

When **L2 has no errors**, expected source loads:

\[
Q_{\mathrm{source}}\approx R(1-H_1)(1-H_2)
\]

For example, `R=1,000/s`, `H_1=80\%`, `H_2=90\%`:

\[
Q_{\mathrm{source}}\approx
1,000\times0.2\times0.1=20\text{ loads/s}
\]

This is a **coarse model** and does not equate "load" with one SQL query: a query-page source load may run multiple SQL statements, or an entity batch load may satisfy multiple IDs. In-flight single-flight reduces loads; retries and failed loads increase DB attempts.

### 4.1. Never Add or Multiply Hit Ratios with the Wrong Denominator

Wrong:

~~~text
80% L1 hit + 90% L2 hit = 170% hits.
80% L1 hit * 90% L2 hit = 72% end-to-end hit.
~~~

Correct assuming zero errors and the same single logical lookup:

\[
H_{\mathrm{anyCache}}=H_1+(1-H_1)H_2
=0.8+(0.2\times0.9)=0.98
\]

This means 98% of eligible reads are served by **L1 or L2** and 2% need the source; it does not mean 98% of HTTP requests avoid the DB if each request makes other source calls.

### 4.2. Separate Hit / Miss / Error / Rejected-Stale

A sound measurement breakdown:

~~~text
cache_access_total{tier="l2",result="hit"}            -> valid hit
cache_access_total{tier="l2",result="miss"}           -> no entry
cache_access_total{tier="l2",result="error"}          -> provider unavailable
cache_access_total{tier="l2",result="rejected_stale"} -> value exists but expired
~~~

If `hit ratio` is defined over clean lookups, the denominator is `hit+miss` (optionally including `rejected_stale` per metric contract), **never counting timeouts as misses**. Show **cache lookup error rate** and **freshness reject rate** alongside it so a hit ratio computed over successful calls never masks an outage.

### 4.3. Distinguish L2 Misses from L1 Misses

Rising `cache_access_total{tier="l1",result="miss"}` after a deploy **does not prove** Redis L2 is missing. If Redis stays warm, L2 hits can climb while source QPS stays low. This is key to distinguishing **cold L1** from a **cold L2 / shared cache**.

### 4.4. When One Request Looks Up Many Keys

A query page returning 20 product IDs may require 20 entity lookups. Display:

- **Per-lookup L1/L2 hit rates**.
- **Requests with at least one miss**.
- **Entity keys resolved per API request**.
- **Batch source loads and actual SQL statements**.

An API request with 19 hits and 1 miss is a 95% entity hit rate across 20 lookups yet still needs a source query and can suffer high p99 latency. Looking only at 95% hit rate misses N+1 bugs or slow cold keys.

## 5. Designing Dashboard Architecture: One Overview Page, Three Views

Organize dashboards around **operational decisions** rather than an unordered wall of 100 graphs. Every panel needs an owner, source metric, filters, time window, baseline comparison, and drill-down path.

### 5.1. Landing / Overview Page

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ SERVICE: catalog-api  REGION: product_card  ENV: prod  1h / 24h     │
├───────────────────────────────────────────────────────────────────────┤
│ [API availability] [API p95/p99] [Freshness violations] [DB QPS]    │
├───────────────────────────────────────────────────────────────────────┤
│ Incoming RPS      L1 hit% / L2 conditional hit%      Source load/s   │
│   trend                trend by region                  trend         │
├───────────────────────────────────────────────────────────────────────┤
│ Redis: latency/error/evicted/memory | Caffeine: evictions/heap/GC   │
├───────────────────────────────────────────────────────────────────────┤
│ Deploy & scale annotations | cache purge | failover | event lag     │
├───────────────────────────────────────────────────────────────────────┤
│ [STEADY]     [COLD / WARM-UP]     [INCIDENT / RESILIENCE]             │
└───────────────────────────────────────────────────────────────────────┘
~~~

Panel order answers: **Are users impacted? → Is the cache working? → Is load piling onto the source? → Which layer is failing? → Did any change coincide?**

### 5.2. Three Specialized Dashboards

| Dashboard | Core Question | Key Signals |
| --- | --- | --- |
| **Steady State** | Under normal traffic, does caching bring stable benefit and accurate data? | p95/p99, hit ratios by region, DB load reduction, memory/evictions, freshness |
| **Cold / Warm-up** | When the cache is new/cold, how much does source load rise and when does it recover? | Restart/purge annotations, L1/L2 hit curves, warmup progress, source bursts, single-flight effectiveness |
| **Incident / Degraded** | Did failures start at cache, source, or invalidation; is fallback safe? | Redis timeouts/role, source saturation, circuit breakers, stale-grace, scope/revision mismatches |

### 5.3. Controlled Dashboard Variables

~~~text
$environment  = prod | staging
$service      = catalog-api
$cache_region = product_card | query_page | description | price_hint
$tier         = l1 | l2
$route        = /api/products/{id} | /api/products
$cluster      = cache-cluster-1
$pod          = All | selected pod
$window       = 5m | 30m | 2h | 24h
~~~

Never put dynamic query text or product IDs into Grafana variables if doing so creates millions of series or exposes data. Keep a `pod` filter for drill-down; the overview must show the entire fleet.

### 5.4. Always-Visible Panel Context

Every page should show:

- Deployment/rolling restart markers, HPA scale-out/scale-in, feature flag/cache-key version changes.
- Redis failovers, key purges, CDN cache rule changes, event consumer reconnects.
- Traffic baseline: time of day, day of week, batch import events.
- Source workload baseline and resource limits.
- Owner, runbook link, and SLO targets; panel thresholds are **reference lines**, not a single constant assumed across every workload.

Without timeline annotations, a post-deploy cold cache can easily be misdiagnosed as a Redis outage.

## 6. Steady-State Dashboard: Measuring Benefits and Safe Boundaries

Steady state does not mean "every line is flat". Traffic shifts, TTL expirations occur, and domain invalidations happen continuously; what matters is **fluctuating within baseline** without violating SLOs or overloading the source.

### 6.1. Layout of an Actionable Steady-State Dashboard

| Row | Panels | How to Read | Drill-down |
| --- | --- | --- | --- |
| 1 | API good requests %, p95/p99, error rate | User-facing SLIs | Route, response class, pod |
| 2 | L1 hit, L2 conditional hit, source load/s | Is cache genuinely offloading work? | Region, value type, cold/warm |
| 3 | L1/L2 GET p95/p99, source loader p95/p99 | Where is latency coming from? | Client, Redis node, DB query |
| 4 | Redis memory/evictions/expired, Caffeine size/evictions | Any capacity pressure? | Node, region, local pod |
| 5 | Value age, stale rejects, event invalidation lag | Are we meeting freshness? | Event, entity/query region |
| 6 | DB QPS / pool active / wait, error rate | Are misses straining the source? | SQL shape, connection pool |
| 7 | Top anomalous cache regions | Which region has low hit / expensive loaders? | Region-specific view |

### 6.2. Hit Ratio Does Not Replace Source Load Reduction

If `product_card` hits 99% while `query_page` hits 5% and generates 1,000 DB searches/s, the source still overloads. Always **group by region** and measure `source_load_total` and real database queries per route.

Likewise, a region at 40% hit whose misses run an indexed primary-key SELECT may matter less to optimize than an 85%-hit region whose misses run an expensive sort/join.

A useful prioritization table:

| Region | Read/s | L1 Hit | L2 Conditional Hit | Source Load/s | Miss Cost p95 | Action |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `product_card` | 2,000 | 90% | 90% | ~20 | 15 ms | Monitor |
| `query_page` | 300 | 30% | 60% | ~84 | 180 ms | Prioritize index/key/cardinality |
| `category_label` | 400 | 97% | 95% | ~0.6 | 8 ms | Monitor |

These numbers are **hypothetical and use the simplified single-lookup, error-free model**; decimals denote expected averages. In practice, measure real source requests instead of multiplying ratios when batches, retries, or multiple cache keys apply.

### 6.3. Baselines by Traffic and Time of Day

Compare p95/p99 across matching traffic classes, times of day, and build versions while accounting for traffic mix:

- Early morning brings more long-tail search queries → hit ratio drops even while healthy.
- A batch import of 100,000 products triggers domain invalidations → source reads rise legitimately.
- A new feature adds a price-tier or currency dimension → key cardinality grows and warm-up lengthens.
- Clients raise page size from 20 to 200 → each HTTP request performs many more entity lookups.

Never label a drop in raw hit ratio from the previous day an incident if the request mix shifted.

### 6.4. Correctness Visibility in Steady State

Mandatory panels that must never disappear from the steady-state dashboard:

~~~text
freshness_violation_total -> rate (expected 0 on hard-deadline paths)
scope_mismatch_total      -> rate/count (expected 0)
revision_regression_total -> rate/count by source/policy
invalidation_lag_seconds  -> p95/p99 + backlog
served_stale_grace_total  -> split by cause and endpoint policy
~~~

A price or permission mismatch is a **business incident** even when cache hit ratio, latency, and Redis CPU all look ideal.

### 6.5. When Increasing TTL or Capacity to Optimize

Do not measure hit rate alone before and after:

1. Keep traffic, source, and correctness windows comparable.
2. Compare p95/p99, cache bytes/evictions, loader QPS, and DB pool pressure.
3. Verify served source age and invalidation lag stay within budget.
4. If L1 TTL rises, confirm it does not reset the absolute freshness bound of an L2 snapshot.
5. Verify key schemas and rollouts so increased reuse never mixes data scopes.

## 7. Cold-Cache Dashboard: Separating Cold L1, Cold L2, and Whole-System Cold

**Cold cache** is not a single failure mode. A new pod starts with an empty local Caffeine cache while shared Redis is already warm. A Redis flush/eviction or a new versioned namespace causes **all pods to miss L2 together**, spiking DB load. A cold CDN or cold DB buffer pool adds further effects.

### 7.1. Quick Differentiation Table

| Scenario | L1 | L2 | Source / DB | Symptoms |
| --- | --- | --- | --- | --- |
| New pod, warm Redis | Low L1 hit | High L2 hit on misses | Little QPS change | L1 misses ↑, Redis GETs ↑, source loads near baseline |
| Fresh Redis warm-up | Many L1 misses | Low L2 hit | Source QPS ↑ | L1 & L2 misses ↑, loader/QPS ↑ |
| Fleet-wide key schema bump | L1 cold on new namespace | L2 cold for vNext | Source burst | Matches deploy/key-version annotation |
| Redis memory eviction | L1 may still hold hot keys | L2 misses rise | Unusual DB load distribution | `evicted_keys` ↑, memory pressure |
| Broad invalidation after domain change | One or more regions cleared | Shared keys invalidated | DB load rises for affected keys | Event/purge annotation |
| Cold source DB buffer pool | App caches may be warm or cold | Varies | Query latency ↑ even at normal QPS | DB IO/reads ↑ |

### 7.2. Warm-up-Specific Panels

| Panel | Purpose |
| --- | --- |
| L1 hit % by **pod age** since startup | Separate new pods from fleet-wide failures |
| L2 conditional hit % by region | Confirm whether shared Redis is still warm |
| Unique keys observed/admitted in sliding window | Estimate the hot set currently warming |
| Source loader attempts/s and in-flight concurrency | Measure miss-driven load |
| Single-flight coalesced/waiters count | Assess stampede protection |
| Redis keyspace/memory/admission/evictions | Separate "not yet warm" from "unable to retain keys" |
| Caffeine `estimatedSize`/GC per pod | Track capacity/heap during refill |
| Warm-up elapsed time & recovery to baseline | Measure final cold-start outcome |
| Error-budget burn / API p99 | Verify whether coldness is hurting users |

Note that **unique keys observed** is not built into Caffeine stats; approximate cardinality (HLL) or sampled events must be instrumented separately within strict memory and PII bounds.

### 7.3. Defining Cold Mode Entry and Exit

The dashboard should display an **inferred state** rather than just a manual toggle:

~~~text
cold_start_trigger:
    deployment rollout OR pod restart OR cache namespace bump
    OR operator purge OR Redis failover/mass evictions

healthy_warmup_exit:
    sustained hit ratios back within baseline band
    AND source QPS/concurrency under budget
    AND API latency/error SLO recovered
    AND no freshness/scope violations
~~~

**Warm-up complete** does not mean the cache holds all possible data. Typically the goal is a **sufficiently warm hot working set** so source load and user latency recover. Define exit criteria with a hysteresis window to avoid flapping between modes.

### 7.4. Synchronized TTL Causing "Periodic Cold Cache"

~~~text
T0         Batch preloads 50,000 keys with TTL=60s.
T0+60s     Most keys expire close together.
T0+60s+    Many requests miss together and push DB QPS high.
~~~

Time-series panels need fine enough resolution to expose **short bursts**, not just 15-minute averages. Where data semantics allow, add TTL jitter while still **capping at absolute `freshUntil`**; measure eviction/expiration causes and source concurrency to prove the fix works.

### 7.5. Cold Mode Must Never Hide Real Incidents

Never mute all alerts simply because a deploy annotation exists. If Redis timeouts spike, error rate burns SLO, or product visibility mismatches appear **during warm-up**, that is still a real incident. Only contextualize hit-ratio/coldness warnings; **correctness and availability guards remain active**.

### 7.6. Do Not Treat Key Count as an Absolute Warm-up Target

Operators sometimes ask "what percentage is warmed?" When the hot set shifts with traffic, the denominator is not fixed. Useful signals include:

- Fraction of an **allowlisted top-K hot-key set** loaded.
- Fraction of request lookups hitting L1/L2 for a stable traffic class.
- Source loads/s returning to steady baseline.
- p95/p99 and error budget recovering continuously over 5–15 minutes.

Never declare a cache "95% warm" just because `estimatedSize` is at 95% of `maximumSize`; entries may be cold one-off keys while hot requests still miss.

## 8. Incident Dashboard: Classifying Failure Modes Before Acting

Different cache failures can produce the same API p99 spike while having totally different roots. The incident dashboard must **compare simultaneously** cache signals, source health, events, and user impact on one shared timeline.

### 8.1. Symptom → Hypothesis Matrix

| Symptom | Supporting Signals | Diagnosis to Verify |
| --- | --- | --- |
| Redis GET timeouts rise, L1 hit stays high | Redis client errors, unhealthy Redis nodes | L2 outage masked by L1; watch fallback on L1 misses |
| Redis timeouts rise, DB QPS surges | `cache_fallback_total`, source in-flight ↑ | Bounded fallback insufficient / retry storm |
| L1 misses rise while L2 hits stay high | Deploy/pod restart, Redis normal | Cold L1, not a Redis outage |
| L1 & L2 misses rise, Redis `evicted_keys` rises | High memory utilization, TTL/memory policy | Shared cache capacity/eviction |
| API p99 high, hit ratio stable | Source query mix, serialization/GC, Redis RTT | High hit does not guarantee cheap CPU/network |
| L1 hit high, yet data age exceeds budget | Freshness violations, event lag, TTL resets | Cache is fast but serving stale/expired data |
| Stale data on only a few pods | L1 version divergence, fanout errors | Missed invalidations / stale local copies |
| Query count/ordering wrong while entity cache is fresh | Query membership/order age rising | Missing query-predicate invalidation |
| 404s rise after DB timeouts | Negative cache writes, source errors | Unavailable misclassified as NotFound |
| Redis role change followed by version regression | Replica lag / failover timeline | Async replication may roll cache state backward |
| CDN HIT high while origin RPS drops abnormally | CDN rule/key change | May be valid; verify private responses/variants |

Do not jump from correlation to causation too quickly. A pod restart **coinciding** with a DB incident may be unrelated; confirm with request traces and source metrics.

### 8.2. Incident Dashboard Layout

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ INCIDENT: start marker / affected region / affected routes / owners │
├───────────────────────────────────────────────────────────────────────┤
│ API SLO burn / p99 / error rate / served stale-scope mismatches     │
├───────────────────────────────────────────────────────────────────────┤
│ Caffeine L1 hits/misses/evictions by pod, version divergence        │
│ Redis L2 client errors, GET latency, role/node/replica lag          │
│ DB source loads, QPS, pool waiters, CPU/IO, query p99                │
├───────────────────────────────────────────────────────────────────────┤
│ fallback paths | breaker | retry | single-flight | invalidation lag │
├───────────────────────────────────────────────────────────────────────┤
│ Incident actions: targeted bypass / purge / source guard / rollback │
└───────────────────────────────────────────────────────────────────────┘
~~~

The "actions" bar holds **runbook links and operational state**, not unreviewed buttons to run `FLUSHALL` or wipe all caches without authorization.

### 8.3. Four Failure Paths to Distinguish

1. **Cache MISS:** key absent or expired; load from source within budget.
2. **Cache UNAVAILABLE:** Redis/client/network timeout—**never merge into misses**; apply bounded fallback.
3. **Cache HIT rejected:** source revision/`freshUntil`/scope/schema check fails; revalidate or return safe error.
4. **Source UNAVAILABLE:** DB/search unreliable; serve stale grace **only on approved endpoints**, never auto-approve checkout or permissions.

If all four get counted as "miss", operators cannot tell a cold cache apart from an outage, and alerts misfire.

### 8.4. Measuring Cache Errors Alone Understates Impact

Redis might time out on 10% of GET requests while Caffeine serves 99.9% from a local hot set, keeping the API temporarily calm. Once a rolling pod restart hits, those 10% failures can immediately degrade the whole fleet. Pair **leading indicators** (Redis errors, pool saturation) with **lagging indicators** (API SLO, source QPS).

### 8.5. Data Correctness Runs Alongside Incident Triage

If `cache_scope_mismatch_total` rises or authorization revocation checks fail, that is a data-safety issue, not merely a performance problem. The top priority may be disabling the cache path and reading directly from the source, **even if p99 climbs**. Correctness-critical alerts must not be silenced automatically simply because an incident is tagged "known Redis issue".

## 9. Instrumenting Caffeine L1 in Spring Boot with Micrometer

Caffeine provides cache-instance efficiency stats, while the application knows **why** a lookup occurred and whether the returned entry satisfies scope and freshness. Both views are needed; Caffeine's `hitCount()` alone cannot see application logic rejecting a stale snapshot after retrieval.

### 9.1. Caffeine `recordStats()` and Metric Binder

Illustrative example of a Caffeine cache in an application:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class LocalProductCacheObservability {
    @Bean
    Cache<String, ProductCardSnapshot> productCardL1(
        MeterRegistry registry
    ) {
        Cache<String, ProductCardSnapshot> cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

        CaffeineCacheMetrics.monitor(
            registry, cache, "product_card",
            Tags.of("tier", "l1")
        );
        return cache;
    }
}
~~~

`ProductCardSnapshot` is an application DTO, not a built-in Caffeine type. `CaffeineCacheMetrics` is a Micrometer binder; exact meter names exported to Prometheus depend on your Micrometer version, naming conventions, tags, and exporter. **Always inspect `/actuator/prometheus` or your live collector before hardcoding PromQL.**

The snippet declares a **native Caffeine Cache**, not a Spring `Cache` for `@Cacheable`. If you use `CaffeineCacheManager` with Spring Boot Actuator, metrics auto-configuration may auto-bind some caches; **do not bind the same cache twice**, as duplicate meters cause confusion. Pick one consistent instrumentation path matching your configuration.

### 9.2. Interpreting Caffeine Statistics Properly

| Caffeine Stat | What It Means | What Not to Infer |
| --- | --- | --- |
| `hitCount` | Lookups satisfied by Caffeine | Does not guarantee snapshot passes business freshness/scope |
| `missCount` | Lookups finding no entry in Caffeine | Does not prove Redis L2 also missed |
| `loadSuccessCount` / `loadFailureCount` | Loader operations if using LoadingCache | Not all DB calls across the application |
| `totalLoadTime` | Loader duration tracked by Caffeine | Not end-to-end HTTP latency |
| `evictionCount` / `evictionWeight` | Entries evicted per Caffeine semantics | Not a complete TTL expiration count by default |
| `estimatedSize()` | Approximate entry count | Not exact retained heap bytes |

**Important:** Caffeine `evictionCount` typically reflects capacity/policy evictions; do not assume it reports every expired entry cleanup. When you need to separate expiration, size eviction, and explicit invalidation, instrument causes via wrappers/application events (and configured removal listeners) and verify exact semantics for your Caffeine version.

### 9.3. Observe Per Pod, Not Just Fleet Averages

~~~text
pod-a (age=2h): L1 hit=96%, size=28k
pod-b (age=2h): L1 hit=95%, size=27k
pod-c (age=35s): L1 hit=20%, size=3k
~~~

Showing only fleet averages hides a cold pod C right after scale-out. Still, avoid exploding every metric into `pod,productId`; drill down by pod while keeping fleet aggregates by region.

### 9.4. Measure Source Age in Serving Logic

Caffeine may return an entry written 5 seconds ago, yet if it was loaded from Redis when already 40 seconds old, **entry age in L1 differs from source age**. Store and validate absolute `freshUntil` from the source:

~~~java
record ProductCardSnapshot(
    String productId,
    long sourceRevision,
    java.time.Instant sourceReadAt,
    java.time.Instant freshUntil,
    String scopeFingerprint
) {}
~~~

At serve time, if `now >= freshUntil`, increment `cache_access_total{result="rejected_stale"}` and follow the freshness policy; do not record a valid `hit` merely because Caffeine found an object.

### 9.5. Metrics for Local Single-Flight

When multiple threads miss the same key concurrently, `Caffeine LoadingCache` can coalesce loads per key depending on the API/call path, though **it does not coalesce across pods**. Measure:

- `cache_singleflight_wait_total`: how many requests waited on an in-flight loader for the same key.
- `cache_singleflight_inflight` gauge: how many keys are currently loading inside a pod.
- `cache_loader_total`: actual source calls made after coalescing.
- Source active concurrency and queue latency: if waiters stall too long, caching is not automatically healthy.

High waiters paired with low source loads shows **single-flight protecting the source**, yet also warns of potential head-of-line blocking hurting p99.

## 10. Instrumenting Redis L2: Client View Differs from Server View

Redis has two perspectives:

1. **Server view:** node/replication/cluster health, memory, keyspace, CPU, network, latency—often shared across multiple workloads.
2. **Application/client view:** GET/MGET/SET operations, timeouts, logical per-region HIT/MISS classification, and fallbacks directly tied to the API.

Neither replaces the other.

### 10.1. Redis `INFO` and Its Signal Groups

In authorized test/operational environments:

~~~redis
INFO stats
INFO memory
INFO clients
INFO replication
INFO cpu
INFO keyspace
~~~

Key fields to observe (depending on Redis version/topology):

| Signal | What It Identifies |
| --- | --- |
| `keyspace_hits` / `keyspace_misses` | Read-key impact on that Redis node, not specific to one app |
| `expired_keys` | Keys removed via TTL expiration |
| `evicted_keys` | Keys evicted under memory pressure per policy |
| `used_memory`, `maxmemory`, fragmentation | Redis memory headroom and capacity planning |
| `connected_clients`, `blocked_clients` | Connection pressure and blocked clients |
| `instantaneous_ops_per_sec` | Estimated server operation load |
| `total_error_replies` or version-equivalent counters | Redis command errors per version |
| `role`, replica offset/lag, master link status | Replication and failover state |
| Network input/output bytes | Bandwidth and traffic amplification |

In Redis Cluster, **aggregate properly across node roles and shards** and drill down per primary/replica. High keyspace hits on one replica do not imply an app-wide hit ratio. Redis exporters also vary in metric names across versions; verify live exposition before assuming specific `redis_*` series names.

### 10.2. Why Can Redis Server Hit Ratio Mislead?

Redis `keyspace_hits/(hits+misses)`:

- May include traffic from multiple services or tenants.
- Varies with `EXISTS`, `MGET`/multi-key commands, and command mix.
- Cannot see local Caffeine L1 hits.
- Does not know whether values violated business `freshUntil` or scope checks.
- Excludes client timeouts that fail before receiving a reply rather than counting them cleanly.

Treat server stats as **Redis node health/trends**. To know `query_page` L2 hit rate, instrument **application cache access outcomes by region**.

### 10.3. Client-Side Timers and Error Counters

A cache adapter can explicitly instrument:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

final class CacheMetrics {
    private final MeterRegistry registry;

    CacheMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    <T> T timedGet(String region, Callable<T> operation)
            throws Exception {
        Timer timer = Timer.builder("cache.operation.duration")
            .description("Cache provider operation latency")
            .tags("region", region, "tier", "l2", "operation", "get")
            .publishPercentileHistogram()
            .register(registry);
        return timer.recordCallable(operation);
    }

    void outcome(String region, String result) {
        // result MUST be bounded: hit, miss, error, rejected_stale
        Counter.builder("cache.access")
            .tags("region", region, "tier", "l2", "result", result)
            .register(registry)
            .increment();
    }
}
~~~

This is an **illustrative wrapper**, not a complete cache adapter: callers must properly classify `null/not found`, exceptions, and schema/scope/expiry checks, recording **exactly one outcome per logical lookup** so errors and misses are never double-counted. `Callable` exceptions propagate rather than swallowing timeouts as misses. Verify Micrometer timer APIs, histogram config, and naming conventions against your project version.

### 10.4. Break Down Redis Latency by Operation and Topology

`GET` of a small ProductCard, `MGET` of 20 IDs, and large `SCAN` operations behave very differently over CPU and network. Redis Cluster adds cross-slot routing, pipelining, and connection pooling; inspect client p95/p99 by `operation`, `region`, and `node/slot group` in trace drill-downs. **Never put raw Redis keys** in metric labels.

### 10.5. Observe TTL and Eviction Purposefully

`TTL key` in Redis only shows **physical expiration remaining** (or absent/no-expire state), not **source freshness** unless the stored value carries timestamps. Redis `evicted_keys` reflects `maxmemory` pressure, while `expired_keys` reflects TTL expiration. Both generate cache misses, yet demand different fixes:

- Memory evictions → review memory budget, value sizes, and admission/eviction policy.
- Synchronized expirations → add TTL jitter and stagger warm-up within the freshness budget.
- Explicit invalidation → review domain events/rollouts, dependency scope, and source protection.

### 10.6. Redis Failover and Version Regression

When a Redis replica is promoted, asynchronous replication can drop recently acknowledged writes. The incident dashboard must overlay **role changes / master link / replica lag** with `cache_version_regression_total`, source revisions, and miss/timeout spikes. Never assume `redis_up=1` guarantees monotonic or source-consistent cache state.

## 11. Measuring Source Loaders, Database, and Invalidation as One System

Caching only succeeds when it keeps the source healthier while serving accurately. If reducing Redis GETs inflates DB QPS via flawed invalidation, the dashboard must expose that trade-off clearly.

### 11.1. Metrics Required on the Source Path

~~~text
source_load_attempts_total{region,source,result}
source_load_duration_seconds_bucket{region,source,le}
source_load_inflight{region,source}
source_batch_items_bucket{region,source,le}
database_queries_total{queryClass,result}
database_query_duration_seconds_bucket{queryClass,le}
db_pool_active_connections{pool}
db_pool_pending_threads{pool}
~~~

These are **proposed metric contracts**, not default names emitted automatically by Spring or HikariCP. Spring Boot Actuator + Micrometer emit different pool/Hikari names depending on version and config; verify exact names on `/actuator/prometheus`. For PostgreSQL, pair these with query plans, I/O, and lock waits in DB monitoring.

### 11.2. Load Attempts Differ from SQL Query Counts

~~~text
1 query-page cache MISS
    -> repository.searchIds(...) may run 1 SQL + COUNT.

1 cached ID-page HIT where 5 entities miss
    -> batch SELECT ... WHERE id IN (...) may run 1 SQL.

1 source.load(...) retried 3 times
    -> may trigger 3 backend attempts.
~~~

Therefore, track **source loader invocations**, **DB statements/queries**, **batch sizes**, and **in-flight concurrency**. A climbing ratio of DB QPS to API RPS flags N+1 queries, query fanout, or retry amplification.

### 11.3. Tracking the Source in Cold Mode

A warm-up dashboard should overlay:

- `source_load_attempts_total` rate.
- Connection pool active/pending counts and DB CPU/IO/query p99.
- Invalidation events/s, loader successes/errors, and retries.
- Caffeine/Redis hit ratios for the same cache region.
- API error-budget burn.

If active DB connections approach saturation while L1/L2 misses climb, **never raise retries**. If the source stays healthy yet cold duration drags on due to huge unique query cardinality, consider admission policies or bounded prewarming instead of blindly scaling DB capacity.

### 11.4. Observing Domain Invalidation

Consider event `ProductPriceChanged(revision=42)` committed at the source and propagating through outbox, relay, and L1 consumers:

~~~mermaid
sequenceDiagram
    participant D as DB commit
    participant O as Outbox relay
    participant I as Invalidator
    participant R as Redis L2
    participant P as Caffeine L1 pods
    D->>O: committed event rev42
    O->>I: deliver event
    I->>R: invalidate query/entity keys
    I->>P: fanout/revalidate generation
    Note over I,P: Measure lag, backlog, retries, skipped/lost events
~~~

Measure each stage:

~~~text
commit -> outbox visible
outbox -> relay publish
relay -> consumer received
consumer received -> Redis invalidated
event -> individual pod L1 applied/revalidated
~~~

There is no atomic transaction spanning DB commit, Redis DEL, and every Caffeine L1; **event lag** is an unavoidable operational metric. Avoid putting event IDs or product IDs into metric labels; keep correlation in redacted sampled traces/logs.

### 11.5. Event Lag Is "Low", Yet Correctness Still Breaks?

If a price change moves a product **into the top 20** while the invalidator only deletes query pages currently containing that product ID, the consumer finishes in 2 ms yet **query membership is still wrong**. Dashboards need synthetic correctness probes and `query_membership_mismatch_total`, not consumer lag alone.

Similarly, a stale-fill race `read → invalidate → put` can write an outdated snapshot back **after** the invalidation event finished. Track revision regressions and rejected stale publishes instead of assuming "key deleted" equals full consistency.

### 11.6. Clock Skew and Source Timestamps

Measuring `event_commit_to_apply_seconds` across hosts requires synchronized clocks, consistent timestamp semantics, and skew bounds. Use monotonic clocks for durations **within a single process**, and verified sequence/timestamps or age buckets for cross-system lag. Never treat negative deltas or sudden jumps as real lag and fire spurious alerts.

## 12. PromQL and Grafana: From Metric Contract to Concrete Panels

The queries below assume **the app instruments the custom metrics from Section 3**, Prometheus scrapes them, and names match the examples. Verify actual series, labels, histogram buckets, scrape intervals, and counter reset behavior before copying. Nothing works automatically just from adding the Spring Cache starter.

### 12.1. L1 Valid Hit Ratio by Region

Define `cache_access_total` as incremented **once per lookup at that tier**, with `result` in `hit|miss|error|rejected_stale`, where `hit` means valid scope/schema/freshness:

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l1"}[5m])
)
~~~

This uses **all L1 lookups** as the denominator. At near-zero traffic or missing series, panels should display **N/A** rather than implying 0% or 100%. Multiply by 100 or format as percent consistently in Grafana.

### 12.2. L2 Conditional Valid Hit Ratio

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

This measures hits among **lookups that actually reached L2**, not across all eligible API requests. When L1 hit is near 100%, L2 sample counts drop and the ratio swings wildly or shows N/A; always place **L2 lookup volume** right next to the ratio chart.

### 12.3. Redis L2 Lookup Error Rate

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="error"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

If a client times out before instrumentation runs and fails to increment the counter, you have a **measurement blind spot**. Wrappers must record `error` even when exceptions are thrown, and scrape health must be watched separately via `up`.

### 12.4. Source Load QPS and Cache Miss Pressure

~~~promql
sum by (region,source) (
  rate(cache_loader_total[5m])
)
~~~

Alongside:

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="miss"}[5m])
)
~~~

Do not expect the two lines to match: an L1 miss can hit L2, a batch load can serve many IDs, and retries multiply loads. **The gap between them is a diagnostic signal, not a fixed invariant.**

### 12.5. Source Loader p95/p99 Latency

Use these queries only when `cache_loader_duration_seconds_bucket` is truly exported as a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

`histogram_quantile` computes an **approximation from buckets**. Never average per-pod p99s into a fleet p99. Always **sum bucket rates by `le` and desired grouping first**, with enough bucket resolution near the SLO. Native histograms use different query syntax; verify your Prometheus version and collection mode.

### 12.6. HTTP p99 by Route Template

In typical Spring Boot/Micrometer setups, `http.server.requests` exports as `http_server_requests_seconds_*` when histograms are enabled. **This example works only if your project exposes these exact names and labels:**

~~~promql
histogram_quantile(
  0.99,
  sum by (le,uri) (
    rate(http_server_requests_seconds_bucket{
      uri="/api/products/{id}"
    }[5m])
  )
)
~~~

If production omits histogram buckets (emitting only `_sum`/`_count` or precomputed percentiles), this query returns no data. Enable HTTP histogram buckets and ensure `uri` normalizes to route templates rather than raw paths or product IDs.

### 12.7. Freshness Violations and Scope Mismatches

~~~promql
sum by (region) (
  increase(cache_freshness_violation_total[15m])
)
~~~

~~~promql
sum by (region) (
  increase(cache_scope_mismatch_total[15m])
)
~~~

These count **instrumented events**; they do not prove "absolute safety" without guards and synthetic probes. Under a zero-tolerance policy, even a single positive count on a sensitive route warrants escalation regardless of hit rate.

### 12.8. Cache Source Age p99 at Serve Time

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_source_age_seconds_bucket{
      serve_class="fresh"
    }[5m])
  )
)
~~~

Record source age **at serve time** from `sourceReadAt` or trusted revision metadata. Recording age only at `cache.put` understates staleness late in a TTL window. Track `serve_class="stale_grace"` in a separate slice/histogram.

### 12.9. Eviction/Expiration Pressure and Redis Server Metrics

In Caffeine, track per region via binders/app wrappers. In Redis, read exporter/`INFO` counters, bearing in mind names and labels differ across exporter versions. Assuming **an exporter emits** `redis_evicted_keys_total`:

~~~promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
~~~

If your exporter exposes `redis_evicted_keys` (without `_total`), **adjust series names to match live exposition**. Counter rates must handle resets after Redis restarts/failovers, missing samples, and role changes; pair this with `used_memory/maxmemory`, replica lag, and source loader QPS panels.

### 12.10. Source Amplification Factor

With `source_load_attempts_total` instrumented per logical loader attempt alongside route HTTP requests:

\[
A_{\mathrm{source}} =
\frac{\mathrm{SourceAttemptRate}}
{\mathrm{EligibleRequestRate}}
\]

This measures **source attempts per eligible API request**, which can exceed 1 when a request triggers multiple query loads. Compare against baseline for **the same route and traffic mix**; a sudden jump from 0.02 to 1.2 points to N+1 queries, a cold set, or retry amplification. Show N/A during low traffic instead of dividing by near-zero denominators.

### 12.11. Watch Counter Resets and Measurement Windows

Pod/Redis counters reset on restarts. Apply `rate()`/`increase()` before summing across instances; never subtract raw aggregated counters across rollouts and mistake resets for miss spikes. Over 1-minute windows with sparse samples, estimated p99 fluctuates heavily; provide 5m/30m views alongside traffic volume so operators can judge statistical confidence.

### 12.12. Bucket-Threshold Alerting

For an SLO like "99% of API requests finish within 150 ms", measure the **SLI below latency threshold** directly from cumulative histogram bucket `le="0.15"` if present, rather than estimating p99 and deriving availability from it. Match bucket boundary, denominator counter scope/route, and approved SLO request exclusions.

## 13. Trace Waterfalls: Finding Latency in L1, Redis, Loaders, or Fanout

Metrics tell you "how much and when"; tracing tells you "**what exact steps one request executed**". When API p99 jumps from 40 ms to 300 ms, the overview dashboard should link directly from the p99 panel to exemplar traces, not just CPU graphs.

### 13.1. Illustrative Request Trace

~~~text
HTTP GET /api/products/{id}              145 ms
  |- authorize scope                       3 ms
  |- cache L1 GET product_card             0.2 ms -> MISS
  |- cache L2 GET product_card            10 ms   -> MISS
  |- source loader product_card           113 ms
  |    |- hikari pool wait                 35 ms
  |    |- SQL SELECT product_card          72 ms
  |    |- mapping/validation                6 ms
  |- cache L2 SET                           8 ms
  |- cache L1 PUT                           0.2 ms
  |- JSON serialize / response              10.6 ms
~~~

This is a **hypothetical** trace; span durations may overlap when async/parallel and should not be summed blindly. The key insight is spotting 35 ms of pool wait + 72 ms of DB execution rather than blaming the 10 ms Redis GET just because the cache missed.

### 13.2. Essential Span Attributes with Controlled Cardinality

~~~text
cache.region = product_card
cache.tier = l1 | l2
cache.operation = get | put | invalidate
cache.outcome = hit | miss | error | rejected_stale
cache.policy_version = v4
cache.source_revision_class = current | behind | unknown
cache.fallback = allowed_source | allowed_stale | safe_error
db.query.class = product_card_by_id
service.route = /api/products/{id}
~~~

Never record raw cache keys, product IDs, SQL bind values, private responses, tokens, or full user identifiers in spans. If key correlation is truly required for forensics, use safe fingerprints inside **sampled, access-controlled traces**, never metric labels.

### 13.3. Trace Links Between Invalidation and Reads

Domain event consumers can attach trace context or a dedicated event correlation ID from the DB outbox relay through Redis DEL to local L1 invalidation. A stale read after an event leaves a traceable trail:

~~~text
ProductChanged rev23 committed
  -> event published
  -> Redis invalidated
  -> pod-A applied L1 event

Read on pod-B:
  L1 hit rev22
  pod-B event consumer was disconnected
~~~

This reveals **invalidation propagation/reconciliation lag**, which Redis `keyspace_hits` could never expose.

### 13.4. Sampling and Tail-Based Traces

Tracing every request at high RPS is too expensive; ultra-fast cache hits generate millions of low-value spans. Strategies include:

- Head-sample a small fraction of normal traffic.
- Tail-sample errors, high-latency requests, and `rejected_stale`/scope mismatches.
- Keep correlation for batch source loaders or Redis timeouts during investigations.
- Redact sensitive attributes and enforce bounded retention.

If tail samplers miss partial spans or collector overload drops traces, the dashboard must display **trace sampling/ingest health**; an absent trace does not mean the request never ran.

### 13.5. Never Average Per-Request Spans as a Substitute for p99

Sampled traces carry selection bias, spans overlap, and one request can run 20 entity lookups with one batch source call. Full-population histogram metrics remain essential for p95/p99 alerts, while traces handle root-cause drill-down. They complement rather than replace one another.

## 14. Observing Correctness: Freshness, Scope, Invalidation, and Negative Caching

A cache dashboard requires a **correctness lane** independent of latency. Caffeine and Redis only know whether a key/value exists; neither knows whether business rules still permit serving it.

### 14.1. Validation Metadata

A cache snapshot can carry:

~~~json
{
  "schemaVersion": 5,
  "value": {
    "productId": "P123",
    "name": "SSD Drive 1 TB",
    "displayPriceMinor": 1250000
  },
  "scopeFingerprint": "public:t42:vi:VND:retail",
  "sourceRevision": 23,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:20Z"
}
~~~

This is an illustrative schema, not a mandatory wire format. At serve time, check:

1. Is `schemaVersion` supported?
2. Does `scopeFingerprint` match the request's tenant/visibility/currency/locale?
3. Is `now < freshUntil` before serving as fresh?
4. If a minimum revision floor is required, is `sourceRevision >= revisionFloor`?
5. For query-result ID lists, are membership, ordering, and count still within policy?

If validation fails, increment `cache_freshness_violation_total` or `cache_scope_mismatch_total` and **do not serve the invalid entry**. Never just emit a metric while returning the bad payload anyway.

### 14.2. Distinguish "Stale Served" from "Stale Rejected"

~~~text
Stale rejected:
  value is past freshUntil; service blocks it and runs bounded requery/error.

Stale grace served:
  value is past freshUntil yet within approved grace window,
  source failed, and endpoint policy allows serving.

Unapproved stale served:
  value exceeds policy deadline or violates scope/permissions;
  must count as a correctness violation/incident.
~~~

The dashboard must keep all three separate. Rising `stale_grace_total` during an upstream outage can be valid graceful degradation, whereas rising `freshness_violation_total` on checkout or authorization paths is an active failure.

### 14.3. Authoritative Synthetic Probes

Using a small set of **non-sensitive team-managed fixtures**:

~~~text
probe product P123 revision 10:
  API should display name, currency, scope of revision 10.

writer commits revision 11:
  record commit/event timestamp.

probe until every configured cache tier converges:
  L1 pod A/B/C, Redis L2, CDN PoP 1/2.

assert:
  no stale beyond permitted budget,
  no cross-tenant response,
  correct sorting/membership if predicate affected.
~~~

Keep fixture counts small and probe rates strictly bounded; never probe real user keys or send unauthorized "poisoning probes" onto production routes.

### 14.4. Low Invalidation Lag Does Not Guarantee Correctness

`event_commit_to_l1_apply_seconds = 20ms` only confirms a pod applied an event per your measurement rule. If an event was dropped or dependency mapping omitted a query page, keys stay stale until TTL expires. Always combine:

- Event backlog / consumer liveness / replay gaps.
- Source vs cached revision probes.
- Query membership/ordering/count probes, especially when items enter or leave top-N.
- Serve-path scope and authorization checks.

### 14.5. Negative Caching Must Also Be Observed

`SOURCE_NOT_FOUND` comes authoritatively from the source under the right scope; `SOURCE_UNAVAILABLE` is a transient error. Turning a DB timeout into a cached empty/404 response **raises hit ratio** while breaking correctness badly.

Instrument:

~~~text
cache_negative_served_total{region}
cache_negative_inserted_total{region,source_result="not_found"}
cache_negative_rejected_total{region,cause}
source_unavailable_total{source}
query_empty_result_total{region}
~~~

Never put raw exception text in `source_result`; use bounded enums. Distinguish legitimately empty queries from empty responses caused by DB/search-index timeouts, and probe create/delete flows where an empty page should turn non-empty.

## 15. Worked Example: Reading a Dashboard Snapshot Across Three States

Assume a catalog endpoint handles **1,000 eligible logical cache reads/s**, with 1 key per read and 1 loader attempt per successful source load (omitting multi-key calls, retries, and single-flight in this simplified math example). These numbers are **simulated** for learning dashboard interpretation:

| Scenario | L1 Valid Hit | L2 Conditional Valid Hit | Estimated Clean Source Loads/s | Priority Signals |
| --- | ---: | ---: | ---: | --- |
| Steady state | 80% | 90% | 20 | API p99 and stale budget healthy |
| New pod / cold L1 | 10% | 90% | 90 | Redis GETs ↑, moderate DB bump |
| Cold Redis L2 & cold L1 | 10% | 10% | 810 | DB overload risk |
| Redis outage, L1 still 80% hit | 80% | N/A due to L2 errors | Governed by fallback budget; clean formula invalid | Client timeouts, source breaker, safe errors |

### 15.1. Row-by-Row Math

**Steady state:**

\[
1,000(1-0.8)(1-0.9)=20
\]

**Cold L1, warm L2:**

\[
1,000(1-0.1)(1-0.9)=90
\]

**Both L1 and L2 cold:**

\[
1,000(1-0.1)(1-0.1)=810
\]

All three apply only assuming **error-free lookups and one source load per miss**. During a Redis outage, `H_2` is no longer a meaningful clean hit probability across all traffic; inspect **L2 error rate**, **source fallback attempts**, **source shed/errors**, and **API SLIs** instead. Never plug `H_2=0` into the clean formula to predict 200 loads/s when policy actually returns safe errors, uses stale-allowed L1, or trips a breaker.

### 15.2. What If One Request Reads 20 Entity Keys?

On a search endpoint returning 20 products, 1,000 requests/s can trigger up to 20,000 entity lookups/s without batching/L1 hits; a `query_page` hit never guarantees entity cache hits. Actual DB SQL could be:

- 1 ID-page query + 1 batched entity query.
- Many `findById` queries if the resolver suffers N+1.
- Zero SQL queries if both query and entities hit.

Include a **requests → logical lookups → source loads → DB statements funnel panel** so viewers never add or subtract mismatched units.

### 15.3. Analyzing Data Without Blaming the Wrong Tier

If moving from steady state to cold L1 raises DB QPS from 20 to 90 within budget while API latency holds SLO, that is an **acceptable warm-up**. If cold L2 projects 810 loads/s against a 100/s source budget, the dashboard must show **bulkheads shedding/batching/coalescing load** rather than trying to push all 810 calls to the DB.

### 15.4. Do Not Divide Zero-Traffic Samples

A region with 3 requests and 2 hits over 5 minutes has a 66.7% hit ratio, which means something totally different from 1,000,000 requests at 66.7%. Always render **sample volume** beside ratios, and display N/A or a confidence indicator under low traffic rather than prioritizing incidents from tiny denominators.

## 16. Case Study: Rolling Restart Makes Caffeine L1 Cold While Redis Stays Warm

A team rolls out a new version of catalog-api across 8 pods using a rolling restart. The shared Redis cache **retains its hot keys**. Operators need to confirm how cold L1 affects users and the DB.

### 16.1. Illustrative 10-Minute Timeline

Hypothetical conditional numbers around 1,000 logical reads/s, not real production metrics:

| Time | L1 Hit | L2 Hit on L1 Misses | Est. Source Load/s | API p99 | Explanation |
| --- | ---: | ---: | ---: | ---: | --- |
| Pre-deploy | 80% | 90% | 20 | 90 ms | Baseline |
| +1 min | 30% | 90% | 70 | 135 ms | New pods reading Redis heavily |
| +3 min | 55% | 90% | 45 | 115 ms | Caffeine warming up |
| +5 min | 70% | 90% | 30 | 100 ms | Most hot keys back in L1 |
| +10 min | 80% | 90% | 20 | 90 ms | Warm-up exit criteria met |

### 16.2. Expected Cold / Warm-up Dashboard Behavior

~~~text
Deployment marker: 10:00:00
New pods starting: 10:00–10:04
L1 hit: dips then recovers
L2 conditional hit: ~90% mostly stable
Redis GET QPS: peaks during L1 miss period
DB load: small temporary bump, within source budget
API p99: rises yet stays inside approved deployment SLO
Stale/scope violations: zero
~~~

If the whole fleet's L1 hit drops to 0% simultaneously even though rollout is rolling in small batches, inspect metric tags and aggregation; **counter resets, scrape gaps, or a cache-key namespace change** may be responsible rather than pod restarts alone.

### 16.3. Appropriate Decisions

When source budgets have room and p99 stays within threshold, let the cache **warm naturally on demand**. Prewarming all 500,000 products is usually counterproductive—pushing cold keys into cache evicts hot keys and raises DB load.

If the spike gets too steep:

- Slow rollout concurrency or increase delays between batches.
- Rate-limit/prewarm a bounded **hot working set**.
- Check live Redis L2 hit rate; if high, do not purge Redis to "clean up".
- Apply local single-flight on hot keys and cache-aware load shedding if needed.
- Prevent pod readiness from taking 100% traffic before core dependencies stabilize, without blocking readiness indefinitely behind prewarm gates.

### 16.4. Signals Indicating More Than Cold L1

- L2 hit also plummets → possible key-version change, Redis flush, or shared eviction.
- Redis errors climb → dependency outage, not clean misses.
- DB p99 rises without query-count growth → source I/O, lock, or pool problem.
- `freshness_violation_total` rises → warm-up is loading stale snapshots.
- Query key cardinality surges → new feature/filter or broken admission policy.

### 16.5. Multi-Signal Exit Criteria

Illustrative exit rule:

~~~text
For at least 10 consecutive minutes:
    L1 hit within 5 percentage points of comparable baseline
    L2 healthy and source load/s below capacity threshold
    API p99 within deployment allowance
    no extra error-budget burn
    zero scope/freshness violations
~~~

"Within 5 percentage points" is purely an example here; low-volume or volatile regions need tailored thresholds and traffic floors. Dashboard mode is not an automated machine state alone—interpret it alongside deploy annotations and workload shifts.

## 17. Case Study: Redis Outage, DB Fallback, and Cache Stampede Risk

A Redis network issue pushes L2 GET timeouts up while most pods still hold warm Caffeine hot sets. Operators checking only API p95 in the first minute may think everything is fine; as L1 entries expire or rolling restarts hit, thousands of requests fall back at once.

### 17.1. Hypothetical Timeline

| Time | Redis Client | Caffeine L1 | Source DB | API | Interpretation |
| --- | --- | --- | --- | --- | --- |
| T0 (normal) | L2 errors ~0 | L1 hit 80% | 20 loads/s | p99 90 ms | Baseline |
| T+10s | L2 timeouts climb | L1 hit still 80% | Bounded fallback begins | p99 ticks up | L1 masks partial failure |
| T+1m | 95% L2 lookups error | L1 drops to 70% from TTL | DB in-flight climbs | p99 & errors climb | Fallback storm risk |
| T+2m | Redis still failing | Some pods restart, cold L1 | Pool near limit | 503/safe errors rise | Source bulkhead protects DB |
| T+5m | Redis reconnects/healthy | L1 gradually re-warms | DB QPS drops | SLO begins recovering | Watch stale/regression post-failover |

These figures are **simulated**; fallback policies define which endpoints allow stale grace, which return safe errors, and which may hit the source directly. Never assume every request queries the DB.

### 17.2. Synchronizing the Incident Timeline

~~~mermaid
flowchart TD
    E["Redis client timeouts rise"] --> L{"Is Caffeine L1 still hot enough?"}
    L -->|Yes| H["Initial user impact may stay low"]
    L -->|No| F["Fallback requests surge"]
    H --> X["L1 TTL expirations / pod restarts hit"]
    X --> F
    F --> B{"Source bulkhead below limit?"}
    B -->|Yes| S["Bounded DB load / permitted grace"]
    B -->|No| D["Shed load / safe error"]
    S --> R["Redis recovery + guarded warm-up"]
    D --> R
~~~

Focus on `cache_fallback_total`, Redis client `error` counts, DB pool pending threads, single-flight waiters, and API SLIs together to expose the **cascading effect**, rather than staring at a lone "Redis down" box.

### 17.3. Post-Recovery Checks After Redis Returns

- Redis node `role`, replication lag/offset, and failover timestamps.
- Whether client reconnects, GET p95/p99, and error counts actually dropped.
- Whether L1 pods still retain stale entries missed during disconnected invalidation fanout.
- Whether `cache_version_regression_total` or source revision gaps appeared after failover.
- Whether source loader QPS falls as L2 warms, or stays elevated because a circuit breaker hasn't reset.
- Whether transient source timeouts left bogus negative-cache entries behind.

Never close an incident as soon as `redis_up=1` reappears: apps can keep failing on exhausted connection pools, stale cached state, or warm-up storms.

### 17.4. Initial Response Runbook

1. Assess affected routes/regions and user impact via API good-request SLIs, not Redis health alone.
2. Inspect L1 hits and L2 errors over the **exact same window**.
3. Protect DB/source with bounded fallbacks, concurrency caps, deadlines, and retry budgets; avoid `catch RedisException → unlimited DB query`.
4. Serve stale grace strictly on policy-approved endpoints with retained snapshots and hard deadlines.
5. For checkout prices, stock, and permissions, verify authoritative sources or return safe errors—never trade correctness for unbounded availability.
6. Upon Redis recovery, throttle warm-up bursts, verify revisions/freshness, and restore full traffic only once guards stay green.

### 17.5. What Triggers an Alert?

Page on-call when Redis errors climb **alongside** SLO burn, source capacity danger, or loss of safe fallbacks. Send a lower-severity warning if Redis errors are elevated while L1 masks the outage so the issue gets fixed before a rolling restart hits. **Correctness violations** always use an independent fast path without waiting for HTTP errors.

### 17.6. Distinguish Cold Redis from Unreachable Redis

~~~text
L2 MISS:
  Redis answered that the key does not exist; client request succeeded.
  Source loader may run within budget.

L2 UNAVAILABLE:
  Request hit timeout/network/auth/connection failure.
  Key existence is unknown.
  Do not record MISS/NOT_FOUND or compute normal hit ratio from this.
~~~

If a dashboard merges both into "cache miss", operators will mistake a Redis outage for an **unusually cold cache** and might even trigger prewarming while Redis is unreachable, making the incident worse.

## 18. Alert Design: SLOs, Source Pressure, and Correctness Over Dozens of Hit-Ratio Thresholds

Dashboards show dozens of diagnostic panels; alerts should only **wake someone up** when actionable impact threatens objectives. A short hit-ratio dip rarely justifies paging.

### 18.1. Three-Tier Signal Classification

| Tier | Examples | Action |
| --- | --- | --- |
| **Page / urgent** | Fast API SLO burn, cross-tenant scope mismatch, freshness hard-deadline breach on sensitive endpoints, DB pool exhaustion during Redis outage | Immediate on-call response, runbook containment |
| **Ticket / working hours** | Gradual L2 eviction pressure, Caffeine hit dip from long-tail queries, shrinking Redis memory headroom | Tune capacity/TTL/admission using evidence |
| **Informational annotation** | Rolling deploy, expected Caffeine cold start, key schema bump, planned warmup | Correlation context only, not an alarm |

### 18.2. Context-Aware Hit Ratio Alerts

Any "low hit ratio" rule should require:

~~~text
region = product_card
eligible lookups/s >= traffic floor
no expected deploy/warmup-only explanation
deviation from comparable baseline > allowed band
AND user latency/source load impacted or forecast source pressure
FOR sustained window with hysteresis
~~~

Never enforce a single 80% floor across high-cardinality `query_page` and hot `category_label`; their baselines and miss costs differ completely.

### 18.3. Multi-Window SLO Burn

Where an API defines an **error budget** against an SLO, track burn rates over **short and long windows** to catch sudden severe outages without paging on slow harmless noise:

\[
\mathrm{ErrorBudgetBurnRate} =
\frac{\mathrm{ObservedBadRequestFraction}}
{1-\mathrm{TargetSLI}}
\]

Suppose target availability is 99.9% and bad fraction is 1% over the measured cohort/window:

\[
\mathrm{BurnRate}=\frac{0.01}{0.001}=10
\]

This means the budget is burning at **10x the steady-pace allocation** over that window, not the exact remaining minutes. Define valid requests, error classification, sample coverage, and windows clearly—never use Redis hit ratio as an API SLO numerator.

### 18.4. Source Protection Alerts

Thresholds on **source active concurrency** require knowing pool max, timeouts, queue depth, DB CPU, and query latency:

~~~text
if source_load_inflight > approved_budget
   AND db_pool_pending_threads > 0
   AND API SLO burn increasing:
    page on-call: source overloaded during cache degradation

if Redis errors rise but source & API still healthy:
    warning: dependency degraded, check L1 expiry/rollout risk
~~~

Never automate `FLUSHALL` or full-fleet pod restarts for "self-healing", as wiping the hot set destroys resilience. Control actions belong in reviewed runbooks with clear rollback paths.

### 18.5. Cold Mode Must Never Silence Correctness Alerts

`cache_scope_mismatch_total > 0`, cached authorizations still granting access after revocation, or source revision regressions violating hard contracts demand **independent investigation** regardless of deploy warm-up windows. Never suppress them automatically during change windows.

### 18.6. No-Data and Telemetry Outage Alerts

If `/actuator/prometheus` stops scraping or the Redis exporter dies, panels go blank instead of dropping to clean zero. Monitor scrape target `up`, sample freshness, expected-series presence, and collector backpressure. A dashboard showing all zeros because an exporter crashed is **not a healthy system**.

## 19. Dashboard as Code: From Instrumentation Config to Versioned Panels

Operational dashboards should not be hand-crafted snowflake edits known to one person. Keep **metric schemas, queries, panel layouts, alert rules, baselines, and runbooks** versioned and reviewed. No single repository tool is mandated here—the principle is **reproducibility and verification**.

### 19.1. Spring Boot Actuator/Micrometer: Illustrative Configuration

With Actuator, Micrometer registry, and Prometheus exporter dependencies present, baseline configuration may start as:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  metrics:
    tags:
      application: "catalog-api"
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

**Version note:** verify exact property names, metric names, default URI labels, and histogram support for your Spring Boot and Micrometer versions. Restrict access to `/actuator/prometheus` via network/auth policies rather than exposing infrastructure tags publicly.

Enabling this config **does not automatically generate** `cache_access_total`, `cache_freshness_violation_total`, or `cache_invalidation_lag_seconds_bucket`; those require explicit application instrumentation.

### 19.2. Establish the Metric Contract Before Building Panels

~~~yaml
cacheMetricContract:
  access:
    name: cache_access_total
    type: counter
    labels: [region, tier, result]
    resultValues: [hit, miss, error, rejected_stale]
    invariant: "one outcome per logical lookup at that tier"
  source:
    name: cache_loader_total
    type: counter
    labels: [region, source, result]
  age:
    name: cache_source_age_seconds
    type: histogram
    labels: [region, serve_class]
  correctness:
    name: cache_scope_mismatch_total
    type: counter
    labels: [region]
~~~

This is an **illustrative YAML contract**, not an executable Prometheus or Spring config file. It aligns developers, metric instrumentation, and dashboards on shared names, labels, and invariants. Any new `result` enum or semantic shift must be reviewed and versioned so dashboards never blend incompatible series.

### 19.3. Recording Rules for Frequent Queries

Illustrative Prometheus recording rules matching the contract:

~~~yaml
groups:
  - name: catalog-cache-observability
    interval: 30s
    rules:
      - record: catalog:cache_l1_valid_hit_ratio:rate5m
        expr: |
          sum by (region) (
            rate(cache_access_total{tier="l1",result="hit"}[5m])
          )
          /
          sum by (region) (
            rate(cache_access_total{tier="l1"}[5m])
          )

      - record: catalog:cache_l2_error_rate:rate5m
        expr: |
          sum by (region) (
            rate(cache_access_total{tier="l2",result="error"}[5m])
          )
          /
          sum by (region) (
            rate(cache_access_total{tier="l2"}[5m])
          )

      - record: catalog:cache_source_loads:rate5m
        expr: |
          sum by (region) (
            rate(cache_loader_total[5m])
          )
~~~

In production, include `environment`/`service` isolation if multiple services share one Prometheus; the snippets above are intentionally concise and **valid only on an already properly scoped dataset**. Preserve or filter on `service` explicitly when present so ratios never mix multiple services.

### 19.4. Versioning Dashboards and Thresholds

A dashboard spec should state:

~~~text
dashboardId: caching-overview-v3
owner: Platform / Catalog
metricContractVersion: 2
dataSources: Prometheus, traces, Redis exporter, DB metrics
panels:
  - api_sli
  - l1_hit_by_region
  - l2_conditional_hit_by_region
  - l2_error_rate
  - source_load_by_region
  - api_p99_and_db_pool
  - source_age_p99
  - invalidation_lag_p99
  - cache_scope_mismatch
links:
  - cold-warmup
  - incident-triage
  - cache-runbook
changeAnnotations:
  - deploy
  - cache-namespace-bump
  - cache-purge
  - redis-failover
~~~

This is an **architectural specification**, not directly importable Grafana JSON. Implement dashboard-as-code using provisioning, Terraform, Grafana API, or your team's chosen tooling, and verify every query in a test environment.

### 19.5. Access Control and Retention Checks

- Prometheus, Grafana, and tracing UIs must not expose Redis endpoints, secrets, or private user payloads to unauthorized viewers.
- Bound retention on high-resolution traces to control storage costs.
- Retain low-cardinality metrics longer for trend baselines while restricting forensic request details to authorized systems.
- Store datasource credentials in a secret manager rather than hardcoding them in dashboards.
- Redact tenant IDs, raw URLs/tokens, and user data when capturing shared screenshots or incident reports.

### 19.6. Quality Checklist for Every Panel

Before merging dashboard updates, reviewers should check:

1. **Metrics actually exist** in live exposition with matching label schemas.
2. Queries handle scrape gaps, counter resets, and low traffic gracefully.
3. p95/p99 queries aggregate histogram buckets rather than averaging per-pod percentiles.
4. Hit-ratio numerators and denominators share identical region, tier, and scope filters.
5. Traffic volume appears beside percentages, and error/timeout rates appear separately.
6. Time ranges, baselines, deploy/incident annotations, and drill-down links are wired up.
7. Correctness and freshness panels stay prominently on the overview page.
8. Dashboards leak no sensitive data via labels or URL variables.
9. Alerts link to owners and runbooks without paging during normal warm-ups.
10. Fault injection produces the expected movement on the right panels.

## 20. Verifying Dashboards Through Controlled Fault Injection

A dashboard earns trust only after the team **deliberately induces known failure conditions** and verifies that panels and alerts respond accurately. Run tests in staging/lab environments on synthetic fixtures; never break production Redis or source systems without formal authorization and a change plan.

### 20.1. Test A — Normal Warm Cache

~~~text
Given:
  1,000 logical cache reads/s on catalog fixture, 1 key/request.
  Caffeine L1 holds the hot set; Redis L2 is warm.
When:
  Run workload for 10–20 minutes.
Then:
  L1 valid hit holds steady around fixture baseline.
  L2 conditional hit has sufficient sample volume and stays steady.
  DB/source loader attempts stay below source budget.
  p95/p99/GC/Redis errors stay within SLO; zero correctness violations.
~~~

Verify traffic, counter, latency, and source panels together—never mark a test passed just because L1 hit hit 90%.

### 20.2. Test B — Rolling Restart, Only L1 Cold

~~~text
Given:
  Redis L2 holds hot keys.
When:
  Restart one test pod via rolling deployment.
Then:
  Restarted pod's L1 hit drops then recovers.
  Redis L2 lookups/s rise while L2 hit stays high.
  DB QPS does not climb proportionally to all L1 misses.
  Deploy annotation appears at the exact timestamp.
~~~

If panels only show fleet averages, verify pod drill-down exposes the individual cold pod.

### 20.3. Test C — Shared Redis Cold While Connectivity Is Healthy

~~~text
Given:
  Test-only Redis keys inside a dedicated namespace.
When:
  Bump cache-key schema version or expire the test namespace.
Then:
  L2 MISS rises (not ERROR).
  Source loads/s and DB QPS climb within bounded limits.
  Warm-up progress and exit criteria become visible.
~~~

Never run `FLUSHALL` on a shared Redis instance; versioned test namespaces are safer and reproducible.

### 20.4. Test D — Redis Timeout / Network Unavailable

~~~text
Given:
  product_card region with fault-injected test connection.
When:
  Trigger controlled Redis GET timeouts.
Then:
  L2 result=error climbs; result=miss does NOT inflate artificially.
  cache_fallback_total{cause="redis_timeout"} climbs.
  Source loader concurrency stays capped; safe errors/grace match policy.
  API p99/error SLIs reflect actual user impact.
~~~

Run this both with Caffeine hot and Caffeine cold to observe **L1 masking the outage early** before fallback pressure spikes later.

### 20.5. Test E — Synchronized TTL Causing Periodic Waves

~~~text
At T0:
  Preload a test batch of hot keys sharing a short TTL.
At T0+TTL:
  Send the same hot workload.
Expected:
  Distinct miss burst, Redis expired_keys ↑,
  source loader concurrency and coalescing visibly engage.
After fix:
  TTL jitter within the freshness budget smooths out the burst.
~~~

Dashboard resolution must be fine enough to capture seconds-long waves rather than smoothing them away in 15-minute averages.

### 20.6. Test F — Redis Memory-Pressure Eviction

~~~text
Use isolated Redis with bounded maxmemory and test data.
Cause keys to be evicted according to configured policy.
Expected:
  evicted_keys ↑ (distinct from expired_keys).
  Redis memory pressure chart and L2 misses move together.
  Redis keyspace hit ratio is not misrepresented as app-specific.
~~~

Under `noeviction`, Redis rejects writes instead of evicting; verify that appears under **write error rate** and warm-up behavior rather than expecting `evicted_keys ↑`.

### 20.7. Test G — Local Caffeine Capacity Eviction

~~~text
Caffeine maximumSize=100, fixture hot/cold IDs exceed capacity.
Expected:
  estimatedSize remains bounded; hit ratio varies with skew.
  eviction counters show capacity pressure.
  DB/source impact depends on Redis L2 hits.
~~~

Do not assert strict victim-eviction ordering unless contracted; simply verify Caffeine capacity eviction separates cleanly from TTL expiration.

### 20.8. Test H — Redis Recovery / Failover and Revision Regression

~~~text
Simulate test Redis failover or revert a test cache value
to an older sourceRevision while DB fixture remains newer.
Expected:
  client reconnect/role change annotated,
  cache_version_regression_total / rejected_stale increase if guarded,
  no incorrect response served beyond source contract.
~~~

If no guard exists yet, log it as a design gap in your dashboard/ADR; `redis_up=1` alone never proves data monotonicity.

### 20.9. Test I — Invalidation Event Delayed/Lost on One Pod

~~~text
Given:
  Source commits product revision42; outbox emits event.
When:
  Pod-B's event consumer is disconnected in lab.
Then:
  invalidation lag/replay gap or listener-untrusted metric rises.
  Pod-B revalidates/clears L1 per policy upon reconnect.
  correctness probe flags stale scope/version while unmitigated.
~~~

Redis DEL does not purge local Caffeine automatically, and a single shared consumer group does not broadcast to every pod; measure delivery against actual topology.

### 20.10. Test J — Stale-Fill Race After Invalidation

~~~text
1. Loader A reads source revision20 and pauses before cache.put.
2. Writer commits revision21; invalidation applies.
3. Resume A to attempt publishing revision20.
4. Expect stale-fill guard to reject it, or readers to see new generation.
5. Dashboard accurately records rejected publish/revision regression.
~~~

Use barriers/latches for deterministic concurrency rather than sleeps, testing both L1 and L2 if they have separate put paths.

### 20.11. Test K — DB Source Timeout Never Cached as Negative Result

~~~text
Source returns UNAVAILABLE when queried for P999.
App must not count this as source NOT_FOUND or cache EMPTY.
Expected:
  source_unavailable_total ↑
  cache_negative_inserted_total does not rise
  fallback/safe error matches endpoint policy
~~~

If the DB recovers yet the API continues returning cached 404s, that is a correctness incident—even if hit ratio rises deceptively.

### 20.12. Test L — Wrong Query Membership/Order Despite High Entity Cache Hit

~~~text
Cached top-20 IDs include P101..P120 sorted by price.
Writer decreases price of P999, previously outside top-20.
Correct query now requires P999 in page.
Expected:
  query membership probe detects mismatch until invalidation,
  query region invalidated/rebuilt under business deadline.
  Entity cache hit ratio alone is not a PASS criterion.
~~~

This test verifies that the dashboard measures **business correctness**, not merely Caffeine/Redis lookup speed.

### 20.13. Test M — Duplicate Requests and Source Single-Flight

~~~text
100 concurrent requests ask for same hot product when L1/L2 miss.
Expected:
  source loader invocations bounded by coordinator policy.
  cache_singleflight_wait_total increases when coalescing.
  source active concurrency and API p99 visible.
~~~

Across 8 pods, local `@Cacheable(sync=true)` does not create a distributed lock; verify the cluster-wide source budget rather than a single JVM.

### 20.14. Test N — Prometheus Scrape Gap and Counter Reset

~~~text
Restart a test pod or temporarily disable a test scrape target.
Expected:
  up/sample freshness warns on no-data.
  rate() over counters handles reset within supported window.
  Dashboard does not display a false "0 errors, all healthy".
  Low-traffic hit ratio may be N/A, not fabricated 100%.
~~~

This tests **dashboard reliability**, not cache implementation.

### 20.15. Test O — Proper Histogram p99 Aggregation

~~~text
Pod A processes many fast requests.
Pod B processes fewer but very slow requests.
Compare:
  WRONG: average of per-pod p99.
  CORRECT: sum histogram bucket rates by le then
           histogram_quantile(0.99, aggregate).
~~~

Without histogram buckets, never approximate a "fleet p99" by averaging simple timer stats.

### 20.16. Test P — Cardinality Explosion and PII Leak in Labels

~~~text
Simulate 10,000 distinct product IDs and many query strings.
Expected:
  Metrics label sets remain bounded by region/route/status.
  Raw productId, email, Authorization token do not appear.
  Traces preserve only sampled/redacted safe fingerprints.
~~~

A dashboard backing 10 million time series creates its own observability outage even while the cache stays healthy.

### 20.17. Test Q — CDN Cache and Browser Cache

~~~text
Public content response is cached at CDN and browser.
Origin source revision changes and CDN target purge is executed.
Expected:
  CDN PoP hit/miss/age reflects propagation by region.
  Browser may retain older response until its own HTTP rules expire.
  Synthetic probe distinguishes edge HIT from browser local hit.
~~~

CDN purge acceptance never guarantees browsers invalidated their local copies.

### 20.18. Final Pass Criteria for the Test Suite

The dashboard test suite passes only when **an injected fault shows up clearly across three levels**:

1. **User-facing SLI:** API latency/errors/correctness reflect the fault.
2. **Layer-specific metrics:** L1, L2, source, events, and HTTP cache stay distinct.
3. **Operator decision:** panels and runbooks pinpoint the right cause and verify safe mitigation.

Watching a single counter tick up is insufficient unless it tells operators **what to do and what not to do**.

## 21. Capstone Lab: Building Three Dashboards for One Cache Region

### 21.1. Scenario

You own observability for a Spring Boot `catalog-api` service featuring:

- 8 application pods, each with Caffeine L1.
- Shared Redis L2, plus CDN caching on select public routes.
- PostgreSQL as the source of truth and a search index serving query pages.
- Domain events via outbox updating entity and query caches.
- `product_card`: each read typically resolves one entity key.
- `query_page`: one read returns ordered IDs and may resolve 20 ProductCards.
- 1,000 eligible product-card reads/s at peak, skewed toward hot IDs.
- Business freshness window for public ProductCards is 20 seconds from source snapshot; permissions and checkout must use authoritative source checks/transactions per policy.

Your lab goal is to build **three steady/cold/incident dashboards** backed by one shared instrumentation contract, rather than unrelated charts that cannot be cross-referenced.

### Task A — Define the Metric Contract

Document the contract for:

~~~text
cache_access_total{region,tier,result}
cache_operation_duration_seconds{region,tier,operation}
cache_loader_total{region,source,result}
cache_loader_duration_seconds{region,source}
cache_invalidation_lag_seconds{region}
cache_source_age_seconds{region,serve_class}
cache_freshness_violation_total{region}
cache_scope_mismatch_total{region}
cache_fallback_total{region,cause,result}
cache_singleflight_wait_total{region}
~~~

For each metric, specify: **Counter/Timer/Gauge/Histogram type, unit, increment point, allowed label values, when NOT to increment, and a test case**. Ensure a single lookup never records two outcomes.

### Task B — Instrument a ProductCard Cache Adapter

Given:

~~~java
interface ProductCardCache {
    CacheReadResult<ProductCardSnapshot> get(ProductCardKey key);
    void put(ProductCardKey key, ProductCardSnapshot snapshot);
    void invalidate(ProductCardKey key);
}
~~~

`ProductCardKey`, `ProductCardSnapshot`, and `CacheReadResult` are placeholder types. Implement:

1. Caffeine L1 stats with `recordStats()` or Spring-managed equivalent.
2. Redis L2 GET/SET timers and typed HIT/MISS/ERROR results.
3. Serve-time freshness validation rejecting when `now >= freshUntil`.
4. Zero user/product IDs in metric labels; use region/tier/result only.
5. Source loader timer/count and batch size (for query-page resolvers).
6. Invalidation reason/domain event lag and publish version guards.

PASS criteria: accurate API responses, zero double-counted outcome counters, PII-free spans, and clean Prometheus scraping.

### Task C — Build the Landing Page

Use layout:

~~~text
Rows:
  1. API SLO / p95 / p99 / error rate
  2. L1 hit; L2 conditional hit; source loads/s
  3. Redis GET p99/error; Caffeine size/eviction; DB QPS/pool
  4. Freshness violations; scope mismatches; invalidation lag
  5. Deploy/cache purge/Redis failover annotations
Links:
  steady-state, cold-warmup, incident-resilience, runbook
~~~

Configure `$service`, `$region`, `$env`, `$window`, and optional `$pod` variables; never allow raw query filters in dashboard variables.

### Task D — Build the Steady-State Dashboard

Under 1,000 reads/s, 80% L1 hit, and 90% conditional L2 hit, verify:

\[
Q_{\mathrm{source}}\approx1,000(0.2)(0.1)=20/s
\]

Plot:

- L1 and L2 hit ratios **with sample volume**.
- API p99 and source loader p99.
- Redis memory/eviction/connection health.
- DB QPS/source in-flight.
- `freshUntil` violations, mismatches, and event lag.

Then change the query mix so `query_page` receives many one-off filters; explain why falling hit ratio is not necessarily an incident while source cost/latency may climb.

### Task E — Build the Cold-Start Dashboard

Execute two distinct scenarios:

**E1 — Cold L1, Warm Redis:**

~~~text
Roll one test pod.
Expected:
  new pod L1 miss ↑
  L2 valid hit stays high
  source loads increase modestly
  p99 returns to baseline as pod warms
~~~

**E2 — Cold L1 + Cold Redis Namespace:**

~~~text
Use versioned test cache keys; do not flush shared Redis.
Expected:
  L1 and L2 misses ↑
  source loader attempts/inflight ↑
  DB QPS limited by bulkhead
  gradual cache admission/recovery
~~~

Measure **time to warm** using SLO/source-concurrency exit criteria rather than max key counts. Explain the difference between "keys loaded" and "hot requests hitting".

### Task F — Build the Incident Dashboard

Inject controlled Redis timeouts:

~~~text
cache_access_total{tier=l2,result=error} increases
cache_fallback_total{cause=redis_timeout} increases
DB source active concurrency bounded
API good requests / safe errors visible
stale-grace served only on allowed public endpoints
correctness violations remain zero
~~~

Also test DB source timeouts, event consumer disconnects, and Redis failovers in the lab. Add a **triage matrix** panel distinguishing cold L1, Redis miss/eviction, Redis unavailable, slow DB, invalidation lag, and source data mismatches.

### Task G — Write PromQL and Verify Histograms

Author at least:

1. L1 valid hit ratio by region.
2. L2 conditional hit ratio by region with volume.
3. L2 lookup error rate.
4. Source load attempts/s.
5. API p99 and loader p95 from **histogram buckets**.
6. 15-minute freshness violation count.
7. Redis eviction rate (matching your actual exporter).
8. Invalidation lag p99 (when buckets are enabled).

Test across two pods with unequal traffic; **never average per-pod p99**. If histogram buckets are absent, report missing instrumentation instead of fabricating p99.

### Task H — Evaluate Alert Thresholds and Low-Traffic Regions

Write alerts for:

- API availability/latency SLO burn.
- Redis L2 errors above baseline, split into page vs warn by user/source impact.
- Source concurrency exceeding budget during cache degradation.
- Invalidation backlog / liveness violations.
- Hard freshness deadline / scope mismatches.
- Scrape target no-data.

Test a region receiving only 2–3 lookups in 5 minutes; hit-ratio alerts must not page on a single miss. Conversely, even one scope mismatch on a sensitive endpoint must trigger investigation.

### Task I — Verify Results and Write an ADR

Expected deliverables:

~~~text
Dashboard IDs and owners:
  caching-overview-v1
  caching-steady-v1
  caching-cold-v1
  caching-incident-v1

Metric contract:
  names, labels, units, per-tier semantics, histogram schema

SLO:
  API good requests and freshness/correctness invariants

State recognition:
  normal baseline, cold trigger/exit, degraded classification

Source protection:
  bulkhead/deadline/retry budget and stampede detection

Evidence:
  screenshots from controlled tests, matching PromQL,
  expected vs actual values and fault timelines

Security:
  no raw keys/PII in metric labels, secure access to traces

Runbook:
  safe bypass/purge/rollback and measurable recovery criteria
~~~

To pass, learners must explain not only **which panels belong**, but **when panels mislead decisions**: confusing L2 miss with error, wrong hit-ratio denominators, cold-cache false alarms, counter resets, no-data illusions, invalid averaged p99s, or ignoring stale data.

## 22. Runbook: Moving Safely from Dashboard to Action

A dashboard never replaces a runbook. On-call engineers must know **preconditions for action**, side effects, and recovery criteria. Never expose a one-click "clear all caches" button on an operational dashboard.

### 22.1. First-Minutes Triage

**Step 1 — Are users or correctness impacted?**

Check API good requests, p95/p99, error rates, fresh deadline violations, scope mismatches, and source revision probes. If cross-tenant/security or authorization correctness may be broken, contain per security policy **before** tuning hit ratios.

**Step 2 — When did it start?**

Align incident start with deploys, pod restarts, Redis failovers, DB maintenance, mass invalidations, key-schema bumps, and CDN rule edits. Correlation narrows candidates; verify with traces, counters, and event timelines.

**Step 3 — Is the cache "cold" or "broken"?**

- L1 MISS ↑, L2 HIT high → ordinary cold local L1.
- L1/L2 MISS ↑, errors ~0 → shared cold cache, eviction, or invalidation.
- L2 ERROR ↑ → dependency outage, not clean misses.
- L1 HIT high while scope/freshness fails → correctness incident.

**Step 4 — How heavily is the source affected?**

View actual DB QPS, active source concurrency, pool waiters, query p99, retry budget, and HTTP errors together. If the source is already strained, **do not purge-all or raise retries**.

**Step 5 — Evidence-Backed Conclusion**

Record:

~~~text
What users saw:
When and where:
Which region/tier:
Expected vs actual source age/latency:
Redis/Caffeine/provider status:
DB/source load and pressure:
Relevant deploy/event/failover markers:
Hypotheses and evidence for/against:
Action, owner, rollback, verification:
~~~

### 22.2. Runbook Case: Low Steady-State Hit Ratio While Source Is Healthy

1. Inspect cache eligibility, key cardinality, and traffic mix.
2. Identify regions flooded with one-off query variants that may **not warrant caching**.
3. Inspect Caffeine capacity evictions, Redis expirations/admission, and value sizes.
4. Look for code paths bypassing cache via Spring self-invocation or CacheManager/serializer misconfiguration.
5. Weigh actual miss cost against memory budget; never raise TTL blindly past freshness limits.

When API SLOs stay healthy, DB QPS has headroom, and low hits have a valid cause, it is **not necessarily an incident**—open an optimization ticket instead of paging.

### 22.3. Runbook Case: Cold L1 After a Rolling Deploy

1. Verify deploy annotations and pod uptime.
2. Check Redis L2 conditional hit rate; if Redis is warm, do not purge it.
3. Confirm DB load bump fits inside the source budget; use coalescing or bounded hot-set prewarming if needed.
4. Watch Caffeine size/hit recover and p99 return to baseline.
5. Record warm-up duration post-recovery to tune rollout concurrency and thresholds.

Never block pod readiness indefinitely waiting for the full catalog to warm; hot sets shift and admission policies vary.

### 22.4. Runbook Case: Rising L2 Misses + Redis Evictions

1. Check Redis `used_memory`/`maxmemory` and eviction policy per node/shard.
2. Separate `evicted_keys` (capacity) from `expired_keys` (TTL).
3. Inspect large values / big keys, memory fragmentation, query-cache cardinality, and shared workloads.
4. Tune admission, capacity, or TTL within business rules instead of "flushing to free memory", which makes the source cold.
5. Monitor DB load, p99, and hot-key recovery after adjustments.

Under `noeviction`, write errors rise instead of evictions; inspect SET failures too.

### 22.5. Runbook Case: Redis Unreachable

1. Declare an incident and track client `error`/timeouts without miscounting them as MISSes.
2. Inspect Redis server/nodes/roles/replicas, networking, and connection pools to isolate provider vs client-config issues.
3. Protect source concurrency with bounded retries, circuit breakers, and safe errors.
4. Keep serving valid Caffeine hits that still meet scope and freshness; allow stale grace only on owner-approved endpoints holding retained snapshots.
5. Avoid mass-restarting pods while L1 masks most of the outage.
6. After Redis returns, watch for stale version regressions, negative caches, and invalidation consumer reconnects.
7. Close only once API SLOs, L2 errors, DB load, and correctness all stabilize.

### 22.6. Runbook Case: Stale Data Despite High Cache Hit Ratio

1. Inspect `freshUntil`/source age, source revision, and scope on sampled test fixtures.
2. Check invalidation event lag/backlog, disconnected listeners, and key dependency mappings.
3. Check whether query filter/sort/membership changed rather than entity fields alone.
4. Check L2→L1 TTL resets, Redis failover regressions, and stale-fill races.
5. When correctness contracts break, bypass/purge the **specific region** and revalidate from source instead of waiting out TTL.
6. Add a regression test and alert targeting the root cause.

If a product was hidden or permissions were revoked, **never permit serving stale data** from an emergency fallback branch.

### 22.7. Runbook Case: Dashboard Shows "No Data"

1. Verify Prometheus scrape target `up`, endpoint reachability, and service discovery.
2. Verify Actuator exposure and restricted access rules.
3. Verify real metric names: `cache_access_total` is custom, and histogram `_bucket` requires explicit config.
4. Check whether a deploy renamed labels (e.g., `region` → `cacheName` or `uri` → `route`).
5. Inspect sample cardinality limits, relabeling rules, dropped metrics, and Prometheus/collector health.
6. Never interpret no-data as 0 errors or 100% hits; ensure missing-series alerts exist.

### 22.8. Recovery Criteria and Postmortem

A cache incident closes only when:

- User-visible API SLIs/SLOs hold recovered across an adequate window.
- Redis/Caffeine—or policy-approved cache bypass—runs stably.
- DB QPS, concurrency, and pool waits return to safe levels.
- `freshness_violation_total` and `scope_mismatch_total` stop climbing.
- Invalidation backlogs are drained or covered by clear reconciliation.
- Warm-up creates no secondary miss storm, and a rollback plan exists.
- Timeline, confirmed root cause, dashboard gaps, and regression tests are documented.

Never use a lone "Redis latency returned to 1 ms" chart as exit criteria if users still receive stale data or the source sits near saturation.

## 23. Dashboard Completion Checklist and Self-Check Questions

### 23.1. Pre-Rollout Design Checklist

| Item | Pass Criteria |
| --- | --- |
| **Service context** | Cache region, owner, source, deploy version, and traffic class clear |
| **Mode coverage** | Overview + steady-state + cold/warm-up + incident views present |
| **API impact** | Shows availability/good requests, p95/p99, error rate |
| **L1 identity** | Caffeine hits/misses by region/pod, bounded size, evictions |
| **L2 identity** | Per-region Redis conditional hits/misses/errors; server metrics separated |
| **Correct denominators** | Per-tier hit rates match actual lookups alongside volume |
| **Histogram correctness** | p95/p99 aggregated properly from histogram buckets |
| **Counter resets** | `rate()`/`increase()` applied before aggregation; no-data handled |
| **Source pressure** | Loader QPS/inflight, actual DB queries/pool/query p99 |
| **Capacity** | Redis memory/evictions/expired; Caffeine estimated size/GC |
| **Cold start** | Pod age, deploy annotations, cold L1 vs cold L2 separated |
| **Warm-up exit** | SLO, source budget, and hit band recovery with hysteresis |
| **Incident triage** | L2 MISS, L2 ERROR, source unavailable, and stale rejects separated |
| **Fallback safety** | Bulkheads/deadlines/retry budgets and endpoint stale grace visible |
| **Freshness** | `freshUntil`/source age and stale deadline violations instrumented |
| **Consistency** | Source revision/regressions, invalidation lag, replay health tracked |
| **Security** | Cache scope mismatches and authoritative checks tracked independently |
| **Tracing** | Sampled traces preserve correlation without PII or raw keys |
| **HTTP cache** | Where CDN applies, edge PoPs, origin, and browser hits distinguished |
| **Alerts** | Driven by SLO/correctness/overload; no noisy hit-ratio-dip pages |
| **No-data monitoring** | Scrape/exporter failures never render as clean zeros |
| **Tests** | Evidence from cold, outage, eviction, stale, failover, and cardinality drills |
| **Ownership** | Every alert/panel lists owner, runbook link, policy version, rollback |

### 23.2. Misconceptions to Avoid

1. **"95% Redis hit rate means 95% application cache hit rate."** False; Redis server counters cover different scopes and miss Caffeine completely.
2. **"80% L1 hit + 90% L2 hit equals 170% or 72% hits."** False; L2 sees only L1 misses; error-free any-cache hit in that example is 98%.
3. **"HTTP requests = cache lookups = DB queries."** False whenever requests resolve multiple keys/queries or use batching/retries.
4. **"Rising L1 misses means Redis is cold."** False when Redis L2 stays warm.
5. **"L2 misses and Redis timeouts are both MISSes."** False; unavailability is a distinct failure mode.
6. **"A cache hit is a correct response."** False; scope, schema, source age, or query membership may be wrong.
7. **"Provider TTL guarantees source data age."** False if L1 resets the lifetime of an already-aged L2 snapshot.
8. **"`evicted_keys` equals `expired_keys`."** False; capacity eviction and TTL expiration stem from distinct mechanisms.
9. **"Caffeine eviction count captures every expiration."** Never assume this.
10. **"Averaging pod p99 values gives fleet p99."** False; aggregate histogram buckets across the proper population first.
11. **"Prometheus no-data means zero errors."** False; scrapes may have failed or instrumentation may be missing.
12. **"0% hit ratio over two requests is a severe incident."** Insufficient sample size and context.
13. **"Steady API p99 means Redis is healthy."** False; hot Caffeine L1 can temporarily mask a Redis outage.
14. **"Cold start always calls for prewarming all data."** False; hot sets are often smaller and require selective admission.
15. **"Muting all alerts during deploys eliminates false alarms."** It can blind you to real Redis outages and correctness violations.
16. **"Low outbox lag means query pages are always accurate."** False if dependency mapping misses membership or ordering changes.
17. **"Successful Redis failover guarantees no cache value regressions."** False; async replication can roll state backward.
18. **"Higher hit ratio from cached 404s means caching improved."** False if timeouts were misclassified as NotFound.
19. **"Every metric needs `productId` for debugging."** Creates cardinality and PII hazards; use sampled secure traces instead.
20. **"If a panel renders data, the metric contract is valid."** False; run scrape/contract tests and dashboard-as-code reviews.

### 23.3. Self-Check Questions

1. Why must a cache dashboard separate steady, cold, and incident states?
2. Which three minimum signal groups does every dashboard need to drive action?
3. How do L1 hit ratio and L2 conditional hit ratio differ in denominators?
4. With `R=1,000`, `H1=80%`, and `H2=90%`, how many source loads/s are expected assuming 1 key/request?
5. Why can you not apply that formula directly when Redis L2 times out?
6. When a search request resolves 20 product IDs, how can per-lookup hit ratio mislead?
7. Which signals prove L1 is cold while L2 remains warm?
8. Which signals prove Redis L2 is unreachable rather than merely empty?
9. Why plot both source loader QPS **and** SQL query QPS?
10. Why does Redis `INFO keyspace_hits` miss Caffeine hits?
11. What does Caffeine `recordStats()` measure, and what does it miss about business correctness?
12. Describe how `histogram_quantile` computes fleet p99 from buckets.
13. How do pod-restart counter resets affect queries?
14. When `/actuator/prometheus` shows no data, which hypotheses must you check?
15. How does source age differ from Redis TTL and L1 entry age?
16. Why can short invalidation lag still leave query page membership wrong?
17. If one pod misses an invalidation event, which dashboard signals catch it?
18. Why can rising stale-grace serves during a Redis outage be both valid and risky?
19. How should a low-traffic region display hit ratio and trigger alerts?
20. Why does CDN purge completion not prove browsers invalidated local copies?
21. Which metrics detect a cache stampede when all pods start cold?
22. During a Redis outage, why can raising retries take down the database?
23. How does adding a user/product ID label affect metric cardinality and security?
24. Besides "Redis is up", what exit criteria permit closing an incident?
25. How do you verify that a dashboard actually surfaces every failure state covered in its runbook?

### 23.4. Conclusion

**A strong cache dashboard explains whether the system is in steady state, cold cache, or an incident—and guides the matching operational action.** In steady state, measure end-to-end API SLIs, Caffeine/Redis hit ratios with accurate denominators, DB source load, and freshness/correctness. During cold starts, separate cold local L1 from cold shared Redis L2, tracking warm-up recovery, source concurrency, and stampede protection. During incidents, separate clean misses from provider errors, source unavailability from NotFound, and align fallbacks, stale grace, invalidation, failovers, and user impact on one shared timeline.

For **DATA_CACHING**, combine **Spring Boot Actuator, Micrometer, Prometheus/Grafana, Caffeine stats, Redis server/client monitoring, distributed tracing, and synthetic correctness probes** under a verifiable metric contract. Never optimize dashboards for hit ratio alone: prove with measurements that caching **reduces latency and source load while controlling correctness, freshness, and capacity**—even after deploys, during cold starts, and throughout outages.
