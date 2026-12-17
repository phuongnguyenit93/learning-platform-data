# Collecting Metrics with Exporters and Distinguishing Metric Sources by Edition

When Nginx sits in front of one or more backends, logs help investigate individual requests but are not enough to track load trends over time. Operations teams need to know active connections, request rates, resource usage, upstream health, and how to collect data consistently across many servers. A common approach is using an **exporter** to convert metrics provided by Nginx into a format that Prometheus can scrape, store, and query.

The metric source depends on the Nginx edition and version. **NGINX Open Source** typically exposes basic metrics through the **stub_status** module. **NGINX Plus** provides a monitoring API with much richer details on upstreams, caches, and other features. The exporter must be compatible with the data source and API schema in use; metric names and labels also need to be checked against the exporter version.

This lesson presents the collection architecture, how to configure status endpoints, deploying the NGINX Prometheus Exporter, distinguishing OSS and Plus metrics, reading metrics, and additional sources required to observe the whole system.

## 1. Metric collection architecture

A collection pipeline typically has four components:

1. **Nginx** provides status data via `stub_status` or the NGINX Plus API.
2. **Exporter** reads the status endpoint, converts data into Prometheus-formatted metrics, and exposes the `/metrics` endpoint.
3. **Prometheus** periodically scrapes `/metrics`, attaches target labels, and stores time series.
4. **Dashboards and alerting** query the data to display trends, detect anomalies, and notify operators.

Overall diagram:

~~~mermaid
flowchart LR
    N[Nginx OSS: stub_status] --> E[NGINX Prometheus Exporter]
    P[NGINX Plus: Monitoring API] --> E
    E -->|/metrics| M[Prometheus]
    M --> G[Dashboard and Alerting]
    O[Node Exporter / cAdvisor] --> M
    A[Application Metrics] --> M
~~~

An exporter does not invent all system metrics on its own. It merely forwards and normalizes information available from the source it reads. For instance, an exporter reading `stub_status` cannot know host CPU, database query time, or per-API p95 latency. That data must be collected from a node exporter, container runtime, the application, or a tracing/APM system.

### 1.1. Distinguishing metrics, logs, and traces

| Data type | Question answered | Example |
|---|---|---|
| Metric | At what level is the system operating and how is the trend changing? | Requests/second, active connections, CPU, memory |
| Log | What happened during a specific event or request? | Status 502, upstream timeout, TLS error |
| Trace | Which components did a request traverse and where did it spend time? | Gateway, service, database, dependency |
| Profile | Where in the code is CPU or memory being consumed? | CPU-intensive handler function, allocation growing RAM |

Metrics suit dashboards and time-based alerts. Logs are useful when inspecting details of a single request. Traces show time spent across services. You should not try to replace all three with a single Nginx exporter.

## 2. Distinguishing metric sources by edition and version

Not all Nginx builds provide the same dataset. Before installing an exporter, identify the exact Nginx edition, version, and available modules.

| Source | Edition/scope | Primary data | Limitations to know |
|---|---|---|---|
| **stub_status** | NGINX Open Source and builds with the corresponding module | Total accepted/handled connections, total requests, active, reading, writing, waiting | Provides only high-level status; no per-endpoint latency or detailed per-upstream-peer stats |
| **NGINX Plus Monitoring API** | NGINX Plus with configured monitoring API | Connections, requests, upstream peers, server zones, cache zones, and other metrics depending on API version/features | Schema and metric set depend on API version, edition, and enabled features |
| **Legacy status endpoint** | Some older configurations or versions | Status data from legacy modules | Do not assume the schema matches the current NGINX Plus API |
| **Application metrics** | Applications running behind Nginx | Per-route requests, business errors, latency histograms, queues, DB, and dependencies | Requires instrumentation in the application |
| **Node/container metrics** | Host or container running Nginx | CPU, RAM, network, disk, file descriptors, cgroup limits | Does not directly describe Nginx request logic |

### 2.1. NGINX Open Source and stub_status

The **ngx_http_stub_status_module** module provides a short status page. This module is not necessarily present in every self-built binary; build flags must be checked. Many distribution packages enable it by default, but you must verify rather than assume.

Check version and build flags:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Look for **--with-http_stub_status_module** in configure arguments. If the module is missing, use an appropriate package or build Nginx with this module according to your environment's deployment process.

`stub_status` provides overview metrics for the Nginx instance. It is useful for basic connection and request monitoring, but it is not a full monitoring API for individual virtual hosts or backends.

### 2.2. NGINX Plus and Monitoring API

NGINX Plus provides a structured monitoring API that can return deeper data than `stub_status`, such as upstream server states, server zones, cache zones, and statistics related to enabled features.

