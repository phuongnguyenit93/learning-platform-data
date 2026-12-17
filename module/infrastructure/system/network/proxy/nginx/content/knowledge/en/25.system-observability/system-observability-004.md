# Monitoring Traffic, Latency, Errors, and Resource Utilization

## 1. What is Nginx observability?

Nginx typically sits at the boundary between clients and backends. A request may traverse DNS, CDN, load balancer, Nginx, upstream application, and database before returning a response. When users report a slow website or API errors, looking solely at the Nginx host's CPU is not enough to identify where the bottleneck lies.

Observability is the ability to understand a system's internal state from the data it emits. With Nginx, you need to combine:

- **Metrics:** quantitative data over time such as request rate, latency, status codes, connections, and CPU.
- **Logs:** records of individual requests and error events, helping pinpoint the cause of a specific case.
- **Traces:** paths across multiple services, showing how much time a request spent in Nginx, the backend, or a given dependency.

In the **NETWORK_PROXY_NGINX** module, observability helps evaluate the performance of virtual hosts, upstreams, TLS, caches, and protection policies; detect slow or unavailable backends; and provide data to configure alerts and investigate incidents.

**Learning objectives:** After this lesson, learners can select suitable metrics for Nginx, enable and protect `stub_status`, collect traffic/latency/error/upstream metrics from access logs, connect exporters to Prometheus, monitor CPU/RAM/file descriptors/network, design dashboards and alerts, and avoid high-cardinality labels or data leaks.

## 2. Three signal types: metrics, logs, and traces

| Signal | Question answered | Example in Nginx |
| --- | --- | --- |
| Metrics | What is changing and to what degree? | Requests/second, p95 latency, 5xx rate, active connections |
| Logs | How did a specific request or event unfold? | Request ID, host, URI, status, upstream address, error message |
| Traces | Which services did a request traverse in what order, and where did time go? | Trace from gateway through Nginx to application and database |

The three signals complement each other. A dashboard may alert on rising p95 latency; metrics indicate the issue concentrates on an upstream; traces reveal a slow dependency; logs provide the request ID to inspect a specific request.

### 2.1. Four signal groups to monitor

For a reverse proxy, start with four groups:

1. **Traffic:** request counts, connections, requests per virtual host and upstream.
2. **Latency:** total request processing time and upstream wait time.
3. **Errors:** 4xx/5xx statuses, connection errors, timeouts, retries, and client-aborted requests.
4. **Saturation/resources:** CPU, memory, file descriptors, sockets, network, and log disk usage.

No single metric reflects overall Nginx health. Evaluate them together and compare against the workload's own baseline.

## 3. Monitoring traffic

### 3.1. Request rate

Request rate is the number of requests Nginx processes per unit of time, usually expressed in requests per second (RPS). It can be derived from access logs or collected from metrics/exporters.

Request rate helps answer:

- Is traffic spiking unusually compared to normal hours/days?
- Is a virtual host or route receiving more requests than expected?
- After deploying caching or routing changes, did requests hitting the backend drop?
- Is a retry storm amplifying traffic?

Inspect both total request rate and breakdowns by virtual host, upstream, or meaningful route groups. Avoid using full URIs as metric labels because each distinct path/query can create millions of time series.

### 3.2. Connection metrics

Nginx can serve multiple requests over one HTTP keepalive connection. Thus, request count does not equal TCP connection count.

Common connection metrics of interest:

- Active connections: connections currently managed by Nginx.
- Accepted connections: total accepted connections.
- Handled connections: total handled connections.
- Reading: connections reading request headers.
- Writing: connections sending responses.
- Waiting: keepalive connections waiting for the next request.

If connections jump sharply without a corresponding jump in request rate, clients may be holding many open connections or there may be timeout/keepalive issues. If `Reading` stays elevated, check for slow-header clients or slow-client behavior. If `Writing` is high, responses may be large or clients may be consuming data slowly.

### 3.3. Traffic by virtual host and upstream

One Nginx instance can serve multiple domains. Total request rate does not reveal which virtual host is consuming capacity.

Access logs should record:

- `$host` or `$server_name` to distinguish virtual hosts.
- `$upstream_addr` to identify the selected backend.
- `$upstream_status` to record the status from the backend.
- `$upstream_cache_status` if using proxy caching.

From this data, a log analytics system can aggregate request counts by host, backend, status, and cache result. When converting to metrics, use only a bounded set of normalized labels.

## 4. Monitoring latency

### 4.1. `$request_time`

`$request_time` measures elapsed time from when Nginx reads the first byte of the request until the access log is written after sending the response. The unit is seconds with millisecond resolution.

