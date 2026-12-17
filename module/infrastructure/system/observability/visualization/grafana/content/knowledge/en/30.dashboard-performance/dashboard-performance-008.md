# Evaluating Query Caching by Backend and Supported Edition

## 1. Why Must You Identify Where Caching Lives?

A Grafana dashboard monitoring checkout has 20 panels. On every open, Grafana queries Prometheus for request rate and p95, Loki for error logs, and Tempo for traces. When multiple on-call engineers open the dashboard concurrently, backends receive duplicate queries. Operations wants to enable caching to lower latency and data-source load.

After enabling caching, the dashboard loads faster, yet two risks emerge:

- **Data is no longer fresh enough:** a panel shows stale results during an active incident;
- **Enabling at the wrong layer:** Grafana query cache is turned on while Prometheus/Loki/Mimir already cache; cost increases with negligible benefit.

Another scenario: a team runs Grafana OSS, cannot find Grafana query caching in settings, and concludes the entire stack cannot cache. That conclusion is wrong because **backends such as Loki, Mimir, and Tempo provide their own caches independent of Grafana edition**.

This lesson belongs to the **Dashboard Performance** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Grafana dashboards query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. In this context, the goal is **evaluating query caching accurately by backend and supported edition**, choosing beneficial cache layers, measuring effectiveness, and keeping data freshness within acceptable limits.

> **Principle:** Before enabling caching, identify **who executes the query, which layer caches, what kind of result is stored, how keys are distinguished, how long TTL lasts, who shares the cache, and maximum tolerated staleness**. Caching is a performance optimization; it never replaces query design, access control, or freshness monitoring.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish browser/editor caching, Grafana query/resource caching, datasource/backend result caching, query-frontend caching, and storage caching.
2. Identify Grafana's built-in query caching availability in **Grafana Enterprise/Grafana Cloud** alongside Grafana OSS limitations.
3. Verify whether a datasource/plugin supports Grafana query caching before configuring it.
4. Explain cache keys, TTL, cache hit/miss, eviction, negative caching, and cache invalidation operationally.
5. Assess when caching helps time-series queries, non-time-series queries, logs, traces, and resource requests.
6. Separate Grafana query caching from native caches in Prometheus-compatible backends, Loki, Mimir, Tempo, or compatible services.
7. Design cache TTLs around update cadence, ingestion delay, dashboard refresh, and freshness SLOs.
8. Recognize stale data, cache stampedes, cache fragmentation, high cardinality, and unshared caches across replicas.
9. Measure hit ratio, latency, backend load, memory, evictions, and data quality after enabling caching.
10. Build a cache selection matrix by edition, backend, workload, and cost.

## 2. Query Caching Is Not a Single Layer

### 2.1. Common Caching Layers

| Layer | What Is Stored? | Location | Example |
|---|---|---|---|
| **Browser/UI cache** | Results or metadata serving UI/query editor | User browser | Editor metadata caching, browser cache |
| **Grafana query cache** | Data frames from datasource queries | Grafana server/cache backend | Grafana Enterprise/Cloud query caching |
| **Grafana resource cache** | HTTP resource request responses from datasource plugins | Grafana server/cache backend | Plugin metadata/resource lists |
| **Datasource/backend result cache** | Query results or computed partial results | Query frontend/backend | Mimir query-frontend, Loki results cache |
| **Backend data cache** | Chunks, indexes, bloom filters, parquet pages, or object metadata | Backend/storage components | Loki chunks, Tempo cache roles |
| **Storage/OS cache** | Read blocks/pages/files/objects | Storage node or OS | Page cache, object-store gateway |

A single query can traverse multiple layers. If Grafana query cache hits, the backend never sees the query. If Grafana misses yet Mimir query-frontend hits, Mimir skips full querier execution. If both miss, the backend reads storage structures and may still hit chunk/index caches.

### 2.2. Query Path Diagram

```mermaid
flowchart LR
    A[Browser / Dashboard]
    B[Grafana Query Engine]
    C[Grafana Query Cache]
    D[Datasource Plugin]
    E[Backend Query Frontend]
    F[Backend Result Cache]
    G[Querier / Query Engine]
    H[Chunk / Index / Storage Cache]
    I[Storage]
    A --> B --> C
    C -->|Hit| A
    C -->|Miss| D --> E --> F
    F -->|Hit| A
    F -->|Miss| G --> H --> I
    I --> H --> G --> F --> E --> D --> B --> A
```

This is a conceptual model; not every datasource includes every layer, and actual ordering depends on architecture. Browsers may also cache metadata or plugin resources independently.

### 2.3. Distinguish Query Cache and Resource Cache

In Grafana, a **query** requests structured data frames for visualizations or transformations. A **resource request** is an HTTP plugin call fetching info/resources such as database lists or metadata.

Resource caching can speed up opening dropdowns, discovering labels, or fetching metadata without directly caching time series panel results. Thus:

- Slow panel loads are not necessarily resource metadata issues;
- Slow variable dropdowns are not necessarily PromQL range query issues;
- Enabling query cache does not automatically speed up every resource request;
- Measure each request type separately.

## 3. Capabilities by Grafana Edition

### 3.1. Overview Support Matrix

| Platform/Edition | Grafana-Side Query/Resource Caching | Backend Caching |
|---|---|---|
| **Grafana OSS** | Built-in query/resource caching is documented by Grafana as **unavailable** | Can use caches in Loki, Mimir, Tempo, Thanos, or other backends |
| **Grafana Enterprise** | **Available**; enabled globally and per datasource | Can simultaneously leverage backend caches |
| **Grafana Cloud** | **Available**; exact capabilities and controls depend on managed environment | Cloud backend services provide their own caches |
| **Grafana with datasource plugins** | Plugin-dependent; built-in query caching supports built-in datasources and compatible backend plugins | Plugins/backends may provide their own caching |

**Key distinction:** Grafana OSS lacking Grafana-side query/resource caching does not mean OSS stacks lack caching. Open-source Loki, Mimir, and Tempo offer rich native caching. Conversely, having Grafana Enterprise/Cloud **does not automatically enable query caching for every datasource**.

### 3.2. Prerequisites for Built-In Grafana Query Caching

According to current Grafana documentation:

- Query/resource caching is available in **Grafana Enterprise and Grafana Cloud**;
- The feature can be enabled in global Grafana configuration;
- Caching must be enabled individually per datasource; by default, datasource queries are **not automatically cached**;
- Supports built-in data sources and backend datasource plugins extending `DataSourceWithBackend` in `@grafana/runtime`;
- If no Cache tab appears in datasource settings while the feature is enabled, that datasource does not support it in the current setup;
- CloudWatch datasource Logs Insights is an example exception that does not support query caching due to how logs are requested.

Menu details, config keys, and plugin support can vary by version/edition. Before designing, inspect **Grafana version, license/Cloud plan, datasource plugin version, and the actual datasource Cache tab**.

### 3.3. Global Configuration Does Not Auto-Enable Every Datasource

Grafana Enterprise uses a `[caching]` config section. Enabling it globally merely allows caching to be used; each datasource must still be enabled individually. Global configuration also sets cache backend, default TTL, max TTL limits, entry size caps, and timeouts depending on version.

Documented Grafana cache backends include:

- **In-memory:** simple, yet grows Grafana's memory footprint and is not shared across multiple Grafana replicas;
- **Redis:** shared cache suited when an external backend is needed;
- **Memcached:** shared cache commonly used for query caching workloads.

For production, Grafana documentation recommends Redis or Memcached over in-memory caching to prevent Grafana memory bloat and per-process isolation.

### 3.4. Verify in UI/Runtime Instead of Guessing from Edition Name

Verification workflow:

1. Confirm Grafana edition/version/Cloud stack.
2. Confirm the query caching feature is enabled globally (if self-managed Enterprise).
3. Open Connections → Data sources (menu name may vary).
4. Select the datasource under evaluation.
5. Check whether a Cache section/tab exists and its Enable state.
6. Confirm the plugin supports query caching.
7. Inspect configured TTL and cache backend.
8. Run a repeated query in a test setup and observe hit/miss/latency.

