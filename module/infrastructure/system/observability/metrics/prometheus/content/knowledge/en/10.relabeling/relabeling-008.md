# Internal Labels __address__, __scheme__, __metrics_path__, and __param_

## 1. Why understand internal labels?

When we see a line like `http_requests_total{job="checkout",instance="10.0.2.15:9100"} 1245`, we usually focus on the metric name and the `job` and `instance` labels. Yet **before Prometheus performs an HTTP scrape**, it must decide: **which host to send the request to, whether to use HTTP or HTTPS, which path, and which query parameters to include?**

In Prometheus, many of these decisions are represented as **internal labels on the target** so that `relabel_configs` rules can modify them. The four key groups in this lesson are:

- `__address__`: target host and port address.
- `__scheme__`: `http` or `https` protocol.
- `__metrics_path__`: HTTP path called to fetch metrics.
- `__param_<parameter_name>`: value of a query parameter included in the scrape request, e.g., `__param_module` or `__param_target`.

This lesson belongs to the **Relabeling** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Understanding these labels helps operate Prometheus end-to-end across discovery, scraping, PromQL, recording/alerting rules, TSDB storage, Grafana, and performance/cardinality control. In particular, it helps you distinguish **the path of the HTTP request** from **the final labels of stored data samples**.

### Learning outcomes

After this lesson, you will be able to:

1. Explain how Prometheus constructs scrape URLs from internal labels.
2. Distinguish the actual scrape target address from the displayed `instance` label.
3. Write relabeling rules to change HTTP/HTTPS, metrics paths, and query parameters.
4. Understand accurately how Blackbox Exporter flows use `__param_target` and `__address__`.
5. Use discovery metadata or regular target labels as inputs for relabeling.
6. Detect network-layer misconfigurations before editing PromQL, dashboards, or alerts.

## 2. Map of internal labels

Suppose you have the configuration:

~~~yaml
scrape_configs:
  - job_name: checkout
    scheme: http
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets:
          - "checkout-1.internal:9100"
        labels:
          environment: production
~~~

When the target is created, its attributes can be viewed as:

~~~text
job="checkout"
environment="production"
__address__="checkout-1.internal:9100"
__scheme__="http"
__metrics_path__="/metrics"
__param_format="prometheus"
~~~

Prometheus combines these components to make a request equivalent to:

~~~http
GET http://checkout-1.internal:9100/metrics?format=prometheus
~~~

This is a **logical representation for learning**, not a time series exposed at the `/metrics` endpoint. Labels starting with two underscores are used internally before scraping and are largely stripped from the final label set of data samples.

| Internal label | Initial value typically comes from | Role in HTTP request | Example value |
| --- | --- | --- | --- |
| `__address__` | Target in static/discovery, can be relabeled | Specifies `host:port` | `checkout-1.internal:9100` |
| `__scheme__` | `scheme` in scrape config, default `http` | Specifies HTTP or HTTPS | `https` |
| `__metrics_path__` | `metrics_path` in scrape config, default `/metrics` | Specifies path | `/internal/metrics` |
| `__param_<name>` | Parameter in `params`; can also be set by relabeling | Sets value of query parameter `name` | `__param_module="http_2xx"` |
| `__meta_*` | Metadata from Kubernetes, Consul, EC2, or other discovery | Source for creating/modifying labels, not directly part of URL | `__meta_kubernetes_pod_name` |
| `__tmp*` | Temporary labels created by relabel rules | Holds intermediate values between steps | `__tmp_port` |

`__param_<name>` is **a family of label names**, not a label literally named `__param_`. For instance, query parameter `module` corresponds to `__param_module`; query parameter `target` corresponds to `__param_target`.

### Do internal labels appear in PromQL?

In the normal target relabeling flow, labels starting with `__` are not retained as labels on ingested time series. Thus the selector:

~~~promql
up{__address__="checkout-1.internal:9100"}
~~~

is not the right way to find a target after data has been stored. Use `job`, `instance`, or regular labels mapped explicitly. To inspect internal labels and relabel outputs, look at **Service Discovery** or **Targets** in Prometheus.

One **conceptual** exception to distinguish is `__name__`: the special label name representing the metric name when processing samples/PromQL. It is not part of the scrape URL host, path, or parameters.

