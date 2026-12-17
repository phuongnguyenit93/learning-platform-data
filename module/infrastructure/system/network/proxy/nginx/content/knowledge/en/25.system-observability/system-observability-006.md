# Building Alerts for 5xx Errors, Timeouts, and Resource Exhaustion

A reverse proxy is only effective when operations teams know a service is failing before users report an incident. Nginx can return 5xx when it cannot reach a backend, when a backend returns an invalid response, when an upstream times out, or when the proxy hits resource limits. Creating only one generic alert for all 5xx errors makes it hard for the on-call engineer to tell whether the fault is in Nginx, the network, the backend, or the host.

An effective alerting system combines three signal groups: **user-visible errors**, **wait times and latency**, and **resource utilization**. Logs reveal what happened to a specific request; metrics show trends and magnitude; dashboards help correlate Nginx with upstreams, hosts, and containers. Alerts should clearly indicate impact, urgency, and the first investigation step.

This lesson belongs to the **System Observability** chapter of the **NETWORK_PROXY_NGINX** module. You will build alerts for 5xx errors, timeouts, and resource exhaustion in an Nginx web server/reverse proxy system; design metrics from access/error logs, collect Nginx status, monitor CPU, memory, file descriptors, connections, and disk; write alert rules with evaluation windows, thresholds, and remediation guidance; and then test alerts in a lab environment.

After this lesson, you will be able to:

- Classify common 5xx codes in Nginx and backends.
- Distinguish upstream connection errors, timeouts, and application errors.
- Build error-ratio, absolute error count, and latency metrics by route/upstream.
- Collect Nginx status and host/container resources.
- Set alerts for CPU, memory, file descriptors, connections, disk, and worker capacity.
- Design thresholds, evaluation windows, severity levels, and anti-noise safeguards.
- Write sample Prometheus rules based on normalized metrics.
- Create dashboards, runbooks, and test alerts end-to-end.

## 1. Observability and alerting model

### 1.1. Three signal layers to combine

| Layer | Question to answer | Signal sources |
|---|---|---|
| Service impact | Are users receiving errors or waiting too long? | HTTP status, request latency, synthetic probes |
| Intermediate components and upstreams | Can Nginx reach the backend? Which backend is failing? | Access logs, error logs, upstream timings/status, health checks |
| Resources | Is Nginx or the host running out of capacity? | `stub_status`, CPU, memory, file descriptors, sockets, disk, container metrics |

A 5xx alert only tells you that requests are failing. Resource alerts help catch leading indicators of failure, such as workers running out of connections, processes hitting OOM, or full filesystems. Combined, they help operations separate symptoms from probable causes.

### 1.2. Observability data flow

~~~text
Client
  |
  v
Nginx
  |-- access log: status, route, request_time, upstream timing
  |-- error log: connect failure, timeout, resource errors
  |-- stub_status: active/reading/writing/waiting, accepts/handled
  |
  v
Backend / upstream
  |-- application metrics, logs, traces, health
  |
  v
Host / container
  |-- CPU, memory, FD, socket, disk, network, OOM
  |
  v
Log pipeline + metrics collector
  |
  v
Time-series database / log store
  |
  v
Dashboard + alert rules + notification + runbook
~~~

Nginx does not provide an alert manager or a full Prometheus metric suite on its own. Logs and metrics must be shipped to an observability platform such as Prometheus and Alertmanager, a centralized logging system, or your environment's monitoring platform.

### 1.3. Distinguishing metrics, logs, and traces

- **Metrics** are structured numerical data over time, suited for computing rates, ratios, percentiles, thresholds, and trends.
- **Logs** record specific events, such as `upstream connect refused` or `upstream timed out`.
- **Traces** link spans of a request across Nginx, applications, and dependencies if instrumentation is present.

Use metrics to detect and quantify; use logs/traces to find root causes. Do not turn every log line into an individual alert, as an incident can generate thousands of duplicate log lines.

### 1.4. Defining service and alert scope

