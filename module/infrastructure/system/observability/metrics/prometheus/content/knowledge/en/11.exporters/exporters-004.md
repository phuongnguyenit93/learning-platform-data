# Blackbox Exporter for Probing External Reachability

An application may report **normal CPU, RAM, request counts, and internal errors** while users still cannot reach it because DNS is wrong, a TLS certificate expired, a reverse proxy returns 502, a firewall blocks traffic, or an external network path failed. Metrics emitted by the application itself via `/metrics` often miss failures along the **client-facing path**. **Prometheus Blackbox Exporter** fills that gap by actively running probes from a specific network location and exposing the results as Prometheus metrics.

This lesson belongs to the **Exporter** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It focuses on deploying and operating Blackbox Exporter to probe HTTP/HTTPS, TCP, DNS, and ICMP; connecting Prometheus through scraping, service discovery/relabeling; building PromQL queries, recording/alerting rules, and Grafana dashboards; and recognizing limits around networking, security, cardinality, and probe success rates.

**Warning on the term "external":** Blackbox Exporter probes **from where it runs**, not from every user's arbitrary location. If the exporter sits on the same host or VPC as the backend, probes usually reflect only internal reachability. To monitor from the Internet, place **probe agents/exporters on a network outside the service infrastructure** or across multiple independent regions, and protect the `/probe` interface from unauthorized callers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **blackbox** monitoring model and how it differs from whitebox monitoring via application metrics.
2. Distinguish Blackbox Exporter's `/metrics` endpoint from `/probe`, which executes probes against real targets.
3. Author `blackbox.yml` defining `modules` for HTTP/HTTPS, TCP, DNS, and ICMP.
4. Configure `prometheus.yml` with `metrics_path: /probe`, `params.module`, and the relabeling trio `__address__ → __param_target → instance` to monitor multiple URLs.
5. Read `up`, `probe_success`, `probe_duration_seconds`, HTTP status, phase durations, and certificate expiry accurately.
6. Build dashboards and alerts for unavailability, exporter scrape failures, expiring certificates, and probe success rates.
7. Diagnose DNS, TCP, TLS, HTTP, redirect, IPv4/IPv6, timeout, ICMP privilege, and misplaced probe vantage issues.
8. Design secure deployments that avoid turning the exporter into an arbitrary internal-network request tool.

## 2. Blackbox and Whitebox Answer Two Different Questions

| Monitoring type | Data source | Questions it can answer |
|---|---|---|
| **Whitebox** | Application, process, Node Exporter, or specialized exporters exposing internal metrics | Request/s, error rate, memory, job backlog, internal service latency |
| **Blackbox** | A probe opening connections or requests to a **monitored address** | From this probe vantage, does HTTP return the expected status? Does TCP connect? Does DNS answer properly? Is TLS valid? |

**Example:** the checkout service has `up{job="checkout"}=1` and a low error rate, yet an external datacenter's Blackbox HTTP probe reports `probe_success=0` because public DNS points to an old load balancer. Both observations are consistent: Prometheus successfully scrapes the **internal metrics endpoint**, while users fail to reach the **public endpoint**.

Blackbox Exporter is a **multi-target exporter**: a single exporter can probe many targets. It differs from Node Exporter because it **does not need to be installed on the observed server itself**. Prometheus asks the exporter to check a specific URL/host; the exporter connects to the target, summarizes the result, and returns Prometheus exposition metrics.

```mermaid
flowchart LR
    P["Prometheus Server"] -->|"GET /probe?module=http_2xx&target=..."| B["Blackbox Exporter<br/>at probe vantage"]
    B -->|"DNS, TCP, TLS, HTTP"| LB["Public DNS / CDN / LB"]
    LB --> APP["Checkout app"]
    B -->|"probe_success, duration, status..."| P
    P --> T["TSDB + Rules"]
    T --> G["Grafana / Alertmanager"]
    P -->|"GET /metrics"| BM["Exporter itself<br/>runtime metrics"]
```

The `GET /metrics` path at the bottom only scrapes the **exporter's own operational metrics**. `GET /probe` performs the actual external check. In practice, Prometheus may sit in a different network while Blackbox Exporter sits on a public network; Prometheus still needs secure network reachability to the exporter's HTTP port.

## 3. "External" Must Be Defined by Network Path

Probe results depend on placement, DNS resolver, network routing, egress IP, proxies, firewalls, IPv4/IPv6, and the endpoint selected behind DNS/CDN.