This represents Nginx's view of request duration, including reading the request and sending the response. A large response sent to a slow client can increase `$request_time` even if the backend returned data quickly.

### 4.2. Upstream timing variables

| Variable | Meaning |
| --- | --- |
| `$upstream_connect_time` | Time to establish a connection to the upstream; for HTTPS this may include the TLS handshake |
| `$upstream_header_time` | Time from starting upstream connection until receiving the response header |
| `$upstream_response_time` | Time from starting upstream connection until receiving the response from the upstream |

These variables can hold multiple values when Nginx tries multiple upstreams or performs internal redirects. When logging, keep them as strings; do not assume every request has only a single backend attempt.

### 4.3. Distinguishing Nginx latency from backend latency

Examples:

| Observation | Possible interpretation |
| --- | --- |
| `$request_time` high, `$upstream_response_time` low | Backend responded fast, but client downloads response slowly, or Nginx spent time reading request |
| `$request_time` and `$upstream_response_time` both high | Slow backend, slow network to upstream, or Nginx waited across multiple attempts |
| `$upstream_connect_time` high | Slow backend connection, DNS/TCP/TLS setup, or overloaded backend/network |
| `$upstream_header_time` high | Backend took a long time before sending the first header |
| `$upstream_response_time` high, header time low | Backend sent headers early, but body streaming is slow or response is large |

These are clues for isolation. Combine error logs, backend metrics, and traces to determine the root cause.

### 4.4. Use percentiles instead of looking only at averages

Average latency can mask a subset of very slow requests. Track:

- p50: typical request in the middle of the distribution.
- p90/p95: the slow tail experienced by a noticeable fraction of users.
- p99: the slowest requests among a large group.

For instance, p50 = 40 ms while p99 = 2.5 s indicates most requests are fast, yet a small group suffers severe latency.

Percentiles should be computed from histograms or sufficiently detailed request data. Do not average percentiles from multiple instances to infer a cluster-wide percentile; merge histogram buckets/counts or use backend metrics supporting histograms.

## 5. Monitoring errors

### 5.1. Status code ratios

Track response counts and ratios by status group:

- 2xx: successful requests.
- 3xx: redirects or cache validation.
- 4xx: invalid, unauthenticated/unauthorized, or rate-limited requests.
- 5xx: server, upstream, or gateway errors.

Not every 4xx is a system outage. 404 may be normal behavior; 401/403 may reflect authentication policy; 429 may mean rate limiting is working. However, sudden changes in the ratio of any group require investigation.

### 5.2. Notable status codes in reverse proxies

| Status | Common meaning | What to correlate |
| --- | --- | --- |
| 499 | Client closed connection before Nginx finished sending the response (Nginx-specific code) | Client timeout, user cancellation, slow response/backend |
| 500 | Internal Server Error | Application or request-processing configuration |
| 502 | Bad Gateway | Connection refused, upstream closed connection, invalid response |
| 503 | Service Unavailable | Backend overloaded/not ready, limits, or maintenance |
| 504 | Gateway Timeout | Nginx waited for upstream longer than configured timeout |

A 499 status does not necessarily mean Nginx failed. If a client times out after 2 seconds while the backend takes 5 seconds, Nginx may log 499 when the client closes the socket. Compare timeouts across client, proxy, and backend.

### 5.3. Error ratio matters more than absolute error count

100 errors in 1 million requests is 0.01%; 100 errors in 200 requests is 50%. Track error ratio alongside request volume:

\[
\text{error ratio} =
\frac{\text{5xx responses}}{\text{all responses}}
\]

In practice, clearly define the numerator/denominator, exclude health checks or non-user-journey traffic if appropriate, and avoid dividing by 0 when there are no requests.

### 5.4. Upstream failures and retries

Monitor:

- Upstream connection fail/refused counts.
- Timeouts when connecting, sending requests, or reading responses.
- Upstream status compared to the final status Nginx returns to the client.
- Retry/failover counts and selected backends.

`$upstream_status` and `$upstream_addr` may contain multiple elements if Nginx tries multiple peers. When analyzing logs, do not assume a request had only one attempt.

## 6. Monitoring resource utilization

Nginx can handle many concurrent connections; practical limits typically involve CPU, memory, file descriptors, sockets, and network.

### 6.1. CPU

Monitor total CPU and per-worker-process CPU. CPU spikes can be caused by:

- TLS handshakes or HTTPS encryption/decryption.
- High rates of small requests.
- Complex regex/location matching or expensive rewrites.
- Logging, compression, or handling large responses.
- Third-party modules or inefficient configurations.

