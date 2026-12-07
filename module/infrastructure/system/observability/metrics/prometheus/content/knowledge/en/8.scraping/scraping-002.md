# Configuring Target Address, Scheme, metrics_path, and Query Parameters

Prometheus collects metrics using a **pull** model: on each scrape, Prometheus actively sends an HTTP request to an endpoint, reads the response, processes labels, and writes samples to the TSDB. Therefore, configuring the **exact URL to reach** is a fundamental step before optimizing service discovery, relabeling, PromQL, recording/alerting rules, or Grafana dashboards.

In the **Scraping** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson focuses on the four components that build a scrape URL: **target address**, **scheme** (`http` or `https`), **`metrics_path`**, and **`params` (query parameters)**. It also explains how to modify them via relabeling, test with `curl`/`promtool`, and diagnose errors when Prometheus fails to collect metrics.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Decompose a scrape URL into `scheme://host:port/path?query` and map each part into `scrape_configs`.
2. Create configurations for the default `/metrics` endpoint, non-default paths (such as `/actuator/prometheus`), and HTTPS/TLS endpoints.
3. Use `params` to send query parameters, understand URL encoding, multiple values for the same key, and the difference between a query parameter and a metric label.
4. Override address, scheme, path, and parameters per target using the internal labels `__address__`, `__scheme__`, `__metrics_path__`, and `__param_<name>` in `relabel_configs`.
5. Properly explain multi-target exporters, especially the Blackbox Exporter pattern using `/probe?module=...&target=...`.
6. Verify the actual URL and scrape status, and distinguish errors in path, protocol, certificates, authentication, invalid metrics responses, and disappeared targets.

## 2. How Does a Scrape Construct Its URL?

An illustrative URL:

```text
https://metrics.internal.example:9443/actuator/prometheus?format=prometheus
└─┬─┘ └─────────────┬─────────────┘└───────┬──────────┘ └───────┬───────┘
scheme           host:port               metrics_path          params
```

In `prometheus.yml`, the same idea is configured as:

```yaml
scrape_configs:
  - job_name: backend_metrics
    scheme: https
    metrics_path: /actuator/prometheus
    params:
      format: [prometheus]
    static_configs:
      - targets:
          - metrics.internal.example:9443
```

**Important assumption:** the example endpoint actually supports the query parameter `format=prometheus`. If it does not, **omit `params` completely**; many applications (including most `/actuator/prometheus` endpoints) do not need this parameter. Do not add query parameters just because the configuration supports them.

```mermaid
flowchart LR
    SD["Targets from static_configs<br/>or service discovery"] --> RL["Target relabeling"]
    SC["Job: scheme,<br/>metrics_path, params"] --> RL
    RL --> URL["Final scrape URL"]
    URL -->|"HTTP GET"| EXP["Application / exporter"]
    EXP -->|"Exposition metrics"| ING["Parse + metric relabel<br/>ingest into TSDB"]
    ING --> API["PromQL / Rules / Grafana"]
```

A typical scrape URL has the form:

```text
<scheme>://<host>:<port><metrics_path>?<query_parameters>
```

If omitted, `scheme` defaults to `http` and `metrics_path` defaults to `/metrics`. `params` is optional; when there are no query parameters, the URL does not need a `?`. **The `host:port` address comes from the target after target relabeling**, not from `job_name` or the `instance` label value.

## 3. Configuring the Target Address

### 3.1. `static_configs.targets` Is an Address Reachable by Prometheus

A simple scrape job:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: payments_api
    static_configs:
      - targets:
          - payments-01.internal:8080
          - payments-02.internal:8080
        labels:
          environment: lab
          service: payments
```

Prometheus will attempt to scrape:

```text
http://payments-01.internal:8080/metrics
http://payments-02.internal:8080/metrics
```

The values above are illustrative hostnames only. They must resolve via DNS and be reachable **from where the Prometheus process runs**; being reachable from an operator's laptop is not sufficient to prove Prometheus can reach them.

| Component | Example | Role |
|---|---|---|
| `job_name` | `payments_api` | Scrape configuration group; normally becomes the `job` label |
| `targets` | `payments-01.internal:8080` | Hostname/IP and port for each endpoint, without the `/metrics` path |
| `static_configs.labels` | `environment: lab` | Labels added to series collected from targets in the group |
| `instance` | `payments-01.internal:8080` | Target identifier label, by default taken from `__address__` after relabeling if not already set |

**Do not specify a full URL directly in `targets` for a normal HTTP scrape job.** The following example is semantically wrong:

```yaml
# WRONG: this is not how a normal HTTP target is declared.
static_configs:
  - targets: ["https://payments-01.internal:8443/metrics"]