Before writing rules, determine:
- Which virtual hosts/domains and routes belong to which service.
- Which upstream group serves each route.
- Which endpoints are critical, such as login, checkout, or core APIs.
- Which health endpoints are permitted for probing.
- Operating hours, SLOs, and which person/team receives alerts.
- Whether Nginx runs on VM, bare metal, container, or Kubernetes.
- How many replicas exist and which CDN/load balancers sit in front of traffic.

Do not create alerts per URL containing resource IDs or per client IP. High-cardinality labels raise storage costs and make alerts hard to aggregate.

## 2. Classifying 5xx errors through Nginx

### 2.1. Meaning of common status codes

| Status | Common scenario | First investigation direction |
|---|---|---|
| 500 Internal Server Error | Nginx or upstream application hit an internal error | Determine whether status came from Nginx or upstream; read error/app logs |
| 502 Bad Gateway | Nginx received an invalid upstream response, connection closed/reset, or protocol mismatch | Check upstream address, connect errors, resets, protocol, and backend logs |
| 503 Service Unavailable | Service temporarily unavailable; may be no available upstream, limits, or maintenance policy | Check upstream health, `limit_conn`/`limit_req`, maintenance, and capacity |
| 504 Gateway Timeout | Nginx did not receive upstream data within the configured timeout | Compare connect/header/response timings, timeout directives, and backend traces |

Status codes do not determine the root cause on their own. For example, 503 can come from Nginx rejecting due to limits, from the backend actively returning 503, or from an upstream group having no available servers. Inspect `$upstream_status`, `$upstream_addr`, and error logs.

### 2.2. Distinguishing final status from upstream status

In access logs:
- `$status` is the final status Nginx sends to the client.
- `$upstream_status` records the status received from the upstream per attempt, if any.
- `$upstream_addr` records the corresponding upstream address.
- `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time` provide attempt timings.

For example, Nginx returning 502 after failing to connect to an upstream may log `status=502` while `upstream_status` is a hyphen because no HTTP response was received from the backend. If the backend returns 500, you usually see `status=500` and `upstream_status=500`. With retries, a single request may record multiple upstream statuses while the final status is 200 even though an earlier attempt failed.

### 2.3. Do not lump all 4xx into server errors

4xx statuses typically reflect requests/clients or policy, not automatically backend outages:
- 400: invalid request.
- 401/403: missing authentication or denied permission.
- 404: missing route/resource or unmatched location.
- 405: unsupported method.
- 408: request timeout per server handling.
- 429: client exceeded rate limit or quota.

499 is a log code commonly used by Nginx when the client closes the connection before Nginx finishes sending the response. It is not a standard status received by the client. Track 499 as a signal of client abandonment or slow requests, but do not fold it into the 5xx ratio.

### 2.4. Classifying by originating source

To distinguish Nginx errors from upstream errors, retain at minimum:
- Final status sent to the client.
- Upstream status per attempt.
- Upstream address.
- Request ID/correlation ID.
- Error logs with timestamps and error messages.
- Normalized route without sensitive IDs.

If final status is 5xx with no upstream attempt, inspect access policies, limits, static/internal responses, Nginx config, or pre-proxy errors. If upstream status is 5xx, investigate the application and dependencies further.

## 3. Monitoring timeouts and latency

### 3.1. Timeouts to understand accurately

| Directive | Scope | Meaning |
|---|---|---|
| `proxy_connect_timeout` | Nginx → upstream | Maximum time to establish an upstream connection |
| `proxy_send_timeout` | Nginx → upstream | Maximum interval between two consecutive writes when sending a request to the upstream |
| `proxy_read_timeout` | Upstream → Nginx | Maximum interval between two consecutive reads from the upstream |
| `send_timeout` | Nginx → client | Maximum interval between two consecutive writes to the client |
| `client_header_timeout` | Client → Nginx | Time allowed to read the request header |
| `client_body_timeout` | Client → Nginx | Maximum interval between two consecutive reads of the request body |

Read/write timeouts generally bound idle gaps between consecutive I/O operations, not total duration to complete an entire response or upload. If an upstream keeps sending data steadily within each `proxy_read_timeout`, the request can last longer than that timeout value.

