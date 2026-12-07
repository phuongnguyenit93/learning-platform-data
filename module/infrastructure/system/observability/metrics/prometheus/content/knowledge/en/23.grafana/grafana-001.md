# Connecting a Prometheus Data Source and Verifying Query Capability

## 1. Context and Objectives

An operations team already has Prometheus scraping the `checkout` application and wants to view metrics in Grafana. The browser can open `http://localhost:3000`, but the dashboard reports **No data**. This situation is not necessarily a Grafana bug: Prometheus may not have ingested metrics yet, the data may reside in a different environment, the PromQL may use the wrong labels, or Grafana may be unable to reach the backend.

This lesson belongs to the **Grafana** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects operational Prometheus knowledge (scraping, discovery, relabeling, time series metrics, PromQL, label design, recording/alerting rules, TSDB, cardinality, and performance) with configuring and testing a **Prometheus data source** in Grafana.

After this lesson, you will be able to:

1. Explain the Grafana → Prometheus HTTP API flow and the distinct responsibilities of the scraper, query engine, and dashboard.
2. Choose the correct URL to reach Prometheus from the **Grafana server**, not just from a laptop.
3. Add a data source via the UI and configure Name, URL, backend type, HTTP method, and scrape interval.
4. Use **Save & test**, Explore, PromQL, and Query inspector to distinguish healthy connectivity from actual data ingestion.
5. Read and troubleshoot DNS, `localhost`, auth, TLS, timeout, label mismatch, and No data errors.
6. Provision a Prometheus data source via YAML, keep a stable UID, and protect credentials.
7. Verify a real application metric and a time-series chart before sign-off.

### Acceptance Criteria

Three layers must **pass independently**:

| Layer | Test | Conclusion |
| --- | --- | --- |
| Connectivity | Grafana **Save & test** succeeds | Grafana can call the API using the current URL and credentials |
| Query engine | Explore runs `vector(1)` and returns value 1 | PromQL can be executed |
| Monitoring data | Explore shows `up` and checkout metrics | Prometheus has ingested the expected targets/metrics |

The **Save & test** button does not by itself prove that checkout metrics exist. Conversely, `up=0` is a **failed scrape sample**, completely different from a result with **no series**.

## 2. Prometheus–Grafana Architecture

~~~mermaid
flowchart LR
    A["Applications and exporters<br/>HTTP /metrics"] -->|"Scrape"| P["Prometheus<br/>TSDB + PromQL + API"]
    SD["Service Discovery<br/>Relabeling"] --> P
    P -->|"/api/v1/query<br/>/api/v1/query_range"| G["Grafana backend<br/>Prometheus data source"]
    G --> U["Browser<br/>Explore / Dashboards"]
    P --> R["Recording / Alerting rules"]
~~~

- **Prometheus** discovers targets, scrapes metrics, stores time series, and evaluates PromQL.
- **Grafana** stores data source configurations, dashboards, and users, and sends queries to Prometheus.
- **Explore** is used to directly inspect metric names, labels, and expression results.
- **Dashboard** is the visualization layer; it does not scrape applications on its own.
- **Recording/alerting rules** and Prometheus scraping are not created merely by adding a data source in Grafana.

In a typical deployment, the **Grafana backend** connects to Prometheus. Therefore, **the URL must be meaningful from the server/container/Pod running Grafana**. An address that a user can open in a browser is not necessarily reachable from that environment.

## 3. Pre-Configuration Checklist

Clarify the following:

- Is Grafana running on the same host as Prometheus, in Docker Compose, on Kubernetes, or on Grafana Cloud?
- Which host, DNS name, and port is Prometheus served on? The default port is usually 9090.
- Is there a reverse proxy or base path? Is the `/api/v1/query` API forwarded?
- Does the backend require Basic Auth, a bearer token, gateway-specific auth, a CA, or mTLS?
- Does the Grafana account have permission to create data sources? On current Grafana versions, this typically requires the **Organization administrator** role or equivalent permissions.
- Which targets does Prometheus currently have, and does the `up` metric exist?
- Is this Prometheus OSS or a compatible backend like Mimir/Thanos? Capability settings may differ.

Do not guess the `job` name from the service name in documentation; during scrape configuration, relabeling may have changed the labels.

### 3.1. URLs Used for Verification

~~~text
http://prometheus:9090/-/healthy
http://prometheus:9090/-/ready
http://prometheus:9090/api/v1/query
http://prometheus:9090/api/v1/query_range
http://prometheus:9090/api/v1/targets
~~~

In a Grafana data source, typically enter the **base URL**:

~~~text
http://prometheus:9090
~~~

Do not pre-fill `/api/v1/query?query=up` into the URL because Grafana automatically selects different HTTP API endpoints depending on the query type.

## 4. Choosing the Right Prometheus Server URL for Your Environment