```

Instead, use `targets: ["payments-01.internal:8443"]`, `scheme: https`, and `metrics_path: /metrics`. An **intentional exception** is a multi-target exporter: the initial target list may contain the URL to probe, and then `relabel_configs` moves that URL into a query parameter and **overwrites `__address__` with the exporter's address** before scraping.

### 3.2. Common Address Mistakes

- **`localhost`/`127.0.0.1`:** only points to **Prometheus's own host/container/network namespace**. If Prometheus runs inside a container, `127.0.0.1:8080` does not automatically point to an application running on the host or in another container.
- **Missing or wrong port:** use the port the service actually listens on; HTTP commonly uses 80 and HTTPS commonly uses 443, whereas exporters often use dedicated ports such as `9100`, `9115`, or `8080`.
- **Using static Pod IPs:** addresses can change when Kubernetes reschedules Pods; in dynamic environments, use Kubernetes SD/file SD and relabeling instead of manually maintained IP lists.
- **Confusing the Prometheus query address with the exporter address:** Prometheus's HTTP API on port 9090 does not inherently replace an application's `/metrics`.
- **Duplicate endpoints:** scraping the same target under multiple jobs can generate semantically duplicate data, increase cardinality, or cause double-counting in queries if labels are not filtered.

For IPv6, the URL requires square brackets around the address, such as `[2001:db8::10]:9100`. Whether the endpoint actually listens on IPv6 and firewalls allow the connection is a separate requirement.

## 4. `scheme`: Choosing HTTP or HTTPS

`scheme` determines the protocol of the **Prometheus → target** connection:

```yaml
scrape_configs:
  - job_name: app_http
    scheme: http
    static_configs:
      - targets: ["app-http:8080"]

  - job_name: app_https
    scheme: https
    static_configs:
      - targets: ["metrics-secure.internal:9443"]
```

`scheme` only accepts `http` or `https`. Setting `scheme: https` does not suddenly make an HTTP endpoint support TLS; the application or reverse proxy on the target **must actually serve HTTPS**. Conversely, using HTTP to scrape a TLS-only port will cause a protocol error.

### 4.1. HTTPS with an Internal CA

For HTTPS using an enterprise CA, for example:

```yaml
scrape_configs:
  - job_name: app_secure
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: metrics-secure.internal
    static_configs:
      - targets:
          - metrics-secure.internal:9443
```

The CA file must be readable by the Prometheus process; the hostname/SNI and the **SAN in the certificate** must match the host the client verifies. `tls_config.server_name` is an optional setting that specifies the name to verify when required; if scraping multiple different hostnames in one job, do not set a single fixed `server_name` without verifying all targets.

In production, **do not fix TLS errors by enabling `insecure_skip_verify: true` by default**. Fix the CA chain, hostname, expiration date, reverse proxy configuration, or server certificate instead.

### 4.2. Authenticated Endpoints

An example when the server uses Basic Auth:

```yaml
scrape_configs:
  - job_name: app_auth
    scheme: https
    static_configs:
      - targets: ["metrics-auth.internal:9443"]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/metrics-reader.password