| Exporter placement | What it observes | What **cannot be inferred** |
|---|---|---|
| Same Pod/host as application | Endpoint on the host or localhost | That Internet users can reach it |
| Same Kubernetes cluster/VPC | Internal network, service DNS, or internal ingress | That public DNS, Internet routing, and edge certs are healthy |
| VM in another network/region | Path from that VM across intermediates to endpoint | That every ISP, country, or both IPv4 and IPv6 succeed |
| Multiple probe agents across regions/ISPs | Differences across locations, paths, and DNS | Full browser experience involving JavaScript, cookies, and login sessions |

**Practical design:** for a public API, monitor at least **one genuinely public URL**, such as `https://shop.example.org/health/ready`, from a location on a different network from the backend. To tell global outages apart from local outages, deploy **multiple exporters in independent regions**, attach tightly governed `probe_region`/`probe_site` labels, and aggregate by region.

Blackbox HTTP validates protocol behavior and optionally response content; it **does not execute a browser, JavaScript, or complex login flows**. If synthetic user journeys (login, cart, checkout) are needed, pair basic probes with an appropriate synthetic transaction tool.

## 4. Protocols Supported by Blackbox Exporter

| Prober | Sample target | Primary checks | Notes |
|---|---|---|---|
| `http` (HTTP/HTTPS) | `https://shop.example.org/ready` | Connection, TLS, status code, redirects, headers, body content | Can enforce HTTPS or check body; **2xx** statuses succeed by default |
| `tcp` | `db-gateway.example.org:5432` | TCP handshake; optionally send/expect bytes and TLS | Successful TCP connect **does not prove** the backend handles queries |
| `dns` | `resolver.example.org:53` | DNS query `query_name`/`query_type` against target DNS server | Distinguish **DNS server** in `target` from **queried name** in module |
| `icmp` | `203.0.113.10` | Receiving ICMP Echo Reply | Requires appropriate socket privileges; blocked ICMP does not mean HTTPS is broken |
| `grpc` | `grpc.example.org:443` | gRPC health checking protocol | Requires the service to implement gRPC health protocol |

These are the common probers; newer releases add others such as Unix sockets/WebSockets. Do not assume every installation, container, or OS allows all protocols. Check documentation for your **exact exporter version** before enabling modules.

### Example Scenario Interpretations

- HTTP `probe_success=0` while TCP to the same `host:443` succeeds: port is reachable, yet TLS, HTTP status, redirects, or body validation failed.
- DNS probe has `probe_success=0` while HTTP still succeeds via an IP: the targeted DNS server may be failing while cached or alternate resolution still works.
- ICMP probe fails while HTTPS succeeds: the destination may drop echo requests, or the exporter lacks ICMP privileges.

**Rule:** each probe verifies **one condition along one connection path**; never treat a single signal as proof that "the entire system is healthy."

## 5. Creating `blackbox.yml` and Defining Modules

Blackbox Exporter reads module definitions from a separate YAML file, such as `/etc/blackbox_exporter/blackbox.yml`. Module names are passed in the `module` query parameter when scraping `/probe`.

```yaml
modules:
  http_2xx:
    prober: http
    timeout: 8s
    http:
      method: GET
      valid_status_codes: []
      follow_redirects: true
      preferred_ip_protocol: ip4
      ip_protocol_fallback: true

  https_strict_200:
    prober: http
    timeout: 8s
    http:
      method: GET
      valid_status_codes: [200]
      follow_redirects: false
      fail_if_not_ssl: true
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s

  dns_a:
    prober: dns
    timeout: 5s
    dns:
      query_name: shop.example.org
      query_type: A
      valid_rcodes: [NOERROR]

  icmp:
    prober: icmp
    timeout: 5s
```

**Important explanations:**

- `valid_status_codes: []` for `http` accepts **any HTTP 2xx** by default, not any status code. `valid_status_codes: [200]` requires strictly 200.
- `follow_redirects: true` follows redirect chains; an initial HTTP 301/302 leading to a final 200 succeeds. Use `follow_redirects: false` when redirects themselves must be observed, paired with corresponding `valid_status_codes`.
- `fail_if_not_ssl: true` enforces HTTPS/TLS, though it does not replace verifying certificate chains, hostnames, and HTTP results. Never enable `tls_config.insecure_skip_verify: true` to hide certificate errors.
- `preferred_ip_protocol: ip4` with `ip_protocol_fallback: true` prefers IPv4 while still trying the other address family per exporter logic. To **test IPv4 and IPv6 independently**, define separate modules/targets with `ip_protocol_fallback: false`.
- Module `timeout` caps probe execution time; actual limits are also bounded by Prometheus's `scrape_timeout` and network overhead.
- `dns.query_name` is the **domain name to query**; for `dns_a`, the query is sent to the DNS server specified in `target`.
- `icmp` requires appropriate OS privileges. If a pod/container lacks ICMP capabilities, valid YAML can still fail at runtime.