Do not grant Admin rights or alter production config just to check for a Cache tab. If unprivileged, ask an administrator for approved configuration evidence.

### 3.5. Browser Caching Does Not Equal Enterprise Query Caching

Some datasources/plugins offer separate browser caching or editor/metadata caching options. For example, the Prometheus datasource provides **Cache level** for editor queries and **Incremental querying (beta)** in supported versions. These are datasource/version features and must not be called Grafana server-side query caching.

When evaluating, note explicitly:

- Does the cache reside in the browser or on the Grafana server?
- Is it shared across multiple users?
- Does it apply to panel queries or only editor/metadata?
- Is it a beta feature with version caveats?
- Does it cache older points and fetch only incremental deltas, or cache full results?

## 4. Cache Keys, TTL, and Cache Hit Opportunities

### 4.1. Cache Keys Determine Which Queries Reuse Results

Grafana documentation describes query cache keys using three components:

1. **Datasource instance**;
2. **Query**;
3. **Time range**.

Hence, two similar-looking requests with a different datasource, query, or time range may not share a cache entry. Additional details depend on plugin and backend; never assume all variables/headers/tenants behave identically.

### 4.2. Time-Series Queries

For time-series queries, Grafana uses **panel interval** to round the time range to nearby cache intervals, improving cache sharing across repeated requests. Interval relates to:

\[
\text{Panel interval} \approx
\frac{\text{Dashboard time range}}{\text{Max data points}}
\]

Example:

- Dashboard range: Last 7 days;
- Max data points: 1000;
- Interval approximately 7d/1000 ≈ 10 minutes.

In this example, Grafana may serve cached data for the panel for up to roughly 10 minutes before rounding requires fetching fresh data. A wider panel or higher Max data points yields a smaller interval and thus fetches new data more often.

**Implication:** Long dashboard ranges and lower point counts hit cache better, while accepting lower resolution and multi-second/minute lag.

### 4.3. Non-Time-Series Queries

For table or SQL queries independent of panel width/time range:

- Interval rounding has little effect;
- Grafana reuses cache only when query and time range match the same cache key within TTL;
- Cache cannot stitch part of an old result into a wider new range.

Example:

| Request | Reuse Potential |
|---|---|
| Query Q, from `t0` to `t1` | Cacheable |
| Query Q, same `t0` to `t1` within TTL | Can hit |
| Query Q, from `t0` to `t2` | Needs fresh query for full range |
| Query Q2, same time range | Different cache key if query differs |

### 4.4. TTL Is a Retention Limit, Not a Freshness Guarantee

**TTL (Time To Live)** is how long a cache entry remains valid before expiring or needing refresh. Compare TTL against:

- Scrape/ingestion cadence;
- Ingestion lag and backfills;
- Rate of data change;
- Dashboard freshness SLO;
- Query purpose: realtime, troubleshooting, or reporting;
- Panel time range and interval.

A 5-minute cache TTL can suit a 30-day capacity dashboard, yet fail an incident panel needing second-by-second responsiveness. A short TTL also cannot guarantee fresh data if downstream backend caches or slow ingestion lag behind.

### 4.5. Multi-Layer TTLs Must Be Evaluated Together

Suppose:

- Grafana query cache TTL = 60 seconds;
- Mimir results cache TTL = 10 minutes;
- Backend ingest delay = 2 minutes.

Expiring or clearing Grafana cache **does not guarantee** Mimir holds fresh data; Mimir can serve its cached result. Conversely, a backend cache miss alongside a Grafana hit means Grafana never calls the backend. Evaluate the entire path and actual output freshness.

### 4.6. Do Not Apply One Fixed TTL to an Entire Dashboard

One dashboard can hold:

| Panel | Update Sensitivity | Suggested Trial TTL |
|---|---|---|
| Incident error rate | Very time-sensitive | Short or uncached if freshness cannot be assured |
| 30-day capacity | Long-term trend | Can be longer |
| Deployment history | Infrequently changing data | Can cache longer |
| Variable label values | Changes on deploys | Match label churn speed |
| Recent 5-minute logs | Continuous arrival | Check ingestion delay and result cache |
| Trace search | Workload-driven search | Evaluate backend/frontend caches separately |

Actual values must come from measurement and policy, never copying an example TTL as default.

## 5. Evaluating by Backend: Prometheus and Prometheus-Compatible

### 5.1. Separate Grafana Cache from Prometheus Datasource Caching

Grafana documentation notes that certain datasources, including **Prometheus**, cache queries themselves; thus Grafana query caching may offer limited extra improvement for Prometheus queries. Resource caching may still benefit metadata requests.

Additionally, Prometheus datasource versions may offer:

- **Cache level** for browser/editor queries;
- **Incremental querying (beta)**: retains prior results and fetches only newly arrived slices via datasource mechanics, with an overlap window compensating for ingestion delay (current docs note a 10-minute default);
- Options for recording rules, min step, query timeout, and max data points.

These are distinct mechanisms. Never lump them together as “Prometheus backend query cache.”

Here `Cache level` is browser caching for **editor queries**, not server-side panel caching in Grafana. `Incremental querying` is a separate Prometheus datasource beta feature: it holds prior query results and requests only new slices, using an overlap window to re-read trailing slices for late-arriving data. Check version, beta status, and slow-ingest behavior before enabling.

### 5.2. Layer-by-Layer Assessment for Prometheus

| Layer | Question | How to Verify |
|---|---|---|
| Grafana query cache | Do edition and datasource support it? | Enterprise/Cloud + Cache tab |
| Prometheus datasource/editor | Browser cache level or incremental query enabled? | Check version/plugin and beta status |
| Prometheus-compatible backend | Is there a query frontend/cache? | Identify whether Prometheus, Mimir, Thanos, Cortex, or managed service |
| Recording rules | Can repeated expressions be precomputed? | Measure raw query and pre-aggregated series |
| TSDB/storage | Is bottleneck in indexes/chunks/IO? | Measure query latency and backend resources |

### 5.3. Recording Rules Are Not Query Cache

Recording rules precompute a PromQL expression and write results as new series on an evaluation schedule. Unlike caches:

- **Cache:** holds query results temporarily for reuse;
- **Recording rule:** creates a named, labeled, periodically updated metric;
- Recording rules simplify dashboard queries over the long term;
- Require governing series names, labels, freshness, and rule logic versions.

Example recorded metric:

```promql
service:http_requests:rate5m
```

Dashboards query this series instead of recalculating complex expressions per viewer, provided the recording rule is genuinely configured and updating. Never assume a metric exists simply because a panel references it.

### 5.4. Mimir Query-Frontend

Grafana Mimir's **query-frontend** accepts Prometheus-compatible APIs and can:

- Split long range queries into smaller queries;
- Shard query work;
- Queue work to query-schedulers and queriers;
- Cache query results, typically backed by Memcached;
- Return cached responses or execute only missing partial sub-queries.

Mimir's cache is a **backend cache**, independent of Grafana Enterprise. It works cleanly with Grafana OSS when Mimir is properly deployed and configured.

### 5.5. Step Alignment and PromQL Conformance

Mimir provides a step-alignment option to improve query cacheability. Mimir documentation cautions that step alignment can boost performance yet **violate PromQL conformance** in certain scenarios. Never enable it merely to bump hit ratios; understand its impact on exact results and timestamp alignment.

### 5.6. Backfills and Stale Results

When historical data is backfilled or new blocks are uploaded, backend query caches may hold responses computed prior to those updates. Mimir provides cache freshness/TTL settings and result-cache flushing options per scenario.

During a backfill:

1. Identify affected time ranges and tenants;
2. Determine whether Mimir's results cache covers those ranges;
3. Evaluate TTL/freshness or flush per backend procedure;
4. Compare before/after with a verified query;
5. Note impacts on dashboards and previously exported reports.

### 5.7. Thanos/Cortex and Compatible Services

Do not assume every Prometheus-compatible backend shares identical caching behavior. Thanos, Cortex, managed Prometheus, or proxies/gateways differ in query frontends, result caches, partial-response behavior, and invalidation. Identify the **exact backend and version** before configuring Grafana-side caching.

## 6. Evaluating by Backend: Loki