The API is enabled in a `location` within HTTP configuration. Read-only example:

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name localhost;

    location /api/ {
        api;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

By default, the **api** directive grants read access. An exporter only needs to read data, so do not enable write access. Do not configure **api write=on** on an endpoint dedicated solely to monitoring.

The NGINX Plus API has schema versions. The API path and supported endpoint set must match the running release and exporter version. When checking, inspect the API version information published by the instance and compare against documentation for that exact release. Do not copy an API version path from another environment without verification.

Some older systems may still use legacy status modules or endpoints. When migrating to the new API, verify field names, units, counter/gauge semantics, and dashboard compatibility. Do not merge data from two schemas and treat them as the same metric without verifying definitions.

### 2.3. Distinguishing Nginx version from exporter version

There are at least three versions to manage:

- **Nginx version/edition:** determines available modules, features, and metric sources.
- **NGINX Plus API version:** determines the data schema returned by the API.
- **Exporter version:** determines which APIs/schemas the exporter can read and the metric names it exposes.

When upgrading a component, check both sides of the integration. A newer exporter may support a newer API while old dashboards still query old metric names; upgrading NGINX Plus API version may require a compatible exporter; an OSS binary built without `stub_status` will prevent the exporter from scraping the endpoint.

Record at minimum:

| Component | Information to record |
|---|---|
| Nginx | Edition, version, build flags, and required modules |
| NGINX Plus API | Enabled API version and readable endpoints |
| Exporter | Binary/container image version and scrape arguments |
| Prometheus | Version, scrape interval, job name, and labels |
| Dashboards/rules | Dashboard version, metric names, and PromQL in use |

Do not use floating image tags like **latest** in environments requiring reproducibility. Pin a tested exporter version, record changes on upgrade, and verify the metric endpoint after every update.

## 3. Configuring stub_status for NGINX Open Source

### 3.1. Creating an internal endpoint

Example configuring a server solely for the exporter to read status:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

The endpoint listens only on loopback so an exporter on the same host can reach it. Requests from external networks cannot connect to this loopback socket.

If the exporter runs in a container or on another host, design a dedicated internal network: Nginx listens on an appropriate private address, firewalls permit only the exporter address, and the location still has `allow`/`deny` for the right source. Do not expose status endpoints to the Internet.

Verify configuration and reload:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Query the endpoint:

~~~bash
curl -sS http://127.0.0.1:8081/stub_status
~~~

The output looks like:

~~~text
Active connections: 12
server accepts handled requests
 1000 1000 2400
Reading: 1 Writing: 3 Waiting: 8
~~~

The numbers are illustrative examples only.

### 3.2. Meaning of stub_status fields

| Field | Data type | Meaning |
|---|---|---|
| **Active connections** | Gauge | Currently active client connections; includes connections in Waiting state |
| **accepts** | Counter | Total client connections accepted since Nginx started |
| **handled** | Counter | Total connections handled |
| **requests** | Counter | Total client requests served |
| **Reading** | Gauge | Connections where Nginx is reading request headers |
| **Writing** | Gauge | Connections where Nginx is sending responses to clients |
| **Waiting** | Gauge | Idle keepalive connections waiting for the next request |

One keepalive connection can serve multiple requests; therefore, **requests** can be larger than **accepts**. With HTTP/2, one connection can carry multiple request streams; active connection count does not equal running request count.

If **accepts** grows faster than **handled** over the same interval, Nginx may have hit a resource limit such as `worker_connections` or file descriptor limits. This is a signal to investigate further, not proof of the cause on its own. Correlate error logs, OS limits, and node metrics.

### 3.3. What stub_status does not tell you

`stub_status` does not directly provide:

- p50, p95, or p99 latency.
- Status codes by route or virtual host.
- Request rate by individual location.
- Time to connect, receive headers, and receive responses from each upstream.
- Detailed state of each peer in an upstream group.
- Host CPU, RAM, disk I/O, or network.
- Business information or internal backend errors.

Do not deduce these metrics from active connections or total requests. Use access logs, application instrumentation, NGINX Plus API, or other exporters appropriate for the data source.

## 4. Deploying NGINX Prometheus Exporter

### 4.1. What does the exporter do?

NGINX Prometheus Exporter reads the Nginx status source and converts it into Prometheus-formatted metrics. For NGINX Open Source, the source is usually the `stub_status` endpoint. For NGINX Plus, the exporter can read the Monitoring API if the exporter version supports the corresponding API version.

The exporter typically opens a dedicated HTTP endpoint, commonly port **9113** by default, at path **/metrics**. Prometheus scrapes this endpoint; Prometheus does not need to read access log files directly or access Nginx management endpoints.

### 4.2. Running the exporter for stub_status

Example running the exporter on the same host as Nginx:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/stub_status \
  --web.listen-address=127.0.0.1:9113
~~~

Flag names can change between exporter versions. Check `--help` and documentation for the exact pinned binary/container version before deployment. The example above illustrates specifying the scrape source and exporter listen address.

Verify the metric endpoint:

~~~bash
curl -sS http://127.0.0.1:9113/metrics
~~~

Look for metrics related to connections and requests. This endpoint is data exposed by the exporter, not the raw `stub_status` page.

If the exporter runs in another container, do not use the exporter container's loopback to point to Nginx because **127.0.0.1** there refers to the exporter container itself. Use a DNS/service name or private address reachable from the exporter container; expose the status endpoint only on an internal network and restrict sources.

### 4.3. Running the exporter for NGINX Plus

For NGINX Plus, configure the read-only API first, then point the exporter's scrape URI to the appropriate API endpoint. Example invocation form:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8082/api \
  --web.listen-address=127.0.0.1:9113
~~~

This is an endpoint example; the exact API path and exporter flags must be confirmed for your running NGINX Plus API version and exporter release. Some releases require selecting a specific API version path or have specific compatibility rules. Check the exporter's documentation and API endpoint output before enabling scraping.

Do not expose the Plus API to public networks. Grant the exporter minimum read access, use a dedicated management network, or apply proper authentication when the two components reside on different hosts.

## 5. Configuring Prometheus to scrape the exporter

A basic Prometheus job:

~~~yaml
scrape_configs:
  - job_name: nginx
    scrape_interval: 15s
    static_configs:
      - targets:
          - 127.0.0.1:9113
        labels:
          environment: staging
          service: network-proxy-nginx
~~~

If Prometheus is on another machine, the target must be an address Prometheus can reach. Open the exporter port only to the monitoring network. Exporter `/metrics` can also reveal hostnames, topology, or system state; do not expose this endpoint casually.

After updating Prometheus configuration, check target status on the Targets page or query:

~~~promql
up{job="nginx"}
~~~

A value of **1** means the last scrape succeeded; **0** means Prometheus could not scrape the target. If the target is down, check the exporter process, network, firewall, `/metrics` URI, and Prometheus/exporter logs.

Scrape interval must balance granularity and cost. 15 seconds is a common practice example, not a mandatory value. For large environments or slowly changing metrics, a longer interval may be chosen; for fast incident observation, choose an appropriate interval while still monitoring scrape load.

## 6. Reading metrics and PromQL queries

### 6.1. Counters and gauges

Two common metric types:

- **Counter** only increases over time and can reset when the process restarts. Examples: total requests or total accepted connections.
- **Gauge** can increase or decrease. Examples: active, reading, writing, and waiting connections.

Do not manually subtract two counter readings in a system with restarts or missed scrapes. Use Prometheus functions such as **rate()** or **increase()** to handle counter resets and compute rates over a time window.

### 6.2. Selected metrics from the exporter

Basic metrics from the exporter for `stub_status` commonly have names like:

| Metric | Type | Meaning |
|---|---|---|
| **nginx_connections_accepted** | Counter | Total accepted connections |
| **nginx_connections_handled** | Counter | Total handled connections |
| **nginx_connections_active** | Gauge | Currently active connections |
| **nginx_connections_reading** | Gauge | Connections reading headers |
| **nginx_connections_writing** | Gauge | Connections sending responses |
| **nginx_connections_waiting** | Gauge | Idle keepalive connections waiting |
| **nginx_http_requests_total** | Counter | Total HTTP requests served |

Metric names may vary by exporter version or scrape source. Always inspect `/metrics` directly and check release notes before writing dashboards or alerts. Do not assume the Plus exporter and OSS exporter share the exact same metric set or labels.

### 6.3. Request rate

Calculate requests per second over a 5-minute window:

~~~promql
rate(nginx_http_requests_total[5m])
~~~

This is the overall instance request rate from the counter provided by the exporter. It does not distinguish routes, status codes, or business success. If you need request rates by endpoint/status, use properly labeled metrics from NGINX Plus, the application, or a carefully designed log pipeline.

### 6.4. Current connections

Number of active connections:

~~~promql
nginx_connections_active
~~~

Track keepalive waiting connections:

~~~promql
nginx_connections_waiting
~~~

Track the ratio of writing connections to total active connections (guarding against division by 0):

~~~promql
nginx_connections_writing
/
clamp_min(nginx_connections_active, 1)
~~~

`Active connections` includes `waiting`; do not add `active + reading + writing + waiting` because that double-counts. `Reading`, `writing`, and `waiting` are component states of active connections.

### 6.5. Accepted and handled connections

Accepted connections over 5 minutes:

~~~promql
increase(nginx_connections_accepted[5m])
~~~

Compare accepted and handled over the same interval:

~~~promql
increase(nginx_connections_accepted[5m])
-
increase(nginx_connections_handled[5m])
~~~

If a positive difference persists, inspect connection limits, `worker_connections`, file descriptors, and error logs. A single short sample or missed scrape is not enough to conclude the system hit a limit.

### 6.6. Checking the exporter and target

Prometheus provides the **up** metric for each target:

~~~promql
up{job="nginx"} == 0
~~~

This query finds targets with failed scrapes. Distinguish whether the exporter process is running from whether the exporter can read Nginx: Prometheus may scrape the exporter successfully while the exporter cannot connect to the Nginx source. Check the status metric exposed by your exporter release, exporter logs, and scrape timestamps to detect this case.

## 7. Supplementing metric sources beyond the Nginx exporter

### 7.1. Node Exporter for the host

Node Exporter collects OS metrics, typically including CPU, memory, filesystems, disk I/O, network, and kernel information. This source is necessary to know whether Nginx is constrained by machine resources.

For example, a steady request rate paired with rising CPU may relate to TLS, compression, logging, or backend workload. Rising active connections paired with saturated network throughput may suggest bandwidth limits. Correlate multiple metrics rather than looking at a single chart in isolation.

### 7.2. Containers and Kubernetes

If Nginx runs in a container, inspect both container and node metrics:

- Container CPU throttling and CPU usage.
- Memory working set, limits, and OOM events.
- Network RX/TX.
- Restart count and container state.
- Pod readiness, replicas, and scheduling if using Kubernetes.

cAdvisor or an equivalent metric source can provide container metrics; `kube-state-metrics` provides Kubernetes object state. The Nginx exporter does not replace these sources.

### 7.3. Application metrics and latency

To understand service quality, instrument backends with metrics per route or API group:

- Request totals by method, route template, and status class.
- Request duration histogram to calculate p50/p95/p99.
- Requests in flight.
- Queue depth, worker pool, connection pool.
- Errors and query durations for DB or dependencies.

Avoid using full URLs or user IDs as Prometheus labels because cardinality can explode rapidly. Use route templates such as `/users/{id}` instead of URIs containing specific IDs.

`stub_status` only has total requests and connection states; it does not provide latency histograms. The NGINX Plus API provides richer operational data, yet you should not assume it automatically provides every per-route percentile. When p95/p99 latency is needed, use application histograms, APM, or a log pipeline designed to build suitable histograms.

## 8. Securing status endpoints and exporters

Status endpoints, APIs, and `/metrics` can all reveal infrastructure details. Apply the principle of least privilege:

1. Listen only on loopback or a management/private network.
2. Restrict source addresses with `allow`/`deny` and firewall security groups.
3. Do not publish `stub_status` or NGINX Plus API ports to the Internet.
4. Keep the NGINX Plus API in read-only mode when used for an exporter.
5. Allow only Prometheus to access the exporter's `/metrics` endpoint.
6. If transporting metrics over untrusted networks, use TLS and appropriate authentication.
7. Do not put tokens, cookies, query strings, or personal data into labels.
8. Monitor access logs for monitoring endpoints and review permissions periodically.

Do not confuse an obscure endpoint path with access control. Protect via network isolation, allowlists, and authentication; a secret path is not a reliable security control.

## 9. Troubleshooting metric collection issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Exporter fails to start | Wrong flag or exporter version does not support flag | Check `--help`, version, and exporter logs |
| Exporter reports scrape error | Nginx not listening on declared URI/port, firewall, or access denied | `curl` the source endpoint directly from the exporter environment |
| stub_status returns 404 | Wrong location, URI, or request hits another virtual host | Check `server_name`, `listen`, and exact location |
| stub_status returns 403 | `allow`/`deny` does not permit the exporter address | Verify source address seen by Nginx and update allowlist |
| stub_status returns 500 or internal error | Missing module, bad configuration, or runtime error | Check `nginx -V`, `nginx -t`, and error log |
| Prometheus target down | Prometheus cannot reach exporter `/metrics` | Check Targets, DNS, route, firewall, and exporter listener |
| Target up but Nginx metrics do not update | Exporter fails to scrape Nginx or reads another endpoint | Inspect exporter logs, scrape status metric, and scrape URI |
| Metric names differ from dashboard | Different exporter version or API source | Inspect `/metrics`, pin version, and update dashboards/rules |
| Counter metrics drop to 0 | Nginx or exporter restarted, counter reset | Use `rate`/`increase` and correlate restart timestamps |
| Missing upstream metrics | Using `stub_status` or API/feature not enabled | Identify edition, scrape source, and API version |

### 9.1. Layered troubleshooting checklist

**Nginx layer:**

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
curl -i http://127.0.0.1:8081/stub_status
~~~

Confirm edition, module, valid configuration, and that the endpoint returns status. If using the NGINX Plus API, query the exact configured read-only API endpoint.

**Exporter layer:**

~~~bash
nginx-prometheus-exporter --version
curl -sS http://127.0.0.1:9113/metrics
~~~

Check version, `/metrics` endpoint, metric names, and latest scrape timestamps in Prometheus. If the exporter runs in a container, run `curl` from the exact network namespace or container network able to reach the Nginx source.

**Prometheus layer:**

- Open the Targets page and inspect job status.
- Check scrape errors and scrape duration.
- Run query `up{job="nginx"}`.
- Verify metric names appear in the query browser.
- Confirm labels and job name match dashboards.

Do not modify dashboards before confirming the exporter emits the right metrics. If a metric does not exist at the source, the dashboard cannot synthesize it.

## 10. Hands-on exercise: collecting Nginx OSS metrics with Prometheus

**Scenario:** An Nginx Open Source instance serves a website and reverse proxies to a backend. The operations team wants to track request rate, active connections, and exporter health.

**Steps:**

1. Check Nginx version and build flags; confirm `stub_status` module presence.
2. Create a `/stub_status` endpoint listening only on loopback or a dedicated monitoring network, restricting source access.
3. Run `curl` against the endpoint to verify `accepted`, `handled`, `requests`, `active`, `reading`, `writing`, and `waiting` data.
4. Install NGINX Prometheus Exporter at a pinned version; set scrape URI to `stub_status` and listen on a private address.
5. Access `/metrics`; confirm connections and requests metrics appear.
6. Add a scrape job in Prometheus with `environment` and `service` labels.
7. Verify the target is up and query `rate(nginx_http_requests_total[5m])`, `nginx_connections_active`, and `nginx_connections_waiting`.
8. Generate a controlled batch of test requests; observe changes in request rate and connection states.
9. Restart Nginx in the test environment to observe a counter reset; confirm dashboards using `rate`/`increase` do not produce erroneous results from resets.
10. Document `stub_status` limitations: no latency percentiles or per-upstream metrics. Propose suitable supplementary sources if dashboards require those metrics.

Example Nginx configuration:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Example running the exporter:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/stub_status \
  --web.listen-address=127.0.0.1:9113
~~~

Example Prometheus scrape job:

~~~yaml
scrape_configs:
  - job_name: nginx
    scrape_interval: 15s
    static_configs:
      - targets: ['127.0.0.1:9113']
~~~

**Completion criteria:**

- Identify the Nginx edition, version, and metric-providing module.
- Distinguish `stub_status` from the NGINX Plus Monitoring API.
- Exporter scrapes the right source and exposes `/metrics`.
- Prometheus scrapes the target successfully.
- Query request rate and connection gauges.
- Explain counter resets and the use of `rate`/`increase`.
- State metrics not provided by `stub_status` and required supplementary sources.
- Monitoring endpoints are not exposed beyond authorized scope.

## 11. Self-check questions

1. Which counters and gauges does `stub_status` provide?
2. Why does `Active connections` already include `Waiting` connections?
3. Why can `requests` exceed `accepts`?
4. What benefits does the NGINX Plus Monitoring API provide compared to `stub_status`?
5. Why is it necessary to record the Nginx version, API version, and exporter version?
6. How does the exporter's `/metrics` differ from the `stub_status` endpoint?
7. Why can't `stub_status` be used to compute per-route p95 latency?
8. When Prometheus reports a target is up yet metrics do not update, which layer must be checked?
9. Why must the NGINX Plus API and exporter endpoint be protected?
10. Which metric sources should be used to monitor CPU, RAM, and application p99 latency?

Effective Nginx metric collection starts by choosing the right data source for the running edition and version. `stub_status` provides a foundation for observing overall connections and requests in NGINX Open Source; the NGINX Plus API provides deeper statistics depending on release capabilities. The exporter turns data into Prometheus metrics, while node exporters and application instrumentation complete the picture of host resources and service quality. Always verify actual metrics, manage version compatibility, and secure monitoring endpoints before building dashboards or alerts.