This is a **user-defined set of modules**. Names like `http_2xx`, `https_strict_200`, `tcp_connect`, and `dns_a` are not mandatory exporter keywords; `prober` and module fields determine behavior. If using the default config bundled with a binary/container, inspect existing modules before referencing names.

### HTTP Modules Can Validate Response Content

A `200` status alone does not guarantee the application works: a reverse proxy may serve a static error page with status 200. The following module also checks for a stable string returned by the app's health endpoint:

```yaml
modules:
  checkout_ready:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [200]
      fail_if_body_not_matches_regexp:
        - '"status":"ok"'
```

Use this example only when the response contains the exact unformatted JSON substring `"status":"ok"`. If the server formats JSON with whitespace or different key order, regex matching may produce false failures; craft an accurate pattern or use JSON/CEL validation if supported by your exporter version. Choose a health endpoint with a clear contract, small body, and no PII or secrets.

## 6. Running the Exporter and Testing Manually Before Connecting Prometheus

Download the binary matching your OS/architecture from the project's official releases page. Record the version and verify checksums, then run in the lab:

```bash
./blackbox_exporter --version
./blackbox_exporter \
  --config.file=./blackbox.yml \
  --web.listen-address=127.0.0.1:9115
```

`127.0.0.1:9115` is for local testing; if Prometheus runs on another host, arrange secure connectivity or configure an appropriate listener. **Never expose `/probe` publicly to the Internet**, because the exporter can be instructed to open connections to arbitrary user-supplied addresses.

### Test Two Completely Different Endpoints

```bash
# Whitebox: inspect internal metrics of Blackbox Exporter itself.
curl --fail --silent --show-error \
  http://127.0.0.1:9115/metrics

# Blackbox: instruct the exporter to run an HTTP probe against another URL.
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://shop.example.org/ready' \
  'http://127.0.0.1:9115/probe'
```

`shop.example.org` is an illustrative hostname; replace it with an **authorized testable endpoint** available in your lab. `curl --data-urlencode` encodes the target URL automatically; do not manually pre-encode `https://...` and double-encode it.

`/probe` outputs metrics such as:

```text
# TYPE probe_success gauge
probe_success 1
# TYPE probe_duration_seconds gauge
probe_duration_seconds 0.142
# TYPE probe_http_status_code gauge
probe_http_status_code 200
```

Numbers are illustrative, not guarantees. A **failed** probe can still return HTTP 200 from the exporter, with `probe_success 0`. Concluding a target URL succeeded solely from the HTTP status of `GET /probe` is **wrong**; always inspect `probe_success` and detailed metrics.

### Enabling Debug Info When Probes Fail

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://shop.example.org/ready' \
  --data-urlencode 'debug=true' \
  'http://127.0.0.1:9115/probe'
```

`debug=true` appends step-by-step probe logs in the response for investigating DNS, connections, TLS, redirects, and HTTP status. Use only when authorized and access-controlled, since target URLs, headers, or destination details can appear in debug output. Exporter application logs help too, though not all per-probe error details appear in default operational logs.

## 7. Configuring `prometheus.yml` with Multi-Target Relabeling

To have Prometheus probe multiple URLs through **one** Blackbox Exporter, use the official pattern:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  # Metrics on the Blackbox Exporter process itself.
  - job_name: blackbox_exporter
    metrics_path: /metrics
    static_configs:
      - targets: ["blackbox-exporter:9115"]

  # Probe results for monitored URLs.
  - job_name: public_http_probe
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://shop.example.org/ready
          - https://api.example.org/health
        labels:
          probe_site: external-vm-1

    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

**Assumptions:** `blackbox-exporter:9115` is the hostname/port **from Prometheus's network perspective**; the exporter runs at the chosen external vantage. Both target URLs are placeholders and must be replaced with real monitored endpoints. `probe_site` is an operator-assigned bounded label reflecting the exporter's true location, not an arbitrary name.

### Why Are Full URLs Listed in Targets?

In a Blackbox job, initial entries in `static_configs.targets` are the **URLs to check**, which are **transformed into query parameters** before Prometheus performs the HTTP scrape:

| Stage | `__address__` | `__param_target` | `instance` |
|---|---|---|---|
| After static discovery | `https://shop.example.org/ready` | Not set | Not set (unless manually specified) |
| After rule 1 | Original target URL | Original target URL | Not set |
| After rule 2 | Original target URL | Original target URL | Original target URL |
| After rule 3 | `blackbox-exporter:9115` | Original target URL | Original target URL |