| Where Grafana Runs | Where Prometheus Runs | Example URL in Grafana |
| --- | --- | --- |
| Process on the same host | That same host, port 9090 | `http://127.0.0.1:9090` |
| Docker Compose | Service `prometheus` on the same network | `http://prometheus:9090` |
| Docker container | Prometheus on the Docker host | `http://host.docker.internal:9090` if supported by the environment |
| Kubernetes | Service `prometheus-server`, namespace `monitoring` | `http://prometheus-server.monitoring.svc.cluster.local:9090` |
| Grafana on VM A | Prometheus on VM B | `http://prometheus.internal.example:9090` |
| Grafana Cloud | Prometheus inside a private network | A secure private connectivity path, possibly using PDC |
| Behind a TLS reverse proxy | API exposed at a public URL with auth | `https://metrics.example.com` or base path per proxy |

The names above are **examples** only; replace them with the actual Service, namespace, domain, and port.

### 4.1. The `localhost` Pitfall in Docker

Inside the Grafana container:

~~~text
localhost:3000 → Grafana inside that same container
localhost:9090 → port 9090 of the Grafana container itself
~~~

It does **not** automatically point to another Prometheus container. When two containers share a Compose network, use Docker DNS:

~~~text
http://prometheus:9090
~~~

If Prometheus runs on the host rather than in a container on the same network, `host.docker.internal` may be appropriate. However, on Linux this often requires host gateway/DNS configuration; do not assume that address always exists.

Port mapping `9090:9090` allows the host to reach the container; it **does not create** `localhost` DNS resolution between containers.

### 4.2. Kubernetes and Internal DNS

Example:

~~~text
http://prometheus-server.monitoring.svc.cluster.local:9090
~~~

Use this only if the Service is actually named `prometheus-server`, in namespace `monitoring`, with HTTP Service port 9090 and NetworkPolicy allowing access. If Grafana runs outside the cluster, `*.svc.cluster.local` DNS will generally not work.

If Prometheus uses a different Service such as `prometheus-operated` or `kube-prometheus-stack-prometheus`, you must use the **actual Service name**. Do not copy an example into production and conclude Prometheus is not running.

### 4.3. Grafana Cloud and Private Prometheus

Grafana Cloud is not inside a cluster's private network by default, so it cannot directly reach internal DNS or Prometheus `localhost`. You can use **Private data source connect (PDC)** if provisioned, or a connection path with TLS, authentication, and routing approved by your organization.

Do not expose the Prometheus API to the public Internet unprotected just to pass Save & test.

## 5. Checking Prometheus Before Creating the Data Source

### 5.1. Readiness

From a network location representative of the **Grafana backend**, try:

~~~bash
curl --fail --silent --show-error \
  'http://prometheus:9090/-/ready'
~~~

If there is a DNS/connection/timeout error, check the Service/route/firewall/network first; there is no need to touch PromQL yet.

A successful readiness check does not prove `/api/v1/query` is properly routed by the proxy or that credentials have query permission. You must test the actual HTTP API.

### 5.2. A Query Independent of Scraped Metrics

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
~~~

A typical response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1704067200, "1"]
      }
    ]
  }
}
~~~

The timestamp is **example data**; an actual result uses the current evaluation time. `vector(1)` creates a sample with value 1 directly in PromQL, so it only proves that **the API and query engine work**.

### 5.3. Checking Scrape Targets

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Meaning:

- `up=1`: target scrape succeeded at the corresponding measurement.
- `up=0`: target is known, but the scrape failed.
- No `up` series: there may be no targets, a wrong selector/backend, or stale data.

Next, check Prometheus **Status → Targets** and **Service Discovery** to see the actual `job/instance` labels and scrape error messages.

### 5.4. Why Testing from a Laptop Can Be Misleading

A `curl localhost:9090` command on your laptop may succeed via port forwarding, while the Grafana container still cannot resolve the Prometheus address.

You should test from:

- The VM running Grafana if Grafana is installed directly.
- A debug container on the same Docker network.
- A debug Pod in a namespace/policy matching Grafana in Kubernetes.
- The Grafana Cloud/PDC side if using Cloud.

A production Grafana container does not need to have `curl` preinstalled; use an authorized debug tool instead of modifying the running image.

## 6. Adding a Prometheus Data Source in the Grafana UI

Grafana includes the Prometheus plugin built in, so you usually **do not need to install an extra plugin**. According to the UI described in Grafana documentation:

1. Sign in with an account that has permission to manage data sources.
2. Select **Connections** in the sidebar.
3. Select **Add new connection**.
4. Search for `Prometheus` and select **Prometheus data source**.
5. Click **Add new data source**.
6. In the **Settings** tab, enter Name, URL, authentication, and key parameters.
7. Click **Save & test**.

Some versions use the path **Connections → Data sources → Add data source**. Menu name changes do not alter the configuration principles.

### 6.1. Naming and URL

Example:

~~~text
Name: Prometheus - Production
Prometheus server URL: http://prometheus:9090
Default: per organization convention
Prometheus type: Prometheus
~~~

- **Name:** display name shown in Explore/panels.
- **Default:** default source used in certain cases when creating a new query/panel.
- **Prometheus server URL:** the **base URL** reachable from Grafana.
- **Prometheus type:** the exact Prometheus-compatible backend in use, because metadata, exemplars, native histograms, and query optimizations may differ.
- **UID:** stable identifier; important when provisioning via YAML or referencing from dashboard JSON.

