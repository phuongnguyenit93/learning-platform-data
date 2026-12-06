# Correlating Traces Across Application, Cache, and Data Source

## 1. Why Must Traces Connect Application, Cache, and Data Source?

In the **Observability** chapter of **DATA_CACHING**, caches are designed to reduce latency and source load while preserving **correctness, freshness, and capacity**. With Caffeine, Redis, Spring Cache, databases, and external services in play, operational questions go beyond "what is our cache HIT percentage?" to:

- Which requests were served from cache without touching the source?
- Which requests MISSED and waited on the DB or partner API?
- Was Redis GET slow, Redis connection acquisition slow, or JSON deserialization slow?
- Did one request hit the source multiple times due to retries, fallback, or a cache stampede?
- Did the cache write happen after DB commit, or did an old loader overwrite a newer value?
- Was a slow p99 request delayed by network RTT, connection pools, locks, serialization, or queue wait?
- Did fallback paths exceed budgets and overload the DB during a Redis fault?

**Distributed tracing** lets you follow every step of a single request journey instead of stitching fragmented logs together. It does not prove cached data is accurate on its own; combine traces with metrics, logs, revision/freshness checks, and domain logic.

### 1.1. Two Requests to the Same URL Taking Different Paths

A Spring Boot application receives `GET /products/42/card`. One request finds the cached DTO in Redis; a later request MISSes after TTL expiration and queries the database.

~~~mermaid
flowchart LR
    U["Client"] --> API["HTTP /products/{id}/card"]
    API --> S["ProductCardService"]
    S --> L1{"Caffeine L1"}
    L1 -- HIT --> RESP["HTTP 200"]
    L1 -- MISS --> L2{"Redis L2"}
    L2 -- HIT --> RESP
    L2 -- MISS --> DB[("Product DB")]
    DB --> L2
    L2 --> L1
    L1 --> RESP
~~~

Illustrative traces:

~~~text
Trace A — fast cache HIT:
HTTP GET /products/{id}/card               8 ms
└─ ProductCardService.read                   6 ms
   └─ cache.lookup [tier=l1, outcome=hit]    0.2 ms

Trace B — Redis MISS, reading source:
HTTP GET /products/{id}/card              112 ms
└─ ProductCardService.read                 109 ms
   ├─ cache.lookup [tier=l1, miss]           0.2 ms
   ├─ cache.lookup [tier=l2, miss]           8 ms
   │  └─ Redis GET                           6 ms
   ├─ source.load [type=database]           88 ms
   │  ├─ JDBC pool wait                     21 ms
   │  └─ SQL SELECT product                 64 ms
   └─ cache.populate                         9 ms
      └─ Redis SET                           7 ms
~~~

Numbers here are **illustrative assumptions**, not benchmarks. Child span durations do not necessarily sum to the parent span: operations can run concurrently, overlap, or contain uninstrumented gaps.

### 1.2. How Tracing Differs From Metrics and Logs

| Signal | Question answered | Example |
| --- | --- | --- |
| **Trace** | Which components did one request traverse, and where did it slow down? | HTTP → Redis GET → SQL → Redis SET |
| **Metric** | What trends appear across millions of requests? | cache hit rate, API p99, Redis timeouts/s |
| **Log** | What discrete event occurred with diagnostic detail? | cache decode failure by region |
| **Business invariant/check** | Is the result properly scoped and fresh enough? | `sourceRevision >= requiredRevision` |
| **Profile** | Where were CPU and heap spent? | JSON deserializer CPU on MISS |

Good traces reveal likely root causes, yet never replace profiling, source-of-truth checks, or load tests. If you capture only slow traces, watch out for sampling bias when judging HIT/MISS proportions.

### 1.3. Learning Objectives

After this lesson, you can:

1. Map **HTTP → service → L1 Caffeine → L2 Redis → DB/HTTP source** with spans separating HIT, MISS, ERROR, fallback, and populate.
2. Explain `traceId`, `spanId`, parent-child relationships, links, and W3C Trace Context propagation.
3. Use Spring Boot, Micrometer Observation/Tracing, and OpenTelemetry (OTel) accurately within version boundaries to create and connect spans.
4. Avoid mistaking Redis command spans for logical cache lookups or concluding "no SQL span = cache HIT" when instrumentation is missing.
5. Attach bounded-cardinality attributes and keep tenant/user/PII out of telemetry.
6. Preserve trace context across HTTP, async executors, Reactor, and message processing per actual topology.
7. Diagnose p95/p99 latency, Redis pools, JDBC pools, retries, cache stampedes, and invalidation lag.
8. Connect traces with cache metrics, exemplars, and logs carrying `traceId`/`spanId`.
9. Design sampling, retention, and overhead budgets without noticeably slowing production.
10. Write tests/drills proving span relationships hold across both cache HITs and MISSes.

## 2. Trace, Span, and Context Boundaries

### 2.1. A Trace Is a Journey; a Span Is a Unit of Work

A **trace** represents an execution across components linked by context. Each **span** typically holds:

- `traceId`: shared ID for the whole trace.
- `spanId`: unique ID for that span.
- `parentSpanId` or parent reference: parent span when present.
- Span name and kind (`SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER`).
- Start/end timestamps and duration.
- Structured attributes, events, and status/error info.
- Links to spans in other traces when **causally related without sharing a parent chain**.

Example:

~~~text
traceId = 80e1e5a4... (shared across trace)
spanId  = 4bb7...     (HTTP server span)
spanId  = c52d...     (Redis client span parented to server/service span)
~~~

A Redis key **does not carry trace context** or become the parent of a later request reading it. Spans link through **instrumented execution**, not simply because two requests read `Product#42`.

### 2.2. Parent-Child vs. Same Trace vs. Span Links

~~~mermaid
flowchart TD
    HTTP["SERVER HTTP GET /products/{id}"] --> SVC["INTERNAL product.read"]
    SVC --> CACHE["INTERNAL cache.lookup"]
    CACHE --> REDIS["CLIENT Redis GET"]
    SVC --> SOURCE["CLIENT DB SELECT"]
    SOURCE --> DB[("Database")]
    SVC --> WRITE["INTERNAL cache.populate"]
    WRITE --> SET["CLIENT Redis SET"]
~~~

**Parent-child:** Redis GET runs inside the request's cache lookup, so it is a child span in the same trace.

**Link:** An invalidation event processed **later** by another worker can start its own trace with a span link back to the message producer's trace context if metadata is carried. Do not force an outbox consumer running minutes later to be a child span of an HTTP request that already finished.

**Different traces:** Two independent requests from two users reading the same key have separate trace IDs. Never merge them into one trace just because they hit the same key or Redis.

### 2.3. Span Kinds Useful When Reading Traces

| Kind | Use case | Notes |
| --- | --- | --- |
| `SERVER` | Spring HTTP server receives request | Starts root or continues trace from inbound context |
| `INTERNAL` | `cache.lookup`, `source.load`, serializer, fallback decision | In-process work |
| `CLIENT` | Redis command, JDBC query, outbound HTTP call | Outbound call; DB spans typically come from client instrumentation |
| `PRODUCER` | Publish invalidation event/message | Can inject propagation context |
| `CONSUMER` | Worker receives invalidation event/message | Parent or link per messaging semantics/topology |

Exact names/semantics depend on libraries and versions. Do not emit `SERVER` for every service method or `CLIENT` for an in-memory Caffeine lookup just to make dashboards look like Redis.

### 2.4. W3C Trace Context Over HTTP

Illustrative headers:

~~~http
GET /api/products/42 HTTP/1.1
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque
~~~

Under W3C Trace Context, `traceparent` version `00` carries a 16-byte trace ID, 8-byte parent ID, and flags; IDs above are illustrative. `tracestate` holds vendor-formatted entries—**never tokens, usernames, or cache keys**.

Services extract inbound context, create local spans, and on outbound HTTP calls **inject a new `traceparent`** keeping the same trace ID and the outbound/current span ID. Trust inbound context only across appropriate trust boundaries, and never treat tracing headers as authentication data.

### 2.5. Baggage Differs From `traceparent` and Carries Risks

W3C Baggage can propagate key-value pairs across services if configured. Because baggage crosses boundaries, it easily leaks to external HTTP partners, proxies, and logs.

**Never put** passwords, bearer tokens, emails, addresses, sensitive customer IDs, raw tenant IDs, cached values, or financial data into baggage. If needed for routing/debugging, allowlist **low-sensitivity attributes**, enforce size/retention limits, and review egress rules. A Trace ID is not a session credential.

### 2.6. Span Duration Does Not Prove Server "Work" Time

A 30 ms Redis client span can include network RTT, client queueing, connection acquisition, or server reply wait—it does not mean Redis burned 30 ms of CPU. A 100 ms DB span can include pool wait or transaction locks depending on instrumentation points. Know your library's **span boundaries** and check server/runtime metrics too.

Never evaluate total time by adding all child span durations: spans can nest or run in parallel. To find the critical path, inspect the timeline waterfall, gaps, and truly sequential steps.

## 3. Identifying HIT, MISS, Populate, and Fallback Accurately in Traces

### 3.1. Cache Lookups Must Record Explicit Outcomes

For each logical cache access:

~~~text
cache.lookup:
    cache.name = productCard
    cache.tier = redis
    cache.operation = get
    cache.outcome = hit | miss | error
    cache.result_state = valid | stale | invalid (if validated)
~~~

This is a **proposed attribute model**, not mandatory OpenTelemetry semantic conventions across every Redis/Caffeine/Spring Cache integration. `cache.*` attributes can be custom low-cardinality keys; pick a stable convention and version your docs. Never attach raw keys or DTO bodies.

### 3.2. Three Paths to Distinguish

**Valid HIT:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   └─ cache.lookup [tier=redis, outcome=hit, state=valid]
      └─ Redis GET
(no source load span)
~~~