The URL Prometheus **actually scrapes** is:

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.org%2Fready
```

Here **Prometheus → Blackbox Exporter** uses HTTP (per the scrape job's `scheme`), while **Blackbox Exporter → website** uses HTTPS (per `target`). Do not confuse the two connections or assume setting `scheme: https` in Prometheus changes the website probe protocol. If the exporter serves `/probe` over TLS, the scrape job itself needs `scheme: https` and appropriate auth/TLS settings.

### Why Set the `instance` Label Before Rewriting?

Omitting the rule that copies `__param_target` to `instance` causes Prometheus to default `instance` to the **exporter address**. Different URLs then become hard to distinguish in queries or even collide in series identity if remaining labels match. Setting `instance` to the monitored URL ensures:

- Each URL gets its own series, e.g., `probe_success{job="public_http_probe",instance="https://shop.example.org/ready"}`.
- Dashboards and alerts pinpoint the exact broken endpoint.
- No reliance on internal `__param_target`, because labels starting with `__` are stripped after target relabeling.

However, **URLs can be dynamic labels**. If the target list includes URLs with user IDs, request IDs, or tokens, cardinality and leakage risk spike sharply. Probe only a **bounded, approved list of stable endpoints**; consider adding a dedicated `target_name`/`service` label for readability.

## 8. Multiple Protocols or Modules: One Job or Multiple Jobs?

To check HTTP and TCP with different criteria, there are two options:

1. **Separate jobs**, each with its own `metrics_path: /probe` and `params.module`. Simple and straightforward for timeouts and labels.
2. **One job with multiple `static_configs` groups** carrying a `probe_module` label and a rule setting `__param_module`; helpful when managing multiple probe types in a unified discovery flow.

Example using one job for HTTP and ICMP:

```yaml
scrape_configs:
  - job_name: blackbox_mixed
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - https://shop.example.org/ready
        labels:
          probe_module: http_2xx
      - targets:
          - 203.0.113.10
        labels:
          probe_module: icmp

    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - source_labels: [probe_module]
        target_label: __param_module
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

`203.0.113.10` is a documentation-range IP (not a real target); replace it with an **authorized destination**. `probe_module` is a regular label retained on samples. `__param_module` is an internal label setting the URL parameter `module=icmp` or `module=http_2xx`.

**Preserve identity uniqueness:** if you probe **the same URL with two modules** inside one job, retain a label distinguishing the modules (such as `probe_module`) on the samples; otherwise both `probe_success` series share the same `job`/`instance`, causing collisions or undefined results.

## 9. Key Metrics and How to Read Them Properly

| Metric | Type | Meaning and limitations |
|---|---|---|
| `up{job="public_http_probe"}` | Prometheus-generated Gauge | Whether scraping **Blackbox Exporter `/probe`** succeeded; does not directly say the target website passed |
| `probe_success` | Gauge | `1` if the probe met module criteria; `0` if it failed |
| `probe_duration_seconds` | Gauge | Duration of **a single probe** by the exporter, in seconds |
| `probe_http_status_code` | Gauge | Observed HTTP status if a response was received; not an error rate |
| `probe_http_redirects` | Gauge | Number of redirects followed by the probe, if applicable |
| `probe_http_duration_seconds{phase="..."}` | Phased Gauge | Measures HTTP phases such as DNS resolve, TCP connect, TLS, processing/transfer depending on version |
| `probe_ssl_earliest_cert_expiry` | Unix timestamp Gauge | Earliest expiry timestamp of the observed TLS certificate; commonly used for expiry alerts |
| `probe_ip_protocol` | Gauge | Reflects selected IP family, useful for IPv4/IPv6 troubleshooting |
| `probe_dns_lookup_time_seconds` | Gauge | DNS lookup duration for the probe, if emitted by the prober |

**An easily misunderstood pair:**

```text
up{job="public_http_probe",instance="https://shop.example.org/ready"} 1
probe_success{job="public_http_probe",instance="https://shop.example.org/ready"} 0
```

This means Prometheus **successfully received metrics from Blackbox Exporter**, while the exporter **failed to validate the target URL**. DNS NXDOMAIN, invalid TLS certificates, HTTP 500, or body-match failures all produce this combination.

When `up=0`, the scrape failed, so `probe_success` may **have no new sample** for that cycle. An alert checking only `probe_success==0` can **miss** exporter/network failures between Prometheus and the exporter. Monitor both `up` and missing targets.

### Analyzing Probe Duration

`probe_duration_seconds` is the value of the **most recent probe**, not a cumulative Counter; never run `rate(probe_duration_seconds[5m])` and call it latency/s. Analyze distribution across probe runs with `avg_over_time` and `max_over_time`:

```promql
avg_over_time(probe_duration_seconds{job="public_http_probe"}[15m])
```

```promql
max_over_time(probe_duration_seconds{job="public_http_probe"}[1h])
```

These statistics cover **scraped probe runs**, not individual user requests. Under load, measure application latency via service Histograms for real p95 user latency; synthetic probe averages/maxes do not replace production latency distributions.