### 6.1. Loki Uses Multiple Caches for Different Purposes

Loki supports caching for:

- **Query results:** stores query results for reuse;
- **Chunks:** caches read chunks to cut storage access;
- **Index/metadata lookups:** depending on index format and config;
- Other query/resource types such as labels, series, volume, and index stats per version/config.

Because Loki has its own query/results cache, Grafana query caching may add little benefit for LogQL queries. Evaluate Loki's built-in caches first, plus Grafana resource caching if metadata calls repeat.

### 6.2. Result Cache Differs from Chunk Cache

| Cache | What It Stores | Where Used | Goal |
|---|---|---|---|
| **Results cache** | Log/metric query results | Query frontend | Avoid re-executing identical queries |
| **Chunks cache** | Chunk data by chunk reference | Querier | Avoid re-reading object storage |
| **Index/lookup cache** | Index/metadata lookups per index format | Read path | Speed up lookup work |
| **Embedded cache** | Entries in process memory | Single instance | Simple for single-binary/small setups |
| **External cache** | Entries shared via Memcached/Redis | Multiple replicas | Share cache across components |

### 6.3. Loki Cache Backends

Current Loki documentation describes options:

- **Memcached:** fits multi-replica deployments since entries share across instances;
- **Redis:** supported as an alternative backend;
- **Embedded/in-process:** stores in process memory, handy for single-binary or small deployments yet unshared across replicas.

In Loki Helm charts, Memcached may be deployed and enabled for chunks/results caches per chart defaults. Never infer current chart config from old snippets; inspect your chart version and generated config.

Current Loki docs note Memcached is included in the Helm chart and enabled by default for `chunksCache` and `resultsCache`. When neither Memcached nor Redis is configured for those two caches, Loki can fall back to an in-process embedded cache. That fallback **does not automatically apply** to index queries cache or write dedupe cache; those must be configured separately.

### 6.4. Negative Caching

Loki's results cache supports **negative caching** for log queries, meaning empty results can also be cached. While helpful when repeatedly querying an empty window, consider:

- New logs may arrive late after an initially empty query;
- TTL and ingestion lag must align;
- Incident dashboards may need immediate visibility into new arrivals;
- During investigations, use fresh queries/windows and inspect cache policy.

### 6.5. Separate Caches per Query Type

Loki offers configurable caches per query type, such as:

| Query Type | Meaning |
|---|---|
| Metric/log range queries | Log/metric query results |
| Index-stats | Index statistics |
| Volume | Volume info |
| Instant metric | Instant metric queries |
| Series | Series lists |
| Label | Label names/values |

Exact flags/YAML structures evolve across Loki releases. Consult the configuration reference for your running version.

### 6.6. TSDB Index and Legacy Caches

Loki docs note legacy index lookup caching applied to BoltDB indexes; when migrating to TSDB indexes, legacy in-memory index lookup caches may no longer apply or be needed as before. Never copy cache config verbatim from an old cluster onto a cluster using a newer index format.

### 6.7. Measuring Loki Effectiveness

Track separately:

- Query frontend latency and request rate;
- Results cache hits/misses and size;
- Chunk cache hits/misses, evictions, and memory;
- Storage/object-store request volume;
- Log search duration and bytes scanned;
- Ingestion delay and negative-cache freshness;
- Memcached/Redis errors, connection limits, and saturation.

A high results-cache hit ratio alongside heavy chunk-cache misses can still overload backends on uncached queries.

## 7. Evaluating by Backend: Tempo

### 7.1. Tempo Caching Focuses on Trace Lookup Structures

Tempo supports external caches to accelerate query performance. Current docs list **Memcached** and **Redis (experimental)**. Cache roles include:

| Role | Cached Data | Purpose |
|---|---|---|
| `bloom` | Bloom filters used for trace ID lookup | Narrow blocks needing reads |
| `trace-id-index` | Trace ID index | Locate traces inside blocks |
| `parquet-footer` | Parquet footer metadata | Accelerate searches and trace-by-ID |
| `parquet-column-idx` | Column index sections | Skip reading unneeded data |
| `parquet-offset-idx` | Offset index sections | Seek data locations |
| `parquet-page` | Parquet data pages | Cache bulk parquet reads |
| `frontend-search` | Query-frontend search job results | Reduce repeated search work |

These roles **are not equivalent to full TraceQL result caching in Grafana**. They help Tempo reuse internal structures and pages for search and trace retrieval.

### 7.2. Splitting Caches by Role and Working Set

Multiple roles can share one cache instance, or high-volume roles like `parquet-page` can move to dedicated pools. Size based on:

- Bloom filter/index working set;
- Item sizes per role;
- Hit ratio/evictions;
- Querier count and concurrency;
- Network latency to cache backend;
- Memory budget and connection limits.

Never raise query concurrency before fixing an undersized cache pool or connection rejections.

### 7.2.1. Memcached Connection Limits

As Tempo instance counts rise, client connections to Memcached climb. Tempo docs note Memcached's default connection limit of 1024; exceeding it causes new connections to be refused while existing ones continue working. Monitor:

- `tempo_memcache_request_duration_seconds_count` by `status_code`;
- `memcached_current_connections` if using memcached exporter;
- Memcached logs for connection/file descriptor limits;
- Client counts, `max_idle_conns`, and per-component pool settings.

Example tracking errors to Memcached:

```promql
sum by (status_code) (
  rate(tempo_memcache_request_duration_seconds_count[5m])
)
```

Never boost concurrency before verifying the cache service has connection and capacity headroom.

### 7.3. Tempo Cache Observability Metrics

Tempo exposes metrics by role/outcome:

- `tempodb_cache_requests_total{role,outcome}`: cache lookup count;
- `tempodb_cache_request_bytes_total{role,outcome}`: bytes served on hit or bytes fetched from backend on miss;
- `tempodb_cache_store_size_bytes`: histogram of stored item sizes by role (buckets suffixed `_bucket`).

Request-based hit ratio:

```promql
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page"
  }[5m])
)
```

This measures **request hit ratio** for the `parquet-page` role, not overall Tempo hit ratio. Also inspect byte hit/miss ratios because a few massive misses can dominate read cost.

Checking P95 item size by role:

```promql
histogram_quantile(
  0.95,
  sum by (role, le) (
    rate(tempodb_cache_store_size_bytes_bucket[5m])
  )
)
```

Item sizes guide Memcached slab-class tuning or isolating large-item roles into separate cache pools. If items consistently fail to store due to size limits, raising concurrency will not cure the root cause.

### 7.4. Experimental Redis

Current Tempo docs mark Redis as **experimental** for cache backends. Do not deploy Redis to production for Tempo just because Grafana query cache also supports Redis. Both features have separate owners, compatibility matrices, configurations, and support statuses. Verify support status in your target Tempo version before deploying.

## 8. Comparing Backends and Cache Layers

### 8.1. Selection Matrix

| Backend | Primary Caches to Evaluate | Caveats | Depends on Grafana Edition? |
|---|---|---|---|
| **Prometheus** | Datasource/editor caching, incremental querying (beta), and recording rules per version | Check existing cache layers; Grafana docs note Prometheus caches queries | Datasource options vary by version; built-in Grafana query cache needs Enterprise/Cloud |
| **Mimir** | Query-frontend results cache, commonly Memcached | Step alignment, partial results, backfill/freshness | No; independent backend cache |
| **Loki** | Results cache, chunks cache, index/metadata caches | Negative caching, index format, multi-replica cache sharing | No; independent backend cache |
| **Tempo** | Bloom/index/Parquet/frontend-search caches | Cache roles, working set, item sizes, experimental Redis | No; independent backend cache |
| **Thanos/Cortex/managed Prometheus-compatible** | Depends on query frontend and deployment | Never assume solely from API compatibility | Backend-dependent; Grafana query cache still needs Enterprise/Cloud |
| **Other datasource plugins** | Grafana query/resource cache if compatible, or plugin/backend native cache | Inspect Cache tab and plugin contract | Grafana query cache needs Enterprise/Cloud |

### 8.2. More Layers Are Not Always Better

Stacking multiple cache layers can:

- Lower query load on repeated calls;
- Yet increase data staleness as each layer holds its own TTL;
- Complicate debugging by obscuring which layer returned old data;
- Raise Redis/Memcached operational and observability overhead;
- Cause cache fragmentation when keys vary by range/step/variables;
- Trigger evictions or cache stampedes on simultaneous misses.

Choose **only the layers matching your measured bottleneck**, rather than turning on every cache simultaneously.

## 9. When Is Grafana-Side Caching Beneficial?

### 9.1. Repetitive Workloads

Grafana query caching helps when:

- Popular dashboards are opened by many users;
- Many viewers run identical queries against the same datasource;
- Time-series queries share similar ranges/intervals;
- Backends are slow or API/rate-limited;
- The datasource plugin supports caching;
- Data does not require fresh updates on every single refresh.

### 9.2. Workloads with Poor Hit Potential

Low benefit when:

- Every user runs different queries;
- Variables create massive cardinality;
- Time ranges/steps shift constantly;
- Non-time-series queries use varying ranges;
- The backend already caches effectively;
- Queries return tiny payloads and execute quickly;
- TTL is shorter than intervals between queries;
- Queries demand near-realtime freshness.

### 9.3. Impact of Panel Width and Max Data Points

Panel width affects Max data points, which governs interval and cache-hit alignment for time-series queries. Two viewers opening the same dashboard at different viewport/panel widths may produce different intervals. Never assume identical query text guarantees cache hits.

Raising Max data points:

- Can request fresh data more frequently;
- Increases point counts and response sizes;
- Raises backend load;
- Can lower cache reuse depending on workload.

Size it to required resolution rather than cranking it up endlessly to force cache freshness.

### 9.4. Refresh Interval and TTL Are Not the Same

| Setting | Controls |
|---|---|
| Dashboard refresh | When Grafana re-runs queries |
| Query cache TTL | How long cached results remain reusable |
| Panel interval | Resolution and time-range rounding boundary |
| Scrape interval | How often Prometheus samples targets |
| Ingestion delay | How late new data arrives at the backend |
| Backend cache TTL | How long results/chunks/indexes remain cached in backend |

Refreshing every 5 seconds **does not guarantee** the datasource executes every 5 seconds while a valid cache entry exists. Conversely, an expired TTL without a refresh does not immediately trigger a new panel query.

## 10. Choosing TTLs Based on Freshness Budget

### 10.1. Define Freshness Budget First

A freshness budget is the maximum acceptable data age for a decision. Examples:

| Panel Type | Purpose | Illustrative Freshness Budget |
|---|---|---|
| Incident error rate | Detect active outages | Seconds to tens of seconds depending on system |
| On-call p95 | Monitor latency trends | Match SLO / real ingestion delay |
| 30-day capacity | Resource planning | Several minutes acceptable |
| Release/deployment history | Show recorded events | Longer if source updates infrequently |
| Monthly report | Trend analysis | Based on data update cycle |

These thresholds are discussion examples, not universal SLAs.

### 10.2. TTL Must Fit Inside the Staleness Budget

Simple planning model:

\[
\text{Max observed staleness}
\approx
\text{Ingestion delay}
+
\text{Sum of cache retention durations}
+
\text{Refresh/render lag}
\]

This is a **conservative estimate**, not an exact formula for every backend. Some caches support partial results, time-range rounding, stale-while-revalidate, or block-based ingestion; measure in practice.

If your freshness budget is 60 seconds while ingestion lag regularly hits 40 seconds, combined TTL across all cache layers leaves very little margin. Never configure 60-second TTLs at both Grafana and backend and claim “fresh within one minute.”

### 10.3. Example Cache Choices Across Three Panels

Suppose on the Checkout dashboard:

1. 5-minute error rate used during incidents: prioritize freshness; skip Grafana caching if it breaches budget; inspect backend cache and query range.
2. 30-day capacity: longer cache TTL works if queries repeat often and numbers shift slowly.
3. Release list: if backed by a metadata API, resource caching or a dedicated TTL helps.

Different panels may require different TTLs. Avoid forcing one long datasource TTL across a whole dashboard when panels sharing that datasource have distinct freshness needs; use panel-level overrides where supported by feature/plugin.

## 11. Cache Hit Ratio and Measuring Effectiveness

### 11.1. Fundamental Formulas

\[
\text{Hit ratio} =
\frac{\text{Cache hits}}
{\text{Cache hits}+\text{Cache misses}}
\]

\[
\text{Miss ratio}=1-\text{Hit ratio}
\]

Example: 800 hits and 200 misses in the same window:

\[
\text{Hit ratio}=\frac{800}{800+200}=80\%
\]

Never combine hits/misses across unrelated cache roles or backends when measurement goals differ.

### 11.2. High Hit Ratio Does Not Guarantee Good Performance

A 95% hit ratio caching tiny queries while the 5% misses are massive queries consuming 90% of CPU still leaves a severe bottleneck. Also measure:

- Hits/misses by **request count**;
- Hits/misses by **bytes**;
- p50/p95/p99 latency;
- Backend query duration;
- Backend request rate and CPU/memory;
- Cache memory usage/evictions;
- Cache connection errors/timeouts;
- Data freshness and stale-response counts.

### 11.3. Before/After Must Compare Identical Workloads

To evaluate caching:

1. Pick representative dashboards/queries;
2. Measure initial cold-cache load;
3. Measure repeated warm-cache loads;
4. Hold time range, variables, datasource, and user load constant;
5. Measure response times and backend load;
6. Verify freshness;
7. Test varied query ranges to gauge cache fragmentation;
8. Account for cache-backend infrastructure and operational cost.

Never compare a quiet off-peak hour against peak hours and credit caching for the difference.

### 11.4. Byte Hit Ratio

For backend caches exposing byte metrics:

\[
\text{Byte hit ratio} =
\frac{\text{Bytes served from cache}}
{\text{Bytes served from cache}+\text{Bytes fetched on miss}}
\]

Many small request hits may save little storage IO. In Tempo, inspect `tempodb_cache_request_bytes_total` alongside `tempodb_cache_requests_total` per role.

### 11.5. Measure Cache Latency Separately

An overloaded or slow cache backend can make requests slower than querying the backend directly. Track:

- Cache read latency;
- Cache write latency;
- Timeouts and retries;
- Active connections / connection limits;
- Eviction rate;
- Network RTT;
- Cache backend CPU/memory/disk.

If cache read latency approaches or exceeds direct backend query time, re-evaluate cache topology, sizing, or technology.

## 12. Cache Stampede, Fragmentation, and Eviction

### 12.1. Cache Stampede

A cache stampede occurs when a popular key expires or gets cleared and many concurrent requests hit the backend simultaneously, causing sharp load spikes right on cache miss.

Mitigations to consider depending on backend:

- Request coalescing/single-flight where supported;
- TTL jitter or staggered expiration;
- Controlled pre-warming for popular queries;
- Concurrency/rate limits;
- Scaling backend query frontends/queriers;
- Avoiding cluster-wide cache clears during peak hours.

### 12.2. Cache Fragmentation

Cache fragmentation occurs when similar queries miss sharing keys because they differ in:

- Datasource instance/UID;
- Query text or label selectors;
- Time range;
- Step/interval;
- Variables;
- Datasource/plugin parameters.

For instance, users on the same dashboard selecting different services generate separate keys. That separation is required for data accuracy; never strip label filters just to boost hit ratio if it breaks data scope.

### 12.3. Eviction and Working Set

Caches have finite capacity. When working sets outgrow capacity:

- Older/less-used entries get evicted;
- Hit ratios drop;
- Misses climb;
- Cache read/write contention spikes;
- Large roles can starve smaller roles of memory.

In Tempo, if bloom/index working sets exceed cache RAM, evictions spike and hit ratios drop. In Loki, chunk caches typically scale with log volume; results caches stay smaller yet still valuable.

### 12.4. Embedded Caches Across Multiple Replicas

Loki's embedded/in-process cache lives solely in each process's memory. Across multiple querier replicas:

- Replica A may hit;
- Replica B may miss the exact same query;
- Entries are not shared;
- Every process spends separate memory.