Clearly distinguish `Prometheus - Dev`, `Prometheus - Staging`, and `Prometheus - Production` to avoid viewing the wrong system.

### 6.2. HTTP Method

Grafana supports GET and POST. Current guidance generally **recommends POST** and uses it as the default. POST suits long PromQL queries because it avoids URL/query-string length limits.

If a gateway/WAF blocks POST to API endpoints, configure the network policy or deliberately choose GET; do not conclude PromQL is wrong solely from HTTP 405/403.

### 6.3. Scrape Interval in Grafana

If Prometheus has:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
~~~

you can set **Scrape interval / Time interval** in Grafana to `15s` so Grafana chooses an appropriate resolution and rate window.

This is a **Grafana query parameter**, not a configuration that instructs Prometheus to change its scrape interval. If jobs use different scrape intervals, per-panel Min step/settings may be needed.

### 6.4. Query Timeout

The timeout configuration must match the server/gateway. Too low a timeout causes long range queries to fail; too high a timeout lets heavy queries consume resources for a long time.

Do not immediately raise the timeout when a query is slow: first inspect the time range, series count, `step`, regex, histogram aggregation, and refresh interval.

### 6.5. Editor and Performance

- **Builder mode:** visual interface to pick metrics, labels, and operations.
- **Code mode:** write PromQL directly; well suited when learning `rate`, `sum by(...)`, and vector matching.
- **Disable metrics lookup:** can reduce metadata/autocomplete load on backends with huge series counts, but it is not the first step when basic queries return No data.

Whether using Builder or Code, always inspect the final expression in Query inspector when suspecting a wrong label or macro.

## 7. Authentication and TLS

### 7.1. No Authentication

In an internal lab, Prometheus may serve unauthenticated HTTP over a private network. In that case, Grafana only needs the appropriate URL.

Do not generalize a lab setup to production. Metrics can expose hostnames, paths, teams, or infrastructure metadata; network isolation and access policies are required.

### 7.2. Basic Authentication

If Prometheus sits behind a reverse proxy requiring Basic Auth:

- Enable **Basic authentication**.
- Provide the username/password in the appropriate auth fields.
- Use HTTPS on untrusted networks.
- Verify that the proxy permits the query endpoints.

HTTP 401 usually indicates missing or invalid credentials; HTTP 403 usually relates to authorization/policy. Both errors are distinct from `No data` caused by a selector.

### 7.3. TLS, CA, and mTLS

If the URL is:

~~~text
https://metrics.example.com
~~~

a CA certificate may be required to verify TLS, and a client cert/private key if the proxy requires mTLS.

Errors to distinguish:

- Hostname does not match certificate SAN.
- CA is not trusted.
- Intermediate certificate is missing.
- Certificate is expired.
- Gateway requires a client certificate, but Grafana does not have one.
- Proxy is forwarding requests to the wrong backend.

**Do not enable Skip TLS verify in production** just to make Save & test pass. Fix the trust chain and server name instead.

### 7.4. Bearer Token or Custom HTTP Header

Some gateways/backends require `Authorization: Bearer ...` or a tenant header. Grafana allows configuring custom HTTP headers and storing sensitive values in the secret/secure JSON data section.

Do not put tokens in URL query strings, dashboard variables, or label values. Do not commit real tokens in provisioning YAML.

### 7.5. Managed Backends and Tenant Permissions

Backends such as Mimir, Thanos, or cloud-managed services differ from Prometheus OSS in capabilities, queries, and auth. Select the right backend type and the auth flow supported by the provider; do not assume every compatible API uses the same username/password.

## 8. Save & Test: Understanding Exactly What Success Means

Click **Save & test** after entering settings. Grafana may display:

~~~text
Successfully queried the Prometheus API.
~~~

This confirms that Grafana successfully queried the API at the URL with the current configuration. It does **not** confirm that:

- Any `checkout` target is being scraped.
- Specific HTTP metrics exist.
- All panels use the right datasource UID.
- Historical data exists across the desired retention window.
- All PromQL expressions are valid.
- Heavy queries will not time out.
- Grafana Alerting is working.

Therefore, immediately after Save & test, run checks in **Explore**.

## 9. Verifying Query Capability with Explore

### 9.1. Checking `vector(1)`

1. Go to **Explore**.
2. Select the **Prometheus - Production** data source.
3. Choose **Code** in the query editor.
4. Enter:

~~~promql
vector(1)
~~~

5. Select **Instant** to view a single sample and run the query.

If you get the value 1, the query engine is working. If there is an error, revisit URL/auth/TLS or inspect the message in the inspector.

### 9.2. Checking the `up` Metric

~~~promql
up
~~~

Illustrative sample output:

~~~text
up{job="prometheus",instance="prometheus:9090"} 1
up{job="checkout",instance="checkout-a:8080"} 1
up{job="checkout",instance="checkout-b:8080"} 0
~~~

- `1`: scrape succeeded.
- `0`: scrape failed.
- No series: target does not exist in the instant selector, or the metric is missing/stale.