## 10. PromQL Queries for Grafana Dashboards

### 10.1. Endpoint Health by Probe Location

```promql
probe_success{job="public_http_probe"}
```

When multiple `probe_site` values exist:

```promql
min by (instance) (
  probe_success{job="public_http_probe"}
)
```

`min` returns `0` if **any site currently has sample `0`**, yet **ignores sites missing data** because no sample exists to aggregate. Never treat that calculation as proof all sites are healthy; verify expected inventory and each site's `up`.

### 10.2. Probe Success Ratio Over a Window

```promql
100 * avg_over_time(
  probe_success{job="public_http_probe"}[1h]
)
```

Assuming regular 30-second scrapes and `probe_success` present every time, this approximates **percentage of successful probes** over one hour. It is **not absolute user uptime**: missed scrapes, exporter disconnects, and unsampled intervals shrink the denominator away from full expectation. For SLO reporting, define the denominator, missing-data policy, and vantage scope explicitly.

### 10.3. Latency and HTTP Status

```promql
probe_duration_seconds{job="public_http_probe"}
```

```promql
probe_http_status_code{job="public_http_probe"}
```

Plot `probe_http_duration_seconds` by `phase` when provided by your exporter version to pinpoint time spent in DNS, connect, TLS, or response. Do not assume individual phases sum **exactly** to total duration; check phase semantics and overhead.

### 10.4. How Many Days Left on the TLS Certificate?

```promql
(probe_ssl_earliest_cert_expiry{job="public_http_probe"} - time())
/
86400
```

`time()` returns current Unix timestamp in seconds, yielding days remaining until the observed certificate expires. This measurement exists only when the probe performs TLS and the exporter obtains certificate details. If the probe fails before the TLS phase, the expiry series may be missing or un-updated; pair expiry alerts with `probe_success` and missing-scrape checks.

## 11. Alerting Rules: Separating Website Failures from Exporter Failures

Example Prometheus rules (thresholds are illustrative; adjust to real SLAs/SLOs):

```yaml
groups:
  - name: public-endpoint-probes
    interval: 30s
    rules:
      - alert: PublicEndpointProbeFailed
        expr: probe_success{job="public_http_probe"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Probe failed: {{ $labels.instance }}"
          description: "Probe from {{ $labels.probe_site }} did not meet conditions."

      - alert: BlackboxExporterScrapeFailed
        expr: up{job="public_http_probe"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape Blackbox Exporter for {{ $labels.instance }}"

      - alert: PublicEndpointCertificateExpiresSoon
        expr: |
          (probe_ssl_earliest_cert_expiry{job="public_http_probe"} - time())
          < 14 * 24 * 3600
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Certificate for {{ $labels.instance }} expires in under 14 days"
```

**Reading the logic carefully:**

- `PublicEndpointProbeFailed` fires when the exporter returned metrics and endpoint checks **failed**.
- `BlackboxExporterScrapeFailed` fires when **Prometheus → exporter** failed to retrieve metrics; this outage may not emit `probe_success=0`.
- `PublicEndpointCertificateExpiresSoon` may have no data when TLS handshakes fail, a target is dropped from config, or the exporter does not emit TLS metrics. Always pair expiry alerts with probe status, scrape status, and inventory verification.
- `for: 2m` requires multiple consecutive failed probes to reduce transient network noise; do not make it too long when fast outage detection is required.
- With multiple probe sites, alert per site or page only when multiple sites fail simultaneously. Handle **missing data from one site** before aggregating with `min()`/`sum()`.

A target **disappearing from service discovery or dropped by target relabeling** stops producing current `up` series; `up==0` does not catch it automatically. `absent(up{job="public_http_probe"})` detects **when the entire job loses all series**, whereas detecting a single missing endpoint/site requires an expected target list or independent inventory check.

Validate rule syntax:

```bash
promtool check rules blackbox-alerts.yml
```

`promtool` cannot confirm thresholds are right or real series exist. Before enabling paging, test queries under passing probes, HTTP errors, unreachable exporter, single missing target, and entire job disappearance.

## 12. Diagnostics: From DNS to HTTP