```

Only use the auth type that the **endpoint actually supports**. Prometheus also provides `authorization`, OAuth2, and TLS client certificate configurations depending on the case. Store secrets in files with appropriate permissions; never put tokens or passwords in `params` because query strings can appear in logs, proxies, traces, or displayed URLs.

## 5. `metrics_path`: Selecting the Right HTTP Resource

Prometheus calls `/metrics` by default, but frameworks and exporters may use a different path:

| Endpoint type | Common path | Notes |
|---|---|---|
| Standard instrumented app / exporter | `/metrics` | Common path, Prometheus default |
| Spring Boot app with Actuator Prometheus enabled | `/actuator/prometheus` | Only works when the actuator dependency and endpoint exposure are configured |
| Blackbox Exporter to run a probe | `/probe` | Requires parameters such as `module` and `target` |
| Prometheus federation | `/federate` | Requires one or more `match[]` selectors to choose series |
| Custom exporter | `/custom/metrics` | Only use if the exporter actually serves this path |

Example separating jobs by metrics path:

```yaml
scrape_configs:
  - job_name: api_plain
    metrics_path: /metrics
    static_configs:
      - targets: ["api-plain:8080"]

  - job_name: api_spring
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["api-spring:8080"]
```

When an application sits behind an ingress or reverse proxy with a path prefix such as `/internal`, verify **what path Prometheus actually sees**; do not infer it from the application's internal route. For instance, if the proxy only forwards `/internal/metrics`, Prometheus must configure that external path.

**Distinguish path from query:** `metrics_path` is the URL path portion, such as `/actuator/prometheus`; queries like `?module=http_2xx` belong in `params`. Do not embed `?foo=bar` inside `metrics_path` as a workaround for declaring params.

For HTTP responses, status 200 only confirms there is an HTTP response; the body must also be in an exposition format Prometheus accepts. An HTML error page returned by a proxy with HTTP 200 will still fail the scrape during parsing.

## 6. `params`: HTTP Query Parameters

`params` is a map from **parameter name** to a **list of string values**:

```yaml
scrape_configs:
  - job_name: exporter_query
    metrics_path: /custom/metrics
    params:
      scope: ["cluster-a"]
      format: ["prometheus"]
    static_configs:
      - targets: ["query-exporter:8080"]
```

If the exporter supports these two parameters, the scrape URL looks like:

```text
http://query-exporter:8080/custom/metrics?scope=cluster-a&format=prometheus
```

**The order of query parameters is not something to rely on**; `format=prometheus&scope=cluster-a` carries the same meaning. `params` only modifies the **HTTP request**; it does not automatically create a label `scope="cluster-a"` in the time series. To have a label in the data, the instrumentation/exporter must emit that label or target labels must be configured where appropriate.

### 6.1. Multiple Values for the Same Key

Federation is a clear use case for multi-valued query parameters:

```yaml
scrape_configs:
  - job_name: upstream_federation
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{job="node"}'
        - '{__name__=~"checkout_.*"}'
    static_configs:
      - targets: ["regional-prometheus:9090"]
```

The request can carry **two parameters with the same name** `match[]`:

```text
GET /federate?match%5B%5D=%7Bjob%3D%22node%22%7D&match%5B%5D=%7B__name__%3D~%22checkout_.%2A%22%7D
```

This is an illustrative URL-encoded representation; ordering may vary. On the server side, both parameters are named `match[]` and each value is a separate PromQL selector. `honor_labels: true` in federation is typically used to preserve labels from the source Prometheus rather than replacing `job`/`instance` labels with the collector target's identity on collision; do not enable it indiscriminately for every scrape job.

Strings containing spaces, braces, `&`, `=`, or another URL as a value will be **URL-encoded**. In YAML, write only the **logical value**, such as `target: ["https://example.org/health"]`—do not pre-encode it as `https%3A%2F%2F...`. Pre-encoding can cause **double encoding**, leading the exporter to receive the wrong value.

### 6.2. Distinguishing Parameters from Other Configs

| Component | Example | Effect |
|---|---|---|
| `params.module` | `module: [http_2xx]` | Sends `?module=http_2xx` to the exporter |
| `static_configs.labels.environment` | `environment: prod` | Attaches label `environment="prod"` to samples |
| `metrics_path` | `/probe` | Determines the URL path |
| `scheme` | `https` | Determines HTTP/TLS transport |
| `scrape_interval` | `30s` | Determines scrape frequency, **not** a URL parameter |
| `relabel_configs` | `__param_target` | Can create/modify a URL parameter before scraping |

Not every exporter accepts every parameter. For instance, `params: {module: [http_2xx]}` makes sense for a Blackbox Exporter configured with that module, whereas a standard Node Exporter does not use this module parameter to change collection behavior.

## 7. Internal Labels and Target Relabeling: Overriding the URL Per Target

During the target relabeling step, Prometheus exposes these internal labels:

| Internal label | Source / effect |
|---|---|
| `__address__` | Target address in `host:port` form; determines where the HTTP request is sent |
| `__scheme__` | Scheme from the job, typically `http` or `https`; can be overridden |
| `__metrics_path__` | Path from the job, defaults to `/metrics`; can be overridden |
| `__param_<name>` | **First** value of query parameter `<name>` in config; used to change/set the parameter |
| `__meta_*` | Metadata from service discovery, available only during the relabeling phase |
| `instance` | Regular label; defaults to `__address__` after relabeling if not already set |

Labels starting with `__` are reserved for internal processing and are dropped from **regular target labels after target relabeling**. Therefore, if you need to query the identity of the monitored target, save it into a public label such as `instance` before replacing `__address__`. Some discovery metadata fields can be used to decide the URL without storing all of them as metric labels.

### 7.1. Different Scheme and Metrics Path Per Target

Suppose a job has two exporters, one over HTTP `/metrics` and one over HTTPS `/internal/metrics`. You can use temporary labels in `static_configs`:

```yaml
scrape_configs:
  - job_name: mixed_metrics
    static_configs:
      - targets: ["app-http:8080"]
        labels:
          scrape_scheme: http
          scrape_path: /metrics
      - targets: ["app-https:9443"]
        labels:
          scrape_scheme: https
          scrape_path: /internal/metrics

    relabel_configs:
      - source_labels: [scrape_scheme]
        target_label: __scheme__
        regex: (http|https)
        action: replace
      - source_labels: [scrape_path]
        target_label: __metrics_path__
        regex: (/.+)
        action: replace
      - action: labeldrop
        regex: scrape_scheme|scrape_path
