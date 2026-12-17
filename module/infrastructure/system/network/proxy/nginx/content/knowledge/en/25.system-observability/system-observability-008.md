# Tracking Cache Hit Ratio and Origin Access Cost

Caching allows Nginx to return stored content without asking the backend to generate a response for every request. When caching works well, the backend receives fewer requests, data transferred from the origin drops, and response times become more consistent. However, merely enabling proxy caching does not prove the system saves resources: the cache can frequently MISS, BYPASS due to cookies or query strings, expire too early, or generate heavy origin traffic when many requests refresh an object simultaneously.

To evaluate effectiveness, you must monitor **per-request cache status**, **bytes served from cache**, **requests and data going to the origin**, and backend resource cost. Distinguish request-based metrics from byte-based metrics; a cache with a high request hit ratio can still transfer most bytes from the origin if large responses frequently MISS.

This lesson guides you through recording cache status, calculating ratios with clear denominators, tracking origin traffic, distinguishing metric sources between NGINX Open Source and NGINX Plus, and using results to tune TTL, cache keys, and refresh policies.

## 1. What are cache hits and origin requests?

In a reverse proxy, Nginx can store upstream responses in a cache. When a subsequent request has a matching cache key and the stored entry is still usable, Nginx returns the response from cache. If no matching entry exists or policy requires skipping the cache, Nginx must call the upstream.

Primary statuses of the **$upstream_cache_status** variable:

| Status | Meaning | Typical impact on origin |
|---|---|---|
| **HIT** | Valid response retrieved from cache | No need to fetch response from origin for that request |
| **MISS** | No matching response found in cache | Request forwarded to origin to fetch content |
| **BYPASS** | Policy requires bypassing the cache | Request goes to origin; response is usually not cached if corresponding no-cache rules apply |
| **EXPIRED** | Cached entry has expired | Nginx must ask origin for a fresh response |
| **STALE** | Nginx serves an outdated entry because a condition allows stale data | Origin may have errored or timed out; client response still comes from cache |
| **UPDATING** | Nginx serves an outdated entry while another request is updating the cache | One refresh flow may be calling origin |
| **REVALIDATED** | Nginx revalidated the cached entry with origin and can continue using stored content | Origin is contacted to check validity, though full body download may be unnecessary |

These statuses do not map strictly one-to-one with whether bytes traverse the origin. For instance, `REVALIDATED` may need only a short validation exchange; `UPDATING` may serve stale to many clients while one request refreshes; `BYPASS` may be intentionally applied to personalized content.

Therefore, when speaking of “cache hit ratio,” clearly define whether you are measuring **direct HITs**, **responses served from cache**, or **bytes saved**.

## 2. Calculating cache hit ratios properly

### 2.1. Request hit ratio

A common measurement is the proportion of `HIT` requests among requests actually evaluated against the cache:

~~~text
Strict HIT ratio (%) =
    requests with cache_status = HIT
    -------------------------------- × 100
    total cache-evaluated requests
~~~

To avoid an ambiguous denominator, define the cache-evaluated request set as:

- HIT
- MISS
- EXPIRED
- STALE
- UPDATING
- REVALIDATED

`BYPASS` requests are reported separately because they are excluded from caching by policy or request conditions. If the goal is evaluating total site traffic, also report the `BYPASS` ratio over total requests; do not quietly drop this group from reports.

Example over a time interval:

| Cache status | Requests |
|---|---:|
| HIT | 7,200 |
| MISS | 1,500 |
| EXPIRED | 400 |
| STALE | 100 |
| UPDATING | 300 |
| REVALIDATED | 500 |
| BYPASS | 1,000 |

Total cache-evaluated requests is 10,000. Strict HIT ratio is:

~~~text
7,200 / 10,000 × 100 = 72%
~~~

BYPASS ratio over all requests is:

~~~text
1,000 / 11,000 × 100 ≈ 9.1%
~~~