**MISS → DB → populate:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   ├─ cache.lookup [tier=redis, outcome=miss]
   │  └─ Redis GET
   ├─ source.load [source=database, outcome=success]
   │  └─ JDBC SELECT
   └─ cache.populate [outcome=success]
      └─ Redis SET
~~~

**Cache I/O error → bounded source fallback:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   ├─ cache.lookup [tier=redis, outcome=error, error.type=timeout]
   │  └─ Redis GET [status=ERROR]
   ├─ source.fallback [reason=cache_unavailable, admission=accepted]
   │  └─ JDBC SELECT
   └─ cache.populate [outcome=failed]
      └─ Redis SET [status=ERROR]
~~~

**An absent source span** in a trace can indicate a cache HIT, **or** **missing instrumentation, sampling, early return, pre-source error, denied permission, or a downstream dropping context**. Always cross-check code paths and metrics.

### 3.3. A Cache HIT May Still Be Unusable

Redis `GET` returns bytes, yet the application finds:

- Redis TTL remains, yet business `freshUntil` expired.
- Product revision is below `requiredRevision`.
- Tenant or authorization scope mismatches.
- JSON fails deserialization or schema/codec version is incompatible.
- Negative-cache marker was only valid for a short window.
- Value was invalidated at another tier.

Distinguish **raw cache HIT** from **usable cache HIT**:

~~~text
Redis GET: bytes_present=true
cache.decode: success
cache.validate: stale_revision
cache.lookup: outcome=invalid
source.load: reason=revision_refresh
~~~

Counting raw Redis hits as cache successes masks correctness bugs. Traces must capture **the business decision point**, not just the Redis command.

### 3.4. Negative Caching and Retries Must Not Be Misrecorded as Success

A source-confirmed `NOT_FOUND` can be a **negative cache HIT**, distinct from a Redis error or HTTP `500`. Emit `cache.outcome=negative_hit` under its own policy. Never store timeouts/`429`/`5xx` as cached values just to emit HIT spans.

With retries, each attempt can have a client child span inside one **logical `source.load`** span, paired with a retry counter:

~~~text
source.load [attempts=2]
  ├─ HTTP GET vendor attempt 1 [503]
  └─ HTTP GET vendor attempt 2 [200]
~~~

If retries exceed the request deadline, inspect total time budget, backoff waits, and circuit breaker decisions—not just the last attempt's HTTP status.

### 3.5. Pick Span Granularity to Avoid Over-Instrumentation

| Detail level | Benefit | Harm if overused |
| --- | --- | --- |
| HTTP server root span | Overall trajectory | Cannot pinpoint cache path |
| One logical `cache.lookup` span | HIT/MISS and decision | Cheap and high value |
| Redis client command span | Per-command RTT and errors | Explodes with loops/batching |
| Source load span | Connects MISS → source | Simplifies p99 analysis |
| Serialization/decode span | Helps on huge or failing payloads | Heavy overhead on tiny values |
| Per-field DTO spans | Rarely justified | Trace/cardinality explosion |
| Async invalidation span + link | Reveals event lag and failures | Needs clean propagation and boundaries |

A microsecond Caffeine HIT at 100,000 QPS rarely justifies its own span on every GET; use **lightweight metrics/Observations, sampling, and targeted spans**. At high trace volumes, focus on logical cache decisions, source calls, and slow/error paths.

## 4. Designing Trace Topologies for Caffeine L1, Redis L2, and Source

### 4.1. Two Tiers Follow Distinct Paths

~~~mermaid
flowchart TD
    HTTP["SERVER HTTP GET"] --> READ["INTERNAL product.read"]
    READ --> L1{"Caffeine L1 lookup"}
    L1 -- HIT --> RETURN["Respond with DTO"]
    L1 -- MISS --> L2{"Redis L2 lookup"}
    L2 -- HIT --> L1PUT["Caffeine populate"]
    L1PUT --> RETURN
    L2 -- MISS --> DB["Database / upstream API"]
    DB --> L2PUT["Redis populate"]
    L2PUT --> L1PUT
~~~

Under the same route, record `cache.tier=l1|l2` and `cache.outcome`. Never assume an absent Redis GET span means broken instrumentation when Caffeine L1 HITs; a healthy L1 HIT trace legitimately has **zero Redis spans**.

### 4.2. Path Observation Table

| Path | L1 outcome | Redis L2 outcome | Source span | Interpretation |
| --- | --- | --- | --- | --- |
| L1 HIT | HIT | Not called | Not called | Warm in-JVM cache |
| L1 MISS, L2 HIT | MISS | HIT | Not called | One Redis read |
| L1 MISS, L2 MISS | MISS | MISS | Present | Source load and populate |
| L1 error | ERROR | Policy-dependent | Policy-dependent | Never confuse with MISS |
| L2 timeout | MISS | ERROR | Present if allowed | Bounded bypass / source admission |
| Stale value | HIT yet invalid | Layer-dependent | Revalidate/reload | Business freshness decision |
| Cold start | Many MISS | Many MISS | Many | Needs prewarm / source budget |
| Cache stampede | Repeated key MISS | Repeated key MISS | Repeated identical calls | Needs single-flight / coalescing |

`Source span` here assumes **full instrumentation**; if JDBC is uninstrumented, the span can be missing even though DB ran.

### 4.3. One Redis Span Does Not Tell HIT From MISS

A successful `Redis GET` proves only that the command finished and measures its latency; Redis could have returned `nil` or bytes. To know logical cache hit:

- Measure lookup outcome in the **cache abstraction layer**.
- Measure decode/validation success if bytes returned.
- Attach outcome to the logical span or event.
- Never rewrite a Redis command span as HIT just because it didn't error.

### 4.4. Redis Pipelining / `MGET` Is One Operation Over Many Keys

An `MGET` across 100 keys emits one Redis command span while holding 70 HITs and 30 MISSes. Metrics count per-key outcomes in the batch decoder, whereas traces should record **batch size and hit/miss counts** as aggregates:

~~~text
cache.batch_lookup:
    cache.name=productCard
    cache.tier=redis
    cache.batch.size=100
    cache.batch.hit_count=70
    cache.batch.miss_count=30
  └─ Redis MGET [command=GET_BATCH]
~~~

`cache.batch.size` and counts can be **span attributes** for diagnostics—never raw keys in metric labels. Bound attributes/operations and skip creating 100 child spans per value unless necessary.

### 4.5. Cache Keys and Tenant Data Must Not Leak in Spans

Wrong:

~~~text
cache.key = customer:email=an@example.test:token=secret
db.statement = SELECT * FROM orders WHERE email='an@example.test'
span.name = /orders/463882719
~~~

Better:

~~~text
cache.name = orderSummary
cache.tier = redis
cache.outcome = hit
http.route = /orders/{id}
db.operation = SELECT
source.name = orders-db
~~~

When debugging a specific key, emit a **controlled, opaque fingerprint** into permissioned logs/traces per security policy—never an unbounded metric label. Keep full SQL with literal PII parameters out of production traces unless redacted/bounded.

## 5. Spring Boot, Micrometer Observation/Tracing, and OpenTelemetry

### 5.1. Building a Verifiable Tracing Pipeline

~~~mermaid
flowchart LR
    APP["Spring Boot API"] --> OBS["Micrometer Observation"]
    OBS --> M["Micrometer Metrics"]
    OBS --> T["Micrometer Tracing + OpenTelemetry bridge"]
    M --> PROM["Prometheus-compatible backend"]
    T --> OTLP["OTLP exporter"]
    OTLP --> COL["OTel Collector"]
    COL --> TRACE["Jaeger/Tempo/trace backend"]
    APP --> LOGS["Structured logs + trace/span IDs"]
~~~

**Micrometer Observation** models a unit of work handled by both metrics and tracing handlers. **Micrometer Tracing** provides the tracing facade bridging to OpenTelemetry (OTel). **OpenTelemetry Collector** receives, processes, and exports telemetry—it will not auto-instrument Redis or JDBC if the app lacks instrumentation.

### 5.2. Illustrative Gradle Dependencies for Spring Boot 3.x

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'

    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Real projects use the BOM matching their Spring Boot release. If also attaching the OTel Java agent, check enabled auto-instrumentations to prevent **duplicate spans** alongside native library instrumentation. Never assume these dependencies automatically emit logical Spring Cache HIT/MISS spans.

### 5.3. Sample YAML for Export and Sampling

~~~yaml
spring:
  application:
    name: product-api

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Spring Boot 3.x-style property names, versions, exporters, and protocols must be verified against your project. The Collector endpoint is illustrative. `probability: 0.10` is probabilistic—not an exact 10% of requests and **not** "the slowest 10%". Never leave sensitive Actuator endpoints exposed publicly.

### 5.4. Instrumentation Points and Automation Coverage

| Point | Common approach | What to verify |
| --- | --- | --- |
| HTTP server | Spring MVC/WebFlux Observation | Root/continued SERVER span |
| HTTP client | Boot-managed `RestClient.Builder`/`WebClient.Builder` | CLIENT span + header propagation |
| Service method | Manual `Observation` or AOP | Span scope and error handling |
| Spring Cache | Custom decorator/adapter | Logical HIT/MISS/ERROR present? |
| Caffeine | Cache stats + custom Observation | Local HIT emits no network span |
| Redis | Lettuce/agent/client instrumentation | Command spans, RTT/retries |
| JDBC/JPA | Instrumented datasource / agent | SQL spans and pool wait visible? |
| Async messaging | Producer/consumer instrumentation | Parent or link context |
| Logs | MDC `traceId`/`spanId` | Traceable logs without PII leaks |

Never assume Redis/JDBC spans appear automatically just by adding starters. Inspect live traces and metrics in staging, identify gaps, and tune sampling.

### 5.5. Verify a Baseline Before Adding Custom Spans

Send a test request, locate its HTTP server span in the backend, and verify `service.name`/env/version. Trigger one Redis GET, one JDBC query, and one outbound HTTP call; check that command/query/client spans appear under the right trace ID. Verify OTel exporter/Collector failures never block business requests. Check for duplicate spans from agent + library before enabling in production.