```

After relabeling, the resulting target URLs are:

```text
http://app-http:8080/metrics
https://app-https:9443/internal/metrics
```

Here `scrape_scheme` and `scrape_path` are **intermediate labels** used to configure the URL and dropped afterward so they do not become labels on every sample. Only use this pattern when targets share other scrape properties such as timeout, authentication, and TLS. If each service has its own secrets or CA, separating **scrape jobs** is usually clearer and safer.

Target relabeling regexes should be carefully constrained; if a label value is missing or does not match, the `replace` rule makes no substitution and the job/default values remain in effect. With service discovery, the same principle applies: `__meta_...` labels can be used to construct `__scheme__`, `__metrics_path__`, or `__address__`, though exact meta label names depend on the discovery type.

### 7.2. URL Relabeling vs. Sample Filtering

```text
static_configs / service discovery
  -> relabel_configs        # Target: host, scheme, path, params, target labels
  -> HTTP scrape
  -> parse / attach labels
  -> metric_relabel_configs # Sample: select/modify metric labels before ingestion
  -> TSDB / remote_write
```

Modifying `__metrics_path__` in `metric_relabel_configs` **does not redirect the HTTP request to a new path**: by then, the HTTP request has already finished. For `remote_write`, `write_relabel_configs` happens after collection and only decides what data is sent remotely, not the scrape URL. Do not use them to try to fix `404 /metrics` errors.

## 8. Practical Example: Blackbox Exporter and Multiple Probe URLs

Blackbox Exporter acts as a **multi-target exporter**: it receives a request at `/probe`, then performs the check against the actual target URL or IP to observe. This is where both the **exporter address** and the **target URL passed in the query** are clearly visible.

Example configuration:

```yaml
scrape_configs:
  - job_name: blackbox_http
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/health
          - https://api.example.org/status
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

**The URLs in `static_configs.targets` are not scraped directly.** Before Prometheus sends the request, the three relabel rules will:

1. Copy the URL to probe from the initial `__address__` into `__param_target`, forming the query parameter `target`.
2. Copy that URL into the `instance` label so the resulting series are distinguished by the monitored URL.
3. Overwrite `__address__` with `blackbox-exporter:9115`, which is **the HTTP address Prometheus actually scrapes**.

Flow:

```mermaid
flowchart LR
    P["Prometheus"] -->|"GET /probe?module=http_2xx<br/>&target=https%3A%2F%2Fexample.org%2Fhealth"| B["Blackbox exporter<br/>:9115"]
    B -->|"HTTPS probe"| W["https://example.org/health"]
    W -->|"HTTP response"| B
    B -->|"Prometheus metrics: probe_success..."| P
```

A final scrape URL (illustrative; query parameter order may differ):

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fexample.org%2Fhealth
```

**Requires a Blackbox Exporter** running at hostname `blackbox-exporter:9115` with the `http_2xx` module configured. A `/probe` HTTP request can be scraped successfully while the website check itself fails. Therefore:

```promql
# Can Prometheus scrape the exporter?
up{job="blackbox_http"}
```

```promql
# Did the target website pass the Blackbox Exporter probe?
probe_success{job="blackbox_http"}
```

`up=1` only confirms that the scrape of the Blackbox Exporter succeeded. `probe_success=0` can indicate that the target website hit a DNS, TLS, timeout, or HTTP status condition mismatch in the module. Inspect `probe_http_status_code` and the exporter's metrics/logs to determine the cause.

Do not pick an arbitrary `module` name: the module must be defined in the Blackbox Exporter configuration. Also do not set `instance` to the exporter's hostname for all probe targets, as series would no longer distinguish the source URLs.

## 9. Verifying Configuration, Actual URL, and Scrape Status

### 9.1. Check Before Reloading

After editing `prometheus.yml`, run:

```bash
promtool check config prometheus.yml
```

Once validation passes, reload using your deployment method (for example, sending `SIGHUP` to the Prometheus process or running `systemctl reload prometheus` if the unit defines `ExecReload` properly). Check the reload status:

```promql
prometheus_config_last_reload_successful
```

`promtool check config` catches structural and certain configuration issues, but **cannot verify** that DNS, network paths, TLS certificates, or real target response bodies are valid. `prometheus_config_last_reload_successful==1` also does not guarantee every target is UP.

### 9.2. Send an HTTP Request Manually to the Exact Scrape URL

Example for an HTTPS endpoint:

```bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/internal-ca.pem \
  'https://metrics-secure.internal:9443/metrics'
```

When testing from a laptop shell, remember that DNS and networking may differ from the Prometheus host/container. Test **from the same network or runtime environment as Prometheus**, with permissions and certificates closely matching the real service.

With query parameters:

```bash
# Let curl handle URL encoding properly using --get and --data-urlencode.
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://example.org/health' \
  'http://blackbox-exporter:9115/probe'
```

If the response is HTML/JSON when Prometheus expects exposition metrics, check the endpoint, reverse proxy routing, and response format. A valid response typically contains metric names, labels, numeric values, and `# HELP`/`# TYPE` lines depending on the format.

### 9.3. Targets Page and API

In the Prometheus UI, open **Status → Targets** (typically at `/targets`) to inspect **Endpoint**, **State**, **Last Scrape**, **Scrape Duration**, and **Error**. Menu names may vary across UI versions.

API:

```bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/targets?state=active'
```

In the JSON response, fields such as `discoveredLabels`, `labels`, `scrapeUrl`, `health`, and `lastError` help distinguish the **initial address** from the **post-relabeling URL**. `scrapeUrl` is usually the clearest evidence to verify `scheme`, `__address__`, `metrics_path`, and `params`. However, URLs can contain sensitive query values if misconfigured; restrict access to the API and logs.

In PromQL:

```promql
# Scrape success/failure status.
up{job="payments_api"}
```

```promql
# Duration of the most recent scrape in seconds.
scrape_duration_seconds{job="payments_api"}
```

```promql
# Number of samples read before metric relabeling.
scrape_samples_scraped{job="payments_api"}
```

```promql
# No up series left for the job in an instant query.
absent(up{job="payments_api"})
```

`up=0` normally means the target **is still in the scrape list** but collection failed. If a target disappears from discovery or is dropped by target relabeling, its `up` series may no longer appear in instant queries; `absent(up{job="..."})` only indicates that **the entire series set** matching the selector is absent, not that one specific replica is missing when other replicas remain.

## 10. Troubleshooting by URL Component

