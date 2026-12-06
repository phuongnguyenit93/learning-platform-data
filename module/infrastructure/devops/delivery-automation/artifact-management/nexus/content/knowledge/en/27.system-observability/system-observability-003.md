# Measuring Latency, Error Rate, and Upload or Download Throughput

> **Chapter:** System Observability
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Build observability for Sonatype Nexus Repository from the perspectives of clients, reverse proxies, request logs, metrics, and upstreams; measure latency, error rate, and request/byte throughput for downloads/uploads; and turn data into dashboards, alerts, and SLIs/SLOs.

## 1. Learning Objectives

After this lesson, you can:
1. Distinguish between usage metrics, health checks, and performance metrics.
2. Identify latency measurement points across clients, ingress, Nexus, and upstreams.
3. Calculate request rate, error rate, and latency percentiles.
4. Measure download/upload speeds by bytes and duration, distinguishing transfer direction.
5. Collect Prometheus metrics and Nexus request/outbound logs according to the exact version.
6. Design dashboards that distinguish client, Nexus, reverse proxy, storage, and upstream issues.
7. Set alerts based on SLIs/SLOs while avoiding alerting on small sample sizes.
8. Perform a lab measuring Maven/npm/Docker load and interpret the results.

**Principle:** measure using actual requests and actual bytes. Total requests in Usage Center do not equal download counts; p95 latency cannot be derived from averages; the throughput of a single HTTP response does not represent the overall speed of a multi-request package or image operation.

## 2. End-to-End Observability Model

Latency for a single artifact download can span multiple layers:

```mermaid
flowchart LR
    C[Client / CI runner] --> P[DNS / TLS / Reverse proxy]
    P --> N[Nexus Repository request handling]
    N --> B[Blob store / database / cache]
    N --> U[Upstream proxy repository]
    U --> R[Remote registry/repository]
    N --> P --> C
    M[Prometheus / log collector] -. scrape .-> N
    M -. collect .-> P
    M -. collect .-> C
```

In a cache hit flow, Nexus can serve from the blob store without calling upstream. A cache miss requires an outbound fetch and may be governed by DNS, outbound proxy, TLS, upstream latency, or rate limits. Hosted uploads usually do not go upstream, but depend on request body, validation, blob store, and metadata/database.

### 2.1. Measurement perspectives

| Measurement point | Metrics | Question answered |
| --- | --- | --- |
| Client | End-to-end elapsed time, bytes received/sent, retries | How long do users/CI actually wait? |
| Reverse proxy/LB | Request duration, upstream duration, request/response size, status | Is time spent at ingress or upstream? |
| Nexus request log | HTTP status, bytes sent, total response time, user/client metadata | How long did Nexus take to process the request? |
| Nexus outbound log | Remote status, bytes sent/received, response time | How long did the proxy fetch from upstream take? |
| Prometheus/JMX metrics | JVM, process, connector, repository/system metrics depending on version | Is there resource saturation or a system trend? |
| Storage/database | I/O latency, throughput, queue, connection pool | Are blob reads/writes or database operations bottlenecked? |

Do not mechanically add durations together: some measurement layers include the time of inner layers. For example, reverse proxy total duration may include the entire time Nexus spent handling the request.

## 3. Defining SLIs and Formulas

### 3.1. Request rate

Request rate is the number of HTTP requests per second within a time window:

\[
RPS = \frac{\text{Number of requests in window}}{\text{Window duration in seconds}}
\]

For example, 12,000 requests in 5 minutes:

\[
RPS = \frac{12000}{300} = 40
\]

A single `docker pull` can generate multiple requests: token challenge, manifest, blobs, and retries. Therefore, RPS is not equivalent to the number of package/image downloads.

### 3.2. Error rate

Error definitions must align with SLIs and client semantics. You can start with:

\[
Error\ Rate = \frac{\text{Number of error responses}}{\text{Total requests}} \times 100\%
\]

Do not assume every 4xx is a Nexus fault:

| Status | Common interpretation | Include in server error SLI? |
| --- | --- | --- |
| 2xx | Success | No |
| 3xx | Redirect | Track separately, not treated as an error by default |
| 400 | Invalid request/client config | Usually separated from server failures |
| 401/403 | Authentication/authorization | Track separately; may be user error or misconfiguration |
| 404 | Resource/path does not exist or permission-hiding behavior | Classify by endpoint |
| 408/429 | Timeout/rate limiting | Track separately per service objective |
| 5xx | Server/proxy/upstream failure | Usually counted in availability/error SLI |

For consumer experience, you may define failed artifact operations as requests that cause package install/pull failures, including 401s caused by expired secrets. For Nexus server reliability, separate client auth/config errors from 5xx. Clearly document denominators, status classes, and excluded routes.

### 3.3. Latency percentiles

Latency is the time from when a request starts until the response completes at the chosen measurement point. Track p50, p90, p95, and p99 instead of only averages:

- p50 describes typical requests;
- p95 shows the slow portion of most requests;
- p99 exposes tail latency, though it is sensitive to low traffic;
- max is useful for investigations but unstable as an SLO.

Percentiles must be computed from the distribution of observations within the same window/group. Do not average p95 values across multiple nodes or minutes to derive a cluster-wide p95; use histogram buckets or raw samples appropriately.

### 3.4. Download throughput

\[
Download\ throughput = \frac{\text{Response bytes}}{\text{Elapsed seconds}}
\]

Common units are MB/s or MiB/s. Specify whether using decimal (MB = 10^6 bytes) or binary (MiB = 2^20 bytes). Client-side measurement reflects end-to-end delivery; measuring `bytes sent` in the request log reflects response body bytes recorded by Nexus according to the logger's semantics.

### 3.5. Upload throughput

\[
Upload\ throughput = \frac{\text{Request body bytes}}{\text{Elapsed seconds}}
\]

To measure uploads, you need the request body size/received bytes and upload duration. Nexus `request.log` may log response bytes sent and duration; do not assume that field represents upload body size. Use reverse proxy/LB access logs or client instrumentation with request size/upload duration, then correlate with Nexus logs via request ID, URI, and timestamp.

### 3.6. Separating cache hits and cache misses

For proxy repositories, measure separately:

- Cache hit: component is already in Nexus, no upstream fetch needed;
- Cache miss: Nexus must fetch upstream;
- Upstream error/timeout: remote cannot serve the request;
- Revalidation/metadata: requests checking metadata/ETags that may not transfer the full artifact.

If these groups are combined, a slow upstream can make the latency dashboard spike even when cache-hit latency is normal.

## 4. Nexus Metrics Endpoints and Prometheus

Nexus Repository can export metrics in Prometheus format. Endpoints depend on version:

| Nexus version | Prometheus metrics path |
| --- | --- |
| Before 3.81.0 | `/service/metrics/prometheus` |
| 3.81.0 and later | `/service/rest/metrics/prometheus` |

The endpoint requires the `nx-metrics-all` privilege according to current Prometheus documentation. Support documentation also notes `/service/rest/metrics/*` requires an administrator or a user with `nx-metrics-all`. Assign a dedicated scrape identity with exact metrics permissions; do not use an admin token for Prometheus.

### 4.1. Scrape config example

The example below uses the Nexus 3.81+ endpoint; adjust hostname/port/auth per deployment:

```yaml
scrape_configs:
  - job_name: nexus
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - nexus.example.internal
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/nexus-metrics-password
```

This is a basic example. In production, use Prometheus secret management/secret file mounts, verify TLS CAs, avoid committing passwords in config, and ensure the metrics endpoint is not public.

### 4.2. Manual endpoint check

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_PASSWORD" \
  https://nexus.example.internal/service/rest/metrics/prometheus