Low CPU does not guarantee the system is healthy: Nginx may be waiting on backends or bottlenecked by network/file descriptors.

### 6.2. Memory

Observe resident memory of master/workers and trends over time. Rising memory can relate to connection concurrency, buffers, caches, TLS sessions, modules, or workload.

Do not infer a memory leak from a single snapshot. Compare over time under similar load conditions, monitor restarts/worker respawns, and distinguish OS page cache from process RSS.

### 6.3. File descriptors and connection limits

Every open socket, log file, or static file consumes a file descriptor. If a process hits its limit, Nginx may report errors opening files or accepting connections.

Monitor:

- Open FDs for master and workers.
- `worker_rlimit_nofile` and OS limits.
- `worker_connections` and actual connection counts.
- Socket states such as `ESTABLISHED`, `TIME_WAIT`, and `LISTEN`.

`worker_connections` limits the number of connections each worker can open, including both client and upstream connections; it is not requests per second. With a reverse proxy, a request can often occupy at least one client connection and one upstream connection.

### 6.4. Network and disk I/O

Network throughput, retransmissions, packet drops, and bandwidth saturation can drive up latency even with low CPU. Large access logs can generate disk I/O and fill filesystems.

Monitor interface throughput, packet errors/drops, filesystem usage, log write rates, and log volume. If logs are shipped via syslog/agents, also monitor collector queues and agent status.

### 6.5. Inspection commands on Linux

~~~bash
ps -o pid,ppid,%cpu,%mem,rss,stat,cmd -C nginx
ss -s
ss -tan state established
cat /proc/1234/limits
df -h
vmstat 1
~~~

Replace the example PID `1234` with the running master process PID. These commands are Linux examples. PID paths, `/proc` read permissions, process names, and available tools vary by distribution/container. Inside containers, distinguish container resource limits from host-wide resources.

## 7. Nginx stub_status

### 7.1. What does stub_status provide?

The `ngx_http_stub_status_module` module provides a basic status page:

~~~text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
~~~

Meaning:

| Field | Meaning |
| --- | --- |
| Active connections | Total currently active connections, including `Reading`, `Writing`, and `Waiting` |
| accepts | Total accepted client connections |
| handled | Total handled connections |
| requests | Total client requests served |
| Reading | Connections reading request headers |
| Writing | Connections sending responses |
| Waiting | Idle keepalive connections waiting for the next request |

Requests can exceed connections because one keepalive connection can carry many requests. If `accepts` is greater than `handled`, Nginx hit some resource limit while handling connections; check worker connections, file descriptors, and error logs.

The `accepts`, `handled`, and `requests` counters are cumulative values since Nginx started or workers were reinitialized. To calculate rates, take differences over time or use an exporter to convert counters into metrics; do not read a cumulative total as instantaneous RPS.

### 7.2. Enabling an internal endpoint

Example configuring status access only from loopback:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Test from the Nginx host itself:

~~~bash
curl http://127.0.0.1:8081/nginx_status
~~~

If the exporter runs on another host or in a separate container, design an allowlist/network policy so only the exporter can access it. Do not expose status endpoints to the public Internet; this page leaks operational information and can be used to profile traffic.

### 7.3. Checking module availability

`ngx_http_stub_status_module` is not compiled into every default binary. Check:

~~~bash
nginx -V 2>&1
~~~

Look for `--with-http_stub_status_module`. If missing, use a package/build with the appropriate module or choose another metrics source. Do not add the `stub_status` directive and reload without confirming the binary supports it.

### 7.4. Limitations of stub_status

`stub_status` provides overall connection counters. Out of the box, it does not provide:

- Request rate and latency per virtual host.
- Full status code breakdowns.
- p50/p95/p99 latency.
- Per-upstream/backend details.
- CPU, RAM, file descriptor, or disk usage.

To get those metrics, combine access logs, OS metrics, other exporters, or the NGINX Plus API. The `stub_status` endpoint is not a backend health check.

## 8. Generating metrics from access logs

### 8.1. Log format for observability

You can emit one JSON record per request:

~~~nginx
http {
    log_format observability escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_length":$request_length,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"request_time":$request_time,'
          '"ssl_protocol":"$ssl_protocol",'
          '"ssl_cipher":"$ssl_cipher",'
          '"ssl_session_reused":"$ssl_session_reused",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"cache_status":"$upstream_cache_status"'
        '}';

    access_log /var/log/nginx/observability.json observability;
}
~~~