## 6. Instrumenting at the Cache Boundary, Not Only Inside `@Cacheable` Bodies

### 6.1. `@Cacheable` Method Bodies Do Not Run on HITs

~~~java
@Cacheable(cacheNames = "productCard", key = "#tenant + ':' + #id")
public ProductCard load(String tenant, long id) {
    // Skipped when the proxy finds a cache HIT.
    return repository.loadCard(tenant, id);
}
~~~

Placing a span inside the method body shows source loads on MISSes yet **misses HITs completely**. For logical `cache.lookup`, instrument `Cache.get`, a custom `Cache` decorator, or a cache-aside adapter. An outer facade span measures total latency but cannot know HIT vs. MISS without access to the cache outcome.

### 6.2. Manual Cache-Aside + Micrometer Observation Example

~~~java
@Service
public class ProductCardReader {
    private final CacheManager caches;
    private final ProductRepository source;
    private final AuthorizationService auth;
    private final ObservationRegistry registry;

    public ProductCardReader(
        CacheManager caches, ProductRepository source,
        AuthorizationService auth, ObservationRegistry registry) {
        this.caches = caches;
        this.source = source;
        this.auth = auth;
        this.registry = registry;
    }

    public ProductCard get(AuthenticatedUser user, long id) {
        // Never put auth checks inside a @Cacheable body that HITs skip.
        String tenant = auth.requireCanViewProduct(user, id);
        String key = "tenant=" + tenant + ":product=" + id;
        Cache cache = Objects.requireNonNull(
            caches.getCache("productCard"));

        ProductCard hit = lookup(cache, key);
        if (hit != null) {
            return hit; // Production must validate scope/freshness.
        }

        ProductCard fresh = observeSource(
            () -> source.loadCard(tenant, id));
        if (fresh == null) {
            throw new ProductNotFoundException(id);
        }
        observePopulate(() -> cache.put(key, fresh));
        return fresh;
    }

    private ProductCard lookup(Cache cache, String key) {
        Observation o = Observation.start("cache.lookup", registry)
            .lowCardinalityKeyValue("cache.name", "productCard")
            .lowCardinalityKeyValue("cache.tier", "redis");
        try (Observation.Scope ignored = o.openScope()) {
            ProductCard value = cache.get(key, ProductCard.class);
            o.lowCardinalityKeyValue(
                "cache.outcome", value == null ? "miss" : "hit");
            return value;
        } catch (RuntimeException e) {
            o.lowCardinalityKeyValue("cache.outcome", "error");
            o.error(e);
            throw e; // Bounded fallback belongs to another policy.
        } finally {
            o.stop();
        }
    }

    private ProductCard observeSource(Supplier<ProductCard> load) {
        Observation o = Observation.start("source.load", registry)
            .lowCardinalityKeyValue("source.type", "database");
        try (Observation.Scope ignored = o.openScope()) {
            return load.get();
        } catch (RuntimeException e) {
            o.error(e);
            throw e;
        } finally {
            o.stop();
        }
    }

    private void observePopulate(Runnable put) {
        Observation o = Observation.start("cache.populate", registry)
            .lowCardinalityKeyValue("cache.name", "productCard");
        try (Observation.Scope ignored = o.openScope()) {
            put.run();
        } catch (RuntimeException e) {
            o.error(e);
            throw e;
        } finally {
            o.stop();
        }
    }
}
~~~

This is an **observability boundary sample**, not a complete production cache implementation. Imports and app classes (`AuthorizationService`, `AuthenticatedUser`, repository) are omitted. `cache.tier=redis` applies only if the cache actually uses Redis; emit separate observations for two tiers. Add TTLs, negative caching, concurrency budgets, source version guards, tenant validation, and stale-fill protection per business contract.

### 6.3. A Redis GET Span Does Not Prove the Value Is Usable

~~~text
cache.lookup [outcome=hit, tier=redis, 8ms]
  └─ Redis GET [command completed, 6ms]
~~~

The command span shows network/operation duration. The logical span at the adapter shows whether bytes decoded/validated cleanly to serve a response or were rejected due to staleness, corruption, or scope mismatch. A successful Redis GET **does not equal a usable cache HIT**.

### 6.4. Span Names and Labels Must Exclude Sensitive IDs

Wrong:

~~~text
span.name = GET /orders/9923713
cache.key = profile:email=user@example.test:token=secret
~~~

Better:

~~~text
span.name = cache.lookup
cache.name = productCard
cache.tier = redis
cache.outcome = hit
http.route = /orders/{id}
~~~

To correlate a specific resource, use protected logs/traces with controlled fingerprints/opaque IDs. Never put raw Redis keys, SQL bind values, emails, tokens, unauthorized tenant IDs, or PII into metric labels or span names.

### 6.5. Cache Child ERROR With Successful HTTP Root

~~~text
cache.lookup [ERROR, Redis timeout]
source.fallback [admitted=true]
source.load [success]
HTTP GET /products/{id} [200 success]
~~~

There is no contradiction: the system degraded gracefully while preserving visibility of the cache fault. If DB/source fallback also fails and the API returns 5xx, the root span reflects the error outcome too.

### 6.6. `@Observed` and AOP Require Runtime Verification

Some codebases use `@Observed`, which relies on `ObservedAspect`/AOP instrumentation; self-invocation and advisor ordering relative to `@Cacheable` affect whether spans appear on HITs. **Never assume tracing works from an annotation alone**—verify traces through the Spring-managed proxy.

## 7. Caffeine L1 and Redis L2: Span Breakdown by Tier

### 7.1. Caffeine Is a Local Object Cache With Zero Redis Network RTT

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

An in-JVM Caffeine HIT produces no Redis client span because no network call happens. With both Caffeine L1 and Redis L2 active, logical tracing should distinguish `cache.tier=l1` and `cache.tier=l2`.

| Path | L1 span | Redis span | Source span |
| --- | --- | --- | --- |
| L1 HIT | `cache.lookup hit` | None | None |
| L1 MISS, L2 HIT | `cache.lookup miss` | `Redis GET` + logical L2 HIT | None |
| L1 MISS, L2 MISS | `cache.lookup miss` | `Redis GET MISS` | `source.load` |
| Redis timeout | L1 MISS | `Redis GET ERROR` | Present if fallback allowed |
| L1 stale, L2 fresh | L1 invalid | `Redis GET` | Possibly none |
| Simultaneous L1/L2 MISS on deploy | Mass MISS | Many GET/SET | Source loads prone to stampede |

Track Caffeine stats via provider metrics wherever possible. Creating trace spans for every microsecond GET at 100,000 QPS can cost more overhead than it saves; metrics plus sampled logical observations usually suffice.

### 7.2. A Logical Lookup Span Can Enclose a Redis Client Span

~~~text
HTTP server GET
└─ product.read
   ├─ cache.lookup [tier=l1, outcome=miss, 0.1ms]
   ├─ cache.lookup [tier=l2, outcome=hit, 14ms]
   │  └─ Redis GET [CLIENT, 11ms]
   └─ cache.populate [tier=l1, 0.1ms]
~~~

The gap between logical `cache.lookup` and `Redis GET` reflects serialization, validation, scheduling, or instrumentation boundaries—do not assume it is Redis server CPU without checking client/Redis/heap metrics.

### 7.3. Redis `MGET`/Pipelining Differs From Sequential GETs

~~~text
100 sequential Redis GETs:
    many network round trips, many client command spans.

1 Redis MGET for 100 keys:
    one command span, many key-level outcomes.
~~~

A batch lookup can record:

~~~text
cache.batch_lookup:
    cache.name=productCard
    cache.tier=redis
    cache.batch.size=100
    cache.batch.hit_count=70
    cache.batch.miss_count=30
  └─ Redis MGET
~~~

These attributes are **custom recommendations**, not mandatory standards. Never emit 100 child spans per key when aggregates suffice, though per-key hit/miss metrics must still increment accurately. In Redis Cluster, `MGET` can be split/routed per slot depending on client and topology—check the execution plan rather than assuming one method call equals one RTT.

### 7.4. Client Timeout, Pool Wait, and Server Processing Differ

A `Redis GET 50 ms` span may bundle connection acquisition, reconnects, retries, network RTT, server wait, or decoding depending on instrumentation. Inspect alongside:

- Server-side Redis command latency.
- Client connection pool active/idle/wait and timeouts.
- Cluster `MOVED`/`ASK` redirects and retries.
- Network RTT/tail latency across AZs/regions.
- JVM CPU/GC and deserializer time.
- Payload size and serialization cost.

A successful Redis GET says nothing about validity: `nil` is MISS, bytes are raw hit, and only a validated DTO is a **usable HIT**.

### 7.5. Do Not Let Redis Client Instrumentation Hide Decode Errors

~~~text
Redis GET status=OK, bytes_present=true
cache.decode status=error, kind=unsupported_schema
cache.lookup outcome=invalid
source.fallback allowed/denied per policy
~~~

The Redis command span can stay green while `RedisCacheManager`/Jackson throws an exception. Instrument the decoder/adapter boundary, classify failures (`schema`, `KMS`, `invalid payload`, `scope`), and enforce fallback quotas. Never auto-evict keys blindly just to turn a red trace green.

### 7.6. Missed L1 Invalidations May Be Invisible on Lookup Spans

Caffeine HITs never touch Redis. If a node missed an invalidation event and serves rev10 while Redis holds rev11, the trace shows only `cache.lookup=hit`. Pair tracing with freshness/revision checks and metrics for required revisions, invalidation lag, and cache age. **Tracing shows the execution path taken, not automatic proof of data correctness.**

## 8. Tracing From Cache MISS Down to Databases and External Services

### 8.1. Logical Source Load Differs From Client Operation Spans

~~~mermaid
flowchart TD
    S["product.read"] --> LOOK["cache.lookup MISS"]
    S --> LOAD["source.load"]
    LOAD --> DB["JDBC SELECT / R2DBC query"]
    LOAD --> HTTP["HTTP external service"]
    DB --> V["validate source DTO"]
    HTTP --> V
    V --> PUT["cache.populate"]