### 3.2. Distinguishing connect timeout and read timeout

- Connect timeout: Nginx could not establish an upstream connection in time. Check network paths, firewalls, listen backlogs, DNS if using dynamic upstream names, and backend accept capacity.
- Read timeout: Nginx sent the request or is waiting for data, yet the upstream sends nothing within the allowed interval. Check queues, application processing, databases, dependencies, streaming, and downstream timeouts.
- Send timeout: Nginx cannot continue writing data to the client within the allowed interval. Check slow clients, downstream networks, and large responses.

An error log message containing `"while connecting to upstream"` usually points to the connect path; `"while reading response header from upstream"` points to header wait time; `"while reading upstream"` can occur while receiving the body. Read the full log line and check configuration instead of matching keywords alone.

### 3.3. Timing metrics help classify timeouts

Useful variables:
- `$request_time`: entire request lifecycle in Nginx.
- `$upstream_connect_time`: time to establish upstream connection.
- `$upstream_header_time`: time from attempt start to receiving response headers.
- `$upstream_response_time`: time from attempt start to receiving the full response.

If connect time spikes, investigate connectivity. If connect time is low yet header time is high, investigate queues and processing before response headers. If header time is low yet response time is high, inspect body streaming, large responses, or upstream network paths. If upstream timings are low yet `request_time` is high, inspect client upload/download speeds, buffering, and downstream network.

### 3.4. Timeouts are not a cure for slow backends

Increasing `proxy_read_timeout` prevents timeouts for legitimate long-running requests, yet also lets hung requests hold resources longer. Setting timeouts too low causes 504 errors for normal requests. Pick timeouts based on latency distributions, maximum business duration, and client deadlines; align timeouts across CDN, load balancer, Nginx, and applications.

For long tasks, consider moving to a job queue and returning a job ID instead of holding an HTTP request open for a long time. For streaming, set timeouts according to expected silence intervals and test with simulated traffic.

## 4. Building metrics from access logs and error logs

### 4.1. Access logs for errors and timings

Minimal log format example for investigating 5xx/timeouts:

~~~nginx
http {
    log_format observability
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /var/log/nginx/access-observability.log observability;
}
~~~

`log_format` must be declared in the `http` context. Place `access_log` in the right context for the servers/locations being observed. If a standard format already exists, extend it per operational workflows to avoid redundant duplicate logging.

`$uri` avoids logging query strings like `$request_uri`, which may hold tokens, emails, or sensitive data. Do not log `Authorization`, `Cookie`, session IDs, or request bodies. For client correlation IDs, trust only validated values or generate IDs at the edge per system policy.

### 4.2. Metrics to derive from access logs

A log pipeline can convert access logs into aggregated metrics:
- Total requests by service, virtual host, route template, method, and status class.
- 5xx counts by specific status: 500, 502, 503, 504.
- 5xx ratio over total requests.
- 502/504 ratio by upstream group.
- Request duration histograms or percentiles by route.
- Count of 499 requests to track client abandonment.
- Count of requests with upstream timeouts or retries.
- Cache status if caching affects request flow.

Metric names depend on the log collector/exporter. For example, `nginx_http_requests_total` and `nginx_request_duration_seconds_bucket` in this lesson are illustrative normalized metric names; not every Nginx exporter emits these exact names. Map actual data into a consistent schema before copying rules.

### 4.3. Error logs for root causes

Error logs record detailed errors across layers such as connect, read/write, SSL, file I/O, workers, and resources. Log level must be sufficient to detect incidents while avoiding system-wide debug logging for long periods.

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

`error_log` can be placed in `main`, `http`, `server`, or `location` scopes as appropriate. Ensure logs are rotated and shipped to centralized storage. When alerting on error logs, parse by event type and upstream group; do not send a notification for every repeated line.

### 4.4. Creating event counters from error logs

A log pipeline can classify events:
- `upstream_connect_failure`: connect refused, no route, network unreachable.
- `upstream_connect_timeout`: connecting to upstream timed out.
- `upstream_read_timeout`: waiting too long for response header/body.
- `upstream_invalid_response`: upstream closed/reset or invalid response.
- `worker_resource_error`: errors opening files, allocating sockets, or worker resources.
- `client_abort`: client closed request before completion.

