# Designing Dashboards and Alert Thresholds Based on Real Traffic

## 1. Nginx observability must start from real behavior

A useful dashboard must answer concrete operational questions:

- Are users currently sending requests to the service?
- Is current traffic normal, spiking unusually, or dropping abnormally?
- Is the successful request ratio declining?
- How long are users waiting to receive responses?
- Is slowness happening in Nginx, the network, or upstream backends?
- Is Nginx or the backend nearing resource limits?
- Does the incident affect one virtual host, one route, or the entire service?
- What action is needed and who is responsible?

Nginx can serve static content, reverse proxy, virtual hosts, WebSocket, gRPC, and multiple backends. Each workload behaves differently. An API has short, steady requests; an export endpoint may hold requests open longer; WebSocket has few handshake requests yet many long-lived connections; large file downloads can consume bandwidth even at low request rates.

Consequently, you cannot pick a single RPS or connection threshold for every service. Measure live traffic, classify workloads, define service objectives, and then design dashboards and alerts.

~~~mermaid
flowchart TD
    T["Live traffic"] --> M["Metrics"]
    T --> L["Access / error logs"]
    T --> R["Traces and backend telemetry"]
    M --> D["Dashboard"]
    L --> D
    R --> D
    D --> S["SLI / SLO"]
    S --> A["Alert rules"]
    A --> O["On-call / runbook"]
    O --> F["Investigate and improve"]
    F --> T
~~~

This lesson belongs to the **System Observability** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

### Learning objectives

After this lesson, you will be able to:

1. Identify operational questions and appropriate metrics for Nginx.
2. Distinguish metrics available from `stub_status` from metrics derived from access logs.
3. Measure real traffic over time, virtual host, route, and status.
4. Build baselines by hour of day, day of week, and workload type.
5. Compute request rate, error ratio, latency percentiles, and concurrency.
6. Design overview dashboards with drill-down to upstreams.
7. Define SLIs/SLOs and evidence-backed alert thresholds.
8. Avoid alert noise caused by low traffic, health checks, or normal traffic shifts.
9. Use Prometheus, Grafana, and Nginx exporter in a lab.
10. Turn alerts into actionable steps with clear runbooks and owners.

## 2. Observability model: metrics, logs, and traces

The three observability signals complement each other. No single signal explains an entire incident by itself.

| Signal | Question answered | Example with Nginx |
| --- | --- | --- |
| Metrics | What is changing over time? | RPS, 5xx ratio, p95 latency, active connections |
| Logs | Which specific request or event occurred? | status 502, upstream timeout, host, URI, request ID |
| Traces | Which components did a request traverse and where was time spent? | Nginx → API service → database or queue |

### 2.1. Metrics reveal trends and magnitude

Metrics are usually stored as time series with a timestamp, metric name, and label set. They suit:

- Plotting traffic by minute/hour/day.
- Calculating error ratios.
- Tracking p50/p95/p99 latency.
- Comparing current state against baselines.
- Detecting saturation or capacity headroom.
- Evaluating SLOs and error budgets.

Metrics must have controlled cardinality. Do not use raw URLs, request IDs, session IDs, emails, or IPs as unbounded labels.

### 2.2. Logs explain specific requests

Access logs help locate a request with an abnormal status, slow upstream, or specific route. Error logs explain Nginx errors, upstream connect errors, TLS handshakes, DNS, or file issues.

A helpful access log should include fields such as:

- Timestamp.
- Virtual host.
- Route template or URI stripped of sensitive queries.
- HTTP method and status.
- Request duration.
- Upstream address/status/response time.
- Request ID to join with backends.

Do not turn every request into a metric label. Keep per-request details in logs, while metrics aggregate only along needed analytical dimensions.

### 2.3. Traces pinpoint where time is spent

When Nginx forwards requests to multiple services, traces show whether time was spent in:

- Queues or gateways in front of Nginx.
- Processing inside Nginx.
- Network between Nginx and upstream.
- Backend application.
- Databases, caches, or downstream dependencies.

With access logs alone, upstream response time is a helpful signal yet does not replace distributed traces when requests cross multiple dependencies.

### 2.4. Combining signals for a single request

Example using Request ID as a correlation key:

1. Dashboard reports rising p95 upstream latency.
2. Access logs filter the route and upstream with high duration.
3. Search the corresponding Request ID in backend logs.
4. Open the trace to pinpoint the slow service or dependency.
5. Correlate deployment timestamps, traffic shifts, and saturation.

Request IDs should be generated by Nginx or received from a trusted gateway per agreed policy. Never put raw tokens or personal data into trace baggage or labels.

## 3. Choosing metrics that truly need monitoring

You do not need to put every Nginx variable on a dashboard. Start with metric groups that lead to action.

### 3.1. Traffic

| Metric | Meaning | Usage |
| --- | --- | --- |
| Requests per second (RPS) | Requests each second | Spot traffic spikes/drops |
| Requests per minute | Total requests in one minute | Compare over time |
| Bytes sent / received | Data volume transferred | Analyze bandwidth and payloads |
| Requests by virtual host | Traffic per hostname | Detect a single site having issues |
| Requests by route | Traffic per endpoint group | Separate API, static, upload, export |
| Protocol distribution | HTTP/1.1, HTTP/2, HTTP/3 | Observe protocol shifts and client behavior |

RPS does not reflect total load. A request returning 1 KB differs from a request streaming a 1 GB file; a 10 ms API request differs from one waiting 20 seconds on a backend.

### 3.2. Availability and errors

Monitor counts and ratios of responses by status:

- 2xx: successful requests per HTTP semantics.
- 3xx: redirects; do not automatically treat as errors.
- 4xx: request/client errors; some codes deserve attention, yet not all are service faults.
- 5xx: server/gateway errors; distinguish Nginx-generated vs. upstream-returned.

Notable status codes:

| Status | Common interpretation | What to investigate |
| --- | --- | --- |
| 400 | Invalid request | Client, header size, request syntax |
| 401 / 403 | Authentication/authorization | Policy or credential changes |
| 404 | Resource not found | Routes, deploys, links, or crawlers |
| 408 | Request timeout | Client/network/header behavior |
| 413 | Body exceeds limit | `client_max_body_size` and client behavior |
| 429 | Request rate/concurrency limited | `limit_req`, `limit_conn`, or gateway policy |
| 499 | Client closed connection before Nginx returned response | Client timeout, cancellation, network, or slow backend |
| 500 | Server or application error | Error log and backend logs |
| 502 | Gateway received invalid response or failed to connect to upstream | Upstream health, protocol, resets |
| 503 | Service temporarily unavailable | Capacity, maintenance, limits, or upstream |
| 504 | Gateway timeout waiting on upstream | Backend latency, timeouts, and dependencies |