~~~

The `source.load` span can enclose retries, decoding, validation, and fallback. `CLIENT` spans in JDBC/HTTP pinpoint individual calls. If an HTTP GET returns 200 yet fails business validation, the logical `source.load` must reflect the semantic error, not just the HTTP status.

### 8.2. JDBC Pool Wait Differs From DB Query Duration

~~~text
source.load [total=140ms]
  ├─ connection.acquire [45ms]  (if instrumented separately)
  └─ JDBC SELECT [87ms]
~~~

A 130 ms JDBC span does not automatically mean "DB spent 130 ms running SQL"; check whether it starts before or after connection acquisition, queueing, locks, prepared-statement setup, or retries. Combine with HikariCP pool metrics (active, idle, pending, acquire time) and SQL/DB server metrics. **Do not assume `spring-boot-starter-data-jpa` creates JDBC spans automatically**; you may need the OTel Java agent, an instrumented datasource, a compatible library, or manual observations.

### 8.3. Use Boot-Managed Instrumented HTTP Client Builders

Example:

~~~java
@Service
public class PartnerCatalogClient {
    private final RestClient client;

    public PartnerCatalogClient(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("https://partner.example.test")
            .build();
    }

    public PartnerCard fetch(String sku) {
        return client.get()
            .uri("/catalog/items/{sku}", sku)
            .retrieve()
            .body(PartnerCard.class);
    }
}
~~~

`PartnerCard` is an application DTO; credential handling, timeouts, retries, schema validation, and imports are omitted. Using Spring Boot's managed `RestClient.Builder` with tracing configured **can auto-inject outbound spans and `traceparent`**. Calling `RestClient.builder()` directly or using an uninstrumented HTTP client can skip context propagation—verify with real tests.

### 8.4. Uninstrumented Downstreams Stop at the Client Span

~~~text
product-api HTTP SERVER
└─ PartnerCatalogClient HTTP CLIENT
     └─ (outbound HTTP traceparent if injected)
          └─ partner-api SERVER (visible only if partner instruments
                                 and traces are accessible)
~~~

For external SaaS providers, you normally see only your `CLIENT` span and HTTP status/latency, not the provider's internal spans. Never send `baggage` containing PII or secrets downstream; trace headers are not credentials and must obey egress privacy rules.

### 8.5. Retries Produce Multiple Client Spans

~~~text
source.load [390ms]
  ├─ HTTP attempt 1 [120ms, timeout]
  ├─ retry.backoff [100ms]
  └─ HTTP attempt 2 [150ms, 200]
~~~

Timings are illustrative. Looking only at attempt 2 hides most of the latency. Measure retry counts, timeout budgets, rate limits, and backoff. Never retry indefinitely and cause cache stampedes or breach upstream quotas; sharing a trace ID never makes retries idempotent.

### 8.6. A Cache HIT Can Still Legitimately Query the DB

An API might cache `ProductCard` while querying the DB for fresh entitlements, inventory, or transaction state. Thus Redis HIT + DB SELECT in one trace **does not automatically mean caching failed**; check **which dependency is cached**. Conversely, missing JDBC spans might result from auth denial, source living in another service, sampling, or missing JDBC instrumentation.

### 8.7. Background Refreshes Get Separate Traces

~~~text
cache.refresh.job [scheduler root span]
  ├─ source.load [database]
  ├─ cache.validate_revision
  └─ Redis SET
~~~

A scheduled refresh must not be forced as a child of an HTTP request that finished minutes ago. If a request enqueues a refresh event, connect producer and consumer via messaging context or span links; use parent-child only when execution truly continues the same operation.

## 9. Propagating Trace Context Across JVMs and Async Work

### 9.1. HTTP Request Context Does Not Cross Every Boundary Automatically

A distributed flow:

~~~mermaid
flowchart LR
    USER["Client"] --> API["Spring API JVM A"]
    API --> HTTP["HTTP CLIENT call"]
    HTTP --> INVENTORY["Inventory JVM B"]
    API --> CACHE["Shared Redis"]
    API --> QUEUE["Invalidate event"]
    QUEUE --> WORKER["Refresh worker JVM C"]
~~~

Across HTTP A→B, W3C `traceparent` propagates automatically when client and server are instrumented. Across queues, message propagation is required. With Redis as a **data cache**, A writing a value and C reading that key **never propagates trace context** from writer to reader.

Never treat a cache entry like a message from an earlier request. Two users reading `Product42` belong to two independent traces even when touching the same key.

### 9.2. Parent-Child on Direct Synchronous Hops

When JVM A calls JVM B during an HTTP request:

~~~text
Trace X:
  product-api HTTP SERVER (JVM A)
    └─ inventory-client HTTP CLIENT (JVM A)
         └─ inventory-api HTTP SERVER (JVM B)
              └─ inventory-db query
~~~

On B, the server span continues as a child of the remote parent context. If B starts a brand-new trace ID, inspect client instrumentation, trusted proxy forwarding, header filters, propagators, and sampling. **HTTP 200 never guarantees trace propagation succeeded.**

### 9.3. Context Inside Executors and Thread Pools Can Be Lost

Example:

~~~java
// MISSING propagation if the executor is uninstrumented.
executor.submit(() -> refreshCache(productId));
~~~

An HTTP thread's `ThreadLocal` trace scope does not automatically transfer to worker threads. Use:

- An instrumented `TaskExecutor` or context-propagating executor wrapper.
- Micrometer Context Propagation (e.g., context snapshot / `TaskDecorator` where supported).
- Proper OTel `Context` capture/restore lifecycle.
- Reactor Context propagation instead of `ThreadLocal` in WebFlux.
- Messaging headers across process boundaries.

Exact mechanisms and auto-propagation flags depend on Spring Boot, Reactor, and Micrometer versions. **Never blindly copy security contexts or tenant authority** alongside tracing context; authentication/authorization follow separate trust boundaries.

### 9.4. Scoped Contexts Must Be Closed to Prevent Trace Contamination

Thread pools reuse worker threads. If a trace context is activated on a worker and never restored, subsequent unrelated requests inherit the previous `traceId`.

Safe pattern:

~~~text
capture parent context
schedule work
on worker:
    restore captured context in a bounded scope
    start child/linked span
    try:
        execute work
    finally:
        end span
        close scope and restore previous context
~~~

Instrumentation libraries handle this automatically; manually setting MDC `traceId` without clearing it cross-contaminates logs and leaks correlation metadata across tenants.

### 9.5. Invalidation via Redis Pub/Sub or Brokers

A writer commits rev11 and emits invalidation:

~~~text
Trace A — write request:
  PATCH /products/{id}
    ├─ DB UPDATE rev11
    └─ event PRODUCER [ProductChanged rev11]

Trace B — background consumer:
  event CONSUMER
    ├─ Redis DEL / guarded revision update
    └─ Caffeine invalidation broadcast
~~~

If a message carries trace context and a consumer runs immediately, parent/consumer semantics may apply per instrumentation. If picked up from a transactional outbox **minutes later**, by multiple independent consumers, or in batches, **span links** or trace/correlation metadata fit much better than stretching the original HTTP span.

Never put `event.userId`, DTO payloads, raw Redis keys, or tokens into baggage or trace attributes. Record event type, stable source category, consumer group, outcomes, and lag metrics.

### 9.6. Lost or Delayed Events Need Dedicated Observability

~~~text
DB commit rev11 at T0
Outbox event inserted in same transaction
Consumer polls at T1
Redis invalidation completes at T2

commit-to-invalidation lag = T2 - T0
~~~

The HTTP request ending at T0 may lack a consumer span in the same trace due to sampling, retention, or async decoupling. Measure **lag via independent metrics**, using protected audit event IDs and consumer failure tracking. A trace showing `Redis DEL success` proves only **that command completed**—not that every JVM Caffeine L1 received invalidation.

### 9.7. Redis Pub/Sub Has No Durable Replay

If a JVM is offline when Pub/Sub fires an invalidation, it misses the event. Producer/consumer tracing exposes context gaps or explicit errors on existing spans, yet **cannot detect an event that was never delivered**. Add reconciliation/checkpoints, reconnect policies, watermarks/version checks, or durable delivery.

With Redis Streams consumer groups, one group load-balances events across members—do not assume every JVM receives every broadcast event. Match fan-out and metrics to actual topology.

### 9.8. Causally Related Traces Should Not Merge Into One

Example during a cache stampede:

~~~text
Trace A: Redis MISS -> loader Product42 -> DB
Trace B: Redis MISS -> waits for same-key loader
Trace C: Redis MISS -> waits then uses populated entry
~~~

These remain **three distinct request traces**. With a single-flight coordinator, A is the loader and B/C are waiters; tag `cache.load.role=loader|waiter` and wait duration instead of forcing independent requests to share a trace ID. Use structured correlation IDs or opaque key fingerprints in access-controlled logs to examine concurrent traces for the same hot key.

## 10. Latency Waterfall and Critical Path Analysis

### 10.1. Trace Duration Follows Timeline Geometry, Not Addition

~~~text
0ms          20ms          40ms          60ms           80ms
|-------------|-------------|-------------|--------------|

HTTP server         [=====================================]
Service logic           [================================]
Redis GET                 [======]
DB source load                    [======================]
Redis SET                                             [===]
Response serialization                                    [=]
~~~

When steps run sequentially, latency roughly equals non-overlapping segments plus overhead. When two sources run **in parallel**, end-to-end time tracks **`max(branch durations)`** rather than their sum. Never add all child span durations to compute response time, and never add Redis p99 + DB p99 to claim exact API p99.

### 10.2. Spotting Uninstrumented Gaps

A trace:

~~~text
HTTP GET [220ms]
  cache.lookup [5ms]
  source.load [100ms]
  cache.populate [5ms]

Unaccounted/overhead/queueing ~= 110ms
~~~