## 3. Lifecycle of scrape URL construction

Internal labels exist during the **target processing stage**. A simplified flow:

~~~mermaid
flowchart TD
    A["static_configs or service discovery"] --> B["Target labels: job, __address__, __scheme__, __metrics_path__, __param_*"]
    B --> C["relabel_configs: keep/drop/replace/..."]
    C --> D{"Is target still kept?"}
    D -->|No| X["Dropped target: do not scrape"]
    D -->|Yes| E["Take address, scheme, path, and query params after relabeling"]
    E --> F["HTTP GET to endpoint"]
    F --> G["Exposition format parser"]
    G --> H["Merge exporter + target labels; honor_labels"]
    H --> I["metric_relabel_configs"]
    I --> J["Prometheus TSDB"]
    J --> K["PromQL, Grafana, rules; remote write if configured"]
~~~

**Important order:**

1. Job configuration and discovery generate initial targets.
2. `relabel_configs` runs **in exact declared order** on the current target label set.
3. If a target is dropped by `keep` or `drop`, Prometheus sends no scrape request for it.
4. For retained targets, Prometheus resolves the URL from values **after relabeling**.
5. After scraping, regular target labels are merged with metric labels from the exporter; `metric_relabel_configs` can process samples **before ingestion**, yet it is already too late to change the HTTP request just executed.

Therefore, a rule modifying `__metrics_path__` in `metric_relabel_configs` **will not make Prometheus switch to another HTTP endpoint**. To control the URL, the rule must reside in `relabel_configs`.

## 4. `__address__` — Where will Prometheus connect?

`__address__` typically holds the target's network address, for example:

~~~text
__address__="10.20.1.15:9100"
__address__="checkout.production.svc:8080"
__address__="node-exporter.internal:9100"
~~~

This value normally follows the **`host:port`** form, without an `http://` prefix or path component. Protocol is governed by `__scheme__` and path by `__metrics_path__`.

### 4.1. How does `instance` differ from `__address__`?

- `__address__` is **the scrape connection address**.
- `instance` is **a regular label** identifying the data source in the TSDB and PromQL.
- If a target lacks an `instance` label after relabeling, Prometheus typically sets `instance` to the final value of `__address__`.

Example with no custom rules:

~~~text
__address__="10.20.1.15:9100"
instance="10.20.1.15:9100"    # default value after target relabeling
~~~

However, these two values do not have to be identical. When scraping through a proxy, we usually want `__address__` to be the proxy so the request reaches the right network hop, while `instance` still describes the original workload.

### 4.2. Rewriting the scrape address via relabeling

Illustrative example: Prometheus must call a central exporter/proxy `metrics-gateway.internal:9443`; the initial target is the workload name and the gateway accepts a `target` parameter:

~~~yaml
scrape_configs:
  - job_name: proxied-metrics
    scheme: https
    metrics_path: /fetch
    static_configs:
      - targets: ["checkout.internal:9100"]

    relabel_configs:
      # Preserve original workload identity before changing connection address.
      - source_labels: [__address__]
        target_label: instance

      # Gateway needs to know the original endpoint.
      - source_labels: [__address__]
        target_label: __param_target

      # Actual HTTP address called by Prometheus.
      - target_label: __address__
        replacement: metrics-gateway.internal:9443
~~~

The HTTP flow becomes:

~~~text
https://metrics-gateway.internal:9443/fetch?target=checkout.internal%3A9100
~~~

The `instance` label remains `checkout.internal:9100`. This example works only when **the gateway genuinely supports `/fetch?target=...`**; this is not a default API of Prometheus or ordinary exporters.

A common misconfiguration is:

~~~yaml
# Wrong: __address__ is not a full URL.
- target_label: __address__
  replacement: https://metrics-gateway.internal:9443/fetch
~~~

Split the components into `__address__="metrics-gateway.internal:9443"`, `__scheme__="https"`, and `__metrics_path__="/fetch"`.

## 5. `__scheme__` — Choosing HTTP or HTTPS

In `scrape_configs`, `scheme` defaults to `http` if omitted. You can also set it job-wide:

~~~yaml
scrape_configs:
  - job_name: checkout-secure
    scheme: https
    static_configs:
      - targets: ["checkout.internal:9443"]