For multi-replica production, consider external shared caches like Memcached/Redis per backend support. Never extrapolate one pod's hit ratio to the whole cluster.

### 12.5. Clearing Cache Is a Scoped Action

Clearing cache can impact multiple datasources or cache roles sharing a Memcached/Redis instance. Before clearing:

1. Identify the cache backend and instance;
2. Identify all datasources/tenants/services sharing it;
3. Estimate the miss-storm load if everything misses at once;
4. Execute during an appropriate maintenance window if wide-impact;
5. Monitor backend health immediately afterward;
6. Log reason and outcome.

Never treat “Clear cache” as step one in troubleshooting before knowing which workloads share that cache.

**Specific caveat for Grafana query caching:** clearing cache on a datasource can affect **every datasource with caching enabled**; when using Memcached, Grafana may flush all data inside that Memcached instance. Do not assume this clears only a single panel or datasource. Map shared cache backends and blast radius beforehand.

## 13. Caching and Data Correctness

### 13.1. Cached Results May No Longer Match the Present

A cache entry valid when computed can become inaccurate after:

- Metric backfills;
- Delayed log ingestion;
- New trace blocks compacted/uploaded;
- Changed label mappings or recording rules;
- Datasource switching tenants/backends;
- Updated dashboard queries;
- Changed SLO thresholds.

### 13.2. No Data and Negative Caching

When a query returns empty and that empty response is cached:

- Newly arriving data may stay hidden briefly;
- Users may wrongly assume a service emitted zero logs/metrics;
- During incident triage, verify whether negative caching is enabled and check its TTL.

Panel designs must separate **measured 0**, **No data**, **stale**, and **query error**. Never map empty results to 0 or Healthy just to make dashboards look calm.

### 13.3. Caching and Access Permissions

A cache is never a security boundary. When multiple users, tenants, or datasource identities share a cache:

- Verify cache-key and authorization scoping of the product;
- Verify tenant headers/identities are handled safely;
- Test authorized user A and unauthorized user B using test data;
- Never leak credentials into query keys or URLs unsafely;
- Never rely on caches for data isolation.

If any risk exists of Tenant A's cached data leaking to Tenant B, halt cache rollout and fix isolation at the authorization/backend layer. Never accept leakage just because “cache hits make queries faster.”

### 13.4. Dashboard Refresh Does Not Guarantee Cache Bypass

Auto-refresh simply re-sends requests on schedule. Caches can still return stale results if TTL or backend policies allow. For incident panels, provide:

- Freshness labels/timestamps;
- Appropriate TTLs;
- Cache bypass/skip mechanisms where supported and authorized;
- Direct verification queries for cross-checks;
- Alerting independent of dashboard caches.

Grafana query caching supports the `X-Cache-Skip: true` header in certain request flows per current docs; apply it appropriately via datasource/proxy/API rather than blindly injecting headers everywhere or assuming backend caches also bypass.

## 14. Configuring and Operating Grafana Query Cache

### 14.1. Controlled Enablement Workflow

For Grafana Enterprise or Grafana Cloud, follow your instance's proper workflow:

1. Confirm query/resource caching is included in your edition/stack.
2. Inspect global cache configuration and chosen backend.
3. Verify Redis/Memcached is running with proper auth/network/limits.
4. Pick a datasource supporting query caching.
5. Enable caching specifically for that datasource.
6. Set an appropriate default TTL.
7. Where needed, configure panel-level TTL overrides for differing freshness needs.
8. Measure cold/warm queries and freshness.
9. Document results, owner, and disable/clear procedures.

### 14.2. Conceptual Global Configuration Example

Grafana Enterprise configuration includes `[caching]` with keys such as `enabled`, `backend`, `ttl`, `max_ttl`, `max_value_mb`, and timeouts. Exact values vary by version and deployment; **never copy an old config snippet into production** without checking the config reference for your running version.

Current Enterprise documentation lists defaults as follows (re-verify for your target version):

| Option | Documented Default | Meaning |
|---|---|---|
| `enabled` | `true` | Allows instance-wide query caching configuration |
| `backend` | `memory` | Cache storage backend |
| `ttl` | `1m` | Default TTL unless overridden by datasource |
| `max_ttl` | `0s` | No maximum TTL cap enforced by this setting |
| `max_value_mb` | `1` | Maximum size of a cached value |
| `connection_timeout` | `5s` | Timeout waiting to connect to cache backend |
| `read_timeout` | `0s` | No cache read timeout configured |
| `write_timeout` | `0s` | No cache write timeout configured |
| `caching.memory.max_size_mb` | `25` | Default in-memory cache cap |
| `caching.memory.gc_interval` | `1m` | Interval for evicting expired entries from in-memory cache |
| `caching.encryption.enabled` | `false` | Query values in cache are unencrypted by default |

These defaults **do not mean datasource queries are cached immediately**. Grafana docs state caching must still be enabled per datasource; `enabled=true` merely allows administrators to configure it. `max_ttl=0s` disables the upper TTL cap; Grafana recommends against disabling this cap in production. Zero-second read/write timeouts mean no timeout is set and are likewise discouraged for production. Consult the exact config reference for your version.

Principles:

- Global enablement does not auto-enable every datasource;
- Global TTL acts as default when datasources do not override;
- Max TTL caps overly long datasource/panel TTLs;
- Entry size limits keep oversized results uncached;
- Cache backend timeouts impact the query path;
- In-memory caching expands Grafana's RAM footprint;
- Redis/Memcached need dedicated capacity and monitoring.

### 14.2.1. Encrypting Cached Values and Secrets

Grafana Enterprise provides `[caching.encryption]` to encrypt query values stored in cache. Current docs default `enabled=false`. When enabled:

- Choose and manage encryption keys per organizational secrets policy;
- Never commit keys to Git or dashboard JSON;
- Without a fixed configured key, Grafana may generate a key on startup, invalidating cached entries on restart;
- To keep encrypted cache data readable across restarts, ensure a stable, protected key;
- Test restore/rotation per your version and key-management process.

Cache encryption does not replace datasource permissions, tenant isolation, or securing network links to Redis/Memcached.

### 14.3. Enabling Cache per Datasource

Current documentation steps:

1. Open Connections → Data sources;
2. Select the datasource;
3. Open the Cache tab;
4. Enable;
5. Configure TTLs for queries/resources as needed.

If no Cache tab appears, the datasource may lack support or the feature is not enabled. Never patch datasource plugins internally or force undocumented fields.

### 14.4. Panel-Level TTL Overrides

One panel may change faster than other panels sharing the same datasource. Where supported by Grafana version/datasource, set a custom TTL in panel Query options. Verify exact units required by UI/API (e.g., milliseconds in some interfaces) before entering values.

Never set long TTLs across all panels simply to inflate hit ratio. For dashboards mixing incident SLIs, capacity panels, and metadata, tune TTLs to each question.

### 14.5. Disabling or Bypassing Cache While Debugging

When suspecting stale cached results:

- Compare normal requests against skip-cache requests if supported;
- Inspect datasource/backend caches independently;
- Query the same time range directly at the backend per authorized procedure;
- Note explicitly which cache layers were bypassed;
- Never blame Grafana cache if the backend itself returns old results.

Disabling cache per datasource or globally requires approval because backend load can spike abruptly. Clearing cache can also affect multiple datasources sharing the same cache backend.

## 15. Observing Caches and Building Performance Dashboards

### 15.1. Metrics to Monitor

A cache-observability dashboard should split by **layer, datasource, backend, cache role, and environment**:

| Metric | Operational Question |
|---|---|
| Query cache hits/misses | Is caching reusing queries? |
| Request hit ratio | What share of lookups are served from cache? |
| Byte hit ratio | How much backend read volume is avoided? |
| Cache read/write latency | Is the cache backend becoming a bottleneck? |
| Cache entry size | Are items exceeding storage size caps? |
| Cache memory/used capacity | Does the working set fit comfortably? |
| Evictions/expirations | Are entries evicted before reuse? |
| Connection errors/timeouts | Are Grafana/backend links to cache healthy? |
| Query frontend latency | Do end users experience faster queries? |
| Backend query rate/CPU/IO | Did backend load actually fall? |
| Data freshness | Is staleness exceeding budget? |
| Cache bypass count | How many queries bypass cache for debug/realtime? |