The two numbers answer different questions. Strict HIT ratio indicates the direct HIT rate among cacheable requests; BYPASS ratio shows how much traffic bypassed the cache.

### 2.2. Cache-served ratio

A response can be served from stored content even when status is not `HIT`. `STALE`, `UPDATING`, and `REVALIDATED` typically still use a body already present in the cache. To measure the proportion of responses whose body came from cache, define:

~~~text
Cache-served ratio (%) =
    HIT + STALE + UPDATING + REVALIDATED
    ------------------------------------- × 100
    total cache-evaluated requests
~~~

Using the example above:

~~~text
(7,200 + 100 + 300 + 500) / 10,000 × 100 = 81%
~~~

This is an operator-defined metric built from statuses, not a single mandatory Nginx formula. State the classification clearly on the dashboard so viewers understand that `REVALIDATED` and `UPDATING` are counted as responses served from cache.

Do not fold `EXPIRED` into the cache-served ratio if a new response had to be fetched from the origin. If the origin returns 304 during revalidation, Nginx can record `REVALIDATED`; that case is classified separately.

### 2.3. Request hit ratio is not byte hit ratio

A 5 KiB HTML response and a 500 MiB installer package each count as one request. Consequently, request hit ratio can be high while bytes fetched from origin remain large if large files frequently `MISS`.

You can additionally measure **byte hit ratio**:

~~~text
Byte hit ratio (%) =
    body bytes sent to clients from cache-served responses
    ------------------------------------------------------ × 100
    total body bytes sent to clients in measured group
~~~

To compute this metric, logs need response bytes and cache status. For example, sum `body_bytes_sent` for requests classified as `HIT`, `STALE`, `UPDATING`, or `REVALIDATED`, then divide by total `body_bytes_sent` in the cache-eligible group. Agree on how to handle error responses, `HEAD` requests, `Range` requests, and `BYPASS` requests.

Byte hit ratio also does not equal the exact percentage of origin cost saved. During `REVALIDATED`, Nginx still contacts the origin though it may fetch only headers; during `UPDATING`, a background refresh request may fetch new content from origin while other requests receive stale entries. To estimate origin traffic, measure data actually exchanged with the upstream separately.

## 3. Recording cache status in access logs

### 3.1. Creating a log format for analysis

The **$upstream_cache_status** variable reports the request's cache status. Combine it with timings, upstream address, and bytes for analysis:

~~~nginx
log_format cache_ops
    '$time_iso8601 '
    'request_id=$request_id '
    'host=$host '
    'method=$request_method '
    'uri="$uri" '
    'status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_response_time=$upstream_response_time '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_bytes_received=$upstream_bytes_received';

access_log /var/log/nginx/cache-ops.log cache_ops;
~~~

Meaningful fields:

- **$upstream_cache_status:** `HIT`, `MISS`, `BYPASS`, and other cache states.
- **$request_time:** total time Nginx processed the request until writing the log after sending the response.
- **$upstream_addr:** backend address called, if the request went to an upstream.
- **$upstream_status:** status received from upstream; may be empty if no upstream was called.
- **$upstream_response_time:** time receiving response from upstream; may hold multiple values if Nginx tried multiple peers.
- **$body_bytes_sent:** body bytes sent to the client.
- **$upstream_bytes_received:** bytes received from upstream, if the Nginx version supports this variable.

Upstream variables may hold multiple values during retries or multiple forwards. Do not assume a request always has only one upstream address or one timing. Check your Nginx version if upstream byte variables are unsupported.

If URLs can contain tokens or personal data, use normalized URIs rather than logging full request URIs and query strings. Do not put `Authorization`, `Cookie`, or request bodies into cache logs merely for analytical convenience.

### 3.2. Using logs to distinguish cache and origin

An illustrative log line:

~~~text
2026-12-06T10:15:30+07:00 request_id=abc123 uri="/assets/app.js" status=200 cache=HIT request_time=0.002 upstream_addr=- upstream_status=- upstream_response_time=- body_bytes_sent=184320 upstream_bytes_received=-
~~~

This line shows the response came from cache and Nginx did not need to read a response from the upstream for that request.

A `MISS` line might look like:

~~~text
2026-12-06T10:16:02+07:00 request_id=def456 uri="/assets/app.js" status=200 cache=MISS request_time=0.045 upstream_addr=10.0.2.15:8080 upstream_status=200 upstream_response_time=0.041 body_bytes_sent=184320 upstream_bytes_received=184950
~~~

In this example, the request went to the upstream and Nginx received data from the backend. Differences between `upstream_bytes_received` and `body_bytes_sent` can come from response headers, framing, or how Nginx measures bytes; do not treat the two fields as identical quantities.

A `HIT` request does not mean zero system cost. Nginx still has to accept the request, look up the cache key, read metadata or cache files, send the response, and write logs. Caching reduces work at the origin; it still consumes CPU, memory, disk I/O, and network at the proxy.

### 3.3. Inspecting response headers in test environments

In staging, you can add a diagnostic header:

~~~nginx
location /assets/ {
    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://app_origin;
}
~~~

Clients can read `X-Cache-Status` to see whether a request got `HIT`, `MISS`, or another status. This header is helpful during testing, but does not necessarily need to be exposed in production. If responses reveal internal info or headers that allow inferring cache structure, restrict visibility and remove the header after testing.

If the application or upstream already emits a header with the same name, check inheritance rules and duplicate headers before adding a diagnostic header.

## 4. Measuring origin access cost

Cache hit ratio is an efficiency indicator, yet the operational goal is usually reducing work and data fetched from the backend. Track at least four groups:

| Group | Metrics | Meaning |
|---|---|---|
| Requests to origin | Origin request rate, counts of MISS, EXPIRED, BYPASS, and refreshes | How many content fetches or validations the backend handles |
| Data from origin | `upstream_bytes_received`, network throughput | Volume Nginx downloads from backend |
| Backend timing | `upstream_response_time`, connect time, header time | Time cost the proxy waits on origin |
| Backend resources | CPU, RAM, DB queries, queue depth, connection pool | Actual load the origin bears |

A cache whose hit ratio rises without origin request rate dropping may have many `BYPASS` requests, high cache-key variation, or frequent background refreshes. Conversely, origin request rate may stay flat while byte transfer drops significantly if large responses get cached.

### 4.1. Estimating origin request ratio

A simple approach is measuring requests that actually called the upstream divided by total requests within cache scope:

~~~text
Origin request ratio (%) =
    requests with upstream interaction
    ---------------------------------- × 100
    total requests within cache scope
~~~

In access logs, upstream address/status/time are helpful signs that a request reached the backend. However, keep in mind:

- One request may try multiple upstream peers.
- `REVALIDATED` may contact origin yet receive only a short validation response.
- `UPDATING` may serve stale to many clients while one refresh request runs in the background.
- Some intentional `BYPASS` requests still go to origin.
- If a request is handled internally or rejected before `proxy_pass`, there is no origin interaction.

Therefore, an accurate definition must account for background updates, revalidation, retries, and processing branches. When counting backend-side origin calls, correlate Nginx access logs with backend request logs or metrics.

### 4.2. Estimating data transferred from origin

The **$upstream_bytes_received** variable helps estimate bytes Nginx received from the upstream per request. When aggregating, handle hyphens, multiple upstream attempts, and counter resets in the metrics system.

If an exporter or log pipeline produces an aggregated counter, you can query origin byte rate over time. The metric names below are illustrative custom metrics derived from logs, not default built-in metrics in every Nginx exporter:

~~~promql
sum(rate(nginx_origin_bytes_received_total[5m]))
~~~

Similarly, if the pipeline creates a counter for requests hitting origin:

~~~promql
sum(rate(nginx_origin_requests_total[5m]))
~~~

Do not treat illustrative metric names as built-in standards. Verify the schema actually emitted by your log collector or metrics adapter.

To assess full origin cost, add backend metrics such as CPU, DB queries, processing time, and network egress. Bytes received at Nginx exclude internal application costs.

## 5. Metric sources for NGINX Open Source and NGINX Plus

### 5.1. NGINX Open Source

NGINX Open Source can record cache status into access logs using **$upstream_cache_status**. This is the standard way to analyze caching when using `proxy_cache`.

However, **`stub_status` does not provide cache zone statistics**. It only provides connection counters and total requests. Consequently, you cannot use `stub_status` to directly calculate cache hit ratios.

Common collection approaches:

1. Write access logs with cache status, bytes, and upstream timings.
2. Use a log collector to parse and aggregate by cache status.
3. Ship logs into an analytics store such as Loki or Elasticsearch for time-series queries.
4. If Prometheus metrics are needed, use a log-to-metrics adapter or suitable exporter to generate counters and histograms.
5. If using third-party modules to export cache zone metrics, verify provenance, maintenance, version compatibility, and build process before deploying.

Do not assume an exporter reading only `stub_status` will automatically have cache metrics. Identify whether metrics come from logs, extension modules, or another source.

### 5.2. NGINX Plus

The NGINX Plus Monitoring API can provide richer cache zone statistics when caching is configured and the API version supports the corresponding fields. Metrics typically inspected include cache size, zone state, and counters for `hit`, `miss`, `stale`, `updating`, `revalidated`, `expired`, or `bypass`.

Endpoint names, field structures, and how exporters translate them into metrics depend on the API version and exporter release. Check documentation for your exact release and API endpoint. Do not reuse dashboards built for a different API version without comparing schemas.

The NGINX Plus API shows cache zones at the Nginx level, yet does not replace per-request logs when identifying a specific URI, client, or response. Combine cache zone counters with access logs and backend metrics to understand both trends and causes.

### 5.3. Comparing the two collection methods

| Criterion | NGINX Open Source | NGINX Plus |
|---|---|---|
| Per-request cache status | Access logs via `$upstream_cache_status` | Access logs and other monitoring sources |
| Cache zone statistics | Usually requires log pipeline or extra module/exporter | Available via Monitoring API depending on API version |
| Origin response time | Access logs via upstream timing | Access logs and appropriate API/metrics |
| Upstream peer details | Access logs show selected peer per request | API provides richer per-peer statistics |
| Cache size/zone state | Depends on modules or extra tools | Can be published by the API |
| Version compatibility | Nginx, modules, and log schema | Nginx Plus release, API version, exporter version |

What must stay consistent is the metric definition. If an OSS dashboard computes direct HITs from logs while a Plus dashboard reads cache zone counters, confirm both sources use the same denominator and same classification of `BYPASS`, `REVALIDATED`, `STALE`, and `UPDATING` before comparing.

## 6. Factors that reduce cache hit ratio

### 6.1. Overly varied cache keys

The cache key determines which requests share a cached entry. If the key includes the query string, two URLs with different queries create two entries even if content is identical. This may be necessary for search APIs, yet wasteful for static assets if queries only carry tracking parameters that do not affect content.

Nginx typically uses a default cache key like:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

If changing the cache key to strip query parameters, verify that stripped parameters do not alter responses. Never drop locale, file version, filters, access permissions, or business parameters just to raise hit ratio.

### 6.2. Too-short TTL or frequently changing content

Low TTL causes entries to expire quickly, increasing requests going back to origin. High TTL can serve stale data longer than business requirements allow.

Expiration can be set per status code:

~~~nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 1m;
~~~

This example caches 200/301/302 responses for 10 minutes and 404 for 1 minute. These are illustrative values only. TTLs should reflect content update frequency, freshness requirements, and origin cache headers.