Do not lump all 4xx into service outages. For example, 404 may be normal crawler traffic or users mistyping URLs; 401 may rise when tokens expire. Define which statuses belong in SLIs and which require alerts per application.

### 3.3. Latency

Track latency percentiles instead of averages alone:

- p50: typical request.
- p90: most requests fall below this level.
- p95: 95% of requests finish faster than or at this level.
- p99: tail latency, helpful for slow-request experience.

Averages can hide a subset of very slow requests. If most requests take 20 ms while 5% take 3 seconds, the average does not accurately describe the affected users' experience.

Distinguish:

- Nginx request time: total time Nginx processes a request from reading the request until finishing the response.
- Upstream response time: time waiting on upstream per Nginx variable semantics; may hold multiple values when retried.
- Time to first byte (TTFB): depends on client or tracing measurement; not identical to `request_time`.

Histograms need buckets aligned with target latency. If buckets lack granularity around the SLO, p95/p99 estimates become inaccurate.

### 3.4. Upstream health and latency

Monitor by upstream/service:

- Ratio of requests with upstream failures.
- Connect timeout or response timeout counts.
- Upstream status distribution.
- Upstream response time p95/p99.
- Retry or backend failover counts.
- Ratio of requests without an upstream.
- Selected backends and relative load if exposed by exporters/applications.

Nginx can record variables like `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time` in access logs. A request retried across multiple backends can emit multiple values; pipelines must preserve that information rather than forcing it into a single backend.

### 3.5. Saturation and capacity

Saturation indicates resources or limits nearing exhaustion:

- Active, reading, writing, waiting connections.
- Worker connection usage.
- Container/pod CPU and memory.
- File descriptors.
- Network throughput and packet drops.
- Upstream connection pools.
- Request concurrency.
- Queue depth or worker pools in backends.

A rising connection metric does not automatically prove Nginx is overloaded. Compare against `worker_connections`, OS file descriptor limits, upstream capacity, and baselines.

### 3.6. TLS and certificates

For HTTPS virtual hosts, monitor:

- TLS handshake failure counts.
- Ratio of HTTPS vs. HTTP requests if both listeners exist.
- Certificate expiration timestamp.
- Certificate renewal failures.
- TLS protocol/cipher distribution when operationally needed.

Certificate alerts should fire early enough before expiration to renew and troubleshoot DNS/ACME failures. Never put private keys, session ticket keys, or secrets into dashboards/logs.

## 4. Collecting data from Nginx

### 4.1. stub_status: basic connection metrics

The Nginx HTTP `stub_status` module provides basic states such as:

- Active connections.
- Accepted connections.
- Handled connections.
- Total requests.
- Reading: reading request headers.
- Writing: sending responses to clients.
- Waiting: keepalive connections waiting for the next request.

Endpoint example:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

In containers, bind the status endpoint on an internal network and allow only the exporter or monitoring subnet. Do not expose this endpoint to the Internet because it reveals operational state.

Verify whether the binary includes the module using `nginx -V`; the module may require the corresponding build option.

### 4.2. Limitations of stub_status

`stub_status` does not provide:

- Request counts by HTTP status.
- RPS by virtual host or route.
- Latency histograms.
- Detailed upstream latency.
- User/tenant dimensions.

Thus, relying solely on `stub_status` yields a basic connection dashboard, insufficient for a user-experience dashboard.

### 4.3. Nginx Prometheus Exporter

Nginx Prometheus Exporter can scrape `stub_status` and expose metrics to Prometheus. Depending on exporter version, common metrics include:

- `nginx_up`.
- `nginx_connections_active`.
- `nginx_connections_reading`.
- `nginx_connections_writing`.
- `nginx_connections_waiting`.
- `nginx_connections_accepted`.
- `nginx_connections_handled`.
- `nginx_http_requests_total`.

Check the exporter's `/metrics` endpoint and documentation for your running version to confirm metric names, labels, and semantics. Do not assume the exporter provides status codes or latency histograms when the `stub_status` source provides neither.

### 4.4. Access logs as a traffic metric source

To measure status, latency, routes, and upstreams, emit structured access logs:

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":$bytes_sent'
        '}';

    access_log /dev/stdout access_json;
}
~~~

A collector reads stdout, parses JSON, normalizes routes, and generates metrics/histograms. You can use OpenTelemetry Collector, Fluent Bit, Vector, or an equivalent log pipeline. The specific choice depends on existing infrastructure.

Do not use `$request_uri` or raw `$request` as metric labels. Query strings can contain tokens and generate unbounded cardinality. Do not use Request ID as a label; keep Request IDs in logs/traces.

### 4.5. Metric contract for dashboards

Queries in this lesson use an illustrative metric contract produced by a log pipeline or telemetry collector:

| Metric | Type | Suggested labels |
| --- | --- | --- |
| `nginx_http_requests_total` | Counter | `service`, `virtual_host`, `route`, `method`, `status` |
| `nginx_http_request_duration_seconds_bucket` | Histogram bucket | `service`, `virtual_host`, `route`, `le` |
| `nginx_upstream_requests_total` | Counter | `service`, `upstream`, `status` |
| `nginx_upstream_request_duration_seconds_bucket` | Histogram bucket | `service`, `upstream`, `le` |
| `nginx_upstream_failures_total` | Counter | `service`, `upstream`, `failure_class` |
| `nginx_connections_active` | Gauge | `instance` |
| `nginx_connections_reading` | Gauge | `instance` |
| `nginx_connections_writing` | Gauge | `instance` |
| `nginx_connections_waiting` | Gauge | `instance` |
| `nginx_worker_connections_used` | Gauge | `instance`, `worker` |
| `nginx_worker_connections_limit` | Gauge | `instance`, `worker` |
| `nginx_tls_certificate_expiry_timestamp_seconds` | Gauge | `service`, `virtual_host` |

These are normalized metric names for dashboard examples; not all are emitted directly by Nginx OSS or `stub_status`. Map your actual exporter/collector metrics to this contract or adjust PromQL to match existing metric names.

Labels should have bounded value sets. For `route`, use a route template like `/users/{id}` instead of `/users/928374`. If route templates are unavailable, use an allowlist or route groups such as `api_read`, `api_write`, `static`, `upload`, `websocket`. Avoid labels based on client IP, user ID, request ID, query string, or highly dynamic upstream addresses.