```

The example uses Basic auth for illustration. Authentication schemes may differ by configuration. Do not enable shell tracing or save output containing secrets.

### 4.3. JSON metrics and status endpoints

Current Support documentation states Nexus 3.81+ provides these metrics endpoints:

| Endpoint | Purpose | Privilege |
| --- | --- | --- |
| `/service/rest/metrics/data` | JSON formatted metric data | Admin or `nx-metrics-all` / metrics permission per version |
| `/service/rest/metrics/ping` | Check if HTTP connector is alive | Metrics permission |
| `/service/rest/metrics/threads` | Capture thread dump | Metrics permission; sensitive operation, protect strictly |
| `/service/rest/metrics/prometheus` | Prometheus metrics | Metrics permission |

Prior to 3.81, paths used the `/service/metrics/*` prefix. Status endpoints `/service/rest/v1/status` and `/status/writable` have their own support history; `/status/check` requires authentication with appropriate privileges and can return 200 even if some checks fail. Read the endpoint documentation for the running version instead of relying solely on status codes.

Do not scrape thread dumps continuously. Thread dumps contain diagnostic data that may expose internal details and generate load.

### 4.4. Available metrics do not guarantee every SLI exists

The Prometheus endpoint may expose JVM, process, connector, and Nexus metrics depending on the release. Do not assume every Nexus version provides HTTP request latency histograms or upload bytes with the same metric names. Before writing PromQL:

1. Scrape a sample from the instance.
2. Inspect metric names, types (counter/gauge/histogram), and labels.
3. Record the version/edition.
4. Check cardinality and whether labels contain usernames/paths.
5. Use `rate()` only on counters.
6. If request histograms are missing, gather latency from reverse proxy/request logs or client instrumentation.

Do not invent metric names based on dashboards from other versions.

## 5. Request Logs: Detailed Source for Latency and Throughput

Sonatype stores logs in `$data-dir/log/`. Key logs:

| Log | Key data | Used for |
| --- | --- | --- |
| `request.log` | Inbound HTTP requests: timestamp, client IP, authenticated user, user-agent, status, bytes sent, total response time | Per-request latency/errors/response bytes |
| `outbound-request.log` | Outbound HTTP: time, user, method, URL, status, bytes sent/received, response time, thread ID | Proxy fetches and upstream performance |
| `nexus.log` | Startup/shutdown, application activity, warnings, errors, debug | Correlating application errors |
| `tasks/*.log` | Per-task logs for scheduled/system tasks | Cleanup, compact, repair, and background tasks |
| `audit.log` | Logins, permission changes, and sensitive operational events when auditing is enabled | Security/administrative events |
| `jvm.log` | JVM stdout/stderr and thread dumps when triggered | JVM diagnostics |

### 5.1. Inbound request log

`request.log` is a key source for measuring HTTP repository endpoint performance. It records response status, bytes sent, and total response time along with user/client metadata. You can aggregate by:

- Repository path/format;
- HTTP method and status class;
- User or service identity (while protecting privacy);
- Client subnet/user-agent;
- Time bucket;
- Response bytes;
- Response duration.

Field layouts can change across versions/logging configurations. Parse according to the actual format rather than assuming fixed columns.

### 5.2. Outbound request log

`outbound-request.log` was introduced in Nexus 3.59.0 according to Support documentation. It shows which remote URLs Nexus called, status, bytes sent/received, and response time. Current documentation states the log rotates daily and retains 90 days by default; verify retention/config on your instance.

Use this log to distinguish:

- Slow remote;
- Slow or erroring outbound proxy;
- TLS/DNS/connectivity failures;
- Remote rate limiting;
- Requests sent to unexpected hosts.

Do not keep verbose request/response logging enabled at high levels long-term without evaluating sensitive data and log volume.

### 5.3. Correlation

To correlate an inbound request with an outbound fetch:

1. Synchronize NTP across clients, proxies, Nexus, and collectors.
2. Record timestamps with explicit timezones.
3. Use a request ID/correlation header if supported by reverse proxies and logging.
4. Cross-check thread ID/URI/host and time windows.
5. Mask credentials/query tokens in centralized logs.

Not every version supports an end-to-end correlation ID. When missing, carefully combine timestamp, endpoint, client identity, URI, and thread information.

### 5.4. Log Viewer

The Nexus UI includes Log Viewer under Settings → Logs. Sonatype documentation notes that users with the `nx-all` privilege can view logs via the UI; in HA deployments, Log Viewer is unavailable in the UI and logs are stored per node. In HA, collect logs from each node/volume into a centralized system.

## 6. Dashboards: Latency, Error Rate, and Throughput

### 6.1. Service-level dashboard

An overview dashboard should include:

| Panel | Metric/SLI | Group |
| --- | --- | --- |
| Request rate | Requests/s | Inbound |
| 5xx error rate | 5xx / total requests | Inbound |
| 4xx breakdown | 401, 403, 404, 429 | Client/auth/rate |
| Latency | p50/p95/p99 | Inbound |
| Download throughput | Response bytes/s and per-download MB/s | Inbound |
| Upload throughput | Request bytes/s and per-upload MB/s | Inbound |
| Upstream latency | Outbound response time p95 | Outbound |
| Upstream error rate | Outbound 4xx/5xx/connect errors | Outbound |
| JVM | Heap, GC, threads, CPU | Runtime |
| Storage | Blob I/O latency/throughput/capacity | Data |
| Task health | Duration, failures, last successful run | Background |

Break down by repository format/type when needed. Do not put usernames, full package paths, or arbitrary URLs into Prometheus labels if they create high cardinality; fine-grained dimensions belong in log analytics.

### 6.2. Client-experience dashboard

For Maven/npm/Docker, display:

- Resolve/pull/install duration;
- Number of requests in a package operation;
- Bytes transferred;
- Cache hit/miss if supported by logs/metrics;
- Retries and timeouts;
- Final HTTP status of the operation.

Client-side measurement catches issues that server request logs cannot fully reflect—for example, a Maven resolve involving hundreds of metadata/POM/JAR requests or a Docker pull with multiple manifest/layer requests.

### 6.3. Computing latency percentiles from histograms

If scraped metrics include an HTTP duration histogram (confirm the metric name first), general PromQL syntax is:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(<http_request_duration_seconds_bucket>[5m]))
)
```

`<http_request_duration_seconds_bucket>` is a placeholder. Replace it with the real histogram metric on your instance or instrument it from the reverse proxy. Do not run verbatim with placeholders.

### 6.4. Request rate and error ratio

With a request counter having status/method/repository labels, general formulas are:

```promql
sum(rate(<http_requests_total>[5m]))
```

Error ratio for 5xx:

```promql
sum(rate(<http_requests_total>{status=~"5.."}[5m]))
/
sum(rate(<http_requests_total>[5m]))
```

This is a template. If request logs are exported via Loki/Elastic instead of Prometheus, use the corresponding query on log metrics. Normalize status labels and exclude health checks/static UI requests if the SLI excludes them.

### 6.5. Throughput

With a byte counter:

```promql
sum(rate(<nexus_response_bytes_total>[5m]))
```

For upload body bytes, you need a metric/proxy log containing request bytes received:

```promql
sum(rate(<http_request_body_bytes_total>[5m]))
```

Metrics in `<...>` are placeholders, not guaranteed Nexus metric names. If byte counters are unavailable, compute from request/proxy logs or client telemetry.

## 7. Measuring Download Speed

### 7.1. Per response

Clients should record:

- Start timestamp and end timestamp;
- HTTP status;
- Actual total bytes received;
- Retry count;
- URL/repository/format;
- Cache state if known;
- Client environment and network zone.

Per-response throughput:

\[
MB/s = \frac{\text{bytes received}}{\text{duration in seconds} \times 10^6}
\]

For example, a client downloading 250 MiB in 5 seconds:

\[
250 \times 2^{20} / 5 / 10^6 \approx 52.4\ MB/s
\]

### 7.2. Multi-request package operations

Maven dependency resolution and Docker image pulls typically consist of many HTTP requests. Measure operation-level throughput by dividing total bytes received by the entire operation duration, rather than summing per-request throughputs.

For example, a 1.2 GiB Docker image downloaded in 40 seconds:

\[
1.2 \times 2^{30} / 40 \approx 32.2\ MiB/s
\]

This is effective client-side throughput; it may be lower than the sum of individual layer speeds due to request overlap, retries, decompression, disk writes, and network contention.

### 7.3. Logged bytes sent

`request.log` logs bytes sent according to the inbound HTTP logger's semantics. For download responses, this is useful for estimating bytes sent by the server. Compare with client bytes to spot aborted/partial transfers and proxy buffering. Do not treat a single 200 response as proof that the entire file was saved successfully by the client.

## 8. Measuring Upload Speed

### 8.1. Client-side measurement

Measure from the start of sending the body until the completion response is received. Record bytes sent, request ID, response status, and retries. Client instrumentation is the clearest way to measure upload operation throughput.

### 8.2. Reverse proxy access log

If a reverse proxy sits in front of Nexus, configure corresponding log fields:

- Request body bytes or request length;
- Response bytes;
- Request duration;
- Upstream response time;
- Status and upstream status;
- Request ID;
- Client source and route.

Field names depend on NGINX/Envoy/HAProxy/load balancer. Check semantics: `$request_length` may include the request line/headers/body rather than pure body bytes; if pure body bytes are needed, use the exact proxy field or telemetry.

### 8.3. What can govern upload speed?

- Client uplink/network;
- Reverse proxy body size limits, buffering, and timeouts;
- TLS encryption and CPU;
- Nexus request processing and format validation;
- Blob store write latency/throughput;
- Database metadata transactions;
- Concurrent uploads and thread pools;
- Antivirus/content scanning or lifecycle integration if in the request path.

Separate client-to-proxy duration from proxy-to-Nexus upstream duration to pinpoint bottlenecks.

## 9. Usage Metrics Are Not Performance SLIs

Nexus Usage Center displays component/request usage depending on Community/Pro edition. Usage metrics update periodically and are not a real-time performance dashboard:

- Some request counts only count HTTP requests to `/repository/*`;
- One component download can generate multiple requests;
- Metadata, Docker token/manifest lookups, uploads, and browsing also increment request counts;
- Some metrics update hourly, while monthly request metrics update daily;
- Usage Center is for scale/entitlement reviews and does not replace latency/error/throughput monitoring.

Nexus Repository Cloud has egress/storage usage metrics; those reflect monthly data totals and storage consumption rather than instantaneous MB/s.

## 10. SLOs and Alerting

### 10.1. Choosing SLOs by operation type

Do not apply a single latency target across health endpoints, Maven metadata, large JARs, and multi-layer Docker pulls. Example internal SLOs may separate:

| SLI | Example target for discussion | Notes |
| --- | --- | --- |
| Repository read availability | 99.9% successful eligible requests over 30 days | Exclude intentional client errors if defined by policy |
| Download latency | p95 below threshold by repository/size class | Compare within the same size class |
| Upload latency | p95 below threshold by artifact size class | Separate validation/storage time |
| 5xx error rate | Below threshold in a 5-minute window | Requires minimum request volume |
| Upstream proxy health | Outbound success/latency per remote | Cache hits do not verify upstream |

Targets must be baselined and agreed upon with consumer teams; this table is not a Sonatype SLA.

### 10.2. Suggested alerts

- 5xx rate exceeding threshold across consecutive windows;
- p95/p99 latency rising alongside request volume;
- Client download throughput dropping while Nexus response bytes/duration stay stable (suggests network/client bottleneck);
- Upstream error/latency rising while cache-hit requests remain normal;
- JVM heap/GC/threads approaching limits;
- Abnormal blob store latency/capacity;
- Rising request timeouts/429s;
- Cleanup/compact tasks running long or failing;
- Certificates nearing expiration.

Alerts require minimum traffic, a `for` duration, runbook links, and owners. Avoid alerting on a single failed request or a p99 without sufficient samples.

### 10.3. Error budget

With a 99.9% availability SLO, the 30-day error budget is roughly 0.1% of total eligible operations. Track burn rates across short and long windows to prioritize reliability work. Define eligible operations and user-visible failures before calculating.

## 11. Diagnosing by Signal

| Observation | Possibility | What to check |
| --- | --- | --- |
| High client latency, low Nexus request duration | DNS/TLS/network/client disk/proxy buffering | Client trace, ingress duration, network metrics |
| High reverse proxy upstream time, high Nexus time | Nexus/storage/database/runtime | Nexus logs, JVM, blob/database metrics |
| Inbound latency up, outbound latency up | Slow upstream/downstream registry | `outbound-request.log`, proxy status, remote health |
| Cache hits healthy, cache misses slow | Upstream or egress | DNS, TLS trust, outbound proxy, remote rate limits |
| 5xx rising, normal RPS | Regression/dependency/storage/runtime | `nexus.log`, request log, task logs |
| 401/403 rising | Credentials, token rotation, role changes | Auth logs, CI secrets, audit log |
| Uploads slow, downloads normal | Blob store writes, request body limits, client uplink | Proxy request size/upstream time, storage write metrics |
| Downloads slow for one format | Connector/routing/remote metadata/cache | Repository-specific request logs and client traces |
| Latency rises during cleanup/compact | Background I/O contention | `tasks/*.log`, storage I/O, task schedule |
| Latency skewed across HA nodes | Node/network/load balancer/storage path | Per-node logs/metrics, LB routing, and data layer |

### 11.1. Example: slow cache miss

1. Client requests through a group.
2. Request log shows a proxy endpoint and high response duration.
3. Outbound log in the same timeframe shows slow/timed-out remote responses.
4. Blob store is not a bottleneck during the same window.
5. Conclude the issue is upstream/egress, not general Nexus request handling.

### 11.2. Example: slow upload

1. Client measures an 800 MiB upload taking 90 seconds.
2. Reverse proxy records high request length and upstream time.
3. Nexus returns status 201, but total duration is high.
4. Storage telemetry shows elevated write latency at the same time.
5. Inspect blob store throughput, concurrent uploads, proxy buffering, and I/O queues.

Do not conclude storage is the root cause from a single symptom alone; correlate by timestamp and the same request.

## 12. Hands-On: Measuring Latency, Error Rate, and Throughput

### Lab prerequisites

- Lab/staging Nexus Repository;
- Prometheus and Grafana or log analytics;
- Scrape identity with `nx-metrics-all`/metrics read privilege;
- A Maven/npm/Docker client;
- One hosted and one proxy/group repository;
- Access to `$data-dir/log/request.log`, `outbound-request.log`, and Nexus logs;
- Small/medium/large test artifacts containing no sensitive data.

### Step A — Collect baseline

1. Record Nexus version/edition and node topology.
2. Identify the Prometheus metrics endpoint per version.
3. Save metric names/types and confirm the scrape target is UP.
4. Collect `request.log` and `outbound-request.log` during the baseline period.
5. Record JVM/storage/network baselines.

### Step B — Measure cache-hit downloads

1. Use the client to download an artifact already cached in hosted/proxy.
2. Record start/end, bytes, and status.
3. Repeat multiple times from the same client/network.
4. Compute p50/p95 and MB/s from client samples.
5. Cross-check `request.log` and Nexus metrics.

### Step C — Measure cache misses

1. Pick a test dependency not yet in the proxy cache.
2. Download via the Nexus proxy.
3. Correlate the inbound request with `outbound-request.log`.
4. Record remote status, bytes received, and response time.
5. Download a second time to compare against cache hit.

### Step D — Measure uploads

1. Publish a test artifact of recorded size to hosted.
2. Record client upload bytes/duration.
3. Capture proxy request length/body bytes and upstream time.
4. Cross-check Nexus `request.log` status/duration.
5. Verify the component/asset is stored and checksums match.

### Step E — Induce a controlled error

1. Use a read-only identity to attempt publishing to lab hosted.
2. Record the 401/403 and Nexus audit/request logs.
3. Do not count auth denials as Nexus 5xx failures.
4. Use an unavailable lab test endpoint/upstream if permitted to observe 5xx/outbound errors.
5. Restore configuration and verify errors disappear.

### Step F — Dashboards and alerts

1. Build panels for RPS, status classes, and latency percentiles.
2. Build separate panels for upload/download throughput.
3. Distinguish cache hits/misses and upstream response times.
4. Configure alerts with thresholds, duration, minimum traffic, and owners.
5. Link dashboards/runbooks to release/operations documentation.

### Acceptance Form

| Item | Result | Evidence |
| --- | --- | --- |
| Prometheus scrape | PASS/FAIL | Target status/scrape sample |
| Metrics version path | PASS/FAIL | Nexus version and endpoint |
| Request log parsing | PASS/FAIL | Sample with status/bytes/duration |
| Outbound log correlation | PASS/FAIL/NA | Remote request sample |
| Download p95/throughput | PASS/FAIL | Client measurement set |
| Upload p95/throughput | PASS/FAIL | Client/proxy measurement |
| Error classification | PASS/FAIL | 4xx/5xx test |
| Dashboard | PASS/FAIL | Panel screenshot/link |
| Alerts | PASS/FAIL | Rule evaluation evidence |

**Passing criteria:** measure latency distribution, request error ratio, download and upload throughput; distinguish cache hits/misses and inbound/outbound; match metric names/paths to version; classify 4xx/5xx; link dashboards to runbooks.

## 13. Best Practices and Limitations

- Scrape metrics over a private management/monitoring network; never expose metrics endpoints publicly.
- Use a dedicated metrics identity with metrics-read privileges only.
- Do not use admin credentials in Prometheus.
- Centralize logs with synchronized timestamps/timezones.
- Avoid high-cardinality labels from usernames, package paths, request IDs, or arbitrary URLs.
- Match sampling/retention to volume; protect request logs as they may contain paths/users/IPs.
- Do not leave debug logging enabled long-term in production without evaluating overhead.
- Measure client-side operations for Maven/npm/Docker instead of treating each HTTP request as one download.
- Separate upload body bytes from response bytes.
- Compare within the same size class and network zone.
- Monitor per node in HA; do not aggregate one node's logs to infer the whole cluster.
- Verify metrics schemas after Nexus upgrades.

## 14. References

Verify against the Nexus Repository version and deployment model you run:

1. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html): Prometheus metrics endpoint, path change in Nexus 3.81, and `nx-metrics-all` privilege.
2. [Sonatype — Logging](https://help.sonatype.com/en/logging.html): `request.log`, `outbound-request.log`, `nexus.log`, task/audit logs, and Log Viewer.
3. [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status and metrics endpoints by version.
4. [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): JSON usage metrics and privileges.
5. [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): how request/component usage is counted and interpretation limits.
6. [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): usage/scale metrics and Community/Pro distinctions.
7. [Sonatype Support — Debug Outbound HTTP Requests](https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3): outbound request log since 3.59.0 and upstream diagnostics.
8. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile calculation and histogram aggregation.

## 15. Summary

Measuring latency, error rate, and throughput for Nexus requires combining client telemetry, reverse proxies, Nexus request/outbound logs, and Prometheus metrics. Request logs provide status, bytes sent, and response duration; outbound-request logs help measure upstream; Prometheus provides runtime/system metrics. The Prometheus endpoint changed in Nexus 3.81, and the scrape identity requires dedicated metrics permissions.

Do not confuse Usage Center with performance SLIs: request count is not download count, averages do not replace p95, response bytes are not upload body bytes, and a Docker pull is not a single HTTP request. Measure client operations, correlate with logs, separate cache hits/misses, and build dashboards/alerts by persona and repository. With clear denominators, status classes, percentile windows, and byte directions, operations teams can isolate bottlenecks across clients, ingress, Nexus, storage, or upstreams and act on evidence.