The missing 110 ms could be thread scheduling, queueing, security filters, JSON serialization, CPU contention, response writing, or simply missing instrumentation. Never guess "network" or "GC" without profiling and JVM metrics.

### 10.3. Redis RTT and Round Trips

Assuming a 2 ms remote Redis RTT:

~~~text
10 sequential Redis GETs:
    network-only lower-order estimate ~= 10 × 2 ms = 20 ms

1 MGET for 10 keys:
    ~ one network round trip + server/bytes cost
~~~

This is an **order-of-magnitude estimate**, not exact latency. `MGET` has payload/cross-slot constraints, while pipelining and parallel calls follow different semantics. Tracing Redis commands inside logical lookup spans immediately exposes sequential N+1 GETs vs. batched calls.

### 10.4. p95/p99 Differ Between HIT and MISS Paths

Suppose:

~~~text
Cache HIT ~ 8 ms
Cache MISS + DB load ~ 130 ms
HIT rate ~ 98%
~~~

Even at 98% HITs, the 2% MISS path can dominate p99 if every MISS is slower than every HIT. That is intuition rather than an exact percentile calculation from two means—use real histograms and inspect overlapping distributions.

Segment response latency by:

- Route + cache outcome.
- L1 HIT vs. Redis HIT vs. source MISS.
- Cache failure fallback vs. normal MISS.
- Cold start vs. warm steady state.
- Single-flight leader vs. waiter.
- Source retries vs. no retry.

**Inspecting only sampled traces** can distort path shares; rely on unsampled metrics for total counts.

### 10.5. Pool Contention Can Be the Critical Path

When Redis slows down, source fallback spikes and DB pools empty:

~~~text
cache.lookup [Redis timeout]            50ms
source admission / queue wait           80ms
DB pool connection acquisition          90ms
SQL SELECT                              25ms
response serialization                   5ms
TOTAL                                   ~250ms
~~~

Wrapping only SQL in a JDBC span fails to separate **admission wait** from **pool wait**. Pair semaphore/queue metrics, HikariCP metrics, logical fallback traces, and client timers—the fix may be bounding fallback rather than scaling DB CPU.

### 10.6. A Cache HIT Can Still Be Slow Due to Decoding

~~~text
Redis GET                       3ms
JSON deserialize               45ms
Business validation             7ms
Total cache.lookup             55ms
~~~

Adding Redis RAM or co-locating AZs will not fix 45 ms of decoding. Measure payload size distributions, allocations/GC, and serializer CPU with a profiler, enabling detailed decode spans selectively if justified over their overhead.

### 10.7. Concurrency and Tail Latency After TTL Expiration

When 1,000 requests MISS the same key simultaneously:

~~~text
Leader:
  cache miss -> load DB -> put cache

Followers:
  cache miss -> wait for leader's result
~~~

Follower spans should show `singleflight.wait` and `outcome=coalesced` rather than looking like 1,000 source loads. If lock leases expire or each JVM runs independent single-flight, multiple leaders appear. Watch duplicate loads, loader roles, and source QPS per window to spot stampedes.

## 11. Sampling: Keeping Signal Without Making Telemetry the Bottleneck

### 11.1. Head-Based vs. Tail-Based Sampling

| Approach | When decision happens | Pros | Cons |
| --- | --- | --- | --- |
| Head-based / probabilistic | At request start / parent receipt | Cheap, caps volume cleanly | Can miss rare errors and tail latency |
| Parent-based | Follows upstream decision | Keeps cross-service traces intact | Unsampled upstreams starve downstreams |
| Tail-based (Collector) | After spans arrive / trace nears end | Prioritizes slow/error traces | Buffer/memory/latency cost; needs complete spans |
| Rule-based | By permitted route/error/latency/context | Keeps critical signals | Risk of selection bias/cardinality/overhead |

**Tail sampling cannot recover spans already dropped before reaching the Collector.** If the app head-samples at 1%, the Collector can tail-select only within that 1% (per config), never seeing the rest of traffic. Design sampling end-to-end for your budget and topology.

### 11.2. Use Full-Traffic Metrics to Fill Trace Sampling Gaps

A 10% trace sampling rate does not mean HIT/MISS metrics sample at 10%; aggregate metrics measure 100% of lookups cheaply:

~~~text
cache.lookup attempts/s         50.000
valid HIT/s                     45.000
MISS/s                           4.000
cache IO errors/s                1.000
traces exported/s                budgeted small sample
~~~

Numbers are illustrative. Taking 100 error traces and declaring "100% cache error rate" mistakes a **biased sample** for full traffic.

### 11.3. Sensitive Sampling for Rare Errors and Cache Correctness

Prioritize keeping traces for:

- Redis timeouts / failovers.
- Cache decode errors / incompatible schemas.
- Rejected source fallbacks / source overload.
- Long `singleflight.wait` and stampedes.
- Invalidation lag/errors and rejected stale-fill guarded PUTs.
- Scope/revision mismatches (excluding PII).

Critical security faults still need dedicated alerts/logs/audits even if traces are unsampled. Never gate security enforcement on whether a trace was exported.

### 11.4. Telemetry Has Resource Budgets

Watch:

- Spans/sec and spans/request.
- Avg/p99 span size and attribute counts.
- Collector memory, queue depth, dropped spans, exporter retries.
- Tracing CPU/allocations/GC inside the JVM.
- Network egress and trace storage/retention cost.
- Ingest delay and late spans (especially async workers).

Never emit one span per item in a 100,000-element batch. Excessive span cardinality, labels, and raw SQL statements can cost more than Redis itself.

### 11.5. Tracer Failures Must Not Break Business Paths

If the OTLP endpoint becomes unreachable, record telemetry pipeline health/metrics and bound exporter retries—never block `GET /products` indefinitely trying to flush traces. Where security decisions demand durable auditing, **best-effort tracing never replaces transactional audit logs**.

### 11.6. Never Let Callers Control Sampling or Attributes Arbitrarily

Inbound `traceparent` comes from clients; trace context is not permission to inject arbitrary labels or force 100% tracing on expensive endpoints. Enforce trust boundaries, sampling override limits, and sanitization. Never copy arbitrary inbound baggage onto span attributes; allowlist strictly and exclude secrets.

## 12. Connecting Traces With Metrics, Logs, and Exemplars

### 12.1. Start Operational Questions From Metrics, Explain With Traces

~~~text
Alert: API p99 /products jumped from 80ms to 450ms.

Metrics:
    Redis GET p99 up?          -> check
    Redis timeout rate up?     -> check
    Cache MISS rate up?        -> check
    DB pool pending up?        -> check

Traces:
    Grab slow/error traces on the same route and window.
    Inspect cache.lookup -> source.load -> pool waits/HTTP retries.
Logs:
    Correlate traceId/spanId and config rollout/version.
~~~

Never generalize one weird trace to the whole fleet. Metrics show trends and rates; traces show individual journeys; logs and provider metrics confirm the cause.

### 12.2. Cache Metrics Need Clear Definitions

Suggested taxonomy:

| Logical metric | Purpose | Caveat |
| --- | --- | --- |
| `cache_lookup_total{cache,tier,outcome}` | HIT/MISS/ERROR/INVALID counts | Exact name depends on instrumentation |
| `cache_lookup_duration_seconds` | Lookup/serialize/validate latency | Must define span boundary |
| `cache_load_total{source,outcome}` | DB/vendor load, retries/failures | Avoid double-counting retries |
| `cache_populate_total{outcome}` | PUT success/failure | Distinct from load success |
| `cache_invalidation_lag_seconds` | Commit→invalidation lag | Needs trustworthy clocks/source signals |
| `cache_singleflight_wait_seconds` | Waiters waiting on loader | Crucial during stampedes |
| `cache_value_age_seconds` | Age of validated snapshots | `fetchedAt` differs from source `lastUpdated` |
| `redis_client_request_duration_seconds` | Client-side Redis RTT | Not DB latency |
| `jdbc_pool_pending_connections` | Pool contention | Exact name varies by registry/version |
| `http_server_requests_seconds` | Route latency | Prometheus naming varies by version |

These are **illustrative metric names**, not a promise Spring Boot/Micrometer emits these exact names automatically. Prometheus formatting (dots to underscores, histogram suffixes) varies by registry and instrumentation version.

### 12.3. Hit-Rate Formulas Must Separate Raw From Usable

~~~text
usable_hit_rate
  = validated_value_served_from_cache
    / logical_cache_lookup_attempts

raw_redis_hit_rate
  = redis_gets_returning_bytes
    / redis_get_requests

source_load_rate
  = authoritative_source_loads
    / application_requests
~~~

A Redis entry returning bytes with a stale or invalid schema is a raw hit, not a usable hit. When requests check L1 then L2, **never add denominators across tiers** into a meaningless "overall hit rate".

### 12.4. Exemplars: From Metric Data Points to Sample Traces

An exemplar attaches a sampled `traceId` to a histogram observation (where supported by backend/exporter/registry). When p99 spikes on a dashboard, operators can jump straight to a **trace linked to that specific bucket observation** rather than hunting logs randomly.

Caveats:

- Not every histogram bucket always carries an exemplar.
- The linked trace may have been dropped by sampling or retention.
- Exemplars do not turn metrics into per-user stores.
- Never attach raw cache keys or user IDs to exemplar labels.
- One trace's timing does not represent the entire p99 distribution.

### 12.5. Structured Log Correlation

~~~json
{
  "timestamp": "2026-12-05T02:00:00Z",
  "level": "WARN",
  "service": "product-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event": "cache_decode_failure",
  "cache": "productCard",
  "tier": "redis",
  "schema_version": "v4",
  "error_kind": "UNSUPPORTED_SCHEMA"
}
~~~

Illustrative log. Use active tracing context/MDC rather than generating random IDs in logs. Never log raw Redis values, bearer tokens, emails, addresses, full SQL parameters, or tenant secrets. Use controlled fingerprints only when permitted, and never promote them to high-cardinality metric labels.