Keep labels bounded to service, upstream group, error class, and environment. Do not create labels from verbatim error messages, IPs, request IDs, or URLs containing IDs because cardinality grows rapidly.

## 5. Collecting Nginx status

### 5.1. Using stub_status

The `ngx_http_stub_status_module` module provides basic connection metrics such as active connections, accepts, handled, requests, and `Reading`/`Writing`/`Waiting` states. It does not directly provide 5xx counts, latency histograms, or per-upstream metrics.

Internal endpoint example:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
        access_log off;
    }
}
~~~

The endpoint listens only on loopback in this example so a collector on the same host can reach it. If the collector is on another machine, use a private interface and allowlist the exact monitoring addresses/ranges; do not expose status endpoints to the Internet. When building Nginx from source, check `nginx -V` to verify whether `stub_status` is compiled in.

### 5.2. Reading stub_status fields

Example output:

~~~text
Active connections: 291
server accepts handled requests
  16630948 16630948 31070465
Reading: 6 Writing: 34 Waiting: 251
~~~

- `Active connections`: active client connections as reported by the module.
- `accepts`: total accepted client connections.
- `handled`: total handled connections; normally equals `accepts`.
- `requests`: total client requests served.
- `Reading`: Nginx reading request headers.
- `Writing`: Nginx writing responses back to clients.
- `Waiting`: idle keep-alive connections waiting for the next request.

If `accepts` exceeds `handled`, Nginx may have hit a resource limit such as `worker_connections`. This is a signal to investigate, not a sole conclusion. Cumulative numbers must be converted to rates by taking differences over time.

### 5.3. Limitations of stub_status

`stub_status` does not report:
- 5xx status codes by route.
- Timings per upstream.
- Requests queued per backend.
- Worker CPU/memory.
- Free file descriptors.
- Connection counts per upstream server.

Combine it with access/error logs, appropriate exporters, host/container metrics, and health checks. If using Prometheus, an exporter can scrape `stub_status` and convert values into metrics; verify metric names and semantics against the installed exporter.

## 6. Resource exhaustion alerts

### 6.1. CPU and CPU throttling

Sustained high CPU can slow worker request processing, raise latency, and contribute to timeouts. In containers, CPU quotas can throttle processes even when host-wide CPU usage has not reached 100%.

Monitor:
- Host and container CPU utilization.
- CPU throttling time/periods when running quota-constrained containers.
- Run queue/load average and CPU pressure.
- Correlation between CPU, request rate, latency, and 5xx.

Do not alert just because CPU exceeds 80% for a few seconds. A host may normally use high CPU while handling heavy load. Use multi-minute windows, sustained thresholds, and check latency/error rates simultaneously.

### 6.2. Memory, swap, and OOM

Memory pressure can cause kernel reclaim, swapping, or OOM-killing of processes/containers. With Nginx, OOMs or worker restarts reduce serving capacity; if the container is killed, health checks and scrape targets may drop out.

Monitor:
- Host available memory.
- Container memory working set/usage vs. memory limit.
- Swap in/out and memory pressure.
- OOM kill counts/events.
- Restart counts and timestamps when Nginx processes change.

An alert like available memory below 10% for 10 minutes is only a starting point. For containers, compare against container memory limits; plenty of free host RAM does not prevent a container from hitting OOM.

### 6.3. File descriptors and sockets

Nginx needs file descriptors for client connections, upstream connections, static files, logs, and other resources. When hitting the limit, error logs may show messages such as `too many open files`, new requests may fail, or workers cannot open new connections.

Monitor:
- Open file descriptors relative to `RLIMIT_NOFILE`.
- `worker_rlimit_nofile` and actual process/service limits.
- Total connections and sockets in abnormal states.
- Error logs containing `EMFILE`/`ENFILE` or file-open errors.
- Connections to upstreams and clients.

Example Node Exporter metric:

~~~promql
node_filefd_allocated / node_filefd_maximum > 0.90
~~~

This metric belongs to Node Exporter; verify your exporter emits it in your environment. Nginx's process limit can differ from the host-wide limit, so collect metrics at the right process/container scope.

### 6.4. Worker connections and backlog

The `worker_connections` directive sets the maximum simultaneous connections each worker can open; both client and upstream connections consume this capacity. The theoretical total is often estimated as `worker_processes × worker_connections`, though real capacity also depends on file descriptors, connection distribution, OS settings, and other configuration.

Monitor:
- Active/reading/writing/waiting connections from `stub_status`.
- Accepted and handled connections.
- Error logs regarding `worker_connections` or `accept`.
- Listen queue/backlog and OS socket errors.
- Simultaneously open upstream connections.

Do not rely solely on `Active connections / (worker_processes × worker_connections)` as absolute proof that workers have spare room. `stub_status` is an aggregate figure, whereas connection capacity is managed per worker and includes upstream connections.

### 6.5. Disk, inodes, and log pipeline

A full filesystem can prevent Nginx from writing access/error logs, prevent creating temporary buffering files, or break applications sharing the same volume. A disk can also have free bytes yet run out of inodes.

Monitor separately:
- Free space percentage on filesystems holding logs.
- Free inode percentage.
- Log growth rate and retention duration.
- Log write, permission, or temp-file errors.
- Whether log collectors are dropping events, lagging, or disconnected.

Example Node Exporter filesystem metric:

~~~promql
node_filesystem_avail_bytes{mountpoint="/"} /
node_filesystem_size_bytes{mountpoint="/"} < 0.10
~~~

Filter filesystems appropriate for your environment, excluding `tmpfs`, `overlay`, or mounts that do not need alerts. Use the actual mountpoint for `/var/log/nginx` and proxy temp directories; do not assume every system writes logs to the root filesystem.

### 6.6. Network and upstream capacity

Network packet loss, retransmissions, interface errors, or conntrack exhaustion can increase connect/read times and cause 502/504s. Backends may exhaust workers, threads, connection pools, or queues even while Nginx and its host still have spare resources.

Monitor:
- Interface drops/errors and retransmissions.
- Connection refused/reset and connect timeouts.
- Upstream health, active connections, and queue depth if exposed by the backend.
- Database pool saturation and dependency latency.
- Nginx upstream retry rate.

Nginx alerts should link to backend and network dashboards. Do not conclude Nginx is the source of the fault merely because clients receive 502/504 at the edge.

## 7. Designing thresholds and alert severities

### 7.1. Prioritizing user impact

Priority order should follow:
1. Service unreachable or errors rising on critical routes.
2. Error ratio/latency exceeding SLOs for a sustained period.
3. An upstream group losing serving capability or timeouts rising.
4. Resources nearing exhaustion with signs of service impact.
5. Early trend warnings to handle during business hours.

Do not wake on-call engineers for every brief spike without impact. Conversely, do not wait until CPU hits 100% when the 5xx ratio has already risen and critical requests are unusable.

### 7.2. 5xx ratio and absolute error count

Use both ratio and count:
- A high 5xx ratio on low traffic may represent only a couple of requests.
- A high absolute error count on massive traffic can affect many users even while the percentage remains low.
- A 5xx ratio needs a minimum traffic condition to avoid dividing by too small a denominator.

A starter lab threshold might be 5xx ratio above 2% over 5 minutes, with request rate above 1 request/second, sustained for 10 minutes. These are not production defaults; adjust them to your SLO, baseline traffic, and route criticality.

### 7.3. Separating 500, 502, 503, and 504

Maintain metric/status breakdowns to identify which error type is rising:
- 500: inspect app logs or Nginx internal errors.
- 502: inspect connect/reset/protocol and upstream health.
- 503: inspect backend unavailability, request/connection limits, maintenance.
- 504: inspect connect/read timeouts, backend queues, and dependencies.

You can use a single overall 5xx alert for fast detection, paired with dashboards or secondary breakdowns by status/upstream to aid investigation. Do not create too many duplicate alerts for the same incident.