This format provides data to aggregate traffic, status, request/response bytes, latency, TLS details, upstream details, and cache status. TLS fields may be empty for unencrypted HTTP requests. If URIs may contain sensitive data, log only `$uri` as shown and do not add `$request_uri` or query strings without a redaction policy.

### 8.2. From logs to metrics

A log collector can read JSON and aggregate:

- Request counts by virtual host and status class.
- 5xx ratio by host or route group.
- Histogram of `request_time`.
- Histogram of `upstream_response_time`.
- Upstream timeout/failure counts by backend.
- Cache HIT/MISS/BYPASS ratios.

Logs are per-request data; metrics are periodically aggregated data. Deriving metrics from logs keeps dashboards lightweight, but aggregation and retention rules must be clearly set. Log-derived metrics often incur ingestion/aggregation delay, so they do not completely replace direct metrics for alerts requiring very fast reaction.

### 8.3. Avoiding high cardinality

Do not use values that change on nearly every request as metric labels:

- Request ID.
- Full client IP.
- URIs with resource IDs or query strings.
- User ID, session ID, token, or API key.
- Free-form error messages.

Such labels can create a huge number of time series, driving up memory and query costs in Prometheus/TSDB. Use bounded labels such as `host_group`, `route_group`, `method`, `status_class`, `upstream_pool`, or `cache_status`. Keep request IDs and detailed URIs in logs/traces for drill-down.

## 9. Collecting metrics with a Prometheus exporter

### 9.1. Nginx Prometheus Exporter with stub_status

For Nginx Open Source, a common way to ingest basic counters into Prometheus is running an exporter that reads the `stub_status` endpoint. The exporter converts Nginx's text output into metrics Prometheus can scrape.

Data flow:

~~~mermaid
flowchart LR
    N["Nginx stub_status"] --> E["Nginx Prometheus Exporter"]
    E --> P["Prometheus"]
    P --> G["Grafana dashboard / alerts"]
    N --> L["Access log JSON"]
    L --> C["Log collector"]
    C --> P
    H["Node Exporter / host metrics"] --> P
~~~

Example running the exporter on the same host:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/nginx_status \
  --web.listen-address=127.0.0.1:9113
~~~

Flags may differ across exporter versions. Check `--help` of the installed binary and pick the right status URI. In this example the exporter listens only on loopback; if Prometheus runs on another host, open the listener on an internal interface and restrict via firewall/network policy.

Prometheus scrapes the exporter endpoint:

~~~yaml
scrape_configs:
  - job_name: nginx
    static_configs:
      - targets:
          - 127.0.0.1:9113
~~~

Prometheus usually runs separately from Nginx; the target address must be an exporter address Prometheus can actually reach. In Docker/Kubernetes, use the service DNS/container network instead of loopback if the two processes are in different containers.

### 9.2. The exporter does not provide all metrics by itself

An exporter reading `stub_status` can only emit the counters that endpoint provides. It cannot know p95 latency, per-vhost status breakdowns, or CPU/RAM.

For a complete dashboard, combine:

- Nginx exporter for active/accepted/handled connections and request counters.
- A log pipeline to aggregate status, latency, and cache metrics.
- Node Exporter or OS agents for CPU, memory, disk, network, and file descriptors.
- Container/Kubernetes metrics if Nginx runs in a container or pod.

### 9.3. NGINX Plus API

NGINX Plus provides a dynamic status API with richer metrics on server zones, upstream groups, peers, cache zones, and other components. Capabilities and schemas depend on the NGINX Plus version.

Example configuring the API open only on the internal network:

~~~nginx
server {
    listen 127.0.0.1:8082;

    location /api/ {
        api;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

The dynamic API is an NGINX Plus feature. Do not add the `api` directive to Nginx Open Source and expect it to work. When deploying Plus, use an exporter compatible with the API version and protect the endpoint like an administrative interface.

### 9.4. Protecting metric endpoints

- Do not expose `stub_status`, NGINX Plus API, or exporter endpoints to the Internet.
- Allow only Prometheus/agents in the monitoring network to access them.
- Use firewalls, security groups, or network policies to restrict sources.
- If scraping over untrusted networks, use TLS and suitable authentication.
- Do not serve the status page on a public virtual host merely for configuration convenience.

## 10. Operating system and container metrics

The Nginx exporter does not replace host monitoring. You must observe the environment Nginx runs in as well.

### 10.1. Host metrics

Node Exporter or equivalent agents can provide:

- CPU utilization, load average, and context switches.
- Memory available, swap, and page faults.
- Filesystem usage, inodes, and disk I/O.
- Network bytes, packets, errors, and drops.
- File descriptors and process metrics (depending on exporter/collector).

Correlate host metrics with Nginx metrics to distinguish Nginx being busy handling requests from the host contending for resources with other processes.

### 10.2. Containers and Kubernetes

If Nginx runs in a container, monitor:

- CPU/memory limits and usage relative to limits.
- Container restarts, `OOMKilled`, and exit codes.
- Network throughput/drops on the container interface.
- Pod readiness/liveness and replica count.
- Scheduling, node pressure, and resource throttling.

Host CPU may have headroom while the container is throttled by its CPU quota. Process memory must be compared against cgroup/container limits, not solely total machine RAM.

### 10.3. File descriptors and worker capacity

Track the ratio of open FDs against soft/hard limits, rather than just absolute counts. If Nginx runs multiple workers, check whether workers have uneven usage and compare against `worker_connections`.

When connection counts approach capacity, check client connections, upstream connections, keepalive pools, file caches, and log files. Raising limits without checking OS limits or backend capacity may simply shift the bottleneck elsewhere.

## 11. Dashboards and alerting

### 11.1. Minimal dashboard

An Nginx dashboard can be organized into rows:

| Row | Panels | Purpose |
| --- | --- | --- |
| Traffic | Requests/s, active connections, requests by host | View overall load and distribution |
| Latency | p50/p95/p99 request time and upstream time | Detect rising latency |
| Errors | 4xx/5xx rate, 502/503/504, 499 | Distinguish client vs. gateway errors |
| Upstream | Requests by peer, connect time, failures/retries | Spot slow or failing backends |
| Cache | HIT/MISS/BYPASS ratio and bytes saved if available | Evaluate cache effectiveness |
| Resources | CPU, memory, FD, network, disk | Detect saturation |
| Availability | Probe results, health state, and replicas | Track serving availability |

Include filters by environment, instance, virtual host, and upstream pool. Use the overview dashboard to detect anomalies, then drill down into logs/traces.

### 11.2. Alerting by SLI/SLO

Do not set alerts just because a metric crosses an arbitrary number. Define SLIs (indicators reflecting experience) and SLOs (service objectives), for example:

- Successful request ratio over 5-minute and 1-hour windows.
- p95/p99 latency for critical routes.
- 5xx ratio by host or upstream pool.
- Availability of public endpoints and backend health.
- FD/connection usage relative to capacity.

Alerts should tie to user impact and be sustained enough to avoid false alarms from brief spikes. Multi-window burn-rate alerts for SLO error budgets can be used if the system has appropriate data and processes.

### 11.3. Example alert groups

| Alert | Illustrative condition | Initial response |
| --- | --- | --- |
| Rising 5xx | 5xx ratio exceeds SLO threshold over several windows | Check statuses, upstreams, and recent deployments |
| Rising latency | p95/p99 exceeds target | Compare request time and upstream timings |
| Upstream unavailable | Multiple connection failures/504s to the same pool | Check backend, DNS, network, and health |
| Connection saturation | Active connections/worker capacity nearing limit | Check traffic, keepalive, FDs, and worker limits |
| Host saturation | CPU, memory, disk, or network exceeds operational threshold | Identify bottleneck resource and competing load |
| Log pipeline lag | Collector queue/backlog growing or ingestion stopped | Check agent, network, disk, and downstream storage |

Production thresholds must be calibrated using baselines, load tests, and real SLOs. Do not treat illustrative tables as default thresholds for all systems.

## 12. Health checks and availability

### 12.1. Distinguishing Nginx being alive from backend readiness

A `stub_status` endpoint returning 200 only shows Nginx is serving the status page. It does not prove the application backend, database, or dependent services are healthy.

Distinguish:

- **Process/liveness:** Is the Nginx process running and the event loop responsive?
- **Readiness:** Can Nginx accept traffic and forward requests to necessary dependencies?
- **Synthetic availability:** Does an external probe executing a user journey or representative request succeed?
- **Backend health:** Is each upstream peer capable of serving requests?

Do not use a single simple probe as a substitute for all of these concepts. If readiness depends on a backend, define clearly which backend is a mandatory dependency and avoid creating health check loops.

### 12.2. Passive health checks in Nginx Open Source

Nginx Open Source can evaluate peers based on live request errors using upstream parameters such as `max_fails` and `fail_timeout`:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=3 fail_timeout=30s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=30s;
}
~~~

This is passive health checking: Nginx only notices a peer has an issue when live requests hit errors counted as unsuccessful attempts under retry policies, such as conditions in `proxy_next_upstream`. No independent probes are periodically sent to check peers.

Behavior depends on upstream type, peer configuration, and version. If an upstream group has only one server, `max_fails` and `fail_timeout` are ignored; that peer is not marked unavailable via this mechanism. Check the upstream module documentation for your running version.

### 12.3. Active health checks

NGINX Plus supports active health checks with the `health_check` directive in appropriate configurations. Nginx actively probes peers periodically and can mark a peer unhealthy before the next user request is sent to it.

This feature belongs to NGINX Plus; do not add `health_check` to Nginx Open Source. With Open Source, use blackbox probes, orchestrators, service discovery, or external tools to check backends and update routing according to your deployment architecture.

### 12.4. Avoiding load from health checks

- Use lightweight endpoints; do not run heavy database queries on every probe.
- Choose reasonable intervals/timeouts and avoid synchronized probing from all nodes.
- Omit health checks from access logs when unnecessary, while keeping separate metrics to verify probes are running.
- Distinguish single probe failures from sustained states; use thresholds and hysteresis to avoid flapping.
- Do not let health endpoints return internal information or secrets.

## 13. Signal-driven diagnostic workflow

### 13.1. When request rate spikes suddenly

1. Determine whether traffic rose across the entire instance or only on one virtual host/route.
2. Compare active connections, request rate, and upstream request rate.
3. Check cache HIT/MISS to see if requests are hitting the backend.
4. Check 429s, retries, and user-agent/IP patterns in logs.
5. Correlate CPU, network, FDs, and backend capacity.

If request rate rises while backend traffic does not rise proportionally, the cache may be absorbing part of the load. If both request rate and upstream rate rise together, review backend scaling and rate limiting.

### 13.2. When latency rises while Nginx CPU stays low

1. Compare `$request_time` with `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time`.
2. Check upstream connection errors, DNS, TCP retransmissions, and network path.
3. Check backend CPU, thread pools, database latency, and dependencies.
4. Inspect client disconnects/499s to compare client-side timeouts.
5. Use request IDs/traces to locate specific requests.

Low Nginx CPU in this scenario usually indicates Nginx is waiting on I/O or backends, though evidence from upstream and host metrics is still required.

### 13.3. When 502/503/504 errors increase

- 502: check connection refused/reset, invalid upstream responses, and backend restarts.
- 503: check backend capacity, maintenance, circuit breakers, or rejected requests.
- 504: distinguish connect timeouts, send timeouts, and read timeouts; compare with backend processing times.

Check `$upstream_status`, `$upstream_addr`, upstream timings, and error logs. If Nginx retries across multiple peers, logs may contain multiple values; determine which peer failed first and which returned the final response.

### 13.4. When active connections approach limits

Check `worker_connections`, worker count, file descriptor limits, client keepalive timeouts, upstream keepalive pools, and open sockets. Do not just raise `worker_connections`: OS file descriptor limits and backend capacity must also suffice.

### 13.5. When metrics stop updating

1. Test the Nginx status endpoint with `curl` from the right host/network.
2. Check whether the exporter scrapes successfully and its endpoint returns metrics.
3. Check Prometheus target state, scrape interval, and scrape errors.
4. Check firewalls, DNS/service discovery, and TLS/auth if configured.
5. Check timestamps, clock skew, and collector queues.

If `stub_status` still returns data while Prometheus lacks new samples, the issue is likely in the exporter or scrape pipeline rather than Nginx.

## 14. Lab exercise: observing Nginx with stub_status and access logs

### 14.1. Preparing the status endpoint

Add an internal server to the lab configuration:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Verify syntax and reload:

~~~bash
nginx -t
nginx -s reload
curl http://127.0.0.1:8081/nginx_status
~~~

If `nginx -t` reports an invalid directive, check that the binary has the stub status module and verify the configuration context.

### 14.2. Sending test traffic

Send a number of requests to the lab virtual host:

~~~bash
for i in $(seq 1 20); do
    curl -sS -o /dev/null http://127.0.0.1:8080/
done
~~~

Read the status endpoint again and observe `accepts`, `handled`, and `requests` counters. Send multiple requests over a single keepalive connection and compare request count with connection count to see that the two quantities are not the same.

### 14.3. Recording and aggregating latency

Enable the JSON access log from section 8, send requests with fast responses and requests to a lab backend with varying latencies. Use `jq` to inspect fields:

~~~bash
jq '{host, method, status, request_time,
     upstream_addr, upstream_status,
     upstream_connect_time, upstream_header_time,
     upstream_response_time}' \
    /var/log/nginx/observability.json