Turn on **Table** view to read labels and values. Do not treat an `up` chart with missing points as a target that was scraped successfully.

### 9.3. Checking a Specific Job

~~~promql
up{job="checkout"}
~~~

If empty while unfiltered `up` has series, check the real job name. The target may carry `job="spring-boot"` or namespace/service labels after relabeling.

Count target series:

~~~promql
count by(job) (up)
~~~

Count successfully scraped targets:

~~~promql
sum by(job) (up)
~~~

For the 0/1 `up` metric, the sum indicates how many series in the group were scraped successfully. It does not synthesize a 0 row for a job that has no series at all.

### 9.4. Failing Target vs. Vanished Target

~~~promql
up{job="checkout"} == 0
~~~

returns targets with `up=0`. However, if the entire job disappears from discovery, this expression may be empty. To know when **the entire job** has no series left:

~~~promql
absent(up{job="checkout"})
~~~

`absent(...)` cannot detect **individual missing Pods** while other Pods of the job still exist. Monitoring expected instances requires an inventory or desired-replicas metric.

### 9.5. Checking an Actual Application Metric

After `up`, try an application counter:

~~~promql
http_requests_total{job="checkout"}
~~~

When the metric exists, compute throughput:

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

The `$__rate_interval` macro is expanded only in **Grafana**; if running directly in the Prometheus Expression Browser or API, use a concrete duration such as `[5m]`.

In Spring Boot/Micrometer, an HTTP metric name might be `http_server_requests_seconds_count`. Always check `/actuator/prometheus` or your environment's Metrics browser before using example names.

## 10. Sample PromQL Queries to Prove End-to-End Data Flow

| Goal | Query | Valid Meaning |
| --- | --- | --- |
| Query engine | `vector(1)` | Numeric sample 1 |
| Targets | `up` | 0/1 series of scrape targets |
| Healthy targets by job | `sum by(job)(up)` | Count of successfully scraped targets |
| Request rate | `sum by(job)(rate(http_requests_total[$__rate_interval]))` | Requests/second |
| Resident memory | `process_resident_memory_bytes` | Bytes |
| Active TSDB head series | `prometheus_tsdb_head_series` | Count (when the metric is ingested) |

### 10.1. HTTP 5xx Ratio

~~~promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[$__rate_interval])
)
/
on(service)
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

This produces a ratio from 0 to 1 when matching data exists. If the source lacks `service` or `status` labels, update the selectors. If the 5xx counter has not created any series yet, the numerator may be empty; do not call an empty result 0% errors.

### 10.2. P95 Request Latency from a Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[$__rate_interval])
  )
)
~~~

Keep the `le` label for classic histograms; the result unit is **seconds**. If the application has not enabled HTTP duration buckets/histograms, the query can return No data even though Grafana and Prometheus are connected normally.

### 10.3. Native Histogram

When the source has appropriate native histogram samples:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[$__rate_interval])
  )
)
~~~

Do not use classic `le` for native histograms. Aggregations are reliable only when sample types and bucket schemas are compatible; queries may include info/warn annotations if some result groups are dropped.

### 10.4. Choosing the Right Grafana Unit

| PromQL Data | Recommended Display Unit |
| --- | --- |
| `up` | State 0/1 |
| `rate(http_requests_total[5m])` | Requests/sec |
| `histogram_quantile(...seconds...)` | Seconds (Grafana can format as ms) |
| `process_resident_memory_bytes` | Bytes |
| `prometheus_tsdb_head_series` | Count |
| HTTP error ratio 0–1 | Percent (0–1), or multiply by 100 and use Percent (0–100), never double-scale |

Do not treat a panel displaying many digits as proof that the source is configured correctly; verify metric units from instrumentation.

## 11. Instant, Range, and Rate Windows

### 11.1. Instant

A query such as:

~~~promql
up{job="checkout"}
~~~

in **Instant** mode fetches values at a single evaluation time. The corresponding HTTP API is `/api/v1/query`, suited for inspecting current state or a Stat panel.

### 11.2. Range

In **Range** mode, Grafana calls the corresponding `/api/v1/query_range` endpoint with:

~~~text
query=<PromQL>
start=<start>
end=<end>
step=<duration>
~~~

Prometheus evaluates the same expression at timestamps:

~~~text
start, start+step, start+2×step, ... <= end
~~~

The result is a time series matrix. Prometheus does not simply "return every scraped sample" without going through the engine.

### 11.3. Three Time Intervals You Must Distinguish

Example:

~~~promql
rate(http_requests_total[5m])
~~~

with:

~~~text
Prometheus scrape interval = 15s
Grafana query step         = 60s
PromQL rate window         = 5m
~~~

- **Scrape interval**: collects metrics every 15 seconds.
- **Query step**: evaluates the expression once every 60 seconds across the graph.
- **Rate window**: at each point, takes counter samples within a five-minute lookback window.

`rate` returns **units/second** regardless of whether the step is 15s or 60s.

### 11.4. `$__interval` and `$__rate_interval`