## 5. Building baselines from real traffic

### 5.1. What is a baseline?

A baseline is a quantitative description of normal service behavior under known conditions. It helps answer:

- What is normal RPS during business hours?
- How does weekend traffic differ from weekdays?
- How does p95 latency vary by hour?
- Does background 5xx ratio differ between APIs and static content?
- How much does traffic rise during campaigns or batch jobs?
- Does one upstream show a different load pattern than another?

A baseline is not an immutable constant. It evolves as the product grows, user behavior shifts, backends are upgraded, or traffic moves behind a CDN.

### 5.2. Capturing sufficient traffic cycles

A practical approach:

1. Collect metrics/logs continuously.
2. Mark deployments, configuration changes, campaigns, batch jobs, and incidents.
3. Observe at least one full week to see weekday/weekend cycles.
4. If traffic has weekly seasonality, use 2–4 weeks for a stronger comparison sample.
5. Segment traffic by virtual host, route class, method, and workload type.
6. Flag incident windows or missing-data periods; do not include them in normal baselines.

The required duration depends on business cycles. A service running monthly batch jobs needs a longer baseline than an API with steady daily traffic.

### 5.3. Do not use one fixed threshold for all times

Suppose an API's traffic looks like:

| Time of day | Typical RPS | P95 latency | 5xx ratio |
| --- | ---: | ---: | ---: |
| 02:00 | 8 | 90 ms | 0.02% |
| 09:00 | 120 | 140 ms | 0.03% |
| 12:00 | 65 | 130 ms | 0.02% |
| 20:00 | 180 | 170 ms | 0.04% |
| 23:00 | 25 | 110 ms | 0.02% |

These are illustrative numbers. Setting an alert for `"RPS above 100 is abnormal"` triggers false alarms right at 09:00 and 20:00 even though that is normal behavior. Setting `"RPS below 100 is abnormal"` triggers alerts most of the time.

Compare the same hour/same day of week, or use a rolling baseline adjusted for seasonality.

### 5.4. Using percentiles and dispersion

For each traffic group, store:

- Median or p50 RPS.
- P90/P95 RPS per time bucket.
- Median/p95 latency.
- Background error ratio.
- Active requests/concurrency.
- Bytes per second.
- Upstream response time.

P95 RPS by time-of-day bucket helps distinguish normal peaks from abnormal spikes. Median resists outliers; percentiles describe the tail. Do not rely on the mean alone when traffic is bursty.

### 5.5. Year-over-year / week-over-week comparison

Example PromQL comparing current RPS against the same time last week:

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
)
/
clamp_min(
  sum by (service, virtual_host) (
    rate(nginx_http_requests_total[5m] offset 1w)
  ),
  0.1
)
~~~

A result above 1 means current traffic is higher than the same interval last week. This is only a comparison, not proof of an anomaly on its own: holidays, campaigns, or deployment schedules can shift traffic intentionally.

### 5.6. Estimating concurrency with Little's Law

In a stable system, the approximate relationship is:

\[
L = \lambda W
\]

Where:

- $L$ is average requests inside the system (concurrency).
- $\lambda$ is arrival rate, e.g., requests/second.
- $W$ is average time a request spends in the system, in seconds.

Example: an API receives 200 requests/second with an average processing time of 0.15 seconds:

\[
L = 200 \times 0.15 = 30
\]

You can expect roughly 30 requests in flight at a given moment if the system is stable. Use average latency in this formula, not p95. This is an overall estimate, not an exact connection limit or capacity bound per worker.

If request time doubles while RPS stays constant, average concurrency can double as well. That is why dashboards need both traffic and latency.

### 5.7. Grouping workloads before setting baselines

Do not lump request types with different characteristics together:

| Workload | Characteristics | Metrics to watch |
| --- | --- | --- |
| Read API | Many short requests | RPS, p95, 5xx |
| Write API | May depend on database/queues | p95, upstream errors, retries |
| Static content | Cache/CDN may dominate | bytes, cache hit ratio, 4xx/5xx |
| Upload | Large bodies, long transfer times | bytes received, request duration, client timeouts |
| Download/export | Long or heavy responses | bytes sent, active requests, upstream time |
| WebSocket | Few handshakes, long-lived connections | active connections, disconnects, duration |
| gRPC | RPC status and stream duration | RPC codes, latency, stream counts |

One overall baseline can mask an incident affecting only a single route group.

## 6. Defining SLIs and SLOs before alerting

### 6.1. What is an SLI?

A Service Level Indicator (SLI) is a measurement reflecting an aspect of service quality experienced by users.

Examples:

- Availability SLI: ratio of valid requests receiving successful responses.
- Latency SLI: ratio of requests completing under a target duration threshold.
- Throughput SLI: requests served within an interval.
- Correctness SLI: ratio of responses valid per business checks, usually requiring application metrics.

Nginx status codes can act as a proxy SLI, though 2xx does not always mean business success. For example, an application may return 200 with an error payload; backend instrumentation is needed to measure correctness.

### 6.2. What is an SLO?

A Service Level Objective (SLO) is a quantitative target for an SLI over a time window.

Examples:

- 99.9% of valid requests have a successful status over 30 days.
- 95% of API read requests finish under 300 ms over 30 days.
- 99% of requests to the payment endpoint finish under 800 ms.

Numbers are illustrative targets. Product owners and operations teams must pick objectives based on user experience, cost, and technical capability.

### 6.3. Determining which requests belong in the denominator

Before computing availability, decide:

- Are health checks excluded from the SLI?
- Are static requests or crawlers excluded?
- Which 4xx are client errors and excluded from service errors?
- Are 429s from rate limiting counted as failed requests for users?
- Does 499 reflect client cancellation or slow backends causing client timeouts?
- Are requests blocked at CDN/WAF within Nginx's SLI scope?

An example policy:

- Denominator consists of valid business requests to the API.
- Exclude synthetic health checks and static assets.
- 5xx from Nginx or upstream count as service errors.
- 429 is tracked separately; if capacity-driven throttling stops users from using the service, it may count toward availability per product definition.
- 499 is tracked separately, correlating with latency and client timeouts before classification.

What matters is keeping definitions consistent and transparent. Never exclude a status from an SLI solely to make numbers look better.

### 6.4. Error budget

With a 99.9% availability SLO, the error budget is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Over a 30-day window, the service can have at most 0.1% failed requests per the SLI definition before breaching the SLO.

Error budgets guide prioritization:

- Low burn rate: continue normal development.
- High short-term burn rate: investigate and mitigate risk.
- Sustained very high burn rate: prioritize reliability recovery, consider freezing rollouts.