### 15.2. Do Not Collapse Cache Roles into One Number

Tempo has distinct cache roles like `bloom`, `trace-id-index`, and `parquet-page`. Loki has results and chunks caches. Mimir has query-frontend results cache. One aggregated hit ratio can hide:

- High results-cache hits alongside high chunk-cache misses;
- High bloom-cache hits alongside an undersized Parquet page cache;
- High Grafana cache hits while another datasource stays slow;
- One tenant/workload suffering far lower hit ratios.

Dashboards should filter by role/backend and compare **request count, bytes, and latency**.

### 15.3. Example: Measuring Tempo Cache Hit Ratio

Request-based hit ratio for role `parquet-page`:

```promql
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page"
  }[5m])
)
```

Title it “Tempo parquet-page cache hit ratio” with Unit Percent (0–1) or Percent (0–100) to match display. This query returns `0` to `1`; if multiplying by 100, adjust Unit accordingly.

Cross-check by bytes:

```promql
sum(
  rate(tempodb_cache_request_bytes_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_request_bytes_total{
    role="parquet-page"
  }[5m])
)
```

This reveals byte-volume hit efficiency rather than just lookup counts. Verify metric and label presence in your Tempo version.

### 15.4. Grafana Query Cache Monitoring Panel

Depending on edition/version, gather data from the cache backend, Grafana internal metrics/logs, or supported observability tooling. Never assume every Grafana version emits identical query-cache metric names. Build panels around **metrics actually available**:

- Cache hit/miss request counts;
- Cache read/write timings;
- Cache memory/size;
- Redis/Memcached connection errors;
- Query duration and datasource request rate;
- Panel freshness.

If direct metrics are unavailable, rely on controlled benchmarks and cache-backend logs/telemetry while documenting observability limits.

### 15.5. Example Latency Impact Calculation

Suppose a query has:

- Cold/backend query: 1.2 seconds;
- Cache hit response: 80 ms;
- Measured hit ratio: 70%.

Simple average latency model:

\[
0.7 \times 0.08 + 0.3 \times 1.2 = 0.416\text{ seconds}
\]

Roughly **416 ms**. This is strictly a mathematical illustration; reality involves cache read/write overhead, queueing, retries, tail latency, and differing query sizes. Never substitute this average for p95/p99 or real end-to-end measurements.

### 15.6. Prove Backend Load Dropped

Caching helps only when it relieves a meaningful bottleneck. Compare identical workloads:

| Pre-Cache | Post-Cache Verification |
|---|---|
| Backend query rate | Did it drop? |
| Backend CPU/memory/IO | Did it drop and stabilize? |
| Query duration p95/p99 | Do users see faster loads? |
| Cache backend load | Did the cache become a new bottleneck? |
| Data freshness | Does it stay inside budget? |
| Errors/rate limits | Did they drop? |
| Total cost | Worth the cache capacity/operations? |

## 16. Sizing Cache Backends and Sharing

### 16.1. Estimating Working Set

When sizing Redis/Memcached:

1. Measure unique cache keys in a representative window;
2. Measure item size distribution, not just mean;
3. Define TTL and new-entry arrival rate;
4. Check hit frequency and replica/client counts;
5. Reserve headroom for bursts and evictions;
6. Account for memory fragmentation/overhead per cache engine;
7. Check network throughput and connection limits;
8. Test behavior if a cache node drops.

Never size caches by multiplying panel counts by an arbitrary constant. One panel can fire multiple queries with wildly varying response sizes.

### 16.2. Memcached vs. Redis

| Criterion | Memcached | Redis |
|---|---|---|
| Common model | Simple in-memory key/value cache distributed across nodes | Cache/data structures with richer operational modes |
| Backend support | Grafana query cache, Loki, Mimir/Tempo per config | Grafana query cache, Loki; Tempo lists experimental in current docs |
| Cross-replica sharing | Yes when clients share cluster/service | Yes depending on deployment/topology |
| Persistence | Not a default goal of Memcached | Supports persistence, yet never treat cache as durable storage |
| Operations | Size memory/eviction/connections | Size memory, persistence/replication/failover per setup |
| Fit | Great for simple caches and supported workloads | Great when stack already standardizes on Redis |

Select per **each product's support matrix**. Redis support in Grafana query cache does not make Redis production-supported across every Tempo role and version.

### 16.3. Multi-Replica Cache Topology

With multiple Grafana replicas, per-process in-memory caches do not share entries across processes. A viewer refreshing may hit another replica behind a load balancer and miss cache. Shared external caches boost hit ratios while introducing a critical dependency.

For Loki/Tempo, cache topology lives inside backend and client configs; never assume Grafana's cache shares automatically with backend caches. Monitor connections, HA, failover, and capacity for every pool.

### 16.4. Separating Cache Pools by Workload

You can separate:

- Grafana query/resource cache;
- Loki results cache;
- Loki chunks cache;
- Tempo high-volume Parquet page cache;
- Tempo bloom/index cache.

Splitting pools prevents one workload from evicting another's entries, at the cost of managing more cache services. Split only when metrics show significant contention, item-size mismatch, or eviction churn.

### 16.5. Cost and Benefit

Account for:

- Cache infrastructure and storage;
- Network traffic across Grafana/backends/caches;
- Client-side cache CPU/memory;
- Operations, backup/HA/monitoring overhead;
- Saved API calls or backend compute;
- Improved p95/p99 load times;
- Freshness/staleness risk under long TTLs.

A high hit ratio that fails to cut query latency or meaningful backend load may not justify maintenance overhead.

## 17. Invalidation, Backfills, and Cache Warming

### 17.1. Cache Invalidation Is Part of Design

Answer:

- When new data arrives, which entries expire?
- When a query definition changes, does the cache key change?
- When labels/schemas change, can stale entries still be served?
- During historical backfills, is cache flushed/expired?
- When switching tenants/datasources, can old entries linger?
- When deleting a panel, does its entry clear immediately or wait out TTL?

There is no single invalidation rule shared by Grafana, Mimir, Loki, and Tempo. Read behavior for each backend/version.

### 17.2. Backfilling Prometheus-Compatible Data

Backfills can alter historical query outcomes after responses are already cached. Procedure:

1. Identify backfilled time ranges and tenants;
2. Identify query-frontend/cache layers holding stale results;
3. Consult backend flush or TTL options;
4. Run verification queries against updated data;
5. Record when data became consistent;
6. Notify owners of dashboards/reports that may have shown pre-backfill results.

For Mimir, documentation describes results-cache freshness/TTL options and procedures to flush cache when block uploads/backfills invalidate cached results. Check exact parameters for your Mimir version.

### 17.3. When New Logs Arrive After a Negative Cache Hit

If Loki cached an empty result:

- Identical queries may keep returning empty until expiry;
- Late-ingested logs will not appear right away;
- During investigations, verify negative cache TTL, ingestion delay, and query context;
- Use backend-supported test/skip mechanisms where available.

### 17.4. Cache Warming

Cache warming proactively runs popular queries ahead of peak traffic to populate working sets—for instance, running overview queries with stable ranges right before shift handoff.

Warm only when:

- Queries are genuinely popular and known;
- Backends have capacity for the warming burst;
- Keys/ranges/variables match real requests;
- Warming stays inside authorized scopes;
- Concurrency limits and schedules exist;
- Realtime queries are not slowed down.

Never warm thousands of high-cardinality queries without evidence they will actually be hit.

### 17.5. Clear Cache at the Narrowest Scope

If only one datasource holds stale data, clear/disable cache for that datasource alone if supported. If a cache backend serves multiple datasources/tenants, evaluate blast radius before flushing globally. Expect a burst of simultaneous cache misses right after clearing.

## 18. When Not to Cache or When to Use Very Short TTLs

### 18.1. Realtime / Incident-Critical

Panels confirming active outages may need fresher data than current caches allow. When freshness cannot be guaranteed:

- Disable query caching on that panel/datasource if supported;
- Use supported query/bypass cache paths;
- Display timestamps/sample age;
- Keep alerting independent;
- Avoid showing Healthy status when data is stale/No data.