`$__interval` generally relates to resolution based on the panel time range and point count. `$__rate_interval` is designed for `rate()/increase()` so the window has enough samples based on the interval and scrape settings.

Do not replace `$__rate_interval` with `$__interval` when scraping is infrequent: too short a window may lack two counter samples, making `rate` empty.

### 11.5. Query Inspector Shows What Macros Expanded To

A dashboard may contain:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

but an actual run may expand it to:

~~~promql
sum(rate(http_requests_total[1m]))
~~~

In that case, check the scrape interval and Min step. When reporting a bug, record the **PromQL rendered by Grafana**, not only the original macro template.

## 12. Query Inspector: Pinpointing Where an Error Occurs

Open **Query inspector** in Explore or the panel editor. Information areas may include **Query**, **Data**, **JSON**, and **Stats** depending on the version.

### 12.1. Query

Check:

- Data source name/UID being used.
- Final PromQL after expanding dashboard variables/macros.
- Instant vs. Range.
- Time range and query step.
- HTTP error or timeout message.

For example, a panel contains:

~~~promql
up{job="$job"}
~~~

If the `$job` variable changes to `unknown`, the final query may be:

~~~promql
up{job="unknown"}
~~~

Every Save & test check can PASS, yet this panel shows No data. Fix the variable/value, not the URL.

### 12.2. Data / JSON

An illustrative Prometheus matrix response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "checkout"},
        "values": [
          [1704067200, "12.5"],
          [1704067260, "14.1"]
        ]
      }
    ]
  }
}
~~~

The timestamps are example data on 2024-01-01 UTC. Prometheus HTTP API values like `"12.5"` are **JSON strings**, which Grafana typically converts into data frames for visualization.

If raw data has series but the panel is still empty, check **transforms, field selection, format, overrides, and panel visualization**. If raw data is empty, return to selectors, time range, ingestion, and staleness.

### 12.3. Stats

Stats shows query duration, response size, and other metrics supported by your version. A data source test may be fast while a heavy dashboard still times out; those are two different checks.

### 12.4. Comparing Directly Against the Prometheus API

If Grafana inspector sends:

~~~promql
sum by(job)(rate(http_requests_total{job="checkout"}[5m]))
~~~

call directly:

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout"}[5m]))'
~~~

Compare **the same evaluation time, backend, labels, and time range**. If Prometheus has data but Grafana does not, suspect the wrong data source, variables, auth/tenant, or query mode.

## 13. Provisioning Data Sources via YAML

In IaC environments, Grafana can be configured with YAML typically placed at:

~~~text
/etc/grafana/provisioning/datasources/
~~~

Example `prometheus.yaml`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus - Production
    uid: prometheus-prod
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
      prometheusType: Prometheus
      timeInterval: 15s
~~~

| Field | Role |
| --- | --- |
| `apiVersion` | Provisioning schema |
| `name` | Display name |
| `uid` | Stable identifier for dashboards/references |
| `type: prometheus` | Selects the Prometheus plugin |
| `access: proxy` | Uses the Grafana backend as a proxy |
| `url` | Base URL as seen from the Grafana server |
| `isDefault` | Marks as default data source |
| `editable: false` | Restricts editing via the UI |
| `httpMethod: POST` | HTTP method |
| `prometheusType: Prometheus` | Backend kind |
| `timeInterval: 15s` | Scrape/query interval used in Grafana |

This is **illustrative content** and must not be written into the repo outside the assigned lesson file.

### 13.1. Why UID Matters

If dashboard JSON references UID `prometheus-prod`, recreating Grafana from YAML with the same UID ensures dashboards point to the right source. Never reuse the same UID for two different sources within the same Grafana organization.

You can split them as:

~~~text
prometheus-dev
prometheus-staging
prometheus-prod
~~~

### 13.2. Provisioned Data Sources Cannot Necessarily Be Edited in the UI

With `editable: false` or a provisioning-managed data source, the UI may lock editing. Edit the YAML/IaC source and reload/redeploy appropriately instead of trying to edit a value that will be overwritten on restart.

If the data source does not appear, check the provisioning path, file read permissions, YAML syntax, and Grafana server logs.

### 13.3. Protecting Secrets

Never commit real passwords in provisioning files. An illustrative Basic Auth configuration:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus - Secure
    uid: prometheus-secure
    type: prometheus
    access: proxy
    url: https://metrics.example.com
    basicAuth: true
    basicAuthUser: grafana-reader
    secureJsonData:
      basicAuthPassword: REPLACE_WITH_SECRET
    jsonData:
      httpMethod: POST
~~~

`REPLACE_WITH_SECRET` is only a placeholder; **do not use it in real systems**. Inject credentials from secret management and protect files, runtime environments, logs, and backups.

If the gateway uses a bearer header, Grafana provisioning can use:

~~~yaml
jsonData:
  httpHeaderName1: Authorization
secureJsonData:
  httpHeaderValue1: "Bearer REPLACE_WITH_SECRET"
~~~

Do not enable OAuth identity forwarding indiscriminately if it overwrites the intended Authorization header.

## 14. Security and Access Control