### 6.5. Latency SLIs require histograms

If the SLO is 95% of requests under 300 ms, you need a histogram with a bucket around 0.3 seconds. Averages alone or precomputed p95 from summaries cannot always be accurately aggregated across instances.

Histogram buckets from an Nginx access log pipeline or backend instrumentation allow computing percentiles and proportions below threshold. Verify bucket boundaries before writing alerts.

## 7. Prometheus queries for dashboards

The queries below use the metric contract from section 4.5. If your exporter or collector emits different metric names, remap them before copying.

### 7.1. Service-wide RPS

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
)
~~~

`rate` calculates counter increase rate over a 5-minute window. For faster-reacting dashboards you can use shorter windows, though low traffic produces noisy curves. Choose windows based on scrape interval and real traffic.

### 7.2. RPS by route

~~~promql
sum by (service, route) (
  rate(nginx_http_requests_total[5m])
)
~~~

Keep only route templates with bounded cardinality. Never group by raw URI, query string, client IP, or Request ID.

### 7.3. 5xx ratio

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, virtual_host) (
    rate(nginx_http_requests_total[5m])
  ),
  0.001
)
~~~

The result is a ratio from 0 to 1. Multiply by 100 to display as a percentage. Very small denominators can make a single failed request create a huge ratio; dashboards should show request volume alongside ratios, and alerts need a minimum traffic guard.

### 7.4. Status distribution

~~~promql
sum by (service, virtual_host, status) (
  rate(nginx_http_requests_total[5m])
)
~~~

Use a stacked graph or table to inspect status classes. Do not display only 5xx; spikes in 401, 403, 404, 413, or 429 can indicate changes in auth, routing, client behavior, or policies.

### 7.5. P95 request latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, virtual_host) (
    rate(nginx_http_request_duration_seconds_bucket[5m])
  )
)
~~~

This is estimated p95 from histogram buckets. If the metric is not a histogram or lacks the `le` label, this query will not work.

### 7.6. P99 by route

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(nginx_http_request_duration_seconds_bucket[5m])
  )
)
~~~

Per-route p99 helps for critical endpoints, but needs sufficient traffic for the percentile to be meaningful. For low-traffic routes, inspect histograms/counts and specific traces rather than interpreting p99 definitively.

### 7.7. Upstream p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, upstream) (
    rate(nginx_upstream_request_duration_seconds_bucket[5m])
  )
)
~~~

If upstream latency rises while overall request time barely rises, check how the collector defines duration. If request time and upstream time rise together, the backend or proxy-to-backend network may be the cause.

### 7.8. Active connections

~~~promql
nginx_connections_active
~~~

Break down states:

~~~promql
nginx_connections_reading
nginx_connections_writing
nginx_connections_waiting
~~~

These are metrics from the `stub_status` exporter if provided by your exporter version. Active connections reflect connection state, not concurrent requests being processed; keepalive waiting connections are also included in active counts.

### 7.9. Current traffic vs. last week

~~~promql
sum by (service, virtual_host) (rate(nginx_http_requests_total[5m]))
/
clamp_min(
  sum by (service, virtual_host) (rate(nginx_http_requests_total[5m] offset 1w)),
  0.1
)
~~~

Use a ratio or percent-change panel. Add annotations for campaigns/deploys to explain intentional spikes.

### 7.10. Certificate days remaining

Illustrative metric:

~~~promql
(
  nginx_tls_certificate_expiry_timestamp_seconds - time()
) / 86400
~~~

The expiry metric must be generated by an exporter or certificate check job. Nginx `stub_status` does not provide certificate expiration dates. Divide by 86400 to display days remaining.

## 8. Designing dashboards to spot problems fast

A dashboard is not a dump of every metric. Arrange panels in order from user impact down to technical causes.

### 8.1. Top row: service health

Recommended panels:

1. Current request rate and baseline.
2. Availability/5xx ratio.
3. P95 and p99 request latency.
4. Upstream p95 latency.
5. Active connections.
6. SLO/error budget burn.

Use the same time range and service/virtual-host filters so panels can be compared directly.

### 8.2. Second row: traffic and status

- RPS by virtual host.
- RPS by route group.
- Stacked 2xx/3xx/4xx/5xx status.
- Bytes sent/received per second.
- HTTP protocol distribution.
- Separate 429/499/502/503/504 panels where meaningful.

### 8.3. Third row: latency and upstreams

- Request latency p50/p95/p99.
- Upstream latency by backend.
- Upstream failure rate.
- Retry/failover counts.
- Top routes by p95 or error ratio.
- Backend saturation if application metrics exist.

If Nginx proxies to multiple upstream groups, filter the dashboard by upstream/service. Avoid unbounded top-N charts or excessive label dimensions.

### 8.4. Fourth row: Nginx and infrastructure

- Active/reading/writing/waiting connections.
- Worker connection utilization if an appropriate metric exists.
- CPU/memory and restart counts.
- File descriptor usage.
- Network throughput/errors.
- Exporter/collector health.
- Certificate expiry.

Connection counts must sit next to capacity. Never conclude overload from high active connections alone without knowing worker count, `worker_connections`, FD limits, and upstream connection behavior.

### 8.5. Filters and drill-down

Common filters:

- Environment: production/staging.
- Service.
- Instance/pod.
- Virtual host.
- Route group.
- Upstream.

Sample drill-down:

1. Select the virtual host with rising 5xx.
2. Filter statuses 502/504.
3. Inspect which route is affected.
4. Inspect upstream latency/failures.
5. Open logs for that time range and Request ID.
6. Open traces or the backend dashboard.
7. Check deploy annotations.

### 8.6. Annotations matter

Mark events on dashboards:

- Deploy/release.
- Nginx config reload.
- Upstream membership changes.
- Certificate renewals.
- Traffic campaigns.
- Database migrations.
- Incident start/end.
- Rate limit or cache policy changes.

Annotations help distinguish natural traffic changes from deployment-induced changes.

### 8.7. Every panel needs context

Each panel should have:

- Clear measurement title.
- Units: `req/s`, `%`, `seconds`, `bytes/s`, or `connections`.
- Label scope: service/host/route/upstream.
- Time range and aggregation window.
- Threshold/SLO if applicable.
- Links to related logs, traces, or runbooks.

Avoid panels labeled just `"Latency"` without saying p95 or p99, or `"Errors"` without saying which status codes are counted.

## 9. Designing traffic-based alert thresholds

### 9.1. Do not copy thresholds from other systems