### 12.6. Do Not Log by `spanId` Out of Scope

An HTTP request has one `traceId` yet **many `spanId`s**. Logging inside `cache.lookup` captures the cache `spanId`; logging in the HTTP controller captures the server `spanId`. Use `trace_id` to stitch logs across the whole journey and `span_id` to pinpoint the phase.

### 12.7. Freshness and Source Correctness Cannot Be Inferred From Duration

~~~text
HTTP status=200
cache.lookup outcome=hit
Redis GET=2ms
ProductCard revision=10
Required revision=11
~~~

The trace is ultra-fast yet the value **fails freshness**. Validate revision and scope on the read path, emitting mismatch metrics and fallback/error outcomes—never mistake low latency for correctness. Traces can record `revision_comparison=behind|ok` as a bounded outcome rather than raw revisions or user IDs.

### 12.8. Dashboards Open Along Three Axes

- **Route/client:** p50/p95/p99, 5xx, timeouts, trace exemplars.
- **Cache tier:** usable HIT/MISS/ERROR, Redis latency, Caffeine local hits, evictions/TTL.
- **Source/fallback:** DB QPS/pool, vendor 429/retries, source in-flight, invalidation lag, stale violations.

A dashboard with only hit rate and Redis memory misses **cache logic bugs, lost events, source overload, and retry-driven tail latency**.

## 13. Linking Traces to Invalidation, Freshness, and Correctness

### 13.1. Never Treat Redis `DEL` Completion as Cluster-Wide Consistency

A writer updates `Product42`:

~~~text
T0: DB COMMIT Product42 rev11
T1: Outbox event ProductChanged(rev11) dispatched
T2: Redis DEL Product42 succeeds
T3: JVM Caffeine L1 on another node still holds rev10 after missing event
T4: HTTP request on that node HITS L1 rev10
~~~

The writer's trace shows SQL/producer; the consumer's trace shows `DEL` succeeded; yet **nothing automatically proves every local L1 cache invalidated**. Design coherence/version checks, reconnect policies, and lag metrics.

### 13.2. Two Distinct Observation Journeys

**Write/commit path:**

~~~text
Trace W:
  PATCH /products/{id}
    ├─ authorization.check
    ├─ DB UPDATE Product42 rev11
    ├─ outbox INSERT ProductChanged
    └─ DB COMMIT [success]

Trace E (async):
  outbox.dispatch
    └─ message PRODUCER
       link/context: write trace if available

Trace C (consumer):
  message CONSUMER
    ├─ cache.invalidation [scope=product, revision_checked]
    │  └─ Redis DEL/requiredRevision update
    └─ event.ack
~~~

**Read path after update:**

~~~text
Trace R:
  GET /products/{id}
    ├─ cache.lookup [tier=l1, hit]
    ├─ cache.validate [requiredRevision=behind, outcome=invalid]
    └─ source.load / L2 fetch / fail according to freshness policy
~~~

In production, **never attach raw product IDs, user/tenant identifiers, or SQL parameters** to spans. Revision numbers can also be sensitive and high-cardinality; tag outcomes `behind|ok` while keeping specific revisions in protected audit logs if needed.

### 13.3. Transactional Outbox and Span Links

Committing an outbox row inside the DB transaction prevents "DB committed without saving event". Consumers may process the row seconds or minutes later, outside the request's direct child execution.

- Writer trace ends after commit.
- Dispatcher/consumer creates spans for its own execution.
- If the message safely and permissibly carries trace context, the consumer can **link** back to the producer span or follow messaging semantics per stack.
- Without stored context, correlate logs using a controlled business audit ID or opaque event ID rather than faking `parentSpanId`.
- Measure **outbox delivery latency** and commit-to-invalidation SLOs with metrics; sampled traces are not durable event logs.

### 13.4. Measuring Commit-to-Invalidation Lag

~~~text
committedAt       = T0 (authoritative commit clock)
invalidateApplied = T2 (cache acknowledged valid mutation)
lag               = T2 - T0
~~~

Caveats:

- Timestamps across two JVMs suffer clock skew; maintain time sync and track clock accuracy.
- Redis `DEL` success measures only the **remote cache call**, not Caffeine L1 eviction completion.
- If an event is dropped, **no consumer span exists**; use checkpoints and reconciliation to catch it.
- With retries/reordering, track both oldest pending event age and required-revision lag.
- Marking `event.processed=true` before durable work/acks complete masks failures.

### 13.5. Stale-Fill Races Need Guarded PUT and Response Tracing

Race:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as Source DB
    participant W as Writer B
    participant C as Shared Cache
    A->>DB: Load Product42 rev10
    DB-->>A: rev10
    Note over A: Waiting before PUT
    W->>DB: Commit rev11
    W->>C: Invalidate + advance generation
    A->>C: Guarded PUT rev10
    C-->>A: REJECT outdated generation
    Note over A: Must not blindly serve rev10 if freshness forbids it
~~~

Logical instrumentation:

~~~text
cache.populate:
    cache.guard.outcome = rejected
    cache.guard.reason  = generation_changed

product.read:
    response.freshness_decision = retry_authoritative | fail_closed
~~~

A rejected guarded PUT is healthy, yet Request A may still hold the old DTO in memory. For strict no-stale paths, verify **the final served outcome**—a trace showing `Redis SET skipped` does not guarantee the HTTP response was fresh.

### 13.6. Negative Caching Needs Distinct Outcome and Freshness Tracking

~~~text
cache.lookup:
    result_state = negative_hit
    negative_reason = not_found_verified
    age_bucket = <=5s
~~~

`NOT_FOUND` from the source can be cached conditionally. It differs from Redis timeouts, access denials, and decode failures. An authorization-scoped `404` can be a private response; never store it as global absence in a shared cache. Metrics and traces should separate `negative_hit` from `hit_valid` and `miss`.

### 13.7. Scope Mismatches Are Security Signals, Not Mere Cache Faults

Serving a cached entry for tenant `t18` under key `t17` is an **access-boundary breach**. Traces can record `cache.validation.outcome=scope_mismatch` and trigger an incident alert without ever exporting raw tenant IDs, keys, or values for casual inspection.

Never put auditing or authorization solely on the cache MISS path. A Spring `@Cacheable` HIT skips the method body; enforce authorization ahead of the cache interceptor or prove it architecturally.

### 13.8. Lost Events Require Reconciliation, Not Just "Turn On Tracing"

An undelivered event produces zero consumer spans. Sampled traces can never prove "no events were lost". You need:

- Checkpointed event logs/streams with proper retention.
- Source revision watermarks and periodic reconciliation.
- Reconnect policies for Caffeine/Redis invalidation subscribers.
- Queue lag and consumer error/retry/dead-letter monitoring.
- Tests for out-of-order, duplicate, and lost events plus cache version guards.

Tracing records **what ran**, not proof that every expected event occurred.

## 14. Trace-Driven Diagnostic Workflows: Pinpointing the Real Cause

### 14.1. General Runbook When p99 Degrades

~~~mermaid
flowchart TD
    ALERT["API p99/5xx rises"] --> RATE{"Cache HIT/MISS/ERROR shifted?"}
    RATE -- "MISS up" --> MISS["TTL/eviction/key churn, source load"]
    RATE -- "Redis ERROR up" --> REDIS["Pool, network, failover, timeout"]
    RATE -- "HIT stable" --> HITS["Decode, other source dependency, queue"]
    MISS --> SRC{"Source QPS/pool wait up?"}
    SRC -- Yes --> STAMP["Stampede, rate limiter, refresh overload"]
    SRC -- No --> PATH["Trace source query/HTTP latency"]
    REDIS --> FALL["Trace fallback admission and retries"]
    HITS --> LAT["Check CPU/GC/serialization and noncached calls"]
    STAMP --> GUARD["Single-flight, admission, TTL jitter"]
    PATH --> FIX["Fix query/network/source according to evidence"]
    FALL --> FIX
    LAT --> FIX
~~~

Branches can overlap. Use metrics to gauge **scope and timing**, traces to inspect specific journeys, and logs/provider metrics to confirm root causes.

### 14.2. Case A — Slow Redis GET

~~~text
HTTP GET                 500ms
  cache.lookup            430ms
    Redis GET             425ms
  response                 20ms
~~~

Do not immediately scale Redis CPU. Check connection pool pending, DNS/TLS reconnects, cluster redirects, packet loss/cross-AZ RTT, payload size, and Redis server slowlog/latency metrics. If the server executes fast while the client span is long, the fault sits in **client/transport**, not hit ratio.

### 14.3. Case B — DB/Source Overloaded After TTL Expiry

~~~text
At 10:00:00:
    cache MISS/s jumps suddenly
    source.load spans cluster densely
    JDBC pool wait p99 spikes
    API p99 spikes
~~~

Check synchronized hot-key TTLs, mass evictions, prefix-changing deployments, per-JVM single-flight, and duplicate cross-JVM loads. Consider TTL jitter + bounded refresh/loads without stretching TTL past freshness contracts. Traces reveal the source-load path while metrics quantify true request volumes.

### 14.4. Case C — HIT Still Slow Due to Deserialization/Validation

~~~text
cache.lookup total 96ms
  Redis GET        4ms
  decode JSON     60ms
  validate DTO    25ms
~~~

Check object allocations, payload p95/p99, Jackson modules, compression, decryption/KMS round trips, and GC. If decode spans add overhead, profile in authorized environments with sampling. Never add Redis RAM when `GET` itself took only 4 ms.

### 14.5. Case D — Cache I/O Error Masked by Successful Fallback

~~~text
HTTP GET 200 [480ms]
  cache.lookup [RedisTimeout]
  source.fallback [admitted]
    JDBC SELECT [220ms]
  cache.populate [failed]
~~~

The API succeeded while fallback loaded the DB—dangerous under higher traffic. Alert on cache errors, source admission/DB saturation, retry budgets, and source fallback success rate. An HTTP 200 does not prove the cache is healthy.