Two distinct layers:

1. **Grafana RBAC**: who can create, use, or edit data sources and dashboards.
2. **Prometheus/gateway auth**: which endpoints Grafana can call and with what credentials/tenant.

A single Prometheus instance does not necessarily provide label-level tenant isolation like multi-tenant metrics systems. Use a backend/gateway with proper authorization when teams have data of different sensitivity levels.

At a minimum:

- Do not expose an unauthenticated Prometheus HTTP API to the Internet.
- Use TLS over untrusted networks.
- Verify CA/server certificates and mTLS when required.
- Restrict egress/network policies to required endpoints.
- Do not log tokens or place them in labels, URLs, or dashboard variables.
- Configure Grafana permission groups following least privilege.
- If Grafana Cloud connects to private sources, use PDC or an approved protected tunnel.

## 15. Troubleshooting Network and HTTP Connectivity

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `connection refused` | Host/port not listening | Check server, Service, container port |
| `no such host` | DNS does not resolve from Grafana backend | Check Docker network or K8s DNS |
| `i/o timeout` | Firewall, network policy, bad route, or hung backend | Test from the Grafana server's network location |
| `401 Unauthorized` | Missing/invalid credentials | Check auth fields/headers |
| `403 Forbidden` | Backend/gateway denies permission | Check policy/tenant |
| `404 Not Found` | Wrong base URL or proxy path rewrite | Test `/api/v1/query` from base URL |
| `502/503` | Proxy/upstream/query engine error | Check logs and readiness |
| `context deadline exceeded` | Network/query timeout | Isolate URL, shrink range/series, and check timeout |
| `x509 unknown authority` | Grafana does not trust the CA | Provide a valid CA |
| TLS hostname mismatch | Certificate SAN/hostname does not match | Use the matching hostname and certificate |
| Save & test PASS but Explore No data | Wrong job/metric/time range | Run `vector(1)` → `up` → real metric |
| Grafana Cloud cannot reach private DNS | No private connectivity | Use PDC or a protected access path |
| POST fails while GET works | Gateway policy blocks method | Configure proxy or consider GET |
| Data source cannot be edited | Managed by provisioning / `editable: false` | Edit the source config and reload |

### 15.1. URL Isolation Procedure

1. Read the URL that the data source is using.
2. Check DNS from the **Grafana environment**.
3. Check port reachability and readiness.
4. Call `/api/v1/query?query=vector(1)` using the corresponding URL/auth.
5. Check HTTP status code and response body.
6. If a reverse proxy uses a path prefix, verify the rewrite is exact.
7. Only after HTTP works, move on to PromQL/ingestion analysis.

### 15.2. When Grafana Save & Test PASSES but Panels Are Empty

1. In Explore, select the right source and run `vector(1)`.
2. Run unfiltered `up`.
3. Inspect the actual `job/instance/service/cluster` labels.
4. Select a recent time range that contains data.
5. Run the raw metric before using `rate`/aggregation.
6. For histograms, inspect `_bucket` and `le`.
7. Open the panel's Query inspector to view variable expansion, mode, and step.
8. If the raw response has data, check transformations/field selection.
9. If the data source actually points to staging, fix the UID/selection.
10. Do not turn No data into 0 to hide scrape issues.

### 15.3. When `vector(1)` PASSES but `up` Is Empty

This indicates the query engine is working. Check:

- Does Prometheus have scrape jobs configured?
- Are targets present in Service Discovery?
- Were labels relabeled/dropped?
- Is data stale or past retention?
- Are you querying a different Prometheus than expected?
- Does the data source/backend have a tenant restriction?

Do not conclude Grafana itself lost connectivity just because `up` is empty.

## 16. Dashboard Variables and Differences Between Actual vs. Editor Queries

Grafana dashboards may use `$cluster`, `$namespace`, `$job`, and `$instance`.

Example:

~~~promql
up{job="$job"}
~~~

If `$job` resolves to `does-not-exist`, the PromQL remains valid but returns an empty vector.

Some variables support multiple values and All; the `=~` matcher may be needed depending on how Grafana escapes values:

~~~promql
up{job=~"$job"}
~~~

Do not replace every `=` with `=~` indiscriminately: overly broad regexes can match thousands of series. Check **Query inspector** to see the final selector sent.

### 16.1. Data Source Variable

A panel may use a data source variable currently selecting **Prometheus - Staging** even though the operator just passed Save & test on **Prometheus - Production**.

Check the source UID/name in the panel editor and inspector, especially after importing dashboard JSON or changing UIDs during a redeploy.

### 16.2. Time Range and Min Step

If a panel views Last 6 hours while you run an instant query at the current time to compare, results can differ. For range queries, Grafana may also align start/end to step; inspect the actual request.

Too large a Min step can miss short-lived changes; too small a Min step can make queries heavy without adding raw scrape samples.

## 17. Performance: Healthy Connectivity Does Not Guarantee a Good Dashboard

### 17.1. Estimating Data Points

A 24-hour window with `step=1m`:

~~~text
N = floor(86400 / 60) + 1 = 1441 points per series
~~~