An alert like `"5xx above 1%"` might fit one API while being overly noisy for a low-traffic endpoint or mismatched to a service with a different SLO.

Set thresholds in order:

1. Identify user journeys and SLIs.
2. Choose SLOs and error budgets.
3. Measure traffic and latency baselines.
4. Pick suitable observation windows.
5. Add a minimum traffic guard.
6. Confirm the alert has an action/runbook.
7. Run in warning/dry-run or evaluate against history before paging.

### 9.2. Absolute thresholds and relative thresholds

**Absolute thresholds** suit product goals or known capacities:

- P95 API latency exceeds 300 ms.
- 5xx ratio exceeds 1%.
- Certificate has under 14 days left.
- Worker connection utilization exceeds 80%.

**Relative thresholds** compare against baselines:

- RPS is 3x higher than the same hour last week.
- Error ratio is 5x higher than baseline.
- P95 latency doubles compared to the 4-week median.

Relative thresholds detect anomalies yet can misfire when baselines are tiny or seasonal traffic shifts. Use both absolute and relative signals with context.

### 9.3. Minimum traffic guard

1 failed request out of 2 creates a 50% error ratio, yet is not necessarily a widespread outage. Conversely, 1% errors at 100,000 requests/second impacts massive user volume.

Ratio alerts should also check request volume:

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
) > 1
~~~

1 request/second is an example only. Pick guards matching your baseline and minimum meaningful impact. For low-traffic services, use synthetic probes or sample-request checks rather than relying solely on ratios.

### 9.4. Using multi-window burn rate

Burn rate is how fast the error budget is being consumed relative to the allowed rate.

With a 99.9% SLO, the allowed error ratio is 0.1%. If the actual error ratio is 1.44%, the burn rate is:

\[
1.44\% \div 0.1\% = 14.4
\]

Using short and long windows together avoids alerting on tiny spikes while catching sustained outages promptly.

Illustrative example for high burn rate:

- Last 5 minutes exceeds 14.4x budget burn.
- Last 1 hour also exceeds 14.4x.
- Traffic is high enough for the ratio to be meaningful.

Burn-rate thresholds must be selected based on the SLO window, response time, and the organization's on-call conventions.

### 9.5. Tiering alert severity

| Tier | Goal | Examples |
| --- | --- | --- |
| Page / critical | Significant user impact, immediate action required | High 5xx burn rate, all upstreams unavailable |
| Warning | Signs of degradation needing investigation during work hours | Rising p95, rising 429, traffic anomaly |
| Info | Notable change without immediate action needed | Traffic peak, certificate 30 days left |
| Dashboard only | Trend observation | Bytes, protocol distribution, connection states |

Do not page for every metric crossing a threshold. An alert must represent an actionable problem with an owner and a runbook.

## 10. Prometheus alerting rules

The rules below are examples for the metric contract in section 4.5. Adjust them for your SLOs, traffic baselines, actual metric names, and organizational routing policies.

### 10.1. Alerting on rising 5xx ratio

~~~yaml
groups:
  - name: nginx-availability
    rules:
      - alert: NginxHigh5xxRatio
        expr: |
          (
            sum by (service, virtual_host) (
              rate(nginx_http_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, virtual_host) (
                rate(nginx_http_requests_total[5m])
              ),
              0.001
            )
          ) > 0.02
          and on (service, virtual_host)
          sum by (service, virtual_host) (
            rate(nginx_http_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
          team: edge
        annotations:
          summary: "Nginx 5xx ratio elevated"
          description: "5xx ratio for {{ $labels.virtual_host }} exceeded 2% for 10 minutes."
          runbook_url: "https://runbooks.example.invalid/nginx/high-5xx"
~~~

In the example, 2% and 1 request/second are illustrative thresholds. Tune to your baseline and SLO. For low traffic, use synthetic probes or absolute error counts instead of a lone ratio.

### 10.2. Alerting on p95 latency

~~~yaml
- alert: NginxHighP95Latency
  expr: |
    histogram_quantile(
      0.95,
      sum by (le, service, virtual_host) (
        rate(nginx_http_request_duration_seconds_bucket[5m])
      )
    ) > 0.8
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[5m])
    ) > 1
  for: 10m
  labels:
    severity: warning
    team: edge
  annotations:
    summary: "Nginx p95 latency high"
    description: "P95 for {{ $labels.virtual_host }} exceeded 800 ms."
~~~

800 ms is an example only. Derive thresholds from latency SLOs or user journeys. If the SLO is 95% of requests under 300 ms, alerting on that SLI is more meaningful than a generic threshold.

### 10.3. Alerting on upstream failures

~~~yaml
- alert: NginxUpstreamFailures
  expr: |
    sum by (service, upstream) (
      rate(nginx_upstream_failures_total[5m])
    ) > 0.5
  for: 5m
  labels:
    severity: critical
    team: backend
  annotations:
    summary: "Sustained upstream failures"
    description: "Upstream {{ $labels.upstream }} has an elevated failure rate."
~~~

The failure metric must be consistently defined. Classify connect errors, timeouts, invalid responses, or upstream 5xx. Do not sum retry attempts and user requests into the same denominator without explicit semantics.

### 10.4. Alerting on worker connection saturation

If telemetry provides normalized utilization metrics:

~~~promql
nginx_worker_connections_used
/
clamp_min(nginx_worker_connections_limit, 1)
~~~

You can alert when utilization exceeds a threshold for a sustained duration. Both metrics must be generated with accurate per-worker/process semantics by the exporter or agent. Do not replace them with a naive division of `stub_status` active connections by `worker_connections` without accounting for worker count, upstream sockets, and file descriptor limits.

### 10.5. Alerting on soon-to-expire certificates

~~~yaml
- alert: NginxCertificateExpiringSoon
  expr: |
    (nginx_tls_certificate_expiry_timestamp_seconds - time()) < 14 * 24 * 3600
  for: 30m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "TLS certificate expiring soon"
    description: "Certificate for {{ $labels.virtual_host }} has less than 14 days remaining."
~~~

The certificate expiry metric must come from a certificate exporter or certificate-checking job. `stub_status` does not provide expiration dates.

### 10.6. Alerting when exporter or scrape target goes down

~~~yaml
- alert: NginxExporterDown
  expr: up{job="nginx-exporter"} == 0
  for: 2m
  labels:
    severity: critical
    team: platform
  annotations:
    summary: "Unable to scrape Nginx exporter"
    description: "Prometheus failed to scrape exporter at {{ $labels.instance }}."
~~~