| Signal | Possible causes | Where to check |
|---|---|---|
| `up=0` for `public_http_probe` | Prometheus cannot reach exporter, wrong path/module, exporter crash | `/targets`, `scrapeUrl`, network from Prometheus to port 9115, exporter logs |
| `up=1`, `probe_success=0`, no status code | DNS/TCP/TLS failed before receiving an HTTP response | Run `debug=true`, inspect logs and phase metrics |
| HTTP `401/403` | Auth/ACL/identity or WAF/CDN blocking the vantage | Use an authorized health endpoint; never embed tokens in URLs |
| HTTP `404` | Wrong path, ingress/rewrite rule, app missing route | Check real URL and reverse proxy routing |
| HTTP `500/502/503` | Backend, load balancer, reverse proxy, or upstream error | Correlate service logs, whitebox metrics, and traces |
| Certificate error, certificate expired | Expired cert, untrusted CA, SNI/SAN mismatch, broken chain | Test from exporter host, verify chain/hostname, never disable verification |
| HTTP 301/302 yet probe succeeds | Default module follows redirects to a 2xx response | Check `probe_http_redirects`; disable redirect following to check canonical URL |
| IPv4 works, IPv6 fails intermittently | Dual-stack DNS, IPv6 routing, selected IP family | Use separate IPv4/IPv6 modules with `ip_protocol_fallback: false` |
| ICMP `probe_success=0` in container | Missing raw/ping socket privilege or network blocks ICMP | Check capabilities/kernel settings, network policy; avoid running as root unnecessarily |
| DNS probe fails | Target DNS server unreachable, wrong `query_name`/`type` or answer | Verify target DNS server and query parameters; check UDP/TCP port 53 |
| TCP `probe_success=1` yet app is broken | TCP handshake works; application layer is failing | Add HTTP/gRPC probes and application metrics |
| High probe duration | Slow resolver, TCP connect, TLS, server processing, or redirects | Analyze phase metrics and test requests from the same vantage |
| Entire probe region fails while others pass | Vantage egress/ISP/route/DNS issue, geofencing | Compare by `probe_site`, DNS/egress IP, and network logs |

### Short Debugging Workflow

1. **Verify exact URL/target:** inspect Prometheus `/api/v1/targets?state=active`; `scrapeUrl` must point to the exporter `/probe` with both `target` and `module`.
2. **Verify exporter:** `curl http://exporter:9115/metrics` from Prometheus's environment and check `up{job="blackbox_exporter"}`.
3. **Manual probe:** `curl --get --data-urlencode ... /probe`, adding `debug=true` to see the failure reason.
4. **Test from the exact vantage:** test DNS, `curl`, or `openssl s_client` **from the exporter host/container**, not only from your laptop or app server.
5. **Cross-check layers:** status code, timeouts, TLS, redirects, DNS lookup, HTTP body match; confirm the module is actually loaded.
6. **Inspect PromQL:** `probe_success`, `up`, duration, `probe_ssl_earliest_cert_expiry`, and presence of `instance`/`probe_site` labels.
7. **Assess blast radius:** single URL, single site, single ISP, or all; compare against whitebox metrics to determine root cause.

## 13. IPv4, IPv6, DNS, and "One Probe Is Not the Whole Internet"

Blackbox Exporter resolves hostnames on each probe using the resolver of its runtime environment. When DNS returns multiple IPv4/IPv6 addresses, a probe picks **one address** based on `preferred_ip_protocol` and `ip_protocol_fallback`; it does not race multiple connections ("happy eyeballs") like modern browsers.

Example testing both address families independently:

```yaml
modules:
  http_ipv4:
    prober: http
    http:
      preferred_ip_protocol: ip4
      ip_protocol_fallback: false

  http_ipv6:
    prober: http
    http:
      preferred_ip_protocol: ip6
      ip_protocol_fallback: false
```

Run both probes against the same URL, but **set distinct `probe_module` labels** to prevent series collisions in Prometheus. If DNS lacks AAAA records or the vantage lacks IPv6 routing, the IPv6 module fails as expected—revealing an IPv6 availability gap invisible to IPv4 users.

Systems behind CDNs or geo-routing may return different IPs depending on DNS resolver location. Multi-vantage checks expose regional issues, yet each probe remains **one discrete observation**; never extrapolate 100% Internet availability from a single `probe_success=1`.

## 14. Security: Do Not Turn the Exporter into an Arbitrary Proxy

Blackbox Exporter opens connections to **any target supplied by a caller** on `/probe`. If port 9115 is exposed publicly, unauthorized actors can make it probe internal addresses, metadata services, or other systems. This is a **server-side request forgery (SSRF)** risk.

Apply these controls:

1. **Never expose `/probe` to the public Internet.** Place it on a monitoring network and restrict source access via firewalls, security groups, or network policies.
2. When cross-network access is required, use mTLS/TLS or HTTP authentication via `--web.config.file` (exporter-toolkit) or an authenticating reverse proxy; protect both `/probe` and `/metrics`.
3. **Restrict egress** from the exporter host/container to intended probe destinations; block private CIDRs, metadata IPs, and sensitive ports via DNS/network controls. Restrict at the gateway/network layer where possible.
4. Run under an unprivileged service account; for ICMP grant **minimal kernel privileges** (ping group range or `CAP_NET_RAW` when required) instead of running the whole exporter as root by default.
5. Never embed passwords or tokens in `static_configs.targets`, `__param_target`, or metric labels; they surface in Prometheus UI, queries, logs, and alerts.
6. Cap probe counts, timeouts, response body limits, target list size, and modules to protect both the exporter and targets from overload.
7. Document endpoint ownership, allowed probe cadence, and alert thresholds. Never use Blackbox as an ad-hoc scanner against unapproved systems.