~~~

Compare `request_time` with `upstream_response_time`. If no backend was called, upstream fields may appear as hyphens or empty depending on the variable and context.

### 14.4. Testing the exporter and Prometheus

Run Nginx Prometheus Exporter with the scrape URI pointing to the status endpoint. Then inspect the exporter endpoint:

~~~bash
curl http://127.0.0.1:9113/metrics
~~~

Verify connection/request counters appear. Configure Prometheus to scrape the exporter and confirm the target transitions to `UP`. If running Prometheus in another container, replace loopback with a service name/routable address on the container network.

### 14.5. Practicing fault diagnosis

Temporarily stop the lab backend or point a route to a port with no listening service. Send requests and observe:

- Final status received by the client.
- `$upstream_status` and `$upstream_addr`.
- Nginx error log.
- Request time and upstream connect time.

Restore the lab backend/configuration after completing the test. Do not intentionally induce faults in production.

## 15. Designing meaningful metrics and dashboards

### 15.1. Choosing labels based on operational questions

Each label should answer a specific question:

| Label | Question |
| --- | --- |
| `environment` | Did the error occur in staging or production? |
| `instance` | Which Nginx node is affected? |
| `virtual_host` | Which domain has a problem? |
| `upstream_pool` | Which backend pool is slow or failing? |
| `method` | Are GET or POST requests affected? |
| `status_class` | Is the 4xx or 5xx error rate rising? |
| `cache_status` | Is the cache HITting or MISSing? |