With 200 fully populated series:

~~~text
200 × 1441 ≈ 288,200 points
~~~

The returned payload alone is substantial. If 20 panels run similar queries, Prometheus and Grafana can face heavy load.

### 17.2. Choosing Step and Rate Window

- Increase step appropriately when plotting long history or narrow panels.
- Do not assume `step=5m` automatically equals the max/avg within each 5-minute block.
- If you want gauge peaks in a window, use an expression like `max_over_time(metric[5m])`.
- For counters, use a rate window with enough samples; `$__rate_interval` is usually appropriate in Grafana.

### 17.3. Cardinality Is Not Fixed by Increasing Step

If `uri` contains IDs like `/orders/12345`, the series count grows with traffic. The query:

~~~promql
rate(http_requests_total[5m])
~~~

can return unbounded series. Increasing step reduces **result data points**, not **ingested series**.

Normalize labels at the source, such as `uri="/orders/{orderId}"`, exclude `request_id` or `user_id` from metrics, and aggregate by bounded service/route dimensions.

### 17.4. Recording Rules

Repeated queries such as:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

can be materialized in a recording rule if used frequently, provided semantics are verified and output cardinality is acceptable. Recording rules create **additional series**; they do not automatically erase the TSDB cost of raw metrics.

### 17.5. Query Inspector as Tuning Evidence

Record:

~~~text
Final PromQL:
Time range:
Step:
Datasource UID:
Number of series:
Query duration:
Warnings / errors:
~~~

Optimize one factor at a time in a controlled way. Do not raise timeouts and refresh rates just to mask an expression with excessive cardinality.

## 18. End-to-End Acceptance Runbook

### Step 1 — Diagram the Connection Path

~~~text
Grafana deployment
  └── URL / DNS / firewall / TLS / auth
       └── Prometheus HTTP API
            └── scrape jobs + targets + TSDB
~~~

Record the URL from the **Grafana backend**, not from the browser.

### Step 2 — Check HTTP

~~~bash
curl --fail --silent --show-error \
  'http://prometheus:9090/-/ready'
~~~

If unreachable, fix network/DNS/auth/TLS first.

### Step 3 — Check the Query Engine

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
~~~

If it errors, inspect the HTTP status/body and API permissions.

### Step 4 — Add Data Source + Save & Test

Set the proper Name/URL/backend type, HTTP method, scrape interval, and authentication. Click Save & test and record the exact message.

### Step 5 — Explore Across Three Levels

~~~promql
vector(1)
~~~

~~~promql
up
~~~

~~~promql
up{job="checkout"}
~~~

Record labels/values and distinguish `up=0` from No data.

### Step 6 — Business Query

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

If the raw counter is missing, inspect the exporter and scraping first.

### Step 7 — Query Inspector

Record the data source, final PromQL, start/end/step, and series count. If the panel and Explore differ, compare time range, variables, and transforms.

### Step 8 — Check Production Readiness

Verify credentials/secrets, TLS, Grafana RBAC, private URLs, stable UID, query cost, intervals, and runbook. Consider the task complete only when **connectivity + query + real service metrics** all pass.

## 19. Practice Exercises with Answers

### Exercise 1 — Docker `localhost`

Grafana and Prometheus run in two containers on the same Compose network; the Prometheus service is named `prometheus`. What is the correct URL?

**Answer:** `http://prometheus:9090`. Inside the Grafana container, `localhost:9090` points only to that container itself.

### Exercise 2 — Save & Test and Scraping

Save & test PASSES, `vector(1)` returns 1, but `up` is empty. Is `checkout` scraping proven?

**Answer:** No. Connectivity and the query engine work, so check Prometheus scrape configuration, targets, and labels.

### Exercise 3 — `up=0` vs. No Data

What does a `up{job="checkout",instance="a"} 0` series mean compared to having no series?

**Answer:** `0` means the target is known, but the scrape failed; a missing series may mean the target is no longer in discovery, the metric is stale, or the selector is wrong.

### Exercise 4 — Kubernetes URL

Service name `prometheus-server`, namespace `monitoring`, port 9090. Sample URL?

**Answer:** `http://prometheus-server.monitoring.svc.cluster.local:9090` if the Service and corresponding network policy match.

### Exercise 5 — Base URL

A user enters `http://prometheus:9090/api/v1/query?query=up` into Prometheus server URL. How should it be fixed?

**Answer:** Enter the base URL `http://prometheus:9090`. Grafana automatically calls the required API endpoints.

### Exercise 6 — Query Engine

Why can `vector(1)` succeed even without any exporter?

**Answer:** It generates a sample in PromQL rather than reading scraped metrics.

### Exercise 7 — Request Throughput

Write a requests/s query by service for the `http_requests_total` counter in Grafana.

**Answer:**

~~~promql
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

The actual metric must have a `service` label. When running directly in Prometheus, replace the macro with a concrete duration like `[5m]`.

### Exercise 8 — Empty Chart Due to Variable

Explore query `up{job="checkout"}` has data, while panel query `up{job="$job"}` is empty. What to check?