Distinguish exporter down from Nginx down. The exporter may fail while Nginx keeps serving traffic; also monitor `nginx_up` if your exporter emits it.

### 10.7. Alerting on abnormal traffic drops

A simple rule comparing against the same time last week:

~~~yaml
- alert: NginxTrafficDropped
  expr: |
    (
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total[10m])
      )
      <
      0.2 *
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total[10m] offset 1w)
      )
    )
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[10m] offset 1w)
    ) > 2
  for: 15m
  labels:
    severity: warning
    team: edge
  annotations:
    summary: "Traffic dropped compared to last week's baseline"
    description: "Check DNS, routing, upstreams, clients, and operational schedules."
~~~

This rule only makes sense for services with fairly recurring traffic schedules. Do not use it for services with erratic traffic, campaigns, or heavily shifting batch schedules. Pair with synthetic checks to detect unreachable services even when natural traffic is low.

### 10.8. Multi-window burn-rate alert

For a 99.9% availability SLO, the error budget ratio is 0.001. Create a recording rule for the error ratio:

~~~yaml
groups:
  - name: nginx-slo-recording
    rules:
      - record: nginx:request_error_ratio:rate5m
        expr: |
          sum by (service, virtual_host) (
            rate(nginx_http_requests_total{status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, virtual_host) (
              rate(nginx_http_requests_total[5m])
            ),
            0.001
          )
~~~

Illustrative alert for a 14.4x burn rate across both 5-minute and 1-hour windows:

~~~yaml
- alert: NginxSLOBurnRateFast
  expr: |
    (
      nginx:request_error_ratio:rate5m > 14.4 * 0.001
    )
    and on (service, virtual_host)
    (
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total{status=~"5.."}[1h])
      )
      /
      clamp_min(
        sum by (service, virtual_host) (
          rate(nginx_http_requests_total[1h])
        ),
        0.001
      )
    ) > 14.4 * 0.001
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[5m])
    ) > 1
  for: 2m
  labels:
    severity: critical
    team: edge
  annotations:
    summary: "Nginx burning error budget too fast"
    description: "Error ratio sustained high burn rate across both windows."
~~~

The formula must use the exact SLI denominator. This example treats all 5xx statuses as errors; if your SLI excludes certain requests or treats 429/499 differently, adjust the expression. For low-traffic services, use minimum request counts or synthetic measurements to avoid meaningless ratios.

## 11. Operating alerts to reduce noise

### 11.1. Alerts must have an owner and action

A good alert should answer:

- Which service or virtual host is impacted?
- What is the severity?
- Which recipient or team is responsible?
- Which signal triggered the alert?
- Which panel/log should on-call inspect first?
- Where is the runbook or recovery procedure?

An alert saying only `"CPU high"` or `"latency high"` without scope, impact, and a runbook wastes the on-call engineer's time.

### 11.2. Grouping and deduplication

Alertmanager can group alerts by `service`, `virtual_host`, or `cluster`. For example, when an entire backend upstream fails, many routes report 502 simultaneously; grouping prevents sending hundreds of identical notifications.

Pick group labels matching failure domains. Do not group so broadly that two unrelated incidents merge, nor so granularly that every route generates a separate notification.

### 11.3. Inhibition and dependencies

If the Prometheus exporter goes down, many connection-metric alerts may flip to `NoData`. Use inhibition or routing to surface one root alert (`scrape target unavailable`) and suppress cascading noise alerts.

If an entire cluster or network fails, per-virtual-host alerts are shared consequences. Use dependencies and grouping so on-call sees the most likely cause first.

### 11.4. No data differs from zero

Distinguish:

- Metric equals 0: system scraped successfully and current value is 0.
- No series: metric not yet created, label mismatch, exporter does not emit it, or data has not arrived.
- Scrape target down: Prometheus cannot fetch data.
- Dashboard `NoData`: query returns no series in the viewed time range.

Do not mechanically convert `NoData` to 0. A traffic panel showing 0 could mean either zero user requests or a dead telemetry pipeline. Include a dedicated panel for scrape health and telemetry freshness.

### 11.5. Testing alerts before enabling paging

Before turning on paging:

1. Evaluate alert frequency against historical traffic.
2. Run rules in staging or warning-only mode.
3. Simulate 5xx/latency scenarios in a lab.
4. Verify labels and notification routing.
5. Confirm runbook links are reachable.
6. Confirm alerts auto-resolve when the incident ends.
7. Record false positives and tune.

Do not silence an alert merely because it is annoying. Find the cause: bad threshold, wrong metric, missing traffic guard, poor grouping, or genuine service instability.

## 12. Hands-on: building an Nginx dashboard with Prometheus and Grafana

This lab uses Nginx `stub_status`, Nginx Prometheus Exporter, Prometheus, and Grafana. It builds a basic dashboard for connection states and total request counters. This lab does **not** build status breakdowns or latency histograms from `stub_status`; those require an access-log pipeline in real environments.

### 12.1. Directory structure

Create directory:

~~~text
nginx-observability-lab/
  compose.yaml
  nginx.conf
  prometheus.yml
  grafana-datasources.yml
~~~

### 12.2. Nginx configuration

Create `nginx.conf`:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr warn;

events {
    worker_connections 512;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time'
        '}';

    access_log /dev/stdout access_json;

    server {
        listen 8080;
        server_name _;

        location = /nginx_status {
            stub_status;
            allow 172.30.0.3;
            deny all;
        }

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            return 200 "nginx observability lab\n";
        }
    }
}
~~~

The status endpoint allows only the exporter at `172.30.0.3` inside the lab network. Do not publish `/nginx_status` publicly on the host. Check whether the binary has the `stub_status` module via `nginx -V`; if missing, build Nginx with `--with-http_stub_status_module`.

### 12.3. Prometheus configuration

Create `prometheus.yml`:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: nginx-exporter
    static_configs:
      - targets:
          - nginx-exporter:9113
~~~

Prometheus scrapes the exporter every 15 seconds. Rate queries need windows with enough samples; 5 minutes is usually smoother to observe than a few seconds.

### 12.4. Grafana datasource configuration

Create `grafana-datasources.yml`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true
~~~

Grafana and Prometheus share the same Docker network, so the datasource uses the service name `prometheus` rather than `localhost`.