Keep label value sets small and stable. If every request creates a new label value, the TSDB will have to store far too many time series.

### 15.2. Latency histograms

If your log pipeline or application instrumentation can generate histograms, pick buckets focused around the service's latency target. For instance, an API with a p95 SLO under 300 ms should have denser buckets around 50–500 ms plus larger buckets to observe the slow tail.

Do not pick buckets based on a single request. Use the same bucket schema across instances so cluster-wide histograms can be aggregated. If an exporter only provides counters, another data source is required to compute percentiles.

### 15.3. PromQL query examples

Metric names depend on the exporter and version. For an exporter exposing a total request counter named `nginx_http_requests_total`, you can calculate request rate:

~~~promql
sum by (instance) (
  rate(nginx_http_requests_total[5m])
)
~~~

Calculating the rate of increase for a counter requires `rate()` rather than treating the current counter value as RPS. When an exporter uses different metric names, substitute the actual names shown at the `/metrics` endpoint.

A `stub_status` exporter does not have status code breakdowns. To query 5xx ratios or p95 latency, you need metrics derived from access logs or another instrumentation source. Do not build dashboard panels based on metrics not emitted by your exporter.

## 16. Common mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Monitoring only CPU | Misses slow upstreams, network, or FD saturation | Monitor traffic, latency, errors, and resources together |
| Looking at average latency | Hides very slow tail requests | Track p50/p95/p99 or histograms |
| Treating `stub_status` as backend health check | Nginx may be healthy while backend is dead | Use dedicated backend health probes and synthetic availability |
| Exposing status/API endpoints publicly | Leaks operational information | Bind to loopback/private interfaces and allowlists |
| Putting request ID/URI/IP in metric labels | Cardinality and TSDB cost explode | Keep detailed data in logs/traces |
| Treating all 4xx as server errors | Noisy alerts and harder to spot real faults | Classify 4xx/5xx by semantics |
| Looking only at `$status` | Unknown which upstream returned the error | Log `$upstream_status`, `$upstream_addr`, and timings |
| Treating `$request_time` as backend time | Misdiagnosis when clients download slowly | Compare request time with upstream timings |
| Raising `worker_connections` without checking FDs | Hits OS limits before reaching new capacity | Check both worker and OS limits |
| Not monitoring log collectors | Loses observability data while Nginx keeps running | Alert on collector lag, queues, and ingestion failures |

## 17. Scenario exercises and solutions

### Exercise 1 — Active connections rise while RPS stays flat

Nginx active connections triple while request rate stays nearly unchanged.

**Answer:** Check keepalive timeouts, `Waiting` connections, clients holding sockets open, slow clients, and upstream connections. Connection count does not equal request count; inspect `Reading`/`Writing`/`Waiting` and FDs to see where resources are held.

### Exercise 2 — p50 is good, yet p99 spikes sharply

**Answer:** A small group of requests is very slow. Break down by host/route/upstream, inspect histograms, upstream header/response times, and traces. Do not optimize solely for averages.

### Exercise 3 — Low CPU, yet 504s increase