### 14.6. Case E — Trace Shows No DB Span

Possible reasons:

- Cache HIT genuinely skipped the query.
- Spring interceptor returned before the method body.
- JDBC instrumentation is disabled.
- Request failed authorization early.
- DB call ran in another service where context propagation broke.
- Head sampling, partial trace, or collector drop.
- Control flow simply skipped the query branch.

Cross-check DB QPS, connection pools, redacted SQL logs, and instrumentation tests. **Never declare a cache HIT solely from the absence of a SQL span.**

### 14.7. Case F — Multiple Traces for the Same Hot Key

When 1,000 requests MISS together:

~~~text
Trace A: loader, DB SELECT.
Trace B: waiter, coalesced result.
Trace C: waiter, timed out; starts own load.
Trace D: loader on another JVM.
~~~

Track duplicate load ratio, `singleflight.wait` duration, lock lease expiry, and cross-instance coordination. Separate trace IDs are right; correlate shared keys via protected logs or aggregate counts rather than forging one merged trace.

### 14.8. Case G — Cache HIT Yet Wrong Data

A trace:

~~~text
cache.lookup outcome=hit
cache.validate outcome=behind_required_revision
source.load missing
response.success=true
~~~

Source freshness policy may have been bypassed. Check read-path business validation, after-commit invalidation, event lag, offline Caffeine L1 nodes, and guarded PUT races. **This is a correctness bug**, not fixed by tuning p99.

### 14.9. Case H — Trace Drops After Switching to Async

If the HTTP span finishes before the executor runs, child spans split into a new trace or logs lose `traceId`:

- Inspect instrumented executors / `TaskDecorator` / context propagation.
- Inspect Reactor context, thread hops, and callback boundaries.
- Verify scope close/restore in workers.
- For queues, check message headers and consumer extraction/link policy.
- Never leak a previous request's context onto unrelated background tasks.

### 14.10. What an Investigation Report Needs

~~~text
Incident timeframe:
  Start, end, affected service versions/JVMs/regions.

Symptoms:
  API p99/5xx, cache hit/miss/error, source QPS.

Evidence:
  A few representative trace IDs (access controlled).
  Redis client/server metrics, pool waits, logs.

Hypothesis:
  e.g. TTL avalanche + no global loader budget.

Reproduction:
  Staging load, fixed key distribution, same TTL settings.

Mitigation:
  Rate limit fallback, stop prewarm, adjust cache policy.

Correctness:
  No stale/tenant-scope violations.

Verification:
  p99 and source QPS recover, no sampling bias claim.
~~~

Never cherry-pick one healthy trace after recovery to dismiss an earlier outage. Match time window, build version, traffic mix, and trace sampling to the incident window.

## 15. Testing Tracing and Verifying Multi-Tier Instrumentation

### 15.1. Seeing Spans Appear Does Not Mean Parent-Child Links Are Right

A tracing integration test must verify:

- HTTP server span starts or continues inbound trace context.
- Logical `cache.lookup` span appears on **both HIT and MISS** if required by design.
- Redis/JDBC/HTTP `CLIENT` spans sit properly as children under the active scope.
- On Redis GET HIT, no unnecessary source-loader runs.
- On MISS, `source.load`, source `CLIENT` spans, and `cache.populate` emit proper outcomes.
- On GET error, the cache child span records the error while source fallback stays bounded.
- Zero duplicate spans from agent + library double-instrumenting.
- Async worker/message spans link or continue context per architecture.
- Logs match `traceId`/`spanId` across services.
- Zero raw keys, tokens, or PII appear in attributes or logs.

Asserting "span count == 10" **is not enough**: extra instrumentation can raise counts while breaking topology. Assert span names, kinds, parent IDs, and critical outcomes on **spans you own**, recognizing auto-instrumented span names can evolve across versions.

### 15.2. Separate Test Layers

| Test layer | Tools / approach | What it proves |
| --- | --- | --- |
| Unit test custom cache adapter | Fake cache/source + recording `Observation` handler | Logical HIT/MISS/ERROR outcomes |
| Spring integration | Spring-managed bean, HTTP test, cache provider | Real proxy/advisor and observation scope |
| Redis integration | Redis Testcontainers or test instance | Real GET/SET command spans and errors |
| JDBC test | Instrumented test DB/datasource | Source spans, SQL calls, and pool behavior |
| HTTP propagation | Mock upstream service capturing headers | `traceparent` and remote parent continuation |
| Async propagation | Executor/reactor/event tests | Context neither lost nor leaked between tasks |
| Multi-JVM test | Two Spring processes, shared Redis | Trace ID across HTTP; separate traces per key |
| Load/fault staging | Controlled traffic, Redis/DB fault injection | Overhead, sampling, source budget, p99 |

Never run destructive Redis/DB commands in production or test with real user accounts. Use isolated test namespaces and synthetic credentials.

### 15.3. Test A — L1 HIT Makes Zero Redis/DB Calls

~~~text
Setup:
    Seed Caffeine L1 with valid ProductCard.
    Reset Redis/DB mock request counters.
    Send HTTP GET /products/42/card.

Expect:
    HTTP root span.
    cache.lookup tier=l1, outcome=hit.
    Redis outbound count = 0.
    DB source load count = 0.
    ProductCard matches trusted tenant and freshness.
~~~

If `cache.lookup` is absent on HITs despite design requirements, you likely instrumented **inside the `@Cacheable` method** instead of around the cache advisor.

### 15.4. Test B — L1 MISS, Redis L2 HIT

~~~text
Setup:
    Caffeine empty.
    Redis contains validated ProductCard rev10.
    DB has same authoritative rev10.

Expect:
    L1 miss, Redis logical hit.
    Redis GET command span present when client instrumentation enabled.
    No DB select for ProductCard data.
    Caffeine may populate after Redis hit.
    Consistent traceId and parent chain.
~~~

A DB authorization check might still appear; assertions should forbid **source loads of cached data**, not blindly forbid every DB call.

### 15.5. Test C — Both Tiers MISS and Populate

~~~text
Setup:
    Both caches empty.
    DB returns ProductCard rev11.

Expect:
    L1 miss -> Redis miss -> source.load
    JDBC SELECT under source.load if instrumented
    Redis SET / L1 populate according to policy
    HTTP 200 with valid DTO

Follow-up request:
    HIT path with fewer source calls.
~~~

If `RedisCacheManager` serializes values yet Redis GET/SET command spans are missing in tests, that points to **missing client instrumentation**, not a broken cache.

### 15.6. Test D — Redis Timeout With Permitted Source Fallback

~~~text
Setup:
    Redis client simulates timeout.
    DB/source healthy, fallback limiter has capacity.

Expect:
    cache.lookup outcome=error (not miss).
    cache I/O error metric increases.
    source.fallback admitted and source.load succeeds.
    HTTP success only if business contract allows.
    Cache put failure separately recorded if it occurs.
~~~

Add a control case when the fallback limiter has no permits left: the API must return a controlled error or policy-validated stale copy rather than hitting the source unchecked.

### 15.7. Test E — Redis Has Bytes Yet Deserialization Fails

~~~text
Redis GET: bytes exist; command status=OK.
Decoder: unsupported schema / malformed value.
Logical cache.lookup: outcome=invalid or error.
Source load: policy-dependent, bounded.
HTTP: never returns corrupted DTO.
~~~

Never label a decoder failure a Redis transport timeout. Redis client span status and logical adapter status can validly differ.

### 15.8. Test F — Trace Context Propagation Over HTTP and Executors

For HTTP:

1. Send a valid inbound `traceparent` to Service A.
2. Have A call B via the instrumented HTTP client.
3. Have B send trace context/telemetry to a test collector.
4. Assert B's trace ID **equals A's trace ID** absent intentional trust-boundary resets.
5. Assert B's server span has the proper remote parent relationship, not just a manually copied string ID.

For executors:

1. A submits a child task within the request scope.
2. A worker runs the task on an instrumented/context-wrapped executor.
3. Assert the child span has the designed parent context or link.
4. Submit an **unrelated** task on the same thread pool.
5. Assert it does not inherit the earlier request's trace ID due to missing scope cleanup.

Use an in-memory/recording tracer/exporter suited to your OTel SDK version in integration tests. Never depend on a 1%-sampled backend to assert individual test traces.

### 15.9. Test G — Outbox Consumer, Delay, and Span Links

~~~text
1. Writer API updates rev11 + commits outbox record.
2. Dispatcher reads event after a controlled delay.
3. Consumer invalidates Redis and optionally Caffeine.
4. Assert consumer span belongs to async execution.
5. If carrying trace context, assert link/parent per design.
6. Assert commit-to-invalidation lag metric recorded.
7. Drop an event and test reconciliation detects gap.
8. Replay duplicate/out-of-order and verify idempotency.
~~~

Do not expect a single trace to hold both writer API and consumer minutes later under head/tail sampling and retention limits. **Trace sampling never replaces durable event tracking.**

### 15.10. Test H — Stale-Fill Race With Barriers

~~~text
Thread A:
    read Product42 rev10 from DB
    pause before Redis guarded PUT

Thread B:
    commit Product42 rev11
    advance requiredRevision/generation
    release thread A

Thread A:
    PUT rejected (generation changed)
    response must not serve rev10 if policy forbids stale
~~~

Assert both business correctness **and** observability:

~~~text
cache.populate guard.outcome=rejected
cache.guard.reason=generation_changed
HTTP outcome=retry_authoritative | fail_closed
stale-read violation counter remains 0
~~~

Seeing only "PUT rejected" does not prove the final HTTP response was clean if Thread A still held `ProductCard` rev10 in memory.

### 15.11. Test I — Controlled Load and Trace Overhead

Compare configurations under identical workloads:

~~~text
A. Tracing disabled, metrics enabled.
B. Sampling 1% with logical cache spans.
C. Sampling 10% with Redis/JDBC client spans.
D. Higher rate in isolated staging for debugging.
~~~