~~~

To let different targets in the same job use different protocols, use `relabel_configs`:

~~~yaml
scrape_configs:
  - job_name: mixed-exporters
    scheme: http
    static_configs:
      - targets:
          - "exporter-a.internal:9100"
          - "exporter-b.internal:9443"
        labels:
          metrics_scheme: https

    relabel_configs:
      - source_labels: [metrics_scheme]
        regex: (http|https)
        target_label: __scheme__
        replacement: $1
~~~

**Scope note:** in the snippet above, `metrics_scheme=https` applies to both targets because they share one `static_configs` group. If exporter A supports only HTTP, separate them into two groups with distinct `metrics_scheme` labels or use separate scrape jobs:

~~~yaml
scrape_configs:
  - job_name: mixed-exporters
    scheme: http
    static_configs:
      - targets: ["exporter-a.internal:9100"]
        labels:
          metrics_scheme: http
      - targets: ["exporter-b.internal:9443"]
        labels:
          metrics_scheme: https

    relabel_configs:
      - source_labels: [metrics_scheme]
        regex: (http|https)
        target_label: __scheme__
        replacement: $1
~~~

As a result, exporter A is scraped over HTTP and exporter B over HTTPS.

**Do not confuse HTTPS with authentication:** setting `__scheme__="https"` changes only the connection protocol. CA verification, client certificates, TLS server name, tokens, or Basic Auth must be configured in `tls_config`, `authorization`, `basic_auth`, etc., as appropriate for the endpoint. The `__scheme__` label does not configure certificates or replace network access policies.

When encountering TLS handshake or certificate errors, check both `__scheme__` and TLS settings plus the target address.

## 6. `__metrics_path__` — Choosing the metrics path

Prometheus uses `/metrics` by default. Exporters may expose data on another path such as `/internal/metrics`, `/actuator/prometheus`, or `/probe`.

Change for the entire job:

~~~yaml
scrape_configs:
  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-app.internal:8080"]
~~~

Change per target label:

~~~yaml
scrape_configs:
  - job_name: mixed-paths
    metrics_path: /metrics
    static_configs:
      - targets: ["spring-app.internal:8080"]
        labels:
          scrape_path: /actuator/prometheus
      - targets: ["node-exporter.internal:9100"]
        labels:
          scrape_path: /metrics
    relabel_configs:
      - source_labels: [scrape_path]
        regex: (/.*)
        target_label: __metrics_path__
        replacement: $1
~~~

Here:

- `scrape_path` is a **regular target label** used as the relabeling source.
- `__metrics_path__` is the **internal label deciding the HTTP path**.
- For targets lacking a valid `scrape_path`, the `replace` rule does not match and the default path is preserved.
- `metrics_path` must be a valid HTTP path (usually starting with `/`), not a full URL containing host and protocol.

If you do not want to keep `scrape_path` on every time series, delete it after extracting its value:

~~~yaml
relabel_configs:
  - source_labels: [scrape_path]
    regex: (/.*)
    target_label: __metrics_path__
  - action: labeldrop
    regex: scrape_path
~~~

**The order of these two rules is critical:** if `labeldrop` runs first, the subsequent rule no longer has `scrape_path` to read.

### Common mistake: bundling query strings into the path

Suppose an exporter needs `/metrics?format=prometheus`. It is best to separate them:

~~~yaml
scrape_configs:
  - job_name: formatted-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["exporter.internal:9100"]
~~~

The path uses `__metrics_path__`; parameters are represented via `__param_format`. Do not treat the query string as part of `__metrics_path__` when individual parameters need dynamic manipulation.

## 7. `__param_<name>` — Controlling query parameters

A scrape URL can contain query parameters:

~~~text
http://exporter.internal:9100/metrics?format=prometheus&region=vn
~~~

In Prometheus, `params` maps parameter names to value lists:

~~~yaml
scrape_configs:
  - job_name: custom-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
      region: [vn]
    static_configs:
      - targets: ["exporter.internal:9100"]
~~~

During target processing, corresponding internal labels include:

~~~text
__param_format="prometheus"
__param_region="vn"
~~~