**Answer:** Nginx may be waiting on backends or the network. Compare upstream connect/header/response times, error logs, backend CPU/database, and client/proxy timeouts.

### Exercise 4 — stub_status returns 200, yet website fails

**Answer:** `stub_status` only reflects Nginx connection counters. Check upstream peers, backend health, application status, and external synthetic probes.

### Exercise 5 — Prometheus reports target DOWN, yet curl to status endpoint succeeds

**Answer:** Verify whether the exporter can read the status endpoint, exporter listen address, scrape target/network namespace, firewall, and Prometheus scrape error. Nginx can be healthy while the exporter or scrape path is broken.

### Exercise 6 — 5xx ratio rises after deployment

**Answer:** Break down by virtual host, upstream pool, and status; correlate deployment timestamps, backend logs, error logs, and retries. If possible, roll back or shift traffic per release procedures while continuing to gather evidence.

### Exercise 7 — Dashboard creates millions of new time series

**Answer:** Check whether labels include request IDs, IPs, user IDs, or dynamic URIs. Remove high-cardinality labels, replace with route groups/status classes, and keep detailed fields in logs.

### Exercise 8 — Failing backend peer still receives traffic

**Answer:** Nginx Open Source mainly uses passive health checks via live requests and peer configuration. Check `max_fails`/`fail_timeout`, whether the error type counts as an unsuccessful attempt, and consider active health checks via NGINX Plus or an external system.

## 18. Observability implementation checklist

- [ ] Define SLIs/SLOs and critical user journeys.
- [ ] Monitor request rate and active/accepted/handled connections.
- [ ] Monitor p50/p95/p99 or latency histograms.
- [ ] Record `$request_time` and upstream connect/header/response timings.
- [ ] Monitor 4xx/5xx, 499, 502, 503, 504, and upstream failures.
- [ ] Distinguish `$status` from `$upstream_status`.
- [ ] Record virtual host/upstream/cache status using bounded-cardinality labels.
- [ ] Enable `stub_status` if supported by the binary and protect the internal endpoint.
- [ ] Combine exporters, access log pipelines, and host/container metrics.
- [ ] Monitor CPU, memory, FDs, worker connections, network, and disk.
- [ ] Do not treat `stub_status` as a backend health check.
- [ ] Distinguish Open Source passive health checks from NGINX Plus active health checks.
- [ ] Design dashboards covering traffic, latency, errors, upstreams, cache, and resources.
- [ ] Alert based on SLOs/baselines, avoiding arbitrary thresholds and noisy alerts.
- [ ] Monitor exporter, Prometheus target, and log collector health.
- [ ] Do not expose metrics/status/API endpoints to the Internet.
- [ ] Do not use request IDs, IPs, tokens, or dynamic URIs as metric labels.
- [ ] Test dashboards/alerts in lab or staging before production.

## 19. Conclusion

Observing Nginx requires combining metrics, logs, and traces. Traffic shows how many requests and connections the system receives; latency shows whether time is spent in Nginx or upstreams; error metrics reveal status codes and failure patterns; resource metrics indicate whether CPU, memory, file descriptors, network, or disk are nearing limits.

`stub_status` is a useful starting point for Nginx Open Source, yet it provides only basic connection counters. To gain status breakdowns, latency percentiles, per-virtual-host/upstream metrics, and host resources, combine JSON access logs, exporters, Prometheus, host/container agents, and tracing. NGINX Plus provides a more detailed status API alongside active health checks in supported configurations.

Dashboards and alerts must reflect user experience, SLIs/SLOs, and workload baselines. Protect metric endpoints, avoid high cardinality, keep detailed data in logs/traces, and use request IDs to investigate individual requests. During incidents, correlate traffic, latency, errors, upstream timings, and resource saturation before changing configuration.

## 20. References

- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): connection states and basic counters.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access logs, log formats, buffering, and conditional logging.
- [Nginx — Embedded Variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables): request timing, upstream timing, and HTTP variables.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): peer state, `max_fails`, `fail_timeout`, and upstream configuration.
- [NGINX Plus — Live Activity Monitoring](https://docs.nginx.com/nginx/admin-guide/monitoring/live-activity-monitoring/): NGINX Plus status API and metrics.
- [NGINX Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter): exporting metrics from Nginx stub status/NGINX Plus API.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters, gauges, histograms, and metric design.
- [Prometheus — Alerting practices](https://prometheus.io/docs/practices/alerting/): designing actionable alerts.
- [OpenTelemetry — Trace Context](https://opentelemetry.io/docs/concepts/context-propagation/): propagating context and correlation across services.