### 18.2. Personalized or Tenant-Scoped Data

When outputs depend on identity, tenant, headers, or authorization context, verify cache keys and backend isolation. If unverified, do not share cache entries across contexts. Caching must never leak cross-tenant data.

### 18.3. Constantly Changing Queries

Ad hoc dashboards, rapidly changing Explore queries, high-cardinality selectors, and shifting time ranges yield poor hit ratios. Focus on query/label tuning, time ranges, recording rules, or backend query frontends before adding caches.

### 18.4. Oversized Queries or Payloads

If a query's response exceeds max cache value size, caching skips it. Never bump max size blindly; examine:

- Can we filter earlier?
- Can we lower Max data points?
- Can we use Top N instead of every series?
- Can recording rules pre-aggregate?
- Can query ranges be split?
- Can tables/aggregates replace raw logs?

### 18.5. Data That Must Recompute on Every Change

If queries depend on dynamic permissions, rapidly shifting metadata, or external APIs with unpredictable semantics, long TTLs cause wrong results. Enable caching only when plugin/backend cacheability and freshness contracts are clear.

## 19. Case Study: Choosing Caches for an SRE Checkout Dashboard

### 19.1. Hypothetical Context

A Checkout dashboard contains:

| Panel | Datasource | Purpose |
|---|---|---|
| HTTP 5xx ratio | Prometheus-compatible Mimir | Error detection |
| p95 latency | Mimir | User experience tracking |
| Request rate | Mimir | Traffic context |
| Timeout log count | Loki | Log trend tracking |
| Recent error logs | Loki | Incident investigation |
| Trace search | Tempo | Trace drilldown |
| Release list | API datasource | Infrequently changing metadata |

Opened by 25 on-call engineers with 30s refresh. The organization runs Grafana OSS alongside self-managed Mimir, Loki, and Tempo.

### 19.2. Analyzing Options

1. **Grafana OSS:** lacks built-in Grafana-side query/resource caching per support matrix; do not try forcing Enterprise configs into OSS.
2. **Mimir:** evaluate query-frontend results cache and Memcached; inspect range splitting, hit rates, step alignment, and freshness.
3. **Loki:** evaluate results/chunks caches, negative caching, Memcached/Redis, and index format.
4. **Tempo:** evaluate Bloom/index/Parquet caches, cache roles, Memcached, and experimental Redis status.
5. **Release list:** if migrating later to Grafana Enterprise/Cloud with a supporting plugin, evaluate resource caching/TTL.

### 19.3. Assumptions Never to Make

- Never conclude “Grafana OSS means zero caching anywhere in the stack.”
- Never enable Redis for Tempo solely because Grafana query cache supports Redis.
- Never use a 5-minute TTL on the 5xx panel with a 30-second freshness budget.
- Never set long negative-cache TTLs on recent error logs used during incidents.
- Never assume 30s Grafana refresh forces Mimir/Loki/Tempo to produce fresh data.
- Never treat cache hit ratio as the sole goal; measure backend load and freshness.

### 19.4. Suggested Design Summary

| Layer | Action |
|---|---|
| Grafana OSS | Keep defaults; optimize panels/queries/recording rules |
| Mimir | Measure and tune query-frontend results cache to workload |
| Loki | Tune results/chunks caches; align negative cache TTL with ingestion lag |
| Tempo | Measure hit ratios per cache role; size pools to working set |
| Dashboard | Add freshness panel, distinct No data, tuned TTL/refresh |
| Operations | Runbook covering stale caches, evictions, connection errors, backfills |

If upgrading to Grafana Enterprise/Cloud later, run a fresh benchmark before enabling Grafana-side query caching to check whether it adds value atop already-cached backends.

## 20. Troubleshooting Matrix

| Symptom | Likely Layer | Check First |
|---|---|---|
| Dashboard refreshes yet numbers freeze | Grafana/backend cache, ingest lag | Sample age, TTL at each layer |
| Queries stay slow despite Grafana cache on | Unsupported datasource, misses, backend cache | Cache tab, plugin, key/range |
| Low hit ratio | Shifting queries/ranges/variables, oversized working set | Cache key dimensions, evictions |
| Grafana memory climbs | In-memory query cache | Cache backend config and RAM |
| Mimir queries slow | Query frontend, scheduler, queriers, results cache | Cache hits, queues, split/shard, storage |
| New Loki logs fail to appear | Negative results cache, ingestion lag | Negative TTL, query frontend, ingest |
| High Loki storage IO | Chunk cache misses/working set | Chunk cache sizing, TSDB index |
| Tempo trace search slow | Bloom/index/page caches | Role-level hit ratios, evictions |
| Tempo Memcached errors | Connection limit/pool saturation | Connections, max clients, timeouts |
| Clearing cache overloads backend | Cache stampede | Clear scope, concurrency, prewarm |
| Users/tenants see wrong data | Cache key/auth boundary | Tenant headers, identity, isolation |
| Backfill does not update dashboard | Backend result cache | Backend TTL/flush procedure |
| One panel fresh, another stale | Differing TTL/intervals | Datasource/panel overrides |
| Missing Grafana Cache tab | Edition/global flag/plugin support | Edition, version, plugin contract |
| CloudWatch Logs Insights never hits | Unsupported query type | Datasource feature matrix |

## 21. Query Caching Assessment Checklist

### 21.1. Platform and Support Identification

- [ ] Grafana edition/version/Cloud stack verified.
- [ ] Grafana OSS distinguished from Enterprise/Cloud.
- [ ] Verified whether datasource/plugin supports Grafana query/resource caching.
- [ ] Actual Cache tab/settings inspected.
- [ ] Existing backend caches inventoried.
- [ ] Beta/experimental statuses explicitly documented.

### 21.2. Workload and Cacheability

- [ ] Sufficiently repetitive workload exists to benefit from caching.
- [ ] Cache key dimensions (datasource, query, time range) evaluated.
- [ ] Time-series and non-time-series queries assessed separately.
- [ ] Variable, range, step, and Max data points impacts on hit ratio assessed.
- [ ] Checked whether backends already cache or use recording rules.
- [ ] Cold/warm behavior measured using equivalent workloads.

### 21.3. Freshness and Correctness

- [ ] Freshness budget defined per panel.
- [ ] Combined TTLs across layers stay inside budget.
- [ ] Ingestion lag/backfills/negative caching accounted for.
- [ ] No data, zero, stale, and query error states separated.
- [ ] Zero cross-tenant/user cache leakage.
- [ ] Cache bypass/debug path understood and safely tested.

### 21.4. Operations and Capacity

- [ ] Cache backends sized with proper HA and connection limits.
- [ ] Memory/evictions/hits/misses/latency monitored.
- [ ] Cache clear blast radius assessed.
- [ ] Plans exist for cache stampedes and warming.
- [ ] Grafana/backend query load compared before/after.
- [ ] Cache operational cost accounted for.
- [ ] Runbook for stale data, backfills, and cache outages has an owner.

## 22. Hands-On Exercise: Evaluating Caching by Edition and Backend

### 22.1. Context

A team runs two environments:

- **Lab A:** Grafana OSS + Prometheus + Loki + Tempo;
- **Lab B:** Grafana Enterprise/Cloud + Mimir + Loki + Tempo;
- Both run a Checkout dashboard with error rate, p95, logs, and trace search;
- Overview dashboard is opened regularly by 20 users with 30s refresh;
- Incident panels require ≤30s freshness (exercise assumption);
- 30-day capacity panels tolerate several minutes of lag.

Goal: build a support matrix, measure workloads, propose cache layers/TTLs, verify freshness, and compare outcomes.

### Part A — Inventory Support

1. Record Grafana edition/version for each lab.
2. List datasource plugins and backend versions.
3. Inspect Grafana-side Cache tabs (where present) per datasource.
4. Record active backend caches: Mimir query frontend, Loki results/chunks, Tempo roles.
5. Check whether browser/editor caches or incremental querying (beta) exist.
6. Document unsupported or untested features explicitly.

### Part B — Classify Workload