Nginx can honor headers such as `Cache-Control`, `Expires`, `Set-Cookie`, and `Vary` from upstreams. Do not use `proxy_ignore_headers` to ignore these directives without understanding the security and data-correctness impact.

### 6.2.1. Distinguishing TTL from cache inactive time

In `proxy_cache_path`, several parameters control storage capacity and lifecycle:

| Parameter | Meaning |
|---|---|
| `levels` | Splits cache files across directory levels to avoid too many files in one directory |
| `keys_zone` | Shared memory zone storing cache keys and metadata; zone size is not disk cache body size |
| `max_size` | Target disk cache size limit; cache manager can evict old objects to stay within limit |
| `inactive` | Duration an object goes unaccessed before being deemed inactive and eligible for eviction |
| `use_temp_path` | Controls where Nginx writes temporary files before moving them into cache |

**TTL** governs how long a response remains fresh and valid under caching policy. **inactive** measures how long an object goes without access; an object can be evicted due to `inactive` even before its TTL expires. Conversely, an object can exceed its TTL yet remain on disk until accessed again or cleaned by the cache manager. Thus, do not use `inactive` as a substitute for TTL.

If cache size frequently hits `max_size` and objects are evicted, hit ratio can drop due to cache churn. If `keys_zone` is too small for the number of keys, metadata may fail to fit as expected. Monitor disk usage, object counts, evictions, and zone state if metric sources support them.

### 6.3. Cookies and Authorization make requests unsuitable for caching

Personalized pages, session-backed pages, or permission-dependent responses should usually not share cache entries across accounts.

For example, you can bypass cache and avoid storing responses when requests carry `Authorization` or session cookies:

~~~nginx
location /private/ {
    proxy_cache content_cache;
    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session;

    proxy_pass http://app_origin;
}
~~~

The two directives play distinct roles:

- **proxy_cache_bypass** instructs Nginx not to serve from cache for matching requests.
- **proxy_no_cache** prevents received responses from being saved to cache if the condition matches.

Reference explicitly identified cookie names and verify real session policy. Do not assume every cookie is sensitive or that every response with a cookie is safe to cache. Avoid sharing personalized responses across users.

### 6.4. Vary and response headers from origin

If a response depends on `Accept-Encoding`, language, or other headers, the origin may use `Vary` to distinguish representations. Nginx must preserve distinct variants according to its cache mechanism.

Do not strip or ignore `Vary` merely to increase hit ratio. If two requests differ in content yet share the same cache key, the cache can serve the wrong version to clients.

### 6.5. Cache stampede when multiple requests MISS together

When an object expires or is absent from cache, many concurrent requests may hit the origin simultaneously for the same content. This creates a sudden load spike.

You can use a cache lock so only one request fetches the object while others wait or proceed per policy:

~~~nginx
location /assets/ {
    proxy_cache content_cache;
    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;

    proxy_pass http://app_origin;
}
~~~

Timeout/age values are examples only. Choose them based on how long the origin takes to build responses and client behavior. Waiting too long can time out requests; setting lock age too short can let multiple requests fetch concurrently.

You can combine stale serving and background updates to reduce wait times:

~~~nginx
location /assets/ {
    proxy_cache content_cache;
    proxy_cache_background_update on;
    proxy_cache_use_stale error timeout updating
                            http_500 http_502 http_503 http_504;

    proxy_pass http://app_origin;
}
~~~

Where appropriate, Nginx can return stale entries during background updates or specific origin errors. Use this policy only for content where business rules allow serving stale data; never apply it casually to account balances, inventory, or transactional states requiring freshness.

## 7. Evaluating caching with dashboards

A helpful dashboard should display charts over the same time window:

| Chart | Question |
|---|---|
| Strict HIT ratio | How many cache-eligible requests got a direct HIT? |
| Cache-served ratio | How many responses were served from cached bodies, including stale/revalidated? |
| BYPASS ratio | How many requests skipped cache by policy? |
| MISS and EXPIRED rate | How many requests needed fresh content from origin? |
| Origin request rate | How many requests did the backend receive from the proxy? |
| Origin bytes received | How many bytes did the proxy download from the backend? |
| Upstream response time | Is the origin responding fast or slowly? |
| Cache size and evictions | Is the cache out of space or evicting objects frequently? |
| Backend CPU/DB/queues | Is the cache actually reducing load at the origin? |

If turning logs into metrics, use low-cardinality labels such as cache status, service, environment, and route template. Do not turn full URIs, query strings, session IDs, or user IDs into labels.

For example, assuming a log pipeline emits a custom counter **nginx_cache_requests_total** with label **cache_status**, strict HIT ratio can be calculated as:

~~~promql
sum(rate(nginx_cache_requests_total{cache_status="HIT"}[5m]))
/
clamp_min(
  sum(rate(nginx_cache_requests_total{
    cache_status=~"HIT|MISS|EXPIRED|STALE|UPDATING|REVALIDATED"
  }[5m])),
  1
)
~~~

This metric is only an example of a custom-built pipeline; it does not appear automatically in every Nginx exporter. Dashboards must clearly document that the denominator excludes `BYPASS` and explain status classification.

When analyzing, inspect multiple curves together:

- HIT ratio rises and origin request rate drops: signs caching is cutting origin calls.
- HIT ratio rises yet origin bytes do not drop: large objects may still MISS, or refreshes/revalidations transfer significant data.
- HIT ratio drops alongside rising MISS after a deploy: check cache keys, TTL, headers, and URI changes.
- BYPASS rises: check cookies, `Authorization`, bypass conditions, and response headers.
- HIT ratio is high yet backend CPU remains high: uncacheable workloads may still dominate resources, or the backend has independent background tasks.
- Cache size stays stable yet MISS is high: objects may mutate frequently, TTLs may be short, or cache keys may have high cardinality.

Do not chase maximum hit ratio at all costs. For personalized content, transactions, or high-freshness data, `BYPASS` can be the right behavior. Measure success by reduced origin cost while preserving data correctness and user experience.

## 8. Investigation workflow when origin traffic increases

When origin request rate or upstream bytes rise unusually, investigate in order:

1. Identify when the rise started and which service/route group is affected.
2. Compare HIT, MISS, EXPIRED, BYPASS, STALE, UPDATING, and REVALIDATED before and after.
3. Check recent deployments for changes to cache keys, TTLs, response headers, or URI rewrites.
4. Inspect distributions of query strings, cookies, `Authorization`, and `Vary`; identify requests that cannot share cache entries.
5. Correlate upstream addresses, upstream response times, and upstream bytes to see which backend takes the load.
6. Check cache zone size, `inactive` time, `max_size`, disk usage, and evictions if metrics support them.
7. Check whether concurrent `MISS`es for a single object are causing cache stampedes.
8. Correlate backend CPU, DB queries, queues, and errors to measure real origin cost.
9. Adjust one main factor such as TTL, cache key, or cache lock in staging; re-measure with the same workload.
10. Deploy with monitoring and compare using the same metric definitions afterward.

Do not purge the entire cache just to “clean it” without assessing impact. A cold cache can trigger a massive wave of `MISS`es and overwhelm the origin. When purging or invalidation is necessary, use a designed mechanism and limit the scope to affected objects.

## 9. Hands-on exercise: measuring cache hit ratio and origin traffic

**Scenario:** An Nginx reverse proxy serves static files and several public backend endpoints. Operations wants to verify whether proxy caching reduces requests and bytes transferred from the origin.

**Steps:**