| Symptom | Where to look first | Explanation and remediation |
|---|---|---|
| `connection refused` or `no route to host` | `__address__`, port, network | Wrong host/port, exporter not listening, blocked by firewall/namespace/network policy |
| `no such host` / DNS error | `targets`, DNS from Prometheus | Prometheus cannot resolve the hostname; test from the same runtime/network |
| `404 Not Found` | `metrics_path`, reverse proxy | Wrong path or prefix/ingress routing differs from expectations |
| `400 Bad Request` from exporter | `params` | Missing required parameter, invalid module, incorrect query key/value |
| `401 Unauthorized` or `403 Forbidden` | Auth/TLS client config, ACL | Wrong or missing credentials, insufficient permissions; do not put secrets in query params |
| `server gave HTTP response to HTTPS client` or TLS handshake error | `scheme`, port, proxy | Port speaks plain HTTP while job uses HTTPS, or vice versa |
| `x509: certificate signed by unknown authority` | `tls_config.ca_file` | Untrusted CA or incomplete certificate chain |
| `x509: certificate is valid for ..., not ...` | Hostname, TLS SAN, `server_name` | Verified name does not match certificate |
| HTML/JSON response, parse failure | `metrics_path`, content type, exporter | URL returns content that is not a supported metrics format |
| `context deadline exceeded` | Timeout, endpoint latency, server load | `scrape_timeout` or slow network/endpoint; check `scrape_duration_seconds` |
| `up=1` but expected metric is missing | Exposition, metric relabeling, query labels | Scrape succeeded, but metric may not be emitted, was dropped, or queried with wrong name |
| `up` disappears instead of becoming 0 | Discovery / target relabeling | Target is no longer being scraped; check `/service-discovery` and targets list |
| Blackbox `up=1` but `probe_success=0` | Target URL in `__param_target` | Exporter itself is scraped fine, while the probe against target failed for a separate reason |

Note that a `404` error can also be caused by authentication or a reverse proxy intentionally hiding an endpoint, rather than definitively proving the path is wrong. Always inspect the HTTP response, access logs, `scrapeUrl`, and server config before making changes.

### Timeout and Scrape Frequency

`scrape_interval` is the period between scheduled scrapes; `scrape_timeout` is the maximum duration for a single scrape. The timeout **must not exceed the interval**. An example configuration:

```yaml
scrape_configs:
  - job_name: slow_exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["slow-exporter:9200"]
```

Increasing the timeout can help an endpoint that genuinely needs more time, but it can also mask a stalled exporter. Measure `scrape_duration_seconds`, response size, sample count, CPU/network, and target count before increasing interval/timeout.

## 11. Security and Performance Impact When Configuring URLs

- **Never put tokens/passwords in `params`**: query strings can be logged in access logs, proxies, traces, or URL-displaying APIs. Use `authorization`/`basic_auth`/`oauth2` or TLS client auth as supported by the endpoint.
- **Restrict access to `/metrics`**: metrics can expose hostnames, environments, versions, or sensitive labels. Use internal networks, TLS, auth, and appropriate ingress/firewall policies.
- **Do not scrape the same endpoint with multiple URL queries just to generate more data** if the exporter returns identical series: colliding identities or volatile labels increase load and cause incorrect reporting.
- **Do not put URLs with dynamic IDs into labels**: `instance` or labels containing per-request IDs can spike cardinality/churn in the TSDB. With Blackbox, monitored URLs are normally a finite, intentional list; avoid creating a target per user request.
- **Control data volume from `params`**: some exporters accept filters that alter how many metrics are returned. Understand which queries return large series counts and monitor `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, and TSDB capacity.
- **Account for redirects and proxies**: if the HTTP client follows redirects or uses a configured proxy, the final destination may differ from the initial hostname. Verify TLS paths, access permissions, proxies, and timeout limits; do not assume a request hits only one system.
- **Separate responsibilities across layers**: Prometheus chooses the URL and scrape schedule; the exporter is responsible for returning valid metrics; Grafana/PromQL only consumes ingested data. Editing a dashboard cannot turn a `404` endpoint into a valid one.

## 12. Hands-On: From Static Configuration to Parameterized Exporters

**Prerequisites:** A Prometheus Server for running PromQL, `promtool`, `curl`, an HTTP application exposing `/metrics` or `/actuator/prometheus`, and Blackbox Exporter if doing Part C. Example hostnames are illustrative; replace them with addresses **Prometheus can actually reach**.

### Part A — Create Two Jobs with Different Schemes/Paths

Create a `prometheus.yml` in a lab environment:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus_self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: spring_actuator
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-app:8080"]
```