### 12.5. Creating compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-observability
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    networks:
      monitor:
        ipv4_address: 172.30.0.2

  nginx-exporter:
    image: nginx/nginx-prometheus-exporter:1.4.2
    command:
      - "--nginx.scrape-uri=http://nginx:8080/nginx_status"
    depends_on:
      - nginx
    networks:
      monitor:
        ipv4_address: 172.30.0.3

  prometheus:
    image: prom/prometheus:v3.5.0
    container_name: prometheus-lab
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    ports:
      - "127.0.0.1:19090:9090"
    volumes:
      - "./prometheus.yml:/etc/prometheus/prometheus.yml:ro"
    depends_on:
      - nginx-exporter
    networks:
      monitor:
        ipv4_address: 172.30.0.4

  grafana:
    image: grafana/grafana:12.1.0
    container_name: grafana-lab
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
    ports:
      - "127.0.0.1:13000:3000"
    volumes:
      - "./grafana-datasources.yml:/etc/grafana/provisioning/datasources/prometheus.yml:ro"
    depends_on:
      - prometheus
    networks:
      monitor:
        ipv4_address: 172.30.0.5

networks:
  monitor:
    ipam:
      config:
        - subnet: 172.30.0.0/24
~~~

These image tags serve the illustrative lab. For long-lived environments, pin tested versions and update through image management procedures. The Grafana password is a lab value; replace it with a secure secret if used outside a personal machine.

### 12.6. Starting and verifying

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Test Nginx:

~~~bash
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/healthz
~~~

The status endpoint is restricted by exporter source IP; direct access from the host will be denied:

~~~bash
curl -i http://127.0.0.1:18080/nginx_status
~~~

Check the Prometheus target at:

~~~text
http://127.0.0.1:19090/targets
~~~

Target `nginx-exporter` should be `UP`. If `DOWN`, check exporter logs, status endpoint address, Docker network, and `stub_status` module.

### 12.7. Generating test traffic

Send a batch of requests:

~~~bash
for i in $(seq 1 100); do
  curl -sS -o /dev/null http://127.0.0.1:18080/
done
~~~

Send additional health requests:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null http://127.0.0.1:18080/healthz
done
~~~

Wait a few scrape cycles, then open the Prometheus expression browser and try:

~~~promql
rate(nginx_http_requests_total[5m])
~~~

~~~promql
nginx_connections_active
~~~

~~~promql
nginx_connections_reading
~~~

~~~promql
nginx_connections_writing
~~~

~~~promql
nginx_connections_waiting
~~~

Metric names can vary by exporter version. Inspect the exporter's `/metrics` endpoint to confirm before building panels:

~~~text
http://127.0.0.1:9113/metrics
~~~

The exporter port is not published to the host in the sample Compose file; inspect via the Prometheus Targets page or run `curl` from a container on the same network.

### 12.8. Creating the Grafana dashboard

Open:

~~~text
http://127.0.0.1:13000
~~~

Log in with user `admin` and password `lab-only-change-me`, then create a dashboard with panels:

| Panel | PromQL |
| --- | --- |
| Total requests/s | `rate(nginx_http_requests_total[5m])` |
| Active connections | `nginx_connections_active` |
| Reading | `nginx_connections_reading` |
| Writing | `nginx_connections_writing` |
| Waiting | `nginx_connections_waiting` |
| Accepted connections/s | `rate(nginx_connections_accepted[5m])` |

In each panel, select suitable units: `requests/sec` or `connections`. Use a 15-minute time range to view test traffic; widen the range to view longer trends.

### 12.9. Inspecting access logs

Read JSON access logs and error logs from the container:

~~~bash
docker logs --tail=100 nginx-observability
~~~

Logs contain status, route, request time, and Request ID. To build status-ratio and p95-latency panels, ship access logs through a collector, normalize routes, and emit metrics conforming to the metric contract in section 4.5. Do not infer status/latency from `stub_status`.

### 12.10. Cleanup

~~~bash
docker compose down
~~~

The lab uses an isolated network and publishes web UIs only on loopback. Do not run load tests against public hosts; never use lab passwords in production.

## 13. Troubleshooting dashboards and alerts

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Dashboard has no data | Prometheus scrape target down or wrong datasource | Check `/targets`, Grafana datasource, and exporter logs |
| RPS is 0 while site still gets traffic | Exporter only has `stub_status` or log pipeline is broken | Compare `nginx_http_requests_total`, access logs, and pipeline health |
| RPS rises yet bytes stay low | Many small requests or cache hits | Inspect routes/statuses and bytes per request |
| P95 rises while average stays flat | Tail latency increased on a subset of requests | Drill down p99, routes, upstreams, and traces |
| High 5xx ratio from a few requests | Traffic denominator is too small | Add minimum volume guard and view absolute error counts |
| 499s increase | Client timeout/cancel or slow upstream | Compare `request_time`, upstream time, and client timeouts |
| 502/504 rise on one upstream | Backend/network/timeout issue | Filter upstream, error logs, and backend metrics |
| Active connections high yet latency stable | Normal keepalive or traffic increase | Inspect `waiting`, RPS, capacity, and baseline |
| Daily traffic spike alert fires | Threshold ignores seasonality | Compare same hour/weekday and use baselines |
| Alert fails to fire when service loses traffic | Metric series disappears or no synthetic probe | Check scrape health, zero series, and synthetic checks |
| Alerts repeat excessively | Missing grouping/dedup or overly sensitive thresholds | Check Alertmanager labels, `for`, and routing |
| Certificate expiry has no data | Certificate exporter not scraped | Check expiry metric source |
| Route dashboard has millions of series | Raw URI or ID used as label | Normalize route templates and reduce cardinality |
| p95 shifts abnormally after deploy | Histogram buckets or metric schema changed | Compare deployment, bucket boundaries, and collector version |
| Nginx exporter UP yet Nginx metrics missing | Exporter cannot read `stub_status` or metrics renamed | Check `nginx_up`, exporter logs, and `/metrics` |

### 13.1. Workflow for investigating a 5xx alert

1. Identify service, virtual host, and time range.
2. Check RPS to verify sufficient volume.
3. Inspect status distribution to pinpoint error codes.
4. Identify affected routes.
5. Compare request latency with upstream latency.
6. Inspect upstream failure counts and backend health.
7. Open access/error logs by timestamp and Request ID.
8. Check deployments/config reloads or upstream changes.
9. Assess user impact and error budget burn.
10. Follow the runbook, document the timeline, and confirm alert resolution.

### 13.2. Workflow for investigating rising latency

1. Confirm whether p95/p99 rose on one or multiple virtual hosts.
2. Locate affected routes and methods.
3. Compare `request_time` with `upstream_response_time`.
4. If upstream time rose, check backend, database, queues, and network.
5. If `request_time` rose while upstream time stayed steady, check client uploads/downloads, buffering, TLS, or network.
6. Check connection states, CPU, memory, and file descriptors.
7. Compare current traffic against baseline and deploy timestamps.
8. Open traces for representative requests.
9. Pinpoint the bottleneck and apply a controlled change.
10. Monitor SLIs after recovery.