### 7.4. Severity and starter threshold examples

| Severity | Example condition | Action |
|---|---|---|
| Critical / P1 | Critical route unavailable; sustained high 5xx ratio or blackbox probes failing from multiple locations | Page on-call, act immediately |
| Warning / P2 | 502/504 rising on one upstream, p95 latency exceeding SLO, memory/FD/disk nearing limits | Investigate promptly, assess trend and capacity |
| Info / P3 | Slight increase in 499, brief CPU spike, or one replica anomalous without user impact | Record and monitor |

Example resource thresholds:
- File descriptor usage above 90% for 5 minutes.
- Available memory below 10% for 10 minutes or container working set near memory limit.
- Disk/inodes below 10% free for 10 minutes.
- CPU above 90% continuously for 10–15 minutes while latency/errors rise.
- Connection/worker utilization nearing capacity alongside accept errors or 5xx.

These are starter thresholds for designing the lab. Production requires benchmarks, time-of-day/day-of-week baselines, machine capacity, and real SLOs.

### 7.5. Evaluation windows and anti-noise safeguards

Use `for` so a condition must persist for a period before firing. A `rate(...[5m])` window smooths counters; longer windows reduce noise at the cost of slower detection.

A sound design typically includes:
- A short window to detect severe outages.
- A longer window to confirm sustained degradation.
- Minimum traffic conditions.
- Labels for severity, service, environment, and upstream group.
- Grouping by service/alertname instead of per request.
- Inhibition so dependent alerts are suppressed when the primary service is down.

Do not set `for` too long for complete service outages; nor too short for naturally fluctuating metrics.

### 7.6. SLOs and error budgets

If the service has an availability SLO, tie 5xx/failed requests to the error budget. Multi-window burn-rate alerts detect when the error budget is being consumed rapidly while avoiding alerts from isolated sporadic errors.

Define clearly:
- Which requests count in the SLI.
- Which statuses count as failed requests.
- Whether health check endpoints, static assets, or client-aborted requests are excluded.
- Whether the SLO is evaluated per route or across the whole service.
- Short/long windows and burn-rate thresholds.

Do not aggregate all 5xx across every virtual host into a single SLI if the service has multiple routes with varying criticality.

## 8. Sample Prometheus alert rules

The examples below use normalized metrics from a log pipeline and exporter; metric names must be mapped to your actual exporter suite.

### 8.1. Metric conventions used in examples

The following rules assume a log pipeline/exporter emits normalized metrics:
- `nginx_http_requests_total{service,route,status}`: counter of completed requests.
- `nginx_upstream_timeout_total{service,upstream,kind}`: counter of timeouts classified from error logs.
- `nginx_request_duration_seconds_bucket{service,route,le}`: request duration histogram.
- `nginx_connections_active{instance}`: active connections scraped from `stub_status`.
- `nginx_connections_accepted_total` and `nginx_connections_handled_total`: connection counters.
- `nginx_upstream_health{service,upstream}`: health signal provided by a health checker/exporter.

These are illustrative metric names, not default metrics emitted by every Nginx exporter. Before using them, check Prometheus `/graph` or the `/metrics` endpoint and adjust metric/label names to match your actual exporter and log pipeline. For counters, apply `rate()` before aggregating.

### 8.2. 5xx ratio alert