1. Verify `spring-app:8080/actuator/prometheus` returns exposition metrics; if Spring Actuator has not exposed the endpoint yet, configure it first.
2. Run `promtool check config prometheus.yml`.
3. Reload Prometheus using your deployment method, open `/targets`, and inspect `scrapeUrl` via the API.
4. Query `up{job="prometheus_self"}` and `up{job="spring_actuator"}`; when targets exist and scrape successfully, each series should equal `1`.
5. Change `metrics_path` to a non-existent path **only in the lab**, observe `up=0` and the 404 error; fix it back and confirm recovery.

If Prometheus runs in a container, `127.0.0.1:9090` refers to that container itself; `spring-app` must be a hostname/DNS resolvable within Prometheus's network.

### Part B — Verify HTTPS and Parameters

Create a separate job for a real HTTPS endpoint with a valid certificate:

```yaml
  - job_name: secure_metrics
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets: ["metrics-secure.internal:9443"]
```

This snippet is **added under `scrape_configs`**, not as a standalone YAML file. Use `curl --cacert ...` to test the endpoint; check `up`, TLS/CA, and CA file read permissions if the scrape fails. If the endpoint does not use an internal CA, omit `tls_config.ca_file` to use the appropriate system trust store.

With an exporter supporting a `scope` parameter, add `params: {scope: ["cluster-a"]}` at the job level and observe the query string in `scrapeUrl`. Confirm again that `scope` is only a URL parameter, not a label automatically created by Prometheus.

### Part C — Blackbox and `__param_target`

1. Run Blackbox Exporter at `blackbox-exporter:9115`, confirm its `/metrics` returns metrics and the `http_2xx` module exists.
2. Add the `blackbox_http` job as shown in Section 8 and adjust the target URLs.
3. Inspect the actual `scrapeUrl`: the host must be `blackbox-exporter:9115`, path `/probe`, and query containing `module` and `target`.
4. Query `up{job="blackbox_http"}` and `probe_success{job="blackbox_http"}`. Distinguish an unreachable exporter from a failed website probe.
5. Temporarily add a non-existent target URL to the list **only in the lab**; verify `probe_success` without confusing it with `up`.

### Self-Check Questions

1. **Is `targets: ["https://app:9443/metrics"]` the right format for a normal HTTP scrape?** No; use `host:port`, `scheme`, and `metrics_path`.
2. **Does `params: {module: [http_2xx]}` automatically add the label `module="http_2xx"` to metrics?** No; it is an HTTP query parameter unless the exporter or target labels actually provide that label.
3. **Does changing `__metrics_path__` in metric relabeling fix a 404 error?** No; you must change the URL **before scraping** via job configuration or target relabeling.
4. **Are Blackbox `up=1` and `probe_success=0` contradictory?** No; the exporter can be scraped successfully while the probe target fails.
5. **Why can `curl` from a laptop succeed while Prometheus still times out?** Because DNS, network namespace, routing, firewall, TLS, and credentials from **the Prometheus environment** may differ.
6. **Does changing `scrape_interval` alter the URL query?** No; it changes the collection schedule, whereas `params` directly forms the query string.

## 13. Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `scheme`, `metrics_path`, `params`, `static_configs`, `tls_config`, and target relabeling.
- [Prometheus — Understanding and using the multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): Blackbox Exporter example, `__address__`, `__param_target`, and the `instance` label.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, `up`, and scrape-generated metrics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets` endpoint to inspect `scrapeUrl` and target status.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): querying `up`, selectors, and label matchers.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): configuration reload and management endpoints.

**Key takeaway:** The URL Prometheus calls is built from **target host:port + scheme + metrics_path + params** and can then be modified during **target relabeling**. Inspect `scrapeUrl` in the Targets API and test from the same network environment as Prometheus. With multi-target exporters, remember that **the exporter address is what Prometheus scrapes**, while the URL to monitor is **the value of a query parameter**.