## 14. Pre-production checklist for dashboards and alerts

### Metric quality

1. Metrics, logs, and traces match operational questions.
2. `stub_status` metrics are distinguished from log-derived/application metrics.
3. Counter metrics have clear reset semantics.
4. Histograms have buckets around the latency SLO.
5. Labels have bounded cardinality.
6. Routes are normalized without user IDs or raw queries.
7. Scrape intervals fit rate windows.
8. Telemetry/exporter health metrics exist.

### Baseline and SLO

9. Traffic is collected across appropriate daily/weekly cycles.
10. Deploys, campaigns, batches, and incidents are annotated.
11. API, static, upload, download, WebSocket, and gRPC workloads are separated.
12. SLI denominators are clearly defined.
13. Rules for counting 4xx, 429, and 499 are specified.
14. SLOs are chosen based on user journeys.
15. Error budgets and burn rates are calculated.
16. Traffic is compared at matching time-of-week windows when seasonal.

### Dashboard

17. Top row shows RPS, availability, p95/p99, upstream latency, and SLO.
18. Breakdowns exist for status, route, and virtual host.
19. Upstream health/failures and latency are displayed.
20. Connection states and resource saturation are displayed.
21. Filters exist for environment/service/instance/host/route.
22. Annotations exist for deploy/config/certificate events.
23. Panels have units, scope, legends, and drill-down links.
24. Synthetic checks cover low-traffic or critical services.

### Alerting

25. Alerts follow SLOs/baselines rather than arbitrary copied thresholds.
26. Minimum traffic guards protect ratio alerts.
27. Multi-window burn rates handle SLO paging where appropriate.
28. Alerts include owner, severity, summary, and runbook.
29. Related root-cause alerts are grouped/deduplicated.
30. Zero, `NoData`, and scrape failures are distinguished.
31. Alerts are tested in staging before enabling paging.
32. False positives are tracked and tuned in a controlled manner.

## 15. Self-check questions

**Question 1.** Which different questions do metrics, logs, and traces answer?

**Question 2.** Why is `stub_status` insufficient to build status-code and latency dashboards?

**Question 3.** Does RPS fully reflect the load of upload/download requests?

**Question 4.** Why inspect p95/p99 instead of only average latency?

**Question 5.** How does 499 differ from 502 and 504?

**Question 6.** Why shouldn't all 4xx be lumped into service errors?

**Question 7.** Which traffic cycles should a baseline cover?

**Question 8.** Why can comparing the same hour last week be helpful?

**Question 9.** What relationship between RPS, latency, and concurrency does Little's Law describe?

**Question 10.** Why separate baselines for API, static, upload, and WebSocket?

**Question 11.** How do SLI and SLO differ?

**Question 12.** Why must requests included in the availability denominator be clearly defined?

**Question 13.** What is the error budget of a 99.9% SLO?

**Question 14.** Why do histograms need buckets around the latency SLO?

**Question 15.** Which metric labels easily cause cardinality explosions?

**Question 16.** Why do Request IDs belong in logs/traces rather than metric labels?

**Question 17.** What does `nginx_http_requests_total` from a `stub_status` exporter tell you and what does it not tell you?

**Question 18.** Why do dashboards need both request latency and upstream latency?

**Question 19.** How does a minimum traffic guard prevent false positives?

**Question 20.** What does a burn rate of 14.4 mean when the error budget ratio is 0.1%?

**Question 21.** Why do alerts need an owner and a runbook?

**Question 22.** How does `NoData` differ from a metric equaling 0?

**Question 23.** Why does exporter `UP` not prove upstream applications are healthy?

**Question 24.** If active connections are high yet latency is normal, what must be checked before concluding overload?

**Question 25.** When 5xx rises, what is the logical drill-down sequence?

### Reference answers

1. Metrics show trends, logs show events, and traces show path and time across components.
2. `stub_status` only has connection states and total requests; no status breakdown or latency histogram.
3. No; large payloads and long requests can impose heavy load even at low RPS.
4. Averages hide tail latency; p95/p99 reveal the slow request group.
5. 499: client closed; 502: bad gateway; 504: timeout waiting on upstream.
6. Many 4xx are client errors or valid policies.
7. Weekdays/weekends, peak/off-peak, and business cycles.
8. It accounts for daily and weekly seasonality.
9. $L = \lambda W$: average concurrency equals arrival rate multiplied by average duration.
10. Because request duration, bandwidth, and connection lifetimes differ.
11. An SLI is a measurement; an SLO is the target for that measurement over a window.
12. So error ratios accurately reflect user journeys.
13. 0.1% failed requests per the SLI definition.
14. Buckets around the SLO yield more accurate percentile estimates.
15. Raw URI/query, IP, request ID, user ID, and session ID.
16. High cardinality; keep IDs in logs/traces.
17. Total requests and connection states; no status/route/latency.
18. To separate proxy time from backend wait time.
19. Requires sufficient volume before evaluating ratios.
20. The error budget is being consumed 14.4 times faster than the allowed sustainable rate.
21. To know impact, responsible owner, and remediation steps.
22. Zero is a measured value; `NoData` means missing series/samples.
23. A healthy exporter does not prove healthy upstreams.
24. Check keepalive, RPS, capacity, FDs, CPU/memory, and baselines.
25. Scope/volume → status → route → upstream → logs/traces → deploy/backend.

## 16. References

- [Nginx stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — basic connection states and request counters.
- [Nginx HTTP Log module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access logs and logging variables.
- [Nginx Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter) — scraping `stub_status` and exposing Prometheus metrics.
- [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — time series, labels, and query semantics.
- [Prometheus functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `histogram_quantile`, and query functions.
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — recording/alerting rules.
- [Prometheus Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, routing, inhibition, and notifications.
- [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/) — panels, variables, and dashboard design.
- [Grafana alerting](https://grafana.com/docs/grafana/latest/alerting/) — alert rules and notifications.
- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — burn-rate alerting and multi-window policies.

**Conclusion:** Nginx dashboards and alerts must be grounded in live traffic, workloads, SLIs/SLOs, and periodic baselines. Use `stub_status`/exporters to track connection states and total requests; use access logs or application telemetry for statuses, routes, and latencies; and combine logs/traces to pinpoint causes. Good alerts require minimum traffic guards, appropriate evaluation windows, owners, and runbooks.