7. Separate time-series, logs, trace search, and resource metadata queries.
8. Record query key dimensions and service/environment/time range variations.
9. Measure repeated requests, cache hits/misses, latency, and response sizes.
10. Spot queries with excessive cardinality/unique keys.
11. Identify repeated queries suited for recording rules.
12. Compute freshness budgets for error rate, p95, logs, and capacity.

### Part C — Design Caching

13. For Lab A, propose backend cache optimizations despite Grafana OSS.
14. For Lab B, select which datasources qualify for Grafana query caching.
15. Pick cache backend (memory/Redis/Memcached) with justification.
16. Set TTLs aligned with freshness budget, ingestion lag, and refresh interval.
17. Decide whether to cache recent logs/negative results.
18. Design separate cache roles for Tempo and Loki.
19. Note risks around step alignment or beta features.

### Part D — Measure Before/After

20. Choose workloads with identical queries/time ranges/variables.
21. Measure cold-cache and warm-cache runs.
22. Compute request hit ratio and, where available, byte hit ratio.
23. Compare p50/p95 latencies and backend QPS/CPU/IO.
24. Measure sample age and confirm incident panels stay within 30s.
25. Test shifted time ranges to evaluate cache fragmentation.
26. Simulate cache-backend unavailability or miss bursts in the lab.
27. Record memory/eviction impacts and cost.

### Part E — Staleness and Security Checks

28. Simulate delayed ingestion/negative caching in the lab.
29. Simulate backfills or historical block uploads if supported by backend.
30. Verify query outputs after TTL expiry/flush.
31. Test two separate test tenants with distinct marker data.
32. Confirm caches never leak cross-tenant data.
33. Verify panel No data/zero/stale/error handling.
34. Document features lacking lab verification paths.

### Part F — Decision Report

35. Build a Grafana edition × datasource × backend support table.
36. State chosen cache layers and rationale.
37. Recommend TTLs per panel class.
38. Weigh performance gains against cache costs.
39. Document conditions where caching must stay off.
40. Write a runbook for stale caches, cache outages, or cache clears.

### 22.2. Deliverables

- Edition/plugin/backend support matrix;
- Workload and cacheability table;
- Cache topology/TTL design;
- Cold/warm benchmark results;
- Hit/miss/freshness/eviction observability dashboard;
- Tenant isolation verification log;
- Go/No-Go decision and runbook.

### 22.3. Grading Rubric

| Competency | Max Points | Criteria |
|---|---:|---|
| Edition & support matrix understanding | 20 | Never attributes Enterprise features to OSS |
| Distinguishing cache layers | 15 | Clear query/resource/backend/storage separation |
| Workload & cache key analysis | 15 | Understands time range, interval, variables |
| TTL/freshness design | 15 | Stays within budget |
| Backend-specific knowledge | 15 | Accurate Mimir/Loki/Tempo cache roles |
| Benchmarking & observability | 10 | Hits/bytes/latency/load measured |
| Security/runbook | 10 | Tenant isolation and cache outage handling |
| **Total** | **100** | Suggested pass: 80 with zero critical freshness/security errors |

## 23. Self-Check Questions

1. Why does query caching span multiple layers rather than just one?
2. How does Grafana query cache differ from Grafana resource cache?
3. Which editions currently support built-in Grafana-side query/resource caching?
4. Can Grafana OSS leverage caching in Loki/Mimir/Tempo?
5. Why doesn't enabling global query caching automatically cache every datasource?
6. What trait must a datasource plugin have to support Grafana query caching?
7. What components define a Grafana query cache key in current docs?
8. Why can time-series queries hit cache even as relative time ranges shift each refresh?
9. Why do non-time-series queries normally require matching queries and time ranges to reuse cache?
10. How do TTL and dashboard refresh interval differ?
11. Why can stacked TTLs across layers make data staler than expected?
12. How do recording rules differ from query caching?
13. How does Mimir query-frontend cache query results?
14. What PromQL conformance risk comes with step alignment?
15. Why can backfills invalidate cached historical results?
16. How do Loki results cache and chunks cache differ?
17. Why can negative caching delay the appearance of newly ingested logs?
18. Why doesn't Loki's embedded cache share across multiple replicas?
19. What do Tempo cache roles `bloom` and `parquet-page` serve?
20. Why doesn't experimental Redis in Tempo mean Redis is supported for every cache role?
21. How do request hit ratio and byte hit ratio differ?
22. Why can a 95% hit ratio still fail to significantly reduce backend CPU?
23. What is a cache stampede?
24. When does cache fragmentation occur?
25. Why can clearing cache cause a sudden load spike?
26. Can a cache act as a security boundary?
27. Why must tenant isolation be tested with caching enabled?
28. When should caching be avoided on incident-critical panels?
29. Why might Grafana query cache add little benefit when backends already cache well?
30. What evidence proves caching truly improved experience without breaking freshness?

**Suggested Answers:** (1) browser/Grafana/backend/storage; (2) data frames vs. HTTP resource metadata; (3) Enterprise and Cloud; (4) yes, backend caches are independent; (5) datasources must support it and be enabled individually; (6) built-in or backend plugin extending `DataSourceWithBackend`; (7) datasource instance, query, time range; (8) time-range rounding by panel interval; (9) keys must match; (10) refresh fires queries, TTL retains results; (11) downstream caches can still serve old data; (12) periodically precomputed series vs. stored query responses; (13) caches results, splits/shards ranges, runs only missing sub-queries; (14) can violate PromQL conformance; (15) new data alters historical outcomes; (16) query results vs. chunk storage data; (17) empty results stay within TTL; (18) each process holds isolated memory; (19) Bloom/index lookups and Parquet pages; (20) support varies by product/version; (21) lookup counts vs. data byte volume; (22) large misses can dominate cost; (23) many concurrent requests missing the same key; (24) keys diverge across query/range/variables; (25) all queries must re-execute at once; (26) no; (27) prevent cross-tenant data leakage; (28) very tight freshness budgets; (29) redundant cache layers; (30) matching-workload benchmarks measuring latency/load/hits/bytes/freshness and security checks.

## 24. Key Takeaways

**Evaluating query caching by backend and supported edition** starts by separating caches in browsers, Grafana, datasources, query frontends, and storage. Built-in Grafana query/resource caching exists in **Grafana Enterprise and Grafana Cloud**; Grafana OSS can still benefit from independent caching in Loki, Mimir, Tempo, or compatible backends. Even on Enterprise/Cloud, datasources must support caching and be enabled individually; never assume every query caches automatically.

Prometheus/Mimir, Loki, and Tempo operate distinct mechanisms: Mimir's query-frontend caches results; Loki provides results/chunks/index-related caches; Tempo caches Bloom filters, trace-ID indexes, Parquet pages, and search jobs. Choose caching around **workload, cache keys, TTL, freshness budget, hit ratios, bytes, latency, backend load, and cost**. Never stack layers just to chase hit ratios; caches can introduce stale data, negative-cache lag, stampedes, evictions, or tenant isolation flaws. Retain caching only when matching-workload benchmarks prove **dashboards load faster, backends carry less load, and data stays fresh and properly scoped**.

## 25. Official References

The following pages are product docs for cross-referencing exact version details. Menu names, beta/experimental statuses, plugin support, and cache settings can change:

At the time of writing (08-12-2026), the Data source management page displayed Grafana documentation **v13.3 (latest)** with a review date of 22-09-2026. Notes marked “current” in this lesson reflect that documentation; when running an older Grafana version, switch to the matching version's docs.

1. [Grafana – Data source management: query/resource caching, support, and TTL](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
2. [Grafana – Configure Grafana Enterprise: global caching configuration](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/enterprise-configuration/)
3. [Grafana – Prometheus data source configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
4. [Grafana – Troubleshoot Prometheus data source performance](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
5. [Grafana Mimir – Query frontend and results cache](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/)
6. [Grafana Loki – Configure caches to speed up queries](https://grafana.com/docs/loki/latest/operations/caching/)
7. [Grafana Tempo – Improve performance with caching](https://grafana.com/docs/tempo/latest/operations/caching/)

In real deployments, prioritize docs for your **exact version/edition** and verified runtime config rather than copying defaults from `latest`.