**Distinguish two TLS legs:** **Prometheus → exporter `/probe`** has its own TLS/auth policy, whereas **exporter → target URL** uses the module's `http.tls_config` and the target's HTTPS settings. Securing one leg does not automatically secure the other.

## 15. Capacity, Cardinality, and Multi-Region Design

Each probe takes network time, sometimes involving DNS, TLS, and HTTP redirects. Overly tight intervals or too many targets increase CPU, open connections, and wait queues:

\[
\text{Average probes/second}
\approx
\frac{\text{Target count} \times \text{Modules per target}}
{\text{scrape interval (seconds)}}
\]

For example, **200 endpoints × 2 modules / 30 seconds ≈ 13.3 probes/s** across the scrape job. This is only an **average**, not peak concurrency; when scrape schedules cluster, many probes run simultaneously. Choose sensible timeouts and measure actual exporter/egress load.

Regarding cardinality, each `probe_success` creates a series for each unique combination of `job`, `instance`, `probe_site`, `probe_module` (and other labels). If targets contain dynamic IDs or timestamps, series count grows rapidly. Use a **stable endpoint set** and add vantages only where they deliver diagnostic value.

### Multi-Vantage Architecture

```text
Central Prometheus
  ├─ Blackbox SG (probe_site="sg")
  │     └─ HTTPS public endpoint via Singapore egress
  ├─ Blackbox EU (probe_site="eu")
  │     └─ HTTPS public endpoint via Europe egress
  └─ Blackbox VN (probe_site="vn")
        └─ HTTPS public endpoint via Vietnam egress
```

A single central Prometheus does not have to scrape every exporter directly; regional Prometheus instances can scrape locally and forward via remote storage. In that setup, standardize `probe_site`/`instance` labels so Grafana and alert aggregations never mix regions or double-count HA collector pairs.

**Note:** if an exporter routes through an egress proxy or NAT in another region, `probe_site` should reflect the **actual egress path**, not merely where the VM is hosted. Always verify this when probes succeed from a region where real users report outages.

## 16. Hands-On Lab: Observing Two URLs from One Probe Vantage

### Prerequisites

A Linux/macOS/VM host with Blackbox Exporter, a Prometheus Server for querying, `curl`, and `promtool`. Use **lab endpoints or endpoints you own and are authorized to probe**; never send bulk requests to unauthorized websites. `shop.example.org` and `api.example.org` in examples are placeholders.

### Part A — Run the Exporter

1. Create `blackbox.yml` with `http_2xx` and `https_strict_200` as shown in Section 5.
2. Run `./blackbox_exporter --config.file=./blackbox.yml --web.listen-address=127.0.0.1:9115` and inspect startup logs.
3. Run `curl http://127.0.0.1:9115/metrics` and confirm internal exporter metrics appear.
4. Query `/probe` using `--data-urlencode 'module=http_2xx'` and `--data-urlencode 'target=https://...'` against an authorized test endpoint.
5. Record `probe_success`, `probe_duration_seconds`, and `probe_http_status_code`; try `debug=true` if it fails.

**Expected:** for a healthy HTTPS endpoint returning 2xx, `probe_success` is `1`. If the endpoint fails, the exporter can still return HTTP 200 for `/probe` with `probe_success` equal to `0`.

### Part B — Connect Prometheus via Relabeling

1. Create `prometheus.yml` with both jobs `blackbox_exporter` and `public_http_probe` as in Section 7. Replace `blackbox-exporter:9115` with the hostname/address **Prometheus uses to reach the exporter**.
2. Run `promtool check config prometheus.yml`.
3. Reload Prometheus and verify `prometheus_config_last_reload_successful == 1`.
4. Open **Status → Targets** and verify the probe job's `scrapeUrl` has `/probe?module=http_2xx&target=...` targeting the exporter host.
5. Query `up{job="public_http_probe"}` and `probe_success{job="public_http_probe"}`; confirm `instance` matches the monitored URL.
6. Build Grafana panels for probe success, probe duration, and certificate expiry; never plot raw `probe_ssl_earliest_cert_expiry` seconds without subtracting `time()`.

### Part C — Inject Controlled Failures