Measure API throughput, p95/p99, heap allocations/GC, exporter queues, dropped spans, and CPU. Never declare "tracing is zero-overhead" from a few requests; test hot cache paths where per-hit span cost adds up quickly. Never run 100% verbose tracing long-term in production without sizing capacity and privacy.

### 15.12. Telemetry Data Governance Checks

An automated test can feed synthetic keys containing `test@example.test` and `test-secret-token` and assert:

- Neither string appears in span names, attributes, or events.
- Neither appears in structured logs or metric labels.
- `http.route` uses path templates instead of concrete IDs.
- `db.statement` excludes sensitive bind values.
- Outbound baggage carries zero secrets to vendors.
- Label cardinality stays within the allowlist.

Never use real credentials to test redaction; use non-sensitive sentinels and inspect exported telemetry before shipping to production.

## 16. Capstone Lab: Building End-to-End Tracing for `DATA_CACHING`

### 16.1. Context

You run a Spring Boot service across 3 JVMs with shared Redis, local Caffeine, and PostgreSQL as authoritative source. A downstream vendor API supplies extra metadata. An outbox invalidates caches after commits.

~~~mermaid
flowchart LR
    USER["Client"] --> A["product-api JVM A"]
    USER --> B["product-api JVM B"]
    A --> L1A{"Caffeine A"}
    B --> L1B{"Caffeine B"}
    L1A --> R[("Redis L2")]
    L1B --> R
    R --> DB[("PostgreSQL")]
    A --> V["Vendor HTTP API"]
    A --> E["Outbox events"]
    E --> W["Refresh/invalidation worker"]
    W --> R
~~~

*Note:* The Redis→DB arrow here illustrates the logical path where a **cache MISS triggers the app to query DB**, not Redis calling PostgreSQL directly.

Endpoints:

~~~text
GET   /products/{id}/card
GET   /products/{id}/availability
PATCH /products/{id}/price
GET   /public/catalog?locale=vi-VN
~~~

`ProductCard` DTOs can cache with tailored TTL/freshness; availability and checkout pricing require authoritative verification per contract. Accounts/tenants must be authenticated and scoped properly.

### 16.2. Task 1 — Baseline and Span Mapping

1. Enable HTTP server tracing in staging and configure `service.name`, environment, and build version.
2. Select the Micrometer Tracing/OpenTelemetry pipeline matching your Spring Boot version.
3. Export OTLP to a collector/test backend without blocking requests on collector faults.
4. Trigger a `GET ProductCard` cache MISS to verify root and source spans.
5. Document which spans are **automatic** and which require manual additions.
6. Use the same `traceId` to find the request's redacted logs.
7. Verify zero tokens, raw cache keys, or emails appear in traces.

### 16.3. Task 2 — Per-Tier Visibility

1. Add logical observation `cache.lookup` with `cache.name`, `cache.tier`, and `cache.outcome`.
2. Trigger an L1 HIT: verify zero unnecessary Redis/SQL source spans appear.
3. Trigger an L1 MISS + Redis HIT: verify Redis GET and Caffeine put.
4. Trigger an L1/L2 MISS: verify `source.load`, JDBC SELECT, and `cache.populate`.
5. Verify a Redis raw HIT failing deserialization records **invalid/error**, never usable HIT.
6. Measure Caffeine hit/miss separately from Redis hit/miss without blindly summing denominators.
7. Test `MGET`/batch lookups and observe reduced Redis RTTs.

### 16.4. Task 3 — Downstream HTTP and Context Propagation

1. Call the vendor API using Boot-managed `RestClient.Builder` or an instrumented client.
2. Propagate trace context over HTTP to a mock test service.
3. Assert the trace ID connects Server A and Server B.
4. Trigger HTTP client timeouts/retries within deadline and inspect each attempt and backoff.
5. Verify Baggage leaks no sensitive data to the vendor.
6. Run a refresh task via an executor and verify context neither drops nor leaks.

### 16.5. Task 4 — Tracing Failures and Source Load

1. Simulate a Redis timeout while DB stays healthy; measure admitted fallback and source pool wait.
2. Simulate a Redis outage with 100 concurrent requests on one key and 100 on distinct keys.
3. Compare source QPS before/after single-flight, bulkheads, and rate limits.
4. Inject invalid-schema values in Redis; verify Redis command success alongside decode failure.
5. Simulate a downstream HTTP `429`; measure retry budgets and rate-limit handling.
6. Confirm HTTP 5xx or graceful fallbacks follow business rules without fabricating data.

### 16.6. Task 5 — Invalidation and Stale-Fill Races

1. Writer commits Product42 rev11 with a transactional outbox.
2. Consumer receives the event, invalidates Redis, and advances generation/required revision.
3. Trace writer and consumer spans, using span links where appropriate.
4. Measure commit-to-invalidation lag and event retry/backlog metrics.
5. Temporarily disconnect JVM B to test missed Caffeine invalidations.
6. Use a barrier so loader rev10 tries to put after rev11; verify the guard rejects it.
7. Verify the read path never serves stale rev10 when policy forbids it.
8. Remember traces are supplemental; add reconciliation and revision validation for correctness.

### 16.7. Task 6 — Sampling, Metrics, and Dashboards

1. Build dashboards for API p50/p95/p99 and 5xx per route.
2. Add logical cache HIT/MISS/ERROR metrics, Redis RTT, and source QPS.
3. Add source pool pending/wait, retry counts, invalidation lag, and stale violations.
4. Inspect trace exemplars from a histogram if supported by your backend.
5. Compare 1% vs. 10% head sampling and measure trace volume/overhead.
6. Watch collector dropped spans, queue memory, exporter retries, and retention.
7. Confirm metrics remain complete even when request traces are dropped by sampling.

### 16.8. Comparison Table Under Identical Workloads

| Metric | No cache | Caffeine L1 | Redis L2 + Caffeine | Redis fault + source fallback |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure | Measure |
| API errors/timeouts | Measure | Measure | Measure | Measure |
| L1 usable HIT/MISS | N/A | Measure | Measure | Measure |
| Redis raw HIT/MISS/ERROR | N/A | N/A | Measure | Measure |
| Logical invalid/stale decisions | N/A | Measure | Measure | Measure |
| Redis command p95/p99 | N/A | N/A | Measure | Measure |
| JDBC/DB QPS and pool wait | Measure | Measure | Measure | Measure |
| Vendor HTTP calls/retries | Measure | Measure | Measure | Measure |
| Single-flight wait/duplicates | N/A | Measure | Measure | Measure |
| Commit→invalidation lag | Measure if any | Measure | Measure | Measure |
| Stale-read/scope violations | Measure | Measure | Measure | Measure |
| Spans/request & dropped spans | Measure | Measure | Measure | Measure |
| Tracing CPU/heap overhead | Measure | Measure | Measure | Measure |

This is a **template table**, not benchmark results. Keep traffic mix, key distribution, JVM count, DB capacity, TTLs, and sampling policies comparable. Measure cold-start vs. warm steady-state, expiry bursts, and outage/fallback separately—never strip failed requests out of availability or latency analyses.

### 16.9. Self-Assessment Questions

- How do traces differ from metrics and logs in purpose?
- What are `traceId` and `spanId`, and how do parent/child relationships differ from span links?
- Does a Redis key automatically pass trace context from writer to reader?
- What are W3C `traceparent`/`tracestate` used for? Are they credentials?
- Why shouldn't tenant IDs, tokens, or raw cache keys be placed into baggage?
- Should a Caffeine cache HIT produce a Redis client span?
- Why doesn't Redis GET command success prove a usable cache HIT?
- Which outcomes should logical `cache.lookup` record?
- Does a `@Cacheable` HIT run the method body where you placed an `Observation`?
- Can a facade span tell HIT from MISS without instrumenting the cache adapter?
- Why shouldn't product IDs be embedded in span names?
- Does a 100-key `MGET` necessarily create 100 command spans?
- When a Redis GET span is slow, how do you separate client pool wait from server execution?
- Does a JDBC span always include connection pool acquire time?
- Does Spring Boot Actuator automatically generate full JDBC/Redis spans on every version?
- What does an outbound HTTP client need to propagate `traceparent`?
- When a SaaS partner lacks tracing, which spans do you see?
- Why shouldn't a background outbox consumer always be parented to the writer HTTP request?
- What causes async `ThreadLocal` context loss or leaks?
- If an invalidation event is completely lost, does tracing catch every case automatically?
- Why doesn't Redis `DEL` success guarantee all JVM L1s are free of stale data?
- Does a rejected guarded PUT automatically guarantee the HTTP response isn't stale?
- How do two sequential Redis GETs differ from `MGET`/batching on a trace waterfall?
- Why shouldn't you add Redis p99 + DB p99 to estimate API p99?
- How does head sampling differ from tail sampling, and can the Collector recover already-dropped spans?
- How do exemplars link a histogram metric to a sample trace?
- If a trace has no SQL span, is that enough to prove a cache HIT?
- Can a Redis ERROR child span validly coexist with an HTTP 200 root span?
- How do you test context propagation across two JVMs and an executor without real secrets?
- Which metrics prove a cache speeds up responses without overloading sources, increasing errors, or serving stale data?

**Conclusion:** Within **Observability**, **correlating traces across application, cache, and data source** requires observing both **logical cache decisions** (HIT/MISS/ERROR/INVALID) and **Redis/JDBC/HTTP client operations**, linking spans properly via parent-child or span links across HTTP, worker, and event boundaries. Micrometer Observation/Tracing and OpenTelemetry provide the plumbing, yet instrumentation, sampling, propagation, attribute schemas, and privacy must be verified in real tests. Combining **waterfalls/critical paths, p95/p99 metrics, usable cache HITs, source QPS, pool wait, retries, invalidation lag, and freshness** separates requests that are fast and accurate from requests that are fast yet stale or cross-scoped. That lets `DATA_CACHING` optimize **latency, source load, and cost** while defending **correctness, freshness, and capacity**.