1. Pick a set of cacheable URLs with stable content containing no personal data.
2. Configure `proxy_cache_path`, cache zone, cache key, and suitable TTLs. Confirm the origin returns valid cache headers.
3. Enable access logs capturing cache status, upstream address/status/timing, body bytes, and upstream bytes if supported.
4. Run a fixed workload first to populate a cold cache; record MISS count, origin requests, and upstream bytes received.
5. Repeat the exact workload once the cache is warm; record HIT count, origin requests, upstream bytes, and response times.
6. Compute strict HIT ratio, cache-served ratio, and BYPASS ratio per published definitions.
7. Compute byte hit ratio from body bytes by cache status; compare with upstream bytes received.
8. Test a request carrying a session cookie or `Authorization` and confirm bypass/no-cache rules do not leak personalized content.
9. Send multiple concurrent requests to a newly expired object to observe cache locking and background updates if configured.
10. Correlate with backend metrics: CPU, request rate, DB queries, and upstream latency.
11. Write a conclusion: how many requests/bytes the cache saved from origin, which content benefits, which must bypass, and remaining freshness risks.

Illustrative configuration example:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=content_cache:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    log_format cache_ops
        '$time_iso8601 request_id=$request_id '
        'uri="$uri" status=$status '
        'cache=$upstream_cache_status '
        'rt=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time '
        'body_bytes=$body_bytes_sent '
        'upstream_bytes=$upstream_bytes_received';

    upstream app_origin {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name cache.example.test;

        access_log /var/log/nginx/cache-ops.log cache_ops;

        location /assets/ {
            proxy_cache content_cache;
            proxy_cache_key $scheme$proxy_host$request_uri;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_revalidate on;
            proxy_cache_lock on;
            proxy_cache_background_update on;
            proxy_cache_use_stale error timeout updating
                                    http_500 http_502 http_503 http_504;

            proxy_pass http://app_origin;
        }

        location /private/ {
            proxy_cache content_cache;
            proxy_cache_bypass $http_authorization $cookie_session;
            proxy_no_cache $http_authorization $cookie_session;

            proxy_pass http://app_origin;
        }
    }
}
~~~

This configuration is an illustrative practice example only. In real environments, verify cache keys, origin headers, cache file permissions, directory read/write permissions, cookie/session policies, and content compatibility. If the upstream returns personalized data, explicitly enforce no-caching or identity-scoped caching; never share a single cache key across multiple users.

**Completion criteria:**

- Explain `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING`, and `REVALIDATED`.
- Compute strict HIT ratio and state the denominator clearly.
- Distinguish request hit ratio from byte hit ratio.
- Measure requests and bytes hitting the origin using logs or appropriate metrics.
- Distinguish metrics from `stub_status`, NGINX Plus API, and log pipelines.
- Explain the impact of cache keys, TTL, cookies, `Authorization`, and `Vary`.
- Evaluate cache locking and stale/background updates.
- Demonstrate that caching reduces origin load while satisfying freshness and privacy requirements.

## 10. Self-check questions

1. Why must the denominator be clearly defined when calculating cache hit ratio?
2. How does strict HIT ratio differ from cache-served ratio?
3. Why does a high request hit ratio not guarantee a high byte hit ratio?
4. How does `BYPASS` differ from `MISS`?
5. How can `REVALIDATED` still incur origin access even though the body comes from cache?
6. Why is `stub_status` insufficient to calculate cache hit ratio?
7. When should `proxy_cache_bypass` be paired with `proxy_no_cache`?
8. How can a cache key containing query strings lower the hit ratio?
9. What kind of sudden load spike at the origin does `proxy_cache_lock` help mitigate?
10. Why shouldn't hit ratio be maximized by caching every response?

Effective cache monitoring requires looking at both responses served from cache and work still forwarded to the origin. Record cache status, bytes, upstream timings, and backend state; publish clear hit ratio formulas; separate request metrics from byte metrics; and tune cache keys, TTLs, and stale policies based on content requirements. A good cache cuts origin costs while preserving the data accuracy, access controls, and freshness the application demands.