If a parameter has multiple values in `params`, `__param_<name>` represents **the first value** available for relabeling; when modifying multi-valued parameters, inspect the actual URL and exporter behavior rather than assuming all values are replaced identically.

### 7.1. Overriding parameters from target metadata

Suppose the same exporter supports region filtering via `?region=<value>`. We want Prometheus to pass `region` from the target label:

~~~yaml
scrape_configs:
  - job_name: regional-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["exporter-a.internal:9100"]
        labels:
          region: vn
      - targets: ["exporter-b.internal:9100"]
        labels:
          region: sg

    relabel_configs:
      - source_labels: [region]
        regex: ([a-z]{2})
        target_label: __param_region
        replacement: $1
~~~

Expected two URLs:

~~~text
http://exporter-a.internal:9100/metrics?format=prometheus&region=vn
http://exporter-b.internal:9100/metrics?format=prometheus&region=sg
~~~

The exporter must support the `region` parameter. Prometheus does not alter exporter logic based solely on the name `__param_region`.

If `region` on the target is sensitive metadata or user-controlled, validate values before moving them into query parameters. Query strings can appear in access logs, proxy traces, and monitoring UIs; never place passwords, bearer tokens, or private data in `__param_*`. Use proper authentication, TLS, and secret management configurations.

### 7.2. Relationship between `__param_target` and `__address__`

`__param_target` **is not a default target label on every job**. It typically appears when an exporter accepts a parameter named `target` to run checks on behalf of Prometheus—most notably Blackbox Exporter.

In this model there are **two distinct targets**:

- **Business destination to probe:** the application or service URL, sent in the `target` query parameter.
- **Actual scrape destination of Prometheus:** the Blackbox Exporter HTTP address, placed in `__address__`.

Confusing the two causes Prometheus to call the application directly at `/probe` or get HTTP 404 errors.

## 8. Key example: Blackbox Exporter with `__param_target`

Suppose you want to check two URLs:

~~~text
http://checkout.production.svc:8080/health
http://billing.production.svc:8080/health
~~~

Blackbox Exporter runs at `blackbox-exporter.monitoring.svc:9115`. With module `http_2xx` configured in Blackbox Exporter, Prometheus has the job:

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - "checkout.production.svc:8080"
          - "billing.production.svc:8080"

    relabel_configs:
      # 1. Turn original target address into the application URL to probe.
      - source_labels: [__address__]
        regex: (.+)
        target_label: __param_target
        replacement: http://$1/health

      # 2. Preserve the probed URL identity as the instance label.
      - source_labels: [__param_target]
        target_label: instance

      # 3. Direct Prometheus HTTP scrape to Blackbox Exporter.
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
~~~

### 8.1. Tracing step by step on the checkout target

**Before relabeling:**

~~~text
job="blackbox-http"
__address__="checkout.production.svc:8080"
__scheme__="http"
__metrics_path__="/probe"
__param_module="http_2xx"
instance=not set yet
~~~

**After rule 1:**

~~~text
__param_target="http://checkout.production.svc:8080/health"
~~~

**After rule 2:**

~~~text
instance="http://checkout.production.svc:8080/health"
~~~

**After rule 3:**

~~~text
__address__="blackbox-exporter.monitoring.svc:9115"
~~~

**URL Prometheus calls:**

~~~text
http://blackbox-exporter.monitoring.svc:9115/probe?module=http_2xx&target=http%3A%2F%2Fcheckout.production.svc%3A8080%2Fhealth
~~~

The order of query parameters in the actual URL does not matter. Characters like `:` and `/` inside the nested URL are URL-encoded when becoming the `target` parameter value.

**Data stored by Prometheus** carries regular labels like:

~~~text
probe_success{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 1
probe_duration_seconds{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 0.043
up{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 1
~~~

These are illustrative numbers, not live output from a running cluster.

### 8.2. Why set `instance` before rewriting `__address__`?

If you do not explicitly set `instance`, the default label will be populated from the **relabeled address** `blackbox-exporter.monitoring.svc:9115`. Different probes would then become indistinguishable or suffer label collisions because multiple target URLs pass through one exporter.

By setting `instance` from `__param_target` before replacing `__address__`, each probe retains a distinct identity despite sharing one Blackbox Exporter.

### 8.3. `up` and `probe_success` answer two different questions

In this job:

- `up=1` means Prometheus scraped **Blackbox Exporter** successfully.
- `probe_success=1` means the probe to the business URL succeeded per module rules (e.g., matching HTTP status).
- It is entirely possible to see `up=1` while `probe_success=0`: the exporter is running and returning metrics, yet the probed service failed or is unreachable from the exporter.

An illustrative alert expression:

~~~promql
probe_success{job="blackbox-http"} == 0
~~~

Monitor `up{job="blackbox-http"} == 0` separately to catch exporter or scrape-path outages; also monitor for targets disappearing from discovery when a specific set of URLs must remain covered.

**Security note:** do not turn Blackbox Exporter into an open prober for arbitrary user-supplied URLs. Enforce network access controls and target validation to prevent abusing the exporter to reach sensitive internal addresses.

## 9. Kubernetes example: changing scheme and metrics path from annotations

Kubernetes SD can generate many targets with rich metadata. An organization may use annotations:

~~~yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/scheme: "https"
    prometheus.io/path: "/internal/metrics"
~~~

These annotations **are not automatically interpreted by Prometheus as scrape policies**. You must write relabeling rules reading the corresponding discovery labels.

Example using `role: pod`, scraping only container ports named `metrics`:

~~~yaml
scrape_configs:
  - job_name: kubernetes-annotated-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [production]

    relabel_configs:
      # Keep only Pods marked for scraping.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"
        action: keep

      # Select only container ports named metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      # If annotation is http/https, update scheme; empty keeps default.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scheme
        regex: (http|https)
        target_label: __scheme__
        replacement: $1

      # If annotation is a path starting with /, update metrics path.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_path
        regex: (/.*)
        target_label: __metrics_path__
        replacement: $1

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
~~~

If the Pod serves metrics at `https://10.20.1.15:9100/internal/metrics`, internal/target labels after relabeling may look like:

~~~text
__address__="10.20.1.15:9100"
__scheme__="https"
__metrics_path__="/internal/metrics"
namespace="production"
pod="checkout-abcdef"
~~~

For HTTPS connections to succeed, appropriate TLS settings and access permissions are required. With `role: pod`, a Pod can declare multiple ports; keeping by port name prevents accidentally scraping application traffic ports.

### When the port must also be replaced

If an application does not declare a named metrics port or the annotated port differs from the discovered port, you can rewrite `__address__`. However, assembling `host:port` via regex is error-prone with IPv6 addresses, multi-container pods, and duplicate ports. A robust alternative is **declaring a named port `metrics` in the Pod spec** and filtering by container port metadata.

If you must rewrite ports from annotations in an **IPv4-only** environment, an illustrative rule is:

~~~yaml
# Include in relabel_configs only after narrowing down to a single target/Pod.
- source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ";"
  regex: '([0-9.]+);([0-9]+)'
  target_label: __address__
  replacement: '$1:$2'
~~~

This regex **cannot be used verbatim for IPv6** and does not automatically deduplicate targets generated from different ports. Check post-relabel target counts to avoid duplicates. If dual-stack or complex Pods are needed, design discovery/relabeling around actual cluster IP formatting rather than assuming dotted IPv4 addresses.

## 10. Relabeling semantics to master to avoid mistakes

A relabeling rule typically has the structure:

~~~yaml
- source_labels: [label_a, label_b]
  separator: ";"
  regex: '(.*);(.*)'
  target_label: target_label_name
  replacement: '$1-$2'
  action: replace
~~~

Meaning:

- `source_labels`: labels read **at the moment the rule executes**, in order.
- `separator`: string joining values, defaulting to semicolon `;`.
- `regex`: regular expression matched against the joined value; per Prometheus semantics, relabel regexes are **anchored across the entire string** by default unless `.*` is explicitly used for partial matching.
- `target_label`: label written or modified; may be internal names `__address__`, `__scheme__`, `__metrics_path__`, `__param_target`.
- `replacement`: replacement value; `$1`, `$2` reference regex capture groups.
- `action`: defaults to `replace`; other actions like `keep`, `drop`, `labelmap`, `labeldrop` serve specific purposes.

### 10.1. What if `replace` does not match the regex?

If input labels are missing or fail to match, the `replace` rule does not update the target label; any existing value is normally kept. For example:

~~~yaml
- source_labels: [preferred_scheme]
  regex: (http|https)
  target_label: __scheme__
~~~

If `preferred_scheme` is missing or `ftp`, the rule leaves `__scheme__` unchanged. This is convenient for preserving defaults, yet requires checking input data—never assume every annotation took effect.

### 10.2. `keep`/`drop` do not rewrite URLs; they decide whether to scrape

~~~yaml
- source_labels: [environment]
  regex: production
  action: keep
~~~

Targets without `environment=production` are dropped right at the target relabeling stage. For dropped targets, **no scrape occurs**, and you cannot wait for `up=0` to appear for that target; inspect dropped targets or discovery to diagnose why.

### 10.3. `__tmp*` for intermediate values

You may need to extract a value and reuse it in a later rule:

~~~yaml
- source_labels: [__address__]
  regex: '([^:]+):[0-9]+'
  target_label: __tmp_hostname
  replacement: '$1'

- source_labels: [__tmp_hostname]
  target_label: node
~~~

This example assumes targets use IPv4/DNS hosts with ports; the regex is not general enough for IPv6. `__tmp_hostname` is an **internal temporary label** and is not kept in final metric labels. The resulting `node` is a regular label usable in PromQL.

### 10.4. When to consider `honor_labels`?

`honor_labels` resolves conflicts between **labels sent by an exporter inside samples** and **target labels Prometheus intends to attach to samples**. It is not a URL-switching toggle and does not replace `__address__`/`__scheme__`/`__metrics_path__`/`__param_*`.

For instance, an exporter may emit its own `instance` label; under the default `honor_labels: false`, Prometheus prioritizes the target label `instance` and renames the exporter's label to `exported_instance`. With `honor_labels: true`, exporter labels win on conflict. Thus, systems scraping through proxies must both set target `instance` properly and consider exporter labels, especially with federation or Pushgateway.

## 11. Practice verifying targets and live URLs

Relabeling changes should follow a verifiable process.

**Step 1 — Record the goal.** For each target, determine four questions: which `host:port`, HTTP or HTTPS, which path, and which query parameters. Write down the expected URL before editing config.

**Step 2 — Update the right `relabel_configs`.** Locate rules rewriting `__address__` or `instance`; do not edit `metric_relabel_configs` when the goal is changing the scrape URL.

**Step 3 — Validate syntax before reloading.**

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Use the environment's actual file path; the example applies only when Prometheus reads that file. Passing syntax validation **does not prove endpoints are reachable** or exporters understand parameters.

**Step 4 — Reload via deployment mechanism.** Depending on the setup, send SIGHUP or use the HTTP lifecycle endpoint (only if `--web.enable-lifecycle` is enabled):

~~~bash
curl --fail --silent --show-error \
  -X POST http://127.0.0.1:9090/-/reload
~~~

Do not expose the lifecycle endpoint to untrusted networks.

**Step 5 — Compare Service Discovery and Targets.** In the Prometheus UI:

- **Service Discovery** shows initial labels, relabeled labels, and dropped targets.
- **Targets** shows actual scrape URLs, Last Scrape, scrape duration, target health, and error messages.
- **Status / Configuration** helps confirm the config loaded. Logs and self-monitoring metrics detect failed reloads.

**Step 6 — Verify metric labels after ingestion.**

~~~promql
# Distinguish whether target scrape succeeded or failed.
up{job="blackbox-http"}

# In a blackbox job, did the probe succeed?
probe_success{job="blackbox-http"}

# Check instances produced by the job configuration.
count by (job, instance) (up{job="blackbox-http"})

# Count TSDB head series to monitor cardinality.
prometheus_tsdb_head_series
~~~

**Do not expect `__*` labels to appear in TSDB results.** Inspect URLs in Targets and discovered labels to verify. If `up=1` yet `probe_success=0`, the issue lies in the probed target check; if `up=0`, inspect networking from Prometheus to the exporter itself.

### Example recording before/after changes

| Attribute | Before relabeling | After relabeling per blackbox job |
| --- | --- | --- |
| `__address__` | `checkout.production.svc:8080` | `blackbox-exporter.monitoring.svc:9115` |
| `__scheme__` | `http` | `http` |
| `__metrics_path__` | `/probe` | `/probe` |
| `__param_module` | `http_2xx` | `http_2xx` |
| `__param_target` | Not set yet | `http://checkout.production.svc:8080/health` |
| `instance` | Not set yet | `http://checkout.production.svc:8080/health` |

This table is also a pre-deployment check: if predicted results differ from what you want to observe, fix relabeling before rolling out.

## 12. Common errors

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| `up=0` with HTTP 404 | Wrong `__metrics_path__` or exporter lacks that endpoint | Open URL in Targets, check path and response |
| TLS handshake fails | `__scheme__` mismatches endpoint protocol, wrong CA/cert config | Check scheme, TLS config, server name, and certificates |
| `up=0`, connection refused | `__address__` wrong `host:port`, exporter not listening, or network blocked | Check relabeled address, service/port, DNS, and firewall |
| HTTP 400 from exporter | Wrong or missing `__param_*`; module does not exist | Inspect actual query string, exporter docs, and exporter logs |
| Blackbox exporter works yet app fails | `up=1` yet `probe_success=0` | Investigate business URL, routing, DNS, and TLS from exporter side |
| Multiple probes share the same `instance` | Forgot to set `instance` before rewriting `__address__` to shared gateway | Set `instance` from `__param_target` before rewriting scrape address |
| Changed `__metrics_path__` in `metric_relabel_configs` yet URL unchanged | Rule runs after HTTP scrape | Move URL rewrite logic to `relabel_configs` |
| `{__address__="..."}` query returns no data | Internal label stripped before ingest | Query by `instance`/`job` or check Targets |
| Path annotation updated yet target still hits `/metrics` | Missing relabel rule, wrong metadata source, or regex mismatch | Check discovered labels and rule ordering |
| Target disappears completely | `keep`/`drop` rule dropped target | Check dropped targets list; verify selector/regex |
| Duplicate scrapes after port rewrite | Multiple discovered targets rewritten to same `host:port` | Filter ports and compare target count pre/post relabeling |
| Cardinality spikes after label change | Volatile `instance` or added dynamic labels | Standardize labels, measure series counts, bound values |
| Query parameter containing token leaks in logs | Placed secret in `__param_*` or URL | Use dedicated auth/secret config, review logging |
| `up` shows only one instance for many probed URLs | Original URLs overwritten by common exporter address without preserving distinct label | Preserve `instance`/stable target label before rewriting `__address__` |

## 13. Relation to TSDB, PromQL, Grafana, and label design

Changing `__address__` does not have to alter series identity, **provided you maintain a stable `instance` label**. Conversely, using a volatile connection IP as `instance` creates new series whenever a node/Pod changes IP. Old series stay in the TSDB until retention expires, while new series must accumulate enough samples for stable `rate()` calculations.

When Prometheus operates across clusters, attach `cluster`/`namespace`/`service` labels cleanly before or after discovery per dashboard goals. Still, distinguish:

- Scrape-controlling HTTP labels (`__address__`, `__scheme__`, `__metrics_path__`, `__param_*`) are **internal**, not grouping labels in PromQL.
- Regular labels such as `job`, `instance`, `service`, and `namespace` are **data labels**, directly affecting calculations, alerting rules, and TSDB series counts.
- `global.external_labels` are used when communicating with external systems; they do not automatically appear on all locally queried series.
- `metric_relabel_configs` can reduce or alter samples before ingestion; `write_relabel_configs` affects only the corresponding remote write stream.

**Privacy reminder:** never put access tokens inside `__param_target` query strings; never copy sensitive parameters into `instance`. The `instance` label routinely appears in dashboards, alerts, APIs, and remote storage.

### Performance optimization

Auto-generating many scrape targets via discovery increases HTTP requests per scrape interval. Rewriting `__address__` to route through a proxy does not eliminate cost either: the proxy can become a bottleneck, amplify failures, and obscure monitoring results. Therefore:

1. Keep only valid targets via relabeling and filter for the exact metrics port.
2. Bound labels with uncontrolled value counts.
3. Avoid multiple jobs scraping the same backend and double-counting data.
4. Pick appropriate scrape intervals and timeouts; monitor `up`, `scrape_duration_seconds`, and sample counts.
5. When using intermediary exporters, monitor **both the exporter and the probed target**.

## 14. Self-check exercises

**Exercise 1 — Predict the URL.**

Given configuration:

~~~yaml
scrape_configs:
  - job_name: order-api
    scheme: http
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["order.internal:9100"]
    relabel_configs:
      - target_label: __scheme__
        replacement: https
      - target_label: __metrics_path__
        replacement: /internal/metrics
~~~

Which URL will Prometheus scrape?

*Answer:* `https://order.internal:9100/internal/metrics?format=prometheus`. To succeed, the endpoint must support HTTPS on port 9100 with valid TLS configuration.

**Exercise 2 — Proxy address and instance.**

Initial target `api.internal:8080`, after relabeling `__address__="blackbox.internal:9115"`. If `instance` was never explicitly set, what will the default `instance` be?

*Answer:* Typically `blackbox.internal:9115`. To preserve the business URL identity, assign `instance` from `__param_target` before replacing `__address__`.

**Exercise 3 — Which label cannot be used directly in PromQL?**

A Kubernetes target has `__meta_kubernetes_namespace="production"` and `__metrics_path__="/metrics"`, with no rule creating a regular label. Does `sum by (namespace) (...)` group by namespace?

*Answer:* Not based on that internal metadata. Map `__meta_kubernetes_namespace` to a `namespace` label in `relabel_configs`.

**Exercise 4 — Why is `up` insufficient for blackbox?**

`up=1` and `probe_success=0` for a payment URL. What can be concluded?

*Answer:* Prometheus scraped Blackbox Exporter successfully, yet the probe against the payment URL failed. Investigate network, DNS, HTTP status, and TLS from the exporter to the destination service; do not check only exporter availability.

**Exercise 5 — Dynamically modifying a query parameter.**

A job scrapes a gateway to check two regions `vn` and `sg`. Sketch a rule reading the target's `region` label into query parameter `region`.

*Hint:*

~~~yaml
- source_labels: [region]
  regex: (vn|sg)
  target_label: __param_region
  replacement: $1
~~~

**Exercise 6 — Why does a path-changing rule have no effect?**

An engineer placed `target_label: __metrics_path__` inside `metric_relabel_configs` instead of `relabel_configs`. Prometheus still calls `/metrics`. Why?

*Answer:* Metric relabeling processes samples after the request has already been sent; only target relabeling before scraping controls the URL.

## 15. Deployment checklist

- [ ] Determine the exact scrape URL: protocol, `host:port`, path, query params.
- [ ] Distinguish `__address__` (connection) from `instance` (time series identity).
- [ ] Switch `__scheme__` to HTTPS only when the endpoint and certificates allow it.
- [ ] `__metrics_path__` is valid and the exporter actually exposes metrics there.
- [ ] `__param_<name>` carries the required value and the backend understands the parameter name.
- [ ] Never place secrets or tokenized URLs in query params or queryable labels.
- [ ] When scraping via Blackbox Exporter, preserve `instance` before rewriting `__address__`.
- [ ] Distinguish exporter `up` from probed-target `probe_success`.
- [ ] URL-modifying rules sit in `relabel_configs` in the right order.
- [ ] Avoid rewriting multiple discovered targets into the same address and colliding label sets.
- [ ] Validate config with `promtool check config`, reload properly, and verify results.
- [ ] Check actual URLs in Targets, internal labels in Service Discovery, and regular labels in PromQL.
- [ ] Verify recording/alerting rules, Grafana, and cardinality impact after changes.
- [ ] Prepare a rollback plan if targets vanish or scrapes fail after reload.

**Key takeaway:** `__address__`, `__scheme__`, `__metrics_path__`, and `__param_<name>` are Prometheus's **scrape-path controls**. Target relabeling rules can rewrite them before sending the HTTP request. These labels determine where and how data is collected; `job`, `instance`, and regular labels determine **how samples are identified, queried, and stored in the TSDB**.

## References

- [Prometheus — Scrape configuration and kubernetes_sd_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Relabeling and internal labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Instrumentation: labels](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Blackbox Exporter](https://github.com/prometheus/blackbox_exporter)