1. Point one target to a lab URL returning HTTP 503: expect `up=1`, `probe_success=0` (with `http_2xx`), and `probe_http_status_code=503` if the response reaches the exporter.
2. Stop Blackbox Exporter temporarily: expect `up=0` for the probe job; `probe_success` will not necessarily emit a fresh 0.
3. Restart the exporter and confirm both series recover while preserving `instance` labels.
4. If able to set up a lab HTTP 302 redirecting to 200: compare `follow_redirects: true` vs. `false` and explain why results differ.
5. Test a **lab** endpoint with a soon-to-expire certificate and compute remaining days via `probe_ssl_earliest_cert_expiry - time()`; never trigger cert errors on production sites.

### Part D — Add a Second Vantage

If you have another VM on an independent network:

1. Deploy the exporter similarly with a distinct `probe_site` label, restricting API access to Prometheus only.
2. Probe **the exact same URL** from both locations, comparing `probe_success` and `probe_duration_seconds`.
3. Explain differences between regions: DNS, CDN, ISP/egress IP, proxies, IPv4/IPv6, and firewalls.
4. Verify aggregated queries: ensure one missing site does not leave dashboards falsely claiming "100% global" just because the other site passes.

### Self-Check Questions

1. **Do `up=1` and `probe_success=0` contradict each other?** No; the exporter returned metrics, while the probe to the target URL failed.
2. **Does placing Blackbox on the same backend count as probing from external Internet users?** No; the vantage must sit on a representative access path.
3. **Does `GET /metrics` perform an HTTP probe to `shop.example.org`?** No; it exposes the exporter's internal metrics. Probing uses `GET /probe`.
4. **Why use `__param_target`?** To pass the initial target URL as the `target` query parameter while rewriting `__address__` to the exporter host.
5. **Does `probe_success=1` prove a website works across every ISP?** No; it is one probe from one vantage to one chosen destination.
6. **If an HTTP module follows redirects, can 301→200 succeed?** Yes, depending on `follow_redirects` and final status code rules.
7. **Should Blackbox Exporter expose `/probe` publicly so users can submit URLs?** No; it risks abuse for opening requests to arbitrary addresses.
8. **Is `avg_over_time(probe_success[1h])` an absolute uptime percentage?** No; it averages collected samples and can omit missing probes/scrapes.

## 17. Production Operations Checklist

| Item | Criterion |
|---|---|
| Probe targets | URLs, SLOs, status/header/body conditions, and protocols clearly defined |
| Vantage | Placed on a representative network; `probe_site` matches true location/egress |
| Modules | Only modules verified compatible with the running exporter version |
| Network | Exporter has required DNS/TCP/TLS/ICMP access; Prometheus can reach exporter |
| Relabeling | `__param_target` holds target URL, `instance` identifies endpoint, `__address__` points to exporter |
| Scrape | `/metrics` and `/probe` use separate jobs/targets; `up` interpreted accurately |
| Availability | `probe_success` has dedicated alerts; scrape errors and missing targets have separate alerts/inventory |
| TLS | Certificate verification never disabled; expiry alerts handle missing metrics |
| Security | `/probe` never public, auth/ACL and egress policies active, no secrets in URLs |
| Capacity | Sensible scrape interval/timeout; CPU/RAM, probes/s, and label cardinality monitored |
| HA / multi-region | Queries grouped by site; missing data and collector duplicates handled properly |
| Troubleshooting practice | Runbook tests `scrapeUrl`, `debug=true`, and DNS/TLS/routing from the vantage |

## 18. Official References

- [Prometheus Blackbox Exporter — README](https://github.com/prometheus/blackbox_exporter): supported protocols, `/probe`, `/metrics`, timeout mechanics, ICMP privileges, and security advice.
- [Blackbox Exporter — Configuration](https://github.com/prometheus/blackbox_exporter/blob/master/CONFIGURATION.md): modules, HTTP/TCP/DNS/ICMP probers, redirects, status codes, TLS, and IP protocol options.
- [Blackbox Exporter — Example configuration](https://github.com/prometheus/blackbox_exporter/blob/master/example.yml): official YAML module examples.
- [Prometheus — Multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): `__address__`, `__param_target`, `instance`, and Prometheus Blackbox scrape config.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `params`, `metrics_path`, `relabel_configs`, and `scrape_timeout`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, `job`, `instance`, and scrape-generated metrics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `avg_over_time()`, `max_over_time()`, and `time()`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, and annotations for probe conditions.

**Takeaway:** Blackbox Exporter adds an **external access-point perspective** without replacing internal application metrics. Prometheus scrapes `/probe` on the exporter, and the exporter connects to the target URL; `up` reports whether scraping the exporter succeeded, whereas `probe_success` reports whether **the target probe** met its criteria. To approximate real user experience, choose a **representative vantage, proper modules, missing-data safeguards, and strict `/probe` access controls**.