**Answer:** Use Query inspector to see the actual value substituted for `$job`, the datasource UID, and the time range; the variable may point to another job.

### Exercise 9 — Scrape Interval and Step

Prometheus scrapes every 15s, and the Grafana query step is 1m. Does that slow Prometheus down to scraping every 1m?

**Answer:** No. Step controls the range query evaluation timestamps; `scrape_interval` remains 15s.

### Exercise 10 — Empty P95

`up` has data, but `histogram_quantile(...)` is empty. Is this a Grafana network error?

**Answer:** Not necessarily. Check histogram buckets, metric name, labels, rate window, and actual request data.

### Exercise 11 — TLS

Grafana reports `x509 unknown authority`. Should you enable Skip TLS verify to fix production?

**Answer:** No. Install the CA chain and verify the certificate/server name.

### Exercise 12 — Provisioned Data Source

The UI does not allow editing the URL because `editable: false`. Where should you make the change?

**Answer:** Edit the source YAML/IaC, then reload/redeploy Grafana using the supported mechanism.

### Exercise 13 — UID

Why declare `uid: prometheus-prod` in provisioning?

**Answer:** To keep a stable identifier for dashboards, panels, and configuration management across redeploys.

### Exercise 14 — Grafana Cloud

Grafana Cloud cannot reach internal K8s Service DNS. Should you open Prometheus port 9090 publicly?

**Answer:** No. Use PDC or a private connection with auth/TLS per organizational policy.

### Exercise 15 — Cardinality

An HTTP metric with a `request_id` label creates huge series counts. Does increasing step to 5m reduce ingest cardinality?

**Answer:** No. It only reduces query/output points; labels must be fixed at instrumentation/exporter level.

### Exercise 16 — Ratio Label Mismatch

The numerator and denominator metrics of an error ratio use different `job` labels. Why might the query be empty?

**Answer:** Vector matching cannot find matching pairs. Align the grouping/aggregation keys to the actual service/job.

### Exercise 17 — HTTP 401

Save & test reports 401. Is the error in scraping or data source authentication?

**Answer:** Usually Grafana is not authenticating properly to the backend/gateway API. Check credentials and headers first; application scraping is a separate layer.

### Exercise 18 — Panel Shows No Data Despite Series in Response

Query inspector shows data frames, yet the panel still shows No data. What should you inspect?

**Answer:** Check the visualization type, field selection, transforms, overrides, and query format rather than assuming a network failure.

## 20. Acceptance Checklist

- [ ] Identify exact deployment locations of Grafana and Prometheus.
- [ ] Choose a base URL reachable from the Grafana backend.
- [ ] Avoid `localhost` in the wrong Docker network namespace.
- [ ] Verify K8s Service DNS/port/policy if applicable.
- [ ] Test `/-/ready` and `/api/v1/query` from the appropriate environment.
- [ ] Confirm permission to create/edit data sources in Grafana.
- [ ] Select the right plugin and Prometheus-compatible backend type.
- [ ] Use a Name that distinguishes environments and a stable UID.
- [ ] Choose GET/POST HTTP method matching proxy rules and query length.
- [ ] Align Grafana's Scrape interval with Prometheus configuration.
- [ ] Understand that Grafana settings do not alter actual Prometheus scraping.
- [ ] Configure credentials/auth/TLS/CA securely and accurately.
- [ ] Never skip TLS verification in production.
- [ ] Run Save & test successfully and record the confirmation message.
- [ ] Verify Explore `vector(1)` returns 1.
- [ ] Verify Explore `up` returns targets with actual labels.
- [ ] Verify `up{job="checkout"}` or the corresponding real job.
- [ ] Distinguish `up=0` from missing series.
- [ ] Inspect raw application metrics before using rate/aggregation.
- [ ] Use `$__rate_interval` in the proper Grafana context.
- [ ] Distinguish query step, scrape interval, and PromQL range window.
- [ ] Use Query inspector when hitting No data or wrong labels/variables.
- [ ] Select the right time range, unit, and visualization.
- [ ] Do not turn No data into 0 to mask scrape failures.
- [ ] If provisioning via YAML, verify file path, UID, and secret policy.
- [ ] Bound time range, series count, query cost, and refresh rate.
- [ ] Reduce high-cardinality dynamic labels at the source.
- [ ] When Grafana Cloud uses private sources, use a protected access path.
- [ ] Verify real query capability, not just the Save & test button.
- [ ] Maintain a runbook for DNS/auth/TLS/PromQL/ingestion.
- [ ] Confirm data source reliability before using it in production dashboards/alerts.

**Remember:** Adding Prometheus to Grafana configures **the query path from the Grafana backend to the Prometheus HTTP API**, not scrape configuration. **Save & test** verifies API connectivity; **Explore with `vector(1)`, `up`, and a real application metric** verifies the query engine and data. When seeing No data, isolate connectivity, access permissions, labels/PromQL, time range, and ingestion status before changing anything.

## References

- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
- [Grafana — Prometheus query editor and Query inspector](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Troubleshoot Prometheus data source issues](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Provision Grafana/data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — PromQL basics and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