~~~yaml
groups:
  - name: nginx-service-errors
    rules:
      - alert: NginxHigh5xxRatio
        expr: |
          (
            sum by (service) (
              rate(nginx_http_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service) (rate(nginx_http_requests_total[5m])),
              0.001
            )
          ) > 0.02
          and
          sum by (service) (
            rate(nginx_http_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "High HTTP 5xx ratio on {{ $labels.service }}"
          description: "5xx ratio exceeded 2% for at least 10 minutes. Check status breakdown, upstreams, and error logs."
          runbook_url: "https://runbooks.example.test/nginx/high-5xx"
~~~

The 2% threshold, 1 request/second traffic, and `for: 10m` are illustrative values. Adjust according to your SLO and baseline traffic. If you need to detect outages during low traffic, add blackbox probes instead of relying solely on request ratios.

### 8.3. Upstream timeout alert

~~~yaml
groups:
  - name: nginx-upstream-timeouts
    rules:
      - alert: NginxUpstreamTimeouts
        expr: |
          sum by (service, upstream) (
            rate(nginx_upstream_timeout_total[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Timeouts rising on upstream {{ $labels.upstream }}"
          description: "Upstream timeouts are increasing. Distinguish connect vs. read timeouts; check backend queues, dependencies, and timings."
          runbook_url: "https://runbooks.example.test/nginx/upstream-timeout"
~~~

If the metric distinguishes `kind="connect"` and `kind="read"`, separate rules can be created. Ensure the log parser does not double-count a single event and increments the metric only when an actual timeout occurs.

### 8.4. p95 latency alert

~~~yaml
groups:
  - name: nginx-latency
    rules:
      - alert: NginxHighRequestLatencyP95
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(nginx_request_duration_seconds_bucket[5m])
            )
          ) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High p95 request latency on {{ $labels.service }}"
          description: "p95 exceeded 1 second for 10 minutes. Correlate request_time, upstream timings, route, and response size."
~~~

The 1-second threshold is an example; use per-endpoint latency objectives. Histograms must be recorded consistently and have buckets aligned with the SLO threshold. If an exporter provides only summary quantiles, cross-replica aggregation works differently; do not sum or average independent quantiles.

### 8.5. File descriptors nearly exhausted alert

~~~yaml
groups:
  - name: nginx-host-resources
    rules:
      - alert: NginxHostFileDescriptorsNearlyExhausted
        expr: |
          node_filefd_allocated / node_filefd_maximum > 0.90
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Host file descriptors nearing limit"
          description: "FD ratio exceeded 90%. Check Nginx processes, systemd limits, sockets, and error logs."
~~~

Host metrics do not necessarily reflect the FD limit of the Nginx process itself. For services with lower process limits, collect dedicated process/container metrics and compare against the exact effective quota.

### 8.6. Filesystem nearly full alert

~~~yaml
groups:
  - name: nginx-host-resources
    rules:
      - alert: NginxLogFilesystemNearlyFull
        expr: |
          (
            node_filesystem_avail_bytes{mountpoint="/var/log"} /
            node_filesystem_size_bytes{mountpoint="/var/log"}
          ) < 0.10
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Nginx log filesystem nearly full"
          description: "Free space below 10%. Check log rotation, log collector, and temporary files."
~~~

Change the mountpoint for your actual system. Also add an alert for low inodes and inspect filesystems holding proxy temp/cache directories. Avoid alerting on virtual filesystems or mounts outside operational scope.

### 8.7. Scrape target down alert

~~~yaml
groups:
  - name: nginx-monitoring
    rules:
      - alert: NginxMetricsTargetDown
        expr: up{job="nginx"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Unable to scrape Nginx exporter"
          description: "Check Nginx process, exporter, metrics endpoint, network, and access permissions."
~~~

A scrape target being down does not always mean user traffic is down. Pair with external blackbox probes to distinguish a monitoring path failure from a real HTTP serving outage.

Metrics in the examples represent a normalized pipeline contract. Before deployment, verify counter/gauge/histogram types, label names, and reset behavior on a real system.

### 8.8. Memory and CPU pressure alerts

~~~yaml
groups:
  - name: nginx-host-pressure
    rules:
      - alert: NginxHostMemoryLow
        expr: |
          node_memory_MemAvailable_bytes /
          node_memory_MemTotal_bytes < 0.10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Nginx host available memory is low"
          description: "Available memory below 10%. Check process/container usage, swap, OOM, and memory pressure."
      - alert: NginxHostCPUHigh
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle"}[5m])
          ) > 0.90
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Nginx host CPU sustained high"
          description: "CPU busy exceeded 90%. Correlate latency, request rate, throttling, and backend load."
~~~

These metrics come from Node Exporter. For containers, add cgroup/container metrics to detect memory limits or CPU throttling; host memory/CPU can hide a container hitting its quota.
