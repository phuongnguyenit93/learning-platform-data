# Preventing Sensitive Data Exposure via Labels, Query Results, or Logs

## 1. The Security Problem of a Metrics System

Prometheus collects and stores **time series**, where the identity of each series is formed from the **metric name and label set**. This structure is very effective for tracking load, latency, error rates, and resources. However, if instrumentation or the pipeline puts sensitive information into labels, help text, URLs, annotations, or logs, the monitoring system can become an **information dissemination channel** outside the business application.

Within the **OBSERVABILITY_METRICS_PROMETHEUS** module, the components already covered—scraping, discovery/relabeling, exporters, PromQL, recording/alerting rules, TSDB, remote write, federation, and Grafana—are all in scope for review. Important rule: **"Data not appearing on a dashboard" does not mean the data has not been stored, cannot be queried, or has not been copied.**

### Learning Objectives

After this lesson, you can:

1. Identify PII, secrets, identifying information, and sensitive infrastructure metadata in metric names, labels, values, exemplars, and metadata.
2. Trace exposure paths: exporter `/metrics` → scrape → TSDB → PromQL/API → Grafana/alerts/logs → remote backends/backups.
3. Design instrumentation **free of sensitive data right at the source**.
4. Use `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs` within their proper scope, without confusing them with access control.
5. Restrict Kubernetes/service-discovery label promotion and OpenTelemetry resource attributes.
6. Understand that **PromQL aggregation is not a redaction mechanism**, and that label/series APIs can expose data absent from panels.
7. Control query permissions, Grafana Explore/dashboard variables, link sharing, alerts/Alertmanager, and query/proxy logs.
8. Run a lab with **completely synthetic data** to compare raw Prometheus ingestion against Prometheus filtered prior to ingestion.
9. Establish an incident response procedure when data has already entered TSDB, WAL, remote write, snapshots, or logs.
10. Apply a production checklist, runbook, and exercises to a production Prometheus system.

**Scope:** focuses on preventing data exposure via **labels, query results, and logs**. TLS/auth security is critical as a supporting layer; however, if a metric already contains a secret and a user has full query permissions, TLS will not remove the secret from query results.

## 2. Threat Model: Who Sees Data Where?

```mermaid
flowchart LR
  A["Application / exporter\n/metrics + metadata"] -->|"scrape"| P["Prometheus ingestion\nlabels + samples"]
  P --> T[("Head/WAL + TSDB blocks")]
  T --> Q["PromQL / Series API\nlabel values, series"]
  Q --> G["Grafana dashboards\nExplore, variables, links"]
  T --> W["Remote write / federation"]
  W --> B[("Central backend\nretention + backups")]
  Q --> L["Query logs / HTTP proxy logs"]
  P --> R["Recording / alert rules"]
  R --> N["Alertmanager\nchat, email, webhook"]
```

Principals/components that can see metrics:

| Principal/Component | Accessible Surface | Risk |
| --- | --- | --- |
| Grafana user with datasource query permission | Panels, Explore, variables, Query Inspector | Retrieves more series than a panel displays |
| Principal with HTTP access to Prometheus | `/api/v1/query`, `/series`, `/labels`, `/metadata`, `/federate` | Enumerates all labels/metadata |
| Log or backup reader | Query log, proxy request URI, alert logs, TSDB backup | Data persists outside dashboards |
| Alertmanager or receiver administrator | Alert labels/annotations, silences, webhook payloads | Alerts containing secrets spread to chat/email |
| Principal with access to exporter | `GET /metrics`, health/debug endpoints | Sees raw data **before** scrape filtering |
| Remote backend/operator | Remote write, snapshots, block storage | Copies remain after local filtering |
| Principal with permission to change Kubernetes labels/annotations | Service discovery metadata | Injects sensitive data into targets/series via labelmap |

**Trust boundary:** The Prometheus Security Model assumes that anyone who can access the HTTP endpoint can view the time series and operational information there; do not treat a standalone Prometheus server as a fine-grained per-label/per-tenant authorization system. See https://prometheus.io/docs/operating/security/ .

### A Typical Incident Chain

1. An application attaches `customer_email` to a metric label for easier debugging.
2. The exporter exposes `customer_email="demo-user@example.invalid"` on `/metrics`.
3. Prometheus scrapes it and writes the series into Head/WAL/TSDB.
4. A user who only has view access to a single dashboard—but holds datasource query permission—uses `/api/v1/label/customer_email/values` to enumerate values.
5. A recording rule or alert annotation copies the label into a notification.
6. The remote-write backend and backups retain the data even after the dashboard removes that panel.

**Security must start at the producer**; it cannot be fixed by hiding a column in Grafana.

## 3. Classification of Information to Protect

| Category | Examples to Avoid in Metrics | Handling Approach |
| --- | --- | --- |
| **Actual secrets** | API keys, bearer tokens, passwords, cookies, private keys, database DSNs with passwords | **Never put in metrics/logs**; rotate immediately if exposed |
| **Direct PII** | Email, phone number, full name, national ID, full street address | Never put in labels; choose aggregates/route templates |
| **Indirect identifiers** | Customer ID, account ID, stable device ID, session ID | Review internal classification; avoid high-cardinality labels |
| **Sensitive infrastructure info** | Internal hostnames, private pod/IP addresses, tenant IDs, branch/deployment IDs | Keep only when operationally necessary; enforce access control/scoping |
| **Commercial metadata** | Customer names, contracts, plan tiers, confidential operating regions | Minimize; restrict query permissions |
| **Business payload content** | Raw URL queries, SQL statements, exception messages, request/response bodies | Do not use as labels/annotations |
| **Trace/exemplar references** | Trace IDs linking to potentially sensitive request data | Use only as exemplars with a properly protected tracing system |

**Aggregated data can still be sensitive:** a Gauge representing the number of customers belonging to a specific client, or event counts in a very small group, can leak information even without containing an email address. Therefore, do not check only regex patterns on label values; you must also review **metric semantics and access permissions to results**.

### Label Values That Are "Harmless" Alone May Not Be Harmless Together

`region="vn-south"`, `customer_segment="enterprise"`, and `service="checkout"` may be acceptable individually. However, combining multiple dimensions with a low-frequency metric can allow inferring the behavior of a single customer. Permissions and aggregation thresholds must be determined by **re-identification risk**, not merely keyword lists.

## 4. Where Sensitive Data Can Appear

An **unsafe** exposition (all values below are completely synthetic):

```text
# HELP demo_login_total Authentication events for the demonstration only.
# TYPE demo_login_total counter
demo_login_total{
  service="auth",
  customer_email="student@example.invalid",
  request_id="LAB-REQ-0001",
  api_token="FAKE-LAB-TOKEN-NOT-A-SECRET",
  status="success"
} 12
```

In a real `/metrics` response, each sample is written **on a single line**; the example is wrapped across lines for readability.

Fields not to overlook:

- **Metric name**: `my_customer_alice_requests_total` directly leaks the customer name.
- **Label keys**: `credit_card_last4` or `customer_email` can indicate sensitive data even if values are hidden on a dashboard.
- **Label values**: emails, IDs, tokens, URL queries, raw SQL.
- **Metric value**: balances, assets, medical conditions, or business events of an individual.
- **HELP/TYPE metadata**: `HELP` text or units may contain sensitive descriptions.
- **Exemplars**: span/trace IDs can lead to traces containing request details.
- **Annotations/alerts**: Go template strings copying labels to chat channels.
- **Logs**: query logs or HTTP request logs can record raw PromQL containing sensitive literals.
- **Service discovery metadata**: Pod/Service labels/annotations can be `labelmap`-copied into labels stored in TSDB.

### Why Labels Both Leak Easily and Consume Resources

Every combination of metric name + labels creates **one time series**. 10,000 customer IDs × 20 routes × 5 status codes can generate up to:

\[
10{,}000 \times 20 \times 5 = 1{,}000{,}000\ \text{series}
\]

for **a single Counter family**, not counting pods, buckets, or environments. High-cardinality labels both create **privacy risk** and inflate memory, WAL, TSDB index, remote write, and query time. Official Prometheus documentation also recommends against using emails/user IDs as labels: https://prometheus.io/docs/practices/naming/ .

## 5. Rule Number One: Design Safe Instrumentation Before Exposing Data

Initial example:

```python
# DO NOT DO THIS: each user/URL creates a series and can contain private data.
requests.labels(
    email=request.user.email,
    path=request.full_path,
    authorization=request.headers.get("Authorization"),
).inc()
```

Replace with a metric contract using **bounded dimensions that are safe within the monitoring scope**:

```python
from prometheus_client import Counter

requests = Counter(
    "service_http_requests_total",
    "Number of handled HTTP requests.",
    ["service", "method", "route", "status_class"],
)

requests.labels(
    service="checkout",
    method="GET",
    route="/orders/{order_id}",
    status_class="2xx",
).inc()
```

Only select `route` from the **router's static route template**; do not try to "strip numbers" from raw URLs and assume all GUIDs/emails/encoded IDs have been removed. When a route is unrecognized, use a constant `"unmatched"` or a predefined bucket.

### Do Not Put Secrets in HELP, Metric Names, or Exemplar Labels

Design reviews must inspect both names and metadata:

```text
# GOOD
service_db_connection_errors_total{db_role="reader"} 3

# DO NOT DO THIS — contains endpoint/credentials:
service_db_connection_errors_total{
  dsn="postgresql://demo:FAKE-PASSWORD@db.internal:5432/app"
} 3
```

If you need to debug a specific request, send IDs/sensitive details to **protected logs/traces** under a separate policy (which also requires redaction/auth/retention). Metrics only need aggregate counters/histograms to detect trends. Tracing is not a place where secrets may be freely logged either.

## 6. Distinguish Three Relabeling Stages Before Choosing a Filtering Tool

Prometheus has multiple label transformation points:

| Configuration | When Does It Run? | Does It Prevent Sensitive Data Entering Local TSDB? |
| --- | --- | --- |
| `relabel_configs` in `scrape_configs` | **Before scraping**, processes target labels from service discovery | Prevents **metadata promotion** to target labels, but does not filter labels sent by the exporter in its payload |
| `metric_relabel_configs` | **After scrape/parsing, before local ingestion**, processes samples | **Yes** for series dropped/labeldropped prior to ingest; raw `/metrics` is still exposed at the source |
| `write_relabel_configs` in `remote_write` | **Before remote sending**, after external labels | **Does not** remove data already in local TSDB; only limits remote copies |
| `external_labels` | Adds labels to external communication per semantics | Not a security filter and not automatically present on every local series |
| Recording rule/PromQL | **After ingest** | Does not remove stored raw data |
| Grafana panel transform | **After query** | Only changes presentation; source API still has the data |

### Critical Timeline

```mermaid
flowchart LR
  SD["Discovery labels"] --> TR["Target relabel"]
  TR --> GET["HTTP GET /metrics"]
  GET --> MR["Metric relabel"]
  MR --> TSDB[("Local TSDB + WAL")]
  TSDB --> WR["Write relabel"]
  WR --> R[("Remote backend")]
  TSDB --> Q["PromQL / HTTP API"]
  Q --> G["Grafana transform"]
```

From the diagram: `write_relabel_configs` **does not prevent** local query exposure; relying only on Grafana transforms is even weaker. The first line of defense must still be **not emitting sensitive data from the exporter**.

### Why Not Simply `labeldrop` Everything?

Because labels determine **time series identity**. Suppose there are two series:

```text
http_requests_total{route="/orders",method="GET",customer_id="A"} 8
http_requests_total{route="/orders",method="GET",customer_id="B"} 10
```

Dropping `customer_id` from both leaves **the exact same metric name + labels**. Within a single scrape there would be **duplicate samples/timestamps** for the same series; Prometheus can reject/log errors or ingest semantically wrong data. **`labeldrop` is not a `sum` operation**; it does not automatically add two Counters together into 18.

Instead: **fix the instrumentation** so the Counter is incremented across bounded dimensions right at the source, or **drop the entire metric family containing PII** until a replacement exists. If you are forced to temporarily drop a label that currently distinguishes series, you must test uniqueness and post-filter business data validity.

## 7. Block Unsafe Metric Families Before Ingestion

When you know a metric contains PII but cannot immediately fix the exporter, **prefer dropping the entire metric family** rather than deleting a distinguishing label and causing collisions.

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_login_total|demo_transaction_by_account'
        action: drop
```

Here, Prometheus still performs HTTP GET and receives the payload from the exporter, but after scrape parsing, samples with the names above are **discarded before being written to local TSDB**. Other metric families can still be ingested. A proper configuration **does not** make the exporter safe for anyone who can directly access `/metrics`.

### Be Careful with Regex and Naming

Prometheus relabeling regexes are **anchored** across the full string by default. Do not assume a regex `transaction` automatically matches every metric with that prefix/suffix. Check `promtool check config` output, test against real expositions, and compare pre/post sample counts.

### When an Allowlist Is Better Than a Denylist

If an exporter emits many uncontrolled metric families, a **positive allowlist** after reviewing names/types may be safer:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'service_http_requests_total|service_queue_depth|service_request_duration_seconds_(bucket|sum|count)'
    action: keep
```

This is **an alternative configuration**; do not run it together with a denylist in every situation without understanding the outcome. It drops **every metric not in the allowlist**, including newly added metrics needed for monitoring. After rollout, monitor `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, and the expected metric list to prevent silent data loss.

### Is `up` Dropped?

`up` and certain **series generated internally by Prometheus after scraping** are not processed like exporter samples inside `metric_relabel_configs`. Do not treat `up=1` as proof that metrics passing an allowlist are present.

## 8. `labeldrop`: A Conditional Defense Layer, Not Absolute Anonymization

If you have **proven** that certain labels are unnecessary and dropping them causes no collisions:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'debug_build|debug_session|temporary_correlation'
```

This configuration removes those **label names** from all samples of the scrape job. It does not inspect whether a label value contains PII; a label named `customer_name` with a different key will still pass through unless covered by another rule.

### Uniqueness Check Before `labeldrop`

Suppose there are three series:

```text
queue_depth{pod="a",queue="billing",debug_build="42"} 5
queue_depth{pod="b",queue="billing",debug_build="43"} 7
queue_depth{pod="c",queue="billing",debug_build="44"} 9
```

After dropping `debug_build`, `pod` still differs, so all three series remain distinguishable. However, if only `queue` remained after dropping, they would **collide**. Know the metric semantics: to get total queue depth, use a **recording rule** over safe raw series, or aggregate at the source; do not use `labeldrop` as summation.

### Why "Anonymized" Labels Are Still Not Enough

- Other labels can enable **re-identification** of a subject.
- A stable token/hash is still an identifier capable of linking events.
- HMAC/hashed account IDs remain vulnerable to lookup/correlation when the value space is small.
- Raw metadata or logs may still hold the original value.
- If the metric value itself carries the meaning of a single individual, removing a label does not ensure privacy.

**Anonymization** is a process evaluated against a threat model and legal/compliance policy, not another name for Prometheus `labeldrop`.

## 9. Target Relabeling: Preventing Metadata Promotion from Service Discovery

In Kubernetes, Prometheus discovery exposes many internal labels such as:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_label_app_kubernetes_io_name
__meta_kubernetes_pod_label_owner_email
__meta_kubernetes_pod_annotation_debug_token
```

The `__meta_*` labels are normally **temporary discovery metadata** and are not automatically converted into time-series labels on every scrape. Risk arises if the configuration contains overly broad rules:

```yaml
# RISKY: copies all Pod labels into TSDB labels.
relabel_configs:
  - action: labelmap
    regex: __meta_kubernetes_pod_label_(.+)
```

If a Pod label contains an email or customer code, `labelmap` can copy it onto **every series scraped** from that Pod, leaking metadata and exploding cardinality.

### Select Only Exact Required Operational Labels

For example, configure `kubernetes_sd_configs` with `role: pod`, then:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - source_labels: [__meta_kubernetes_pod_label_app_kubernetes_io_name]
    target_label: app
    action: replace

  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
    action: replace
```

The `pod` label can also reveal topology and generate churn; if per-Pod drill-down is unnecessary, consider aggregating in recording rules or service-level exporter metrics. Only keep `namespace`/`app` if that metadata is approved under data classification. Never copy arbitrary annotations into labels—especially debug annotations that might contain secrets.

### Note on Kubernetes Permissions

Do not place Kubernetes Secrets into Pod labels/annotations in the first place. Grant the Prometheus ServiceAccount list/watch permissions only on the required namespaces/resources—not blanket Secrets access just for service discovery. If sensitive metadata still exists, fix the Kubernetes manifests/controllers upstream first; relabeling is only a **spread-limiting layer**, not a substitute for hardening the Kubernetes API.

## 10. Custom Exporters and Textfile Collectors: Data Entering Through Side Paths

Besides web applications, Prometheus can scrape:

- Custom exporters pulling data from databases, queues, or APIs.
- Node exporter and the textfile collector reading `*.prom` files produced by cron/jobs.
- Kubernetes state metrics exporters converting labels/annotations into series.
- Blackbox/SNMP exporters using target query parameters.
- Pushgateway and gateways from other metrics pipelines.

A shell script running:

```bash
# DO NOT DO THIS: echoing a SECRET variable as a metric label.
printf 'backup_status{access_token="%s"} 1\n' "$ACCESS_TOKEN"
```

can create a file containing a plaintext secret that is then exposed by the textfile collector. **Never run this example with a real token.**

Safe alternative design:

```text
backup_status{job="nightly",result="success"} 1
backup_last_success_timestamp_seconds{job="nightly"} 1750000000
```

Do not turn bucket/object keys, database DSNs, webhook URLs, auth headers, or paths containing customer IDs into labels just for troubleshooting convenience. For exporters that accept arbitrary URLs via query parameters, enforce network restrictions and authentication; such endpoints can create **SSRF or send credentials to unintended destinations** if left open to untrusted callers.

## 11. OpenTelemetry Collector and Resource Attributes

OTel metrics carry **resource attributes** describing the service/process/host (e.g., `service.name`, `service.instance.id`, `k8s.cluster.name`) alongside **data-point attributes**. When converting OTLP to Prometheus, these attributes can:

- Be **promoted into labels** on every series.
- Appear on a metadata metric such as `target_info`.
- Be transformed/filtered/dropped at the Collector or Prometheus receiver.

A configuration that is **dangerous in environments with uncontrolled metadata** is enabling `promote_all_resource_attributes` for all resources. It can replicate `customer.id`, `container.id`, or debug tags across huge numbers of time series.

### Choose an Approved List of Resource Attributes

If Prometheus receives OTLP/HTTP directly, you can use:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - deployment.environment.name
```

This snippet depends on a Prometheus version with the OTLP receiver enabled and only makes sense if those fields are approved. Do not include personally identifying attributes in `promote_resource_attributes`. Even when not promoted, **resource metadata may still appear on `target_info`**, so **do not treat omission from the promotion allowlist as complete removal of sensitive data from the backend**.

### Collector as a Pre-Export Filtering Layer

With the OTel Collector, filter/transform processors can **delete resource attributes or data-point attributes before sending** to the Prometheus exporter/Remote Write. Configure the right metrics pipeline, verify ordering, and test thoroughly:

```yaml
processors:
  transform/remove_sensitive:
    metric_statements:
      - context: resource
        statements:
          - delete_key(attributes, "customer.email")
          - delete_key(attributes, "http.request.header.authorization")
```

This example uses the OTTL transform processor from Collector Contrib; check syntax and support for your exact version/distribution. **Deleting in the `resource` context does not automatically delete a data-point attribute of the same name**—you must check each context. This is a fallback layer, not an excuse for instrumentation emitting secrets into collectors/logs upstream.

## 12. Remote Write, Federation, and External Labels Expand the Blast Radius

Once Prometheus has ingested a series containing PII, two mechanisms can leak data into other systems:

**Remote Write** ships samples per the `remote_write` configuration, potentially to a backend managed by another team or platform.

**Federation** allows a higher-level Prometheus server to call `/federate` with `match[]` to pull source time series. If the source contains PII and the endpoint has broad access, merely specifying narrow selectors in a global config **is not server-side access control** against other callers hitting the endpoint.

### Filtering Specifically on the Remote Write Path

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_login_total|demo_transaction_by_account'
        action: drop
```

This is a **pre-send filter** applied after external labels; it does not make series already in local TSDB safe. The `example.invalid` URL is a placeholder—real auth/TLS/receiver setup is required. To prevent exposure from the start, fix instrumentation and `metric_relabel_configs`.

### External Labels Are Not a Place for Arbitrary Metadata

`global.external_labels` typically holds `cluster`, `replica`, and `environment`. Do not attach:

```yaml
global:
  external_labels:
    customer_email: "student@example.invalid" # DO NOT DO THIS
    api_token: "FAKE-LAB-TOKEN"                # DO NOT DO THIS
```

These labels can be attached to data during remote write/federation/alerts, widening the scope of exposure. Choose source labels that are **stable, bounded, and non-sensitive**. Verify actual output on the remote backend and Alertmanager; do not assume from a local raw query that external labels do not appear elsewhere.

## 13. Prometheus Query API: Exposing Labels Even When Dashboards Do Not Use Them

Prometheus does not only have `/api/v1/query` and `/api/v1/query_range`. Other APIs let callers inspect data:

| Endpoint | Returns | Risk If Labels Contain Sensitive Data |
| --- | --- | --- |
| `/api/v1/query` | Instant vector/scalar/matrix PromQL result | Returns exact labels of matching series |
| `/api/v1/query_range` | Series data across multiple evaluation timestamps | Exposes historical labels and values |
| `/api/v1/series` | List of labelsets matching selectors | Exposes label values **without needing sample values** |
| `/api/v1/labels` | Label names | Lists which sensitive labels exist |
| `/api/v1/label/{name}/values` | All values of a label within query range | Enumerates stored emails/account IDs |
| `/api/v1/metadata` | HELP/TYPE/unit metadata | Metadata may contain sensitive descriptions |
| `/api/v1/targets` | Targets, discovered labels, scrape URLs, and errors | Can expose internal topology/endpoints/metadata |
| `/api/v1/status/config` | Loaded configuration (YAML representation) | Can expose internal endpoints, relabeling logic |
| `/federate` | Selected series in exposition format | Can export broad series if endpoint is unprotected |

Note: time-range behavior of `/series` and `/label/.../values` may include series with no samples inside the exact window due to index/approximate time handling. Do not treat `result=[]` from an instant query as proof that index/historical metadata is clean.

### Example Using Only Synthetic Labels

```bash
curl -fsSG \
  --data-urlencode 'match[]=demo_login_total' \
  'http://127.0.0.1:9090/api/v1/series'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/labels'
```

These endpoints are **not "attack tricks"**; they are legitimate API features. Access/query permissions must therefore be based on data classification. Hiding a Grafana panel alone does not stop anyone who holds equivalent Query API access.

### Should You Use POST Instead of GET to Hide Queries Containing Secrets?

Prometheus supports POST form-data for several Query API endpoints. POST can avoid putting queries into URLs in some HTTP access logs, but **it does not make secrets in queries safe**: request bodies can still be logged by APM/proxies, query loggers, audit tooling, or Query Inspector. **Never place secrets inside PromQL selectors in the first place**; instead use non-sensitive operational labels and a properly gated business or tracing system.

## 14. PromQL Aggregation Does Not Remove Data Already in TSDB

Suppose you have raw metrics:

```text
demo_payment_requests_total{service="checkout",customer_email="one@example.invalid"} 30
demo_payment_requests_total{service="checkout",customer_email="two@example.invalid"} 50
```

A dashboard runs:

```promql
sum by (service) (
  rate(demo_payment_requests_total[5m])
)
```

The result may keep only the label `service="checkout"`, yet:

- Raw `demo_payment_requests_total` remains stored in local TSDB.
- `/api/v1/series` can still return the raw labelsets.
- `/api/v1/label/customer_email/values` can reveal the email addresses.
- A recording rule writing a new aggregate **does not delete** the raw series.
- Remote write may already have shipped a raw copy before the aggregate query ran.

**Aggregation is for analysis and performance, not access control or data sanitization**.

### PromQL `label_replace` Does Not Filter Source Data Either

A `label_replace` creates or modifies labels in the **expression result**; it does not alter samples already stored in TSDB. If users still have permission to query the raw metric, they can bypass the "safe" expression and query the original metric directly.

### A Useful Architectural Exception

If raw metrics are collected **inside a tightly protected environment**, and only a subset of **non-sensitive aggregates** is exported to a backend accessible to a broader audience, the boundary between those two systems can enforce data minimization. However, you must verify that the **viewer-facing backend/query gateway cannot reach the raw TSDB through any other path**, and that histogram/rate/label aggregation preserves valid business semantics without leaking small groups.

## 15. Query API Authorization: Do Not Use Dashboards as a Security Boundary

Prometheus can protect its web/API surface with **TLS and Basic Auth** via `--web.config.file`, or sit behind a reverse proxy/auth gateway. However, **requiring login does not mean Prometheus enforces per-label/per-tenant RBAC on its own**.

### Grant Permissions by Data Tier

| Tier | Need | Suitable Architecture |
| --- | --- | --- |
| Platform on-call | Raw host/pod/instance metrics | Protected internal backend, access auditing |
| Service team | Approved service/namespace metrics | Query gateway or tenant/project-scoped backend |
| Business viewer | Non-sensitive aggregate SLIs/KPIs | Datasource containing only safe aggregates, no raw access |
| Public status page | A few aggregated SLOs | Dedicated export API with only approved schema/fields |

A **viewer** who only views one dashboard but holds query permission on the entire Prometheus backend is **not** restricted to "only running the queries inside that panel". Review datasource and Query API permissions; do not rely on dashboard folder permissions as the sole mechanism to restrict data inside a datasource.

### Prometheus TLS + Basic Auth

Illustrative `web.yml` snippet:

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key

basic_auth_users:
  metrics_reader: "$2y$10$REPLACE_WITH_A_REAL_BCRYPT_HASH"
```

Start Prometheus with:

```text
--web.config.file=/etc/prometheus/web.yml
```

This is **not a runnable file until real TLS certificates and a real bcrypt hash are supplied**. Never put real passwords into documentation or use third-party hashing services for production secrets. `basic_auth_users` provides authentication **for the web/API**, not a rule saying "this user may only query label X". Add an auth proxy/RBAC/backend isolation appropriate to your organization, and always use HTTPS because Basic Auth does not hide username/password over plaintext HTTP.

### HTTP Endpoint Exposure Rules

- Never expose Prometheus `:9090`, Alertmanager `:9093`, or exporter `/metrics` to the public Internet by default.
- Place them behind a TLS proxy/ingress with proper authentication, authorization, and rate limiting.
- Only expose necessary endpoints; `--web.enable-admin-api` and `--web.enable-lifecycle` are normally kept **disabled**.
- For sensitive tenants, use **backend/tenant isolation** or a query gateway with real policy enforcement—do not treat regex selectors in dashboards as RBAC.
- Test direct access paths to Pod IPs, Service/LoadBalancer endpoints, port-forwarding, and internal APIs to prevent proxy bypass.

## 16. Grafana: Explore, Variables, and Datasource Permissions

Grafana renders charts, but it is also a **Query API access surface**. Features to review:

1. **Explore:** users with access can write arbitrary PromQL against permitted datasources.
2. **Dashboard variables:** dropdown lists of label values can expose customers/emails if a variable query lists `label_values(...)`.
3. **Query Inspector:** shows requests/responses, labelsets, and sometimes URLs.
4. **Panel legend/table:** `{{customer_email}}` or identifying labels can be printed in screenshots/shares.
5. **Data links/drilldowns:** URLs with query parameters carrying label values can be copied into chat/browser history/proxy logs.
6. **Dashboard export/JSON:** contains queries, variable definitions, and hard-coded literals.
7. **Snapshots/scheduled reports/sharing:** can create data copies outside normal day-to-day permissions.
8. **Grafana Alerting:** labels/annotations can be sent to contact points.

### A Common Risk: Restricting Only Dashboard Folders

Suppose you grant view access only to the `Service Overview` dashboard while still allowing queries against a Prometheus datasource containing sensitive raw metrics. A user with datasource query permissions can write another PromQL query via Explore or a new panel, depending on Grafana permissions. **Folder permissions do not automatically protect all underlying data in the datasource**.

Grafana Enterprise/Cloud offers **datasource permissions** and certain **Label Based Access Control (LBAC)** capabilities depending on edition/product support; do not assume every OSS version has the same features. See https://grafana.com/docs/grafana/latest/administration/data-source-management/ .

### Grafana Operational Policy

- Create datasources aligned with **data classification** and tenant/namespace scope.
- Restrict Query/Edit/Admin permissions on datasources, not just folders/panels.
- Review variables that query label values; allow only approved labels in dropdowns.
- Do not paste raw Query Inspector responses/query results into public tickets.
- Control exports, snapshots, report recipients, data links, and permalink lifecycles.
- When BI/public dashboards are needed, export **sanitized aggregate data** through a separate datasource.

## 17. Grafana Query History and Audit Logs Can Retain Queries Containing Secrets

Grafana Explore has **query history**, which can save executed expressions. Per current documentation, history is typically stored in the Grafana database according to a retention policy (for example, around two weeks for non-starred queries), while starred queries have a different lifecycle; never treat a default timeframe as the organization's **guaranteed data-deletion SLA**. Specific features and retention depend on version, configuration, and edition.

Suppose someone submits:

```promql
demo_login_total{api_token="FAKE-LAB-TOKEN-NOT-A-SECRET"}
```

Even as a query, that literal string can be stored in:

- Grafana query history/saved queries.
- Dashboard JSON/versions or browser copies/permalinks.
- Prometheus query log if enabled.
- Reverse proxy/WAF/ingress access logs when queries are sent via HTTP GET.
- Error reports/tracing/APM/query performance tooling.
- Screenshots, reports, or tickets pasted by users.

**Never rely on "the query matched no metric so it's safe"**. A literal secret can be logged before Prometheus returns an empty result. If exposure is suspected, follow the incident workflow including removing/restricting copies and **rotating credentials**, not just editing the query.

## 18. Prometheus Query Log: Useful for Debugging, but Increases Sensitive Surface

Prometheus supports a query log configured via `global.query_log_file`:

```yaml
global:
  scrape_interval: 15s
  query_log_file: /var/log/prometheus/query.log
```

The path must be writable by the process and have clear retention, rotation, and log shipping rules. The query log helps investigate expensive queries and usage, but it can contain **PromQL expressions, selectors, identifiers, and timing/caller-related metadata** depending on format/version. Do not enable broad logging without reviewing data classification.

### Exposure Mechanism via HTTP Access Logs

Given the request:

```text
GET /api/v1/query?query=demo_login_total%7Bapi_token%3D%22FAKE-LAB-TOKEN%22%7D
```

a reverse proxy can record the entire request URI, including the URL-encoded query string. URL encoding is **not cryptographic encryption**. Avoid putting secrets into PromQL literals, sample names/labels, URL parameters, or debug endpoints.

### Filtering Logs Properly

- Do not log Authorization/Cookie headers, Remote Write payloads, or OTLP bodies.
- At the reverse proxy, disable/mask query strings for sensitive paths or log **route/status/latency** instead of full URIs.
- If you must audit who queried metrics, retain **authenticated principal, timestamp, response status, and a coarse resource/query category** under a policy that avoids query text with secrets wherever possible.
- Restrict log read permissions by role, set appropriately short retention, and govern backups and log shipping destinations.
- Ensure exporter debug logs/traces do not accidentally log scrape URLs containing `?token=...` or exceptions containing credentials.

**Log redaction is defense-in-depth**. Log filters can miss URL encoding, nested JSON, Unicode escapes, stack traces, and variations of a secret. The strongest control remains never putting secrets into queries or labels upstream.

## 19. Alerting Rules and Alertmanager: Labels Follow Notifications

Prometheus generates alert instances from the vector labels of the rule expression. Rules can preserve/attach labels and render annotations with templates. If an input label contains PII, it can be forwarded through:

```text
Prometheus alert evaluation
  → ALERTS series / API
  → Alertmanager grouping/routing
  → email / chat / webhook / ticket
  → notification logs / retention / forwarding
```

### Example to Avoid

```yaml
groups:
  - name: unsafe-demo
    rules:
      - alert: DemoLoginFailures
        expr: demo_login_total > 10
        annotations:
          description: 'Failed logins for {{ $labels.customer_email }}'
```

Not only does this leak the label into Alertmanager, **the notification template actively copies PII** to recipients whose permissions may differ from TSDB access.

### Safe Design Pattern

```yaml
groups:
  - name: auth-sli
    rules:
      - alert: AuthServiceErrorsHigh
        expr: |
          sum by (service) (
            rate(service_auth_errors_total[5m])
          ) > 5
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Elevated authentication errors in service {{ $labels.service }}'
          runbook_url: 'https://runbooks.example.invalid/auth-error-rate'
```

This is an optional snippet, not an auto-running lab rule. It requires a clean `service_auth_errors_total` source from safe instrumentation, with data rates/thresholds aligned to SLOs. **Never dump `$labels` wholesale** in messages or templates as a debug dump because unreviewed labels could be included. Alertmanager routing labels should also avoid customer IDs/emails in `group_by` or receiver identifiers.

### Alertmanager Surfaces to Review

- `/api/v2/alerts` and the UI can reveal alert labels/annotations.
- Silences/matchers can contain literal label values.
- Webhook JSON payloads, chat bot logs, and third-party paging providers retain data under their own policies.
- Notification templates can transmit raw labels/annotations; render only approved fields.
- External labels on Prometheus can appear in outbound alerts depending on configuration.

Note: the `ALERTS` time series stores a copy of alert instance labels inside Prometheus; therefore **an unsafe alert rule can create an additional copy of PII right inside TSDB**.

## 20. Once Data Is in TSDB: Adding a Filter Does Not Erase History

Suppose Prometheus scraped metrics containing `customer_email` for 24 hours. Today you add:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: demo_login_total
    action: drop
```

Outcome:

1. **New samples of that metric** are not ingested after the configuration takes effect.
2. **Old samples can still exist** in TSDB blocks/head/index until handled by lifecycle retention/remediation.
3. `/api/v1/series` or past range queries can still discover them.
4. TSDB WAL, snapshots, remote write backends, object stores, file backups, and logs may retain copies.
5. Recording rules/alerts may already have created **derived series** or notifications containing labels from the old data.
6. Someone who previously had access may already have copied/exported the data; external copies cannot be recalled via Prometheus config alone.

### Why Can't a PromQL Query Delete Them?

PromQL is a query language, not a command to update or delete labels in TSDB. Functions like `label_replace`, `sum`, `without`, and `drop_common_labels` (if present in older versions) only transform the expression's output; **they do not remove metadata stored on disk**.

### Administrative Deletion API: Special Procedure, Not a Routine "Undo" Button

Prometheus provides TSDB admin APIs (when `--web.enable-admin-api` is enabled) for maintenance actions such as deleting series and cleaning tombstones. They can impact data integrity and **do not automatically delete copies** in WAL/snapshots/backups/remote systems. Only authorized operators should run them under incident/change control after verifying retention, backups, scope, and irreversible effects. Do not expose the Admin API publicly or run mass delete APIs casually to mask an instrumentation mistake.

### Impact Triage

| Where Data Already Exists | What to Do |
| --- | --- |
| Exporter currently emitting | Fix/remove instrumentation or disable the metric family; controlled rollback |
| Local Prometheus TSDB | Stop new ingestion, determine timeframe and remediation ownership |
| Remote-write/Mimir/Thanos/VictoriaMetrics | Contact backend owner to apply corresponding deletion/retention policy |
| Snapshots/backups/object store | Inventory and execute approved remediation without missing copies |
| Grafana dashboards/history/reports | Remove/restrict artifacts and access according to procedure |
| Alertmanager/chat/email/ticket | Identify recipients, propagation, and third-party retention |
| Proxy/query/debug logs | Redact/delete per retention, audit, and legal hold policies |
| Exposed secret | **Rotate/revoke immediately** per risk severity; do not wait for TSDB cleanup |

### Do Not Arbitrarily Shorten Retention

Changing Prometheus retention to "wipe quickly" can destroy vital SLO/forensics data, and still fails to address remote copies or anyone who already retrieved the data. Establish the **exposure window, recipient scope, and retention/incident-response obligations**, then execute an approved remediation plan.

## 21. Concrete Scenario: Pre-Ingest Filtering and Shrinking the Query Surface

A defense-in-depth strategy:

```mermaid
flowchart TB
  A["Instrumentation code review\nNo PII/secrets attached"] --> B["Exporter /metrics\nPrivate network"]
  B --> C["Prometheus target relabel\nSelect required metadata"]
  C --> D["Metric relabel\nDrop unsafe families"]
  D --> E[("Safer TSDB\nretention/backups")]
  E --> F["Query API / Grafana\nAuthZ, isolation"]
  F --> G["Safe dashboards / alerts\nOnly approved labels"]
  E --> H["Remote write / federation\nRestricted scope"]
  E --> I["Query logs\nRedaction + retention"]
```

### Protection Scope of Each Layer

**Code review:** prevents secrets at the source, drastically lowering leak probability across all downstream stages.

**Private exporter network:** callers outside the scraping plane cannot hit `/metrics` directly.

**Scrape relabeling:** stops unapproved metadata from entering TSDB; catches metric families carrying risky labels.

**Datasource isolation:** separates internal raw data from datasources used by viewers or tenants.

**Grafana/Alertmanager controls:** renders only reviewed labels; prevents uncontrolled sharing of query responses.

**Retention/audit:** tracks where data lives so incidents can be properly contained if they happen.

A single bypass path—such as a public `/federate` endpoint or broadly permitted pod port-forwarding—can render several downstream controls ineffective.

## 22. Lab: Demonstrating Risk with Completely Synthetic Data

The lab builds **one Python exporter** emitting classified metric families, and **two independent Prometheus servers** scraping **the same exporter**:

1. **Prometheus RAW**: intentionally applies no metric filtering to demonstrate what **must never be done with real data**.
2. **Prometheus SAFE**: uses `metric_relabel_configs` to **drop the unsafe metric family** and `labeldrop` a debug label proven not to cause collisions.

```mermaid
flowchart LR
  E["Demo Python exporter\nFAKE LABELS ONLY"] --> RAW["Prometheus RAW\nNo filter - demo only"]
  E --> SAFE["Prometheus SAFE\nMetric relabel before ingest"]
  RAW --> API1["/api/v1/series\ncustomer_email values visible"]
  SAFE --> API2["/api/v1/series\nunsafe family absent"]
```

### Lab Policy

- **All emails/IDs/tokens are synthetic strings**, such as `student@example.invalid` and `LAB-FAKE-TOKEN-NOT-SECRET`. Never use internal system data or real credentials.
- Host Prometheus ports bind only to `127.0.0.1`; the exporter publishes no host port.
- No remote write, federation, Grafana Cloud, email/webhooks, or storage systems outside Compose are used.
- The two TSDBs use **separate named volumes** so no series from RAW can "bleed" into SAFE through a shared data path.
- Never treat the RAW server as an acceptable production setup; it is an intentional control group using harmless data.
- **Do not run DELETE/clean_tombstones admin APIs** or treat synthetic samples as real incident data.

### Verification Matrix

| Test | RAW | SAFE |
| --- | --- | --- |
| `demo_login_attempts_total` with fake `customer_email` and `api_token` | **Present**, solely to show risk | **Absent** (family dropped before ingest) |
| `demo_service_requests_total` without PII | Present | **Present** |
| `demo_service_queue_depth` without PII | Present | **Present** |
| `demo_build_info` with fake `debug_session` | Has this label | Metric kept, **`debug_session` dropped** |
| `up{job="demo-exporter"}` | 1 when exporter healthy | 1 when exporter healthy |
| `/api/v1/label/customer_email/values` | Returns fake value | **Does not return** fake value when SAFE TSDB holds only lab data |

Key takeaway: **pre-ingest filtering prevents new PII series from forming in SAFE**, while RAW and the exporter itself still contain the synthetic data, proving why source hygiene and network isolation matter.

## 23. Create the Lab Structure and Directories

With Docker Engine/Desktop + Compose V2, inside a dedicated lab directory:

```bash
mkdir -p prometheus-sensitive-labels-lab/exporter
mkdir -p prometheus-sensitive-labels-lab/config
cd prometheus-sensitive-labels-lab
```

File layout:

```text
prometheus-sensitive-labels-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
└── config/
    ├── prometheus-raw.yml
    └── prometheus-safe.yml
```

### Versions

- `python:3.12-alpine` to run the exporter using Python's standard library.
- `prom/prometheus:v3.5.0` for the two Prometheus servers with separate TSDBs and Query APIs.
- Image tags are **illustrative only**, with no claim of being the latest release or production-hardened; check security advisories and pin approved digests before real deployment.

On Windows PowerShell you can create the equivalent directories with File Explorer/`New-Item`. These lab files are **learner-created examples**, not files that an automated worker writes outside the two lesson files.

## 24. Python Exporter: Generating Three Safe Metrics and One Synthetic Unsafe Metric

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()
FAKE_EMAIL = "student@example.invalid"
FAKE_TOKEN = "LAB-FAKE-TOKEN-NOT-SECRET"


def build_exposition():
    elapsed = max(0, int(monotonic() - START))

    lines = [
        "# HELP demo_service_requests_total Safe request counter.",
        "# TYPE demo_service_requests_total counter",
        (
            'demo_service_requests_total{service="checkout",'
            'route="/orders/{order_id}",code="200"} '
            + str(elapsed * 5)
        ),
        (
            'demo_service_requests_total{service="checkout",'
            'route="/orders/{order_id}",code="500"} '
            + str(elapsed)
        ),

        "# HELP demo_service_queue_depth Safe queue depth.",
        "# TYPE demo_service_queue_depth gauge",
        'demo_service_queue_depth{service="checkout"} 3',

        "# HELP demo_build_info Synthetic build info.",
        "# TYPE demo_build_info gauge",
        (
            'demo_build_info{service="checkout",version="1.0.0",'
            'debug_session="LAB-SESSION-ONE"} 1'
        ),

        "# HELP demo_login_attempts_total Unsafe label example, FAKE ONLY.",
        "# TYPE demo_login_attempts_total counter",
        (
            'demo_login_attempts_total{service="auth",'
            f'customer_email="{FAKE_EMAIL}",api_token="{FAKE_TOKEN}",'
            'result="success"} '
            + str(elapsed * 2)
        ),
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return

        payload = build_exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Lab Safety Notes

Only two static fake strings exist; nothing reads the environment, databases, request headers, Kubernetes Secrets, real user accounts, or credential files. The unsafe metric is created **intentionally** to practice detection, whereas in a real system you **must fix the exporter so it never emits that metric**, rather than intentionally generating PII for tests.

### Metric Names and Label Semantics

The two request Counters are already aggregated by the route template `/orders/{order_id}`, not by individual order IDs; distinct status codes produce two valid series. `demo_build_info` has only one series carrying `debug_session`, so dropping that label **creates no collision with another series** in the lab dataset. `demo_login_attempts_total` carries a fake email/token and will be dropped **as an entire family** on SAFE.

### Expected Query Throughput

On both RAW and SAFE:

```promql
sum by (service) (
  rate(demo_service_requests_total[1m])
)
```

will be close to **6 requests/s** once two samples have been scraped and Counter rates stabilize (5/s + 1/s), subject to scrape timing/extrapolation variance. Do not apply `rate` to the Gauge `demo_service_queue_depth`.

## 25. Prometheus RAW: Unfiltered Control Configuration

Create `config/prometheus-raw.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

**This configuration exists solely to demonstrate risk using synthetic data.** It ingests `demo_login_attempts_total` along with fake `customer_email` and `api_token` labels into **RAW's separate TSDB**. Never use a configuration like this for real metric families containing secrets or PII.

### What to Observe

Prometheus RAW accepts both safe Counters and the metric carrying risky fake labels. Querying `demo_login_attempts_total`, `/api/v1/series`, and `/api/v1/label/api_token/values` reveals the information even if no dashboard creates a panel for that metric.

## 26. Prometheus SAFE: Filtering Before Local Ingestion

Create `config/prometheus-safe.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: demo_login_attempts_total
        action: drop

      - action: labeldrop
        regex: debug_session
```

**Intentional ordering:**

1. Drop **all series** of `demo_login_attempts_total` before they enter TSDB.
2. For remaining series, drop the fake `debug_session` label verified not to cause collisions (in the lab there is only one `demo_build_info` series).
3. Keep the `service`, `route`, and `code` labels needed for PromQL and source identity intact.

### This Is Not Yet End-to-End Sanitization

The `demo-exporter:8000/metrics` exporter still emits the fake labels **in its HTTP payload** before SAFE filters them. Anyone able to reach the exporter directly still sees them. Therefore production requires **fixing instrumentation**, combined with network policy/auth to protect the exposition endpoint; `metric_relabel_configs` is a stopgap when the source is not yet fixed.

### Why Not Filter by the Fake Value?

A regex matching the literal `LAB-FAKE-TOKEN-NOT-SECRET` only blocks one known string and lets new values slip through. **Filtering by data contract/metric family or entire label policy** is far more reliable than blacklisting individual secret values with regex. If you want to retain login attempt counts, fix the exporter to emit an **aggregated Counter without customer/email/token**, and allow that new metric into TSDB; do not try to strip email and merge two user Counters via label manipulation.

## 27. Compose: Two Isolated TSDBs for Safe Experimentation

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prom-raw:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus-raw.yml:/etc/prometheus/prometheus.yml:ro
      - raw-tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

  prom-safe:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-safe.yml:/etc/prometheus/prometheus.yml:ro
      - safe-tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  raw-tsdb:
  safe-tsdb:
```

### Ports and Trust Boundaries

| Host URL | Data | Purpose |
| --- | --- | --- |
| `http://127.0.0.1:9091` | Prometheus RAW | Control group **with fake sensitive values only** |
| `http://127.0.0.1:9090` | Prometheus SAFE | Verify labels are blocked prior to ingestion |
| `http://demo-exporter:8000/metrics` | Raw exporter inside Compose network | Not published directly on the host |

**Never use this Compose setup as-is in production.** Even though ports bind to loopback, Docker/host users with corresponding privileges can access them, and TSDB volumes retain data unless cleared per policy. The lab omits TLS/auth only because it uses synthetic data.

### Why Not Share a TSDB Volume?

Two Prometheus processes must never write to the same TSDB directory, and sharing data would obscure which series were blocked right at ingestion. Independent `raw-tsdb` and `safe-tsdb` volumes guarantee that when SAFE queries show filtered data, that outcome comes from **its own pre-ingest metric relabeling**, not from "deleting series" out of RAW.

## 28. Validate Configuration with promtool and Start Up

Inside `prometheus-sensitive-labels-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-safe \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

### Readiness Check

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

If a container enters a restart loop:

```bash
docker compose logs --tail=80 demo-exporter
docker compose logs --tail=80 prom-raw
docker compose logs --tail=80 prom-safe
```

`promtool check config` only proves that **configuration schema and syntax are valid**; it does not verify that the exporter serves valid data, that series are sanitized, or that privacy policies are satisfied. The subsequent checks are **runtime verification** steps to perform on the learner's machine.

### Inspect the Exporter Inside the Container

No need to publish port 8000 to the host:

```bash
docker compose exec demo-exporter python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Expect both the **fake sensitive label values** and the safe metric families to appear in the raw exposition. That is why **unrestricted access to production exporters must never be allowed**, even when downstream SAFE filters them out.

## 29. Experiment 1: RAW Query API Can Enumerate Fake Labels

### Check All Series of the Intentionally Unsafe Metric

```bash
curl -fsSG \
  --data-urlencode 'query=demo_login_attempts_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

After a successful scrape, the JSON result typically contains:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "demo_login_attempts_total",
          "customer_email": "student@example.invalid",
          "api_token": "LAB-FAKE-TOKEN-NOT-SECRET",
          "result": "success",
          "service": "auth",
          "job": "demo-exporter",
          "instance": "demo-exporter:8000"
        },
        "value": [1750000000, "42"]
      }
    ]
  }
}
```

**The timestamp/value numbers illustrate the structure only**, not an exact required server response. The point to observe is that the labelset mirrors what the exporter emits; what panels omit, the API still reveals.

### `/series`: Seeing Fake PII Without Needing Sample Values

```bash
curl -fsSG \
  --data-urlencode 'match[]=demo_login_attempts_total' \
  'http://127.0.0.1:9091/api/v1/series'
```

The endpoint returns matching labelsets; any `customer_email`/`api_token` present in the index can be exposed to callers with matching API access.

### `/label/{name}/values`: Enumerating Values in One Request

```bash
curl -fsS \
  'http://127.0.0.1:9091/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9091/api/v1/label/api_token/values'
```

Expect the lists to contain the **fake values**. If these were real secrets or PII, this would be a security incident—not an "unenabled Grafana feature". Never perform similar enumeration on production without authorization and an approved audit task.

### Verify Safe Metrics Still Have Data

```promql
sum by (service) (
  rate(demo_service_requests_total[1m])
)
```

The result is close to **6 requests/s** once enough samples exist, proving RAW has no problem scraping the source Counters.

## 30. Experiment 2: SAFE Retains Only Allowed Metric Families and Labels

Query `http://127.0.0.1:9090`:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_login_attempts_total' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'match[]=demo_login_attempts_total' \
  'http://127.0.0.1:9090/api/v1/series'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/api_token/values'
```

Expect **empty results** for `demo_login_attempts_total` and the fake labels that existed solely on that metric. The API may return `status="success"` with `result=[]`/`data=[]`; that is the **intended outcome**, not a query failure.

### Verify `labeldrop` Removes Only the Debug Label

```bash
curl -fsSG \
  --data-urlencode 'query=demo_build_info' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect `demo_build_info{service="checkout",version="1.0.0",job="demo-exporter",instance="demo-exporter:8000"}` to remain present and **`debug_session` to be absent**. On RAW, `demo_build_info` includes `debug_session="LAB-SESSION-ONE"`.

### Verify Safe KPIs Were Not Accidentally Dropped

```bash
curl -fsSG \
  --data-urlencode 'query=demo_service_queue_depth' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=sum by(service)(rate(demo_service_requests_total[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

The Gauge should still equal **3**, and the Counter rate close to **6 req/s**, provided enough samples exist and the app is running. "Filtering well" by **dropping all data needed for operations** is unacceptable.

### Prove Scraping Remains Healthy Even Though the Sensitive Metric Is Dropped

```promql
up{job="demo-exporter"}
```

This should equal 1 on both RAW and SAFE while the exporter is responsive. `up=1` does not mean every raw series was ingested; the exact goal on SAFE is to **prevent unauthorized series**.

## 31. Experiment 3: Comparing Sample Counts and Controlling Side Effects

On each Prometheus server:

```promql
scrape_samples_scraped{job="demo-exporter"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-exporter"}
```

These two metrics show how many samples Prometheus **scraped before relabeling** and how many **remained after metric relabeling**. In the lab dataset, SAFE drops the samples of `demo_login_attempts_total`; `labeldrop` only modifies labels, so by itself it does not reduce sample count. Self-generated scrape series are not counted as exporter samples.

### A Drop-Ratio Metric (For Targeted Auditing Only)

```promql
(
  scrape_samples_scraped{job="demo-exporter"}
  -
  scrape_samples_post_metric_relabeling{job="demo-exporter"}
)
/
scrape_samples_scraped{job="demo-exporter"}
```

A zero denominator or empty scrape source can produce NaN/no-data; never treat that as "no leaks". This KPI only measures filtered sample volume; **it does not prove the remaining metrics are free of PII**. Label/metadata audits and code changes are still required.

### Do Not Write Suspected Label Values to Logs During Testing

In production, a compliance test can use a **test harness that classifies types/counts matches** and records only PASS/FAIL or offending series counts, rather than dumping full label values containing secrets into CI logs. In a purely synthetic lab, printing values for illustration is acceptable; never copy that habit into production with real data.

## 32. Experiment 4: Why Adding a Filter Today Does Not Delete RAW History

In a **synthetic-data lab**, suppose `prom-raw` scraped for 15 minutes. You then edit `prometheus-raw.yml` to add `metric_relabel_configs` dropping the metric family and reload/restart Prometheus **without deleting the named volume**.

Immediately after the change:

- An instant query for `demo_login_attempts_total` may still return old samples via **lookback/staleness** for a period depending on restart/scrape behavior.
- Querying `/api/v1/query_range` over the **preceding 15 minutes** can still show previously ingested labels/series.
- `/api/v1/series` can return old labelsets still held in the index/retention.
- Nothing changed at the exporter `/metrics` endpoint because the source was not modified.

If SAFE is clean afterward while RAW still holds historical data, **that accurately illustrates historical persistence**. Real systems require incident response across retention/backups/remote copies and authorized remediation decisions; do not enable the admin delete API just to clean up a demo.

## 33. Less-Obvious Exposure Paths: Exemplars, Traces, Service Discovery, and External Notifications

### Exemplars Are Not Ordinary Labels

A Histogram/Counter observation can carry an **exemplar** containing a trace/span ID to jump from a chart to a tracing backend. This is valuable for root-cause analysis, but:

- Trace IDs are **reference keys** and should not be attached as labels on every time series.
- The tracing backend may hold HTTP headers, URLs, user attributes, or DB statements unless instrumentation strips them.
- Users allowed to view metrics **should not by default gain trace access** across all tenants.
- Grafana data links from exemplars can open traces containing sensitive data if trace backend auth is weak.

**Design:** keep exemplar metadata minimal, never put bearer tokens/user emails in exemplar attributes, and enforce independent authorization on the tracing backend.

### Service Discovery / Target Pages

Kubernetes service discovery labels or `__param_*` / `__address__` can carry URLs/ports/annotations. Prometheus target pages and the Targets API can expose **internal hostnames, metadata, and scrape failure details**, even when `metric_relabel_configs` drops a metric family. Never put credentials in target query strings; use `authorization.credentials_file`/`basic_auth.password_file` or an appropriate workload identity mechanism.

### Exporter Debug Endpoints

A Go exporter may expose `/debug/pprof`; another exporter may accept a target via query parameters; a service `/health` endpoint may return detailed config. **Do not** treat `/metrics` as the only endpoint requiring access restriction. Audit all routes/listening ports, debug flags, and ingress/pod Services.

### Notification Destinations

Chat/email/webhook providers may:

- Have retention outside the control of the TSDB owner.
- Record webhooks in audit logs and delivery retries.
- Admit new channel members after the original alert fired.
- Copy content into tickets/search indexes.

**Send only summaries, runbook links, and approved operational labels**—never raw emails, sessions, tenant secrets, full label dumps, or tokenized URLs.

### Dashboard Screenshots and CSV Exports

A rendered panel can be screenshotted, exported to CSV, or attached to reports. Even if backend query permissions are later revoked, those images/files may persist. Data **permitted to be viewed on shared channels** must therefore be pre-aggregated and approved, rather than relying on URL expiration.

## 34. Detective Controls: Policies and Negative Tests

You cannot prove "zero PII" with a few regexes alone. However, you can build a layer of **automated checks** to catch common mistakes before release.

### Label Policy Aligned with Analytical Purpose

Example:

| Metric Family | Allowed Labels | Labels Requiring Review / Prohibited |
| --- | --- | --- |
| `service_http_requests_total` | `service,method,route,status_class,cluster` | `user_id,email,session,token,raw_path` |
| `service_auth_errors_total` | `service,result,reason_category` | `username,password,ip_full,auth_header` |
| `service_queue_depth` | `service,queue_role,region` | `order_id,account_id,payload_id` |
| `service_db_connections` | `db_role,service,cluster` | `dsn,password,connection_string` |
| `service_request_duration_seconds_bucket` | `service,method,route,le` | `request_id,trace_id,customer_email` |

A **per-metric-family allowlist** beats a global regex blocking `token`: a key like `id` might be an acceptable operational `pod` identifier on raw metrics, yet be an inappropriate `customer_id` elsewhere.

### Negative Tests Against Reintroduction

Create synthetic fixtures, run them through the pipeline, and assert:

1. Safe expositions contain none of the label names `customer_email`, `api_token`, `authorization`, or `request_id`.
2. The viewer backend's `/api/v1/series` contains no labels outside policy.
3. Critical metric families still produce accurate data/rates and were not over-dropped.
4. `labeldrop` creates no duplicate series across targets.
5. Grafana dashboard JSON/variables contain no selectors/legends displaying sensitive labels.
6. Alertmanager templates never render raw `$labels` and have no PII destinations.
7. Remote backends contain no out-of-scope samples after `write_relabel_configs`/routing.
8. Query/proxy logs do not record Authorization headers or query strings containing real data.

### Testing Against Real Data Must Avoid Creating Extra Sensitive Copies

CI scanners or audit scripts **should not print full offending values** to logs. Keep output like:

```text
Policy: prometheus-labels/checkout-v3
Checked: 42 metric families
Unexpected label keys: 2
Offending series count: 17
Verdict: FAIL
Values: REDACTED
```

Label key counts and names are enough for developers to fix issues through a secure channel; do not create extra "evidence copies" holding emails/tokens inside GitHub Actions logs, build artifacts, or public issue trackers.

### When Label Names Alone Are Not Enough

Sensitive values can hide inside `path`, `error`, `info`, `instance`, or metric HELP text. Scanning key names is **not sufficient**. You need instrumentation reviews, structured field classification, pattern checks on **synthetic/test data**, and tightly governed sampling under authorized oversight. Avoid scanning all production raw metrics and dumping unredacted findings into a new channel.

## 35. Incident Runbook: Labels, Query Responses, or Logs Have Exposed Data

### Quick Decision Table

| Finding | Priority Action | What Not to Do |
| --- | --- | --- |
| Exporter emits real API key/token | Block source, **revoke/rotate key**, restrict access | Simply hide the Grafana label and call it resolved |
| User email appears in TSDB labels | Stop creating new series, assess scope/retention | Drop a label causing untested collisions |
| Public `/api/v1/label/.../values` | Tighten network/auth/authorization immediately | Treat shared Basic Auth as per-tenant isolation |
| Query log contains literal secret | Lock down log read/shipping access, rotate/revoke, remediate per policy | Paste raw logs into public tickets |
| Grafana dashboard/report exposes PII | Restrict sharing, review variables/links/query permissions | Delete the panel while ignoring TSDB |
| Alert notification sends user emails | Disable unsafe template, trace recipients/propagation | Delete the alert while ignoring chat/webhook copies |
| Remote backend received sensitive labels | Contact backend owner, apply retention/deletion policy | Assume `write_relabel` retroactively erases remote data |
| Excess labels promoted from Kubernetes | Roll back `labelmap`, fix source manifests | Drop all labels and lose source identity |
| Aggregate query masks underlying PII | Inspect raw TSDB/API and datasource permissions | Use an aggregated query result as proof data is "clean" |

### Step 1 — Identify Data Type and Sensitivity Level

Distinguish secrets that can be exploited immediately (tokens/passwords) from emails/identifiers/metadata, yet **never delay containment** while completing full verification. Record the **metric family, environment, timeframe, source data, and potential copy locations**, using redacted identifiers in tickets.

### Step 2 — Contain Propagation Paths

- Temporarily disable the metric family or deploy fixed instrumentation.
- Restrict access to exporter `/metrics`, Prometheus Query API, `/federate`, remote receivers, and Grafana datasources according to role.
- Disable notifications/templates or scheduled reports forwarding raw labels.
- If credential exposure is suspected: **rotate/revoke per incident policy** without waiting for historical investigation to finish.
- Do not blindly shut down all monitoring while critical SLOs/alerts depend on it; choose targeted isolation with fallback coverage.

### Step 3 — Stop New Ingestion

Prefer a code fix. Until deployed, add `metric_relabel_configs` to drop the unsafe family before local TSDB. If data flows remotely, check `write_relabel_configs`/routing and backend ingest rules per topology. Validate with `promtool` and **negative tests using synthetic labels**, never printing secrets into logs.

### Step 4 — Inventory All Copies

```text
Exporter → Collector/receivers → local TSDB/WAL
         → remote write/federation → backend/object store
         → PromQL Query API → Grafana panels/Explore/report
         → recording/alert rules → Alertmanager/chat/ticket
         → query logs/proxy logs/APM/CI → backups/snapshots
```

Each owner confirms presence and retention policy; track status as "verified/pending/out of scope" rather than assuming no copies exist because an endpoint returned an empty result.

### Step 5 — Historical Data Remediation

Follow the playbooks of security/privacy/storage owners to restrict permissions and apply appropriate deletion or retention policies across **local TSDB, remote backends, object storage, backups, logs, and notifications**. Never invoke admin delete/clean tombstones casually; doing so can affect other monitoring data and does not guarantee removal of every copy.

### Step 6 — Verify Clean New Data and Critical Metrics

On the **sanitized backend**:

```promql
sum by (service) (
  rate(demo_service_requests_total[5m])
)
```

to verify KPIs remain accurate. Simultaneously inspect `/api/v1/series`, labels/values, raw exporter output, and remote data within authorized scope to confirm **no further recreation of sensitive series**. Do not treat success/no-data on one query as verification that all historical copies have been addressed.

### Step 7 — Notification and Evidence

Per internal procedures and applicable law, determine who must be notified (security, privacy, data controller, backend owners, customers/regulators if obligated). Evidence must be **redacted**, access-controlled, audit-trailed, and retention-governed; avoid spreading data further through incident reports.

### Step 8 — Prevent Recurrence

Add metric schema/label tests in CI, review Kubernetes labelmaps, OTel resource promotion, Grafana permissions, Alertmanager templates, and query/proxy log policies. Assign explicit owners for sensitive metric families, remediation deadlines, regression tests, and rollback plans.

## 36. Hardening Roadmap in a Running System

### Phase A — Inventory

1. List exporters and metric families per team, including custom/textfile/Pushgateway/OTel.
2. Classify labels by service/environment/identity; pinpoint user/account IDs and secrets.
3. Audit access permissions on exporter HTTP endpoints, Prometheus Query API, Grafana datasources, and Alertmanager.
4. Locate overly broad `labelmap` rules or `promote_all_resource_attributes`.
5. Inventory remote write/federation paths, long-term storage, snapshots, and logging sinks.

### Phase B — Design Safe Contracts

1. Standardize metric names, allowed labels, units, cardinality budgets, and aggregation grain.
2. Update instrumentation to use route templates, status classes, and service/cluster/role labels.
3. Exclude user/account IDs as metric dimensions; route per-user drill-down needs to properly controlled business or tracing systems.
4. When temporary filtering is unavoidable, choose **dropping the metric family** rather than collision-prone `labeldrop`.
5. Align datasource/backend tenant boundaries with reader groups.

### Phase C — Staging and Canary

1. Build synthetic sensitive fixtures similar to the lab—never use real secrets.
2. Run `promtool check config`, test scrapes, and negative API checks.
3. Compare baselines of `scrape_samples_scraped`/`post_metric_relabeling` and expected KPI lists.
4. Test recording/alert rules, Grafana variables/permissions, and remote-write scopes.
5. Test new Kubernetes label/annotation changes, OTel resource attributes, and new exporter deployments.

### Phase D — Rollout and Monitoring

- Roll out job by job / namespace by namespace; avoid wiping out observability because an allowlist regex missed a metric name.
- Monitor sample counts, TSDB head series, ingest errors, rule evaluation failures, and query data freshness.
- Review raw exporter output, query access scope, and alert templates after every change.
- Never log offending values when scanning production.
- Maintain a rollback path that restores only safe metrics—never re-enable source instrumentation that leaked secrets.

### Phase E — Periodic Audits

Monthly or quarterly per policy, audit the **metadata/labels inventory, Grafana datasource permissions, query/report sharing, Alertmanager receivers, remote backend access, retention/backups, and CI schema tests**. Never assume a one-time filter exempts future exporters or service discovery rules from inspection.

## 37. Practice Exercises and Answers

All questions assume **no real credentials or PII** in the prompt data. When working in the lab, use only synthetic values such as `example.invalid` or `LAB-FAKE-*`. The objective is practicing how to reason about **where risk lives before and after ingestion**, rather than memorizing a single regex.

### Exercise 1 — Is an email label safe if only internal viewers see it?

An exporter emits `http_requests_total{user_email="student@example.invalid"}`. The team says "it's internal-only, so it's fine." Comment?

**Answer:** **insufficient**. Email is a dimension that does not belong in TSDB labels due to privacy/cardinality risk and multiple internal access paths. Aggregate by route/status/service and query per-user details in a system with appropriate authorization and retention.

### Exercise 2 — After hiding a panel, is the label gone?

Grafana removes the `customer_email` column from a table. Does Prometheus `/api/v1/series` still see the label?

**Answer:** **it can still be visible**. Grafana transforms only alter presentation after the Query API; they do not delete the raw labelset from TSDB/index.

### Exercise 3 — Is `sum without` redaction?

`sum without(customer_email)(metric)` returns results without email addresses. Has PII been removed from the database?

**Answer:** **no**. The query result is aggregated; raw samples and metadata still exist and can be queried via other endpoints.

### Exercise 4 — Which endpoint enumerates label values?

On an accessible Prometheus server, which API reveals all values of the `customer_email` label?

**Answer:** `GET /api/v1/label/customer_email/values`, along with `/api/v1/series` which can show full labelsets. Access policy must therefore protect the Query API, not just panels.

### Exercise 5 — Does target relabeling filter labels inside an exporter?

An exporter emits `metric{api_token="FAKE"} 1`. Will configuring `relabel_configs` solely on `__meta_kubernetes_*` remove this label from the sample?

**Answer:** **no**. Target relabeling processes discovered target labels prior to scraping. Labels inside exporter payloads require fixing instrumentation or applying `metric_relabel_configs` after scraping/before ingestion.

### Exercise 6 — Distinguish `metric_relabel_configs`

When does metric relabeling run, and does it stop sensitive data before the raw exporter HTTP response is sent?

**Answer:** it runs **after scrape parsing but before local TSDB ingestion**; it does not stop the exporter from emitting sensitive data on `/metrics`.

### Exercise 7 — Where does write relabeling block data?

`write_relabel_configs` drops `unsafe_metric`. Do previously ingested samples on the local Prometheus disappear?

**Answer:** **no**. Write relabeling only limits samples sent to the remote endpoint; the local raw TSDB still holds the data.

### Exercise 8 — Why can `labeldrop` cause errors?

Two series differ only by `account_id`; after dropping that label they share the same metric name + labels. What happens?

**Answer:** **collisions/duplicate timestamps, corrupted samples, or ingest errors**. `labeldrop` does not automatically sum values. Fix instrumentation or drop the metric family instead of expecting Prometheus to aggregate automatically.

### Exercise 9 — When is `labeldrop` relatively safe?

Metrics `build_info{pod="a",debug_build="42"}` and `build_info{pod="b",debug_build="43"}` have no other series sharing `pod`. Can `debug_build` be dropped?

**Answer:** potentially **if uniqueness has been verified** to remain guaranteed by `pod` and business semantics stay valid; impact during rollouts/restarts/metadata updates must still be tested.

### Exercise 10 — Kubernetes labelmap

What is risky about writing `action: labelmap` with regex `__meta_kubernetes_pod_label_(.+)`?

**Answer:** all Pod labels can be promoted into TSDB labels, including PII/debug metadata and high-cardinality values. Explicitly map only approved `namespace`/`app`/`cluster` labels instead.

### Exercise 11 — OpenTelemetry resource promotion

Does omitting `customer.email` from `otlp.promote_resource_attributes` guarantee the email never reaches a Prometheus OTLP receiver?

**Answer:** **no**. Resource metadata may still appear on `target_info` or via another processor/exporter; filter upstream at the SDK/Collector before export and verify the backend.

### Exercise 12 — Can HELP text leak information?

An exporter HELP string contains a database DSN with a password, though the metric labels are safe. Is there a risk?

**Answer:** **yes**. HELP/metadata is part of the exposition and can leak via `/metrics`, metadata APIs, and logs; secrets must never appear in any telemetry field.

### Exercise 13 — Basic Auth and label-based RBAC

Prometheus enables `--web.config.file` with Basic Auth. Can you assume user A can only view `team="a"` labels?

**Answer:** **no**. Basic Auth authenticates web/API access; it does not provide per-label or per-tenant query authorization. Enforced gateway/backend isolation or policies are required.

### Exercise 14 — Dashboard folder permissions

A viewer can only open the "Public KPIs" folder, yet the Prometheus datasource is full of raw metrics. Is the viewer prevented from querying other metrics?

**Answer:** **not necessarily**, especially if the viewer still holds `datasources:query`/Explore query rights. Check datasource permissions and backend access scope; do not use folder permissions as the sole boundary.

### Exercise 15 — Data in query strings

Someone pastes a real token into `/api/v1/query?query=metric{token="..."}` to search for a series. Where can it leak?

**Answer:** HTTP proxy/access logs, Prometheus query logs if enabled, Grafana query history, browser history/permalinks, and debugging/tracing/APM tools. URL encoding offers no protection.

### Exercise 16 — Does switching from GET to POST solve everything?

A query containing a secret is sent via POST instead of GET. Is it completely safe now?

**Answer:** **no**. HTTP bodies, query loggers, APM, CI logs, or saved dashboards can still capture the text. The right rule is **never put secrets into queries**.

### Exercise 17 — Alert templates

An alert annotation uses `{{ $labels.customer_email }}`, and the receiver is a public channel. What happens?

**Answer:** PII from TSDB labels gets forwarded into Alertmanager/webhooks/chat/logs and creates extra persisted copies. Use safe service/runbook labels and restrict recipients.

### Exercise 18 — Do alert labels create another series?

An alert fires with an email label. Can Prometheus generate an `ALERTS` metric containing that label too?

**Answer:** **yes**. Synthetic `ALERTS` series carry alert labels, so unsafe alerting rules multiply where sensitive labels are stored.

### Exercise 19 — Is the raw exporter still exposed after metric relabeling?

Prometheus SAFE successfully drops `demo_login_attempts_total`. Will someone issuing a direct GET to the exporter `/metrics` see the fake sensitive values?

**Answer:** **yes** in the lab; metric relabeling runs **after the exporter has already emitted the data**. Fix the source and protect the exporter endpoint.

### Exercise 20 — Expectations across the two lab TSDBs

What do queries for `demo_login_attempts_total` return on RAW vs. SAFE?

**Answer:** RAW has series with fake `customer_email`/`api_token`; SAFE returns no series because `metric_relabel_configs` drops the whole family before ingest, while `demo_service_requests_total` remains present on both.

### Exercise 21 — Relabel sample counts

On SAFE, `scrape_samples_scraped` is larger than `scrape_samples_post_metric_relabeling`. Does that mean all remaining series passed privacy review?

**Answer:** **no**. It only proves some samples were dropped before ingestion; it says nothing about the remaining samples or other metadata. Label inventories, policy tests, and source reviews are still needed.

### Exercise 22 — Metrics ingested before the filter existed

RAW scrapes a metric containing a fake label for 1 hour. Then you add a drop rule and restart Prometheus while keeping the TSDB volume. Can a range query back 1 hour still see the label?

**Answer:** **yes**, until historical data is handled through retention or remediation. Filters do not retroactively delete previously stored samples.

### Exercise 23 — Remote Write copies

Local TSDB already ingested an email label and shipped it to Mimir/Thanos Receive. The team fixes only local metric relabeling. What else must be done?

**Answer:** assess the data already residing in the remote backend, tenants, backups, retention, and backend owners for approved remediation; fixing local filters only stops new data and does not erase old remote copies.

### Exercise 24 — Source metrics split by customer

Two Counters were split per customer, and you drop `customer_id` while keeping the same service/route/status. Should the remaining value be treated as total business traffic?

**Answer:** **no**. `labeldrop` does not aggregate; duplicate/OOO risks arise. Aggregate in instrumentation over non-sensitive dimensions, or use recording rules inside a protected raw-ingestion boundary and export aggregates outward.

### Exercise 25 — Does Query API `result=[]` mean data is deleted?

An instant query on SAFE returns empty. Can you declare all historical copies/logs deleted?

**Answer:** **no**. Check query ranges, index/series metadata, logs, snapshots, and remote copies—not to mention raw exporter output. One empty endpoint is not proof of complete erasure.

### Exercise 26 — Secrets in scrape URLs

An exporter has the URL `https://exporter.internal/metrics?token=...`. Is putting a real token in the query string a good choice?

**Answer:** **no**. URLs can leak via targets, APIs, access logs, and proxies. Use supported authentication mechanisms like `authorization.credentials_file`, Basic Auth password files, TLS, or workload identity, while still restricting access and logging.

### Exercise 27 — Can aggregated data still be sensitive?

An aggregated metric contains no emails, yet each time series uniquely describes one small customer. Is zero business exposure guaranteed?

**Answer:** **no**. Data can be inferred from small cohorts or correlated labels; apply classification, thresholds, coarsening, RBAC/tenant isolation, and review with privacy owners.

### Exercise 28 — Exposed token after series deletion

A real API token appeared in an alert notification before being deleted from Prometheus. Is deleting local TSDB enough?

**Answer:** **no**. You must revoke/rotate the token, check Alertmanager/chat/webhooks/logs/backups, and execute the incident process. The token may still exist in copies outside TSDB.

### Exercise 29 — Auditing policy test logs

A CI scanner detects 17 series carrying a sensitive label. Should it log all label values as evidence?

**Answer:** **no**. Log label keys, policy ID, counts, and redacted evidence in a restricted channel; raw offending values should only be handled under an authorized security process.

### Exercise 30 — End-to-end verification workflow

List at least six steps when rolling out sensitive-data leak prevention in Prometheus.

**Answer:** (1) fix instrumentation; (2) review resource/SD labels; (3) block unsafe metrics before ingest; (4) verify Query/Series/Label APIs and raw exporters; (5) protect Grafana datasources/Alertmanager/query logs; (6) audit remote copies/retention/backups; (7) verify safe KPIs still work; (8) establish negative tests/monitoring and incident response.

## 38. Production Checklist: From Origin to Final Copy

### A. Instrumentation and Metric Contracts

- [ ] Never emit API keys/passwords/cookies/auth headers/private keys in metric labels, HELP text, names, or values.
- [ ] Keep emails, customer/account IDs, full IPs/URL queries, and personal data out of uncontrolled labels.
- [ ] Use route templates instead of raw request paths, and status categories instead of request-specific strings.
- [ ] Metric families have clear **owners**, schema reviews, intended audiences, and data classifications.
- [ ] Per-metric-family label allowlist/denylist policies exist, not merely a single global regex blacklist.
- [ ] Counter/Gauge/Histogram semantics are understood before merging or dropping labels.
- [ ] Do not attach `trace_id`/`span_id` as labels on every sample; use exemplars/tracing only with proper auth.
- [ ] Metric values and tiny groups cannot expose inferred personal or confidential commercial data.
- [ ] HELP/metadata, textfile collectors, and custom exporters are included in policy review.
- [ ] Never use real secrets in fixtures or demo/test screenshots.

### B. Scrape, Discovery, and Relabeling

- [ ] Exporter `/metrics` endpoints are reachable only from the trusted scraping plane, never unauthenticated publicly.
- [ ] `relabel_configs` promote only approved Kubernetes/service-discovery metadata.
- [ ] No overly broad `labelmap` copies all Pod labels/annotations into TSDB.
- [ ] Discovery ServiceAccounts hold permissions only on required resources/namespaces, without blanket Secrets read access.
- [ ] `metric_relabel_configs` drop metric families classified as unsafe **prior to local ingestion**.
- [ ] Wherever `labeldrop` is used, uniqueness/absence of duplicate series/collisions is proven.
- [ ] `scrape_samples_scraped` vs. `scrape_samples_post_metric_relabeling` is checked so essential KPIs are not silently lost.
- [ ] `up=1` is never taken as proof that all expected metrics are present.
- [ ] Credentials are never placed in scrape URL query parameters or target labels.
- [ ] `basic_auth.password_file`/`authorization.credentials_file`, TLS, and secret mounts are securely managed.

### C. OpenTelemetry and Backends

- [ ] `promote_all_resource_attributes` is not enabled without privacy and cardinality review.
- [ ] `target_info`, resource attributes, and OTLP data-point attributes are inspected separately.
- [ ] Collector filters/transforms are actually wired into `service.pipelines.metrics` and tested in the right context.
- [ ] `write_relabel_configs` serves strictly as a remote boundary and is never assumed to clean local TSDB.
- [ ] Federation `/federate` allows only trusted callers; client `match[]` is not treated as server-side ACLs.
- [ ] External labels `cluster/replica/environment` are stable and contain no PII or secrets.
- [ ] Remote backends/Mimir/Thanos/long-term stores have clear tenant/data classification and retention/backup owners.
- [ ] The same logical stream is not shipped through multiple ingest paths lacking clear ownership/deduplication contracts.
- [ ] Pipeline logs/error reports never dump unredacted OTLP bodies or Remote Write samples.

### D. Query API, Grafana, and Access Control

- [ ] Prometheus HTTP APIs enforce proper authentication, TLS, and ingress/network isolation.
- [ ] `/query`, `/query_range`, `/series`, `/labels`, `/label/.../values`, and `/metadata` have been reviewed.
- [ ] `/targets`, `/status/config`, and debug/admin/lifecycle endpoints are protected.
- [ ] Admin/lifecycle APIs remain disabled unless specifically needed under strict control.
- [ ] Operators understand Basic Auth does not grant label-based RBAC; user Query API scope matches data classification.
- [ ] Grafana datasources isolate raw internal data from aggregate viewer/public datasources.
- [ ] Viewers do not gain broad query permissions solely from dashboard folder grants.
- [ ] Datasource permissions/LBAC are verified against actual Grafana edition/feature support.
- [ ] Variables, Explore, Query Inspector, and data links do not expose sensitive labels.
- [ ] Dashboard exports, JSON revisions, snapshots, screenshots, reports, and permalink sharing have governance policies.
- [ ] Query history/saved queries/query caches are assessed for access and retention.

### E. Query Logs, Alertmanager, and Notifications

- [ ] Query logger `global.query_log_file` is enabled only purposefully with clear access/retention rules.
- [ ] Proxy logs avoid recording full query strings, Authorization, Cookie headers, or OTLP bodies unnecessarily.
- [ ] Audit logs capture principal/time/status and redacted query categories wherever possible.
- [ ] Raw offending label values are never printed into CI/logs/tickets.
- [ ] Alerting rule labels/annotations render only approved fields, never dumping full `$labels` arbitrarily.
- [ ] Alertmanager receiver/chat/email/webhook routes match appropriate audiences and retention policies.
- [ ] The `ALERTS` metric and silence matchers are also treated as surfaces storing labels.
- [ ] Exemplar-to-trace links and the tracing backend enforce independent authorization.
- [ ] Debug logging is never treated as a primary fix when data exposure is suspected.

### F. Incident Response, Retention, and Validation

- [ ] Runbooks exist for secrets/PII appearing in labels, metric values, Query APIs, logs, or notifications.
- [ ] Exposed real secrets are revoked/rotated promptly per incident severity.
- [ ] Source emission and new ingestion are stopped before attempting historical data deletion.
- [ ] Local TSDB/head/WAL, remote write, federation, snapshots, object stores, and backups are inventoried.
- [ ] Grafana query history/reports, Alertmanager notifications/chat/tickets, and proxy logs are inventoried.
- [ ] Historical remediation is approved by storage/security/privacy owners; admin delete APIs are never called arbitrarily.
- [ ] Legal hold/compliance/retention and operational recovery impacts are weighed.
- [ ] Negative tests use **synthetic dummy data**, checking both absence of offending series and presence of KPIs.
- [ ] Rollouts testing new Pod labels, OTel resource attributes, and new metric families catch regressions.
- [ ] Every review confirms raw exporter endpoints and backend Query APIs hold appropriate access scope.
- [ ] Records show when filters took effect and that new samples are clean; complete copy erasure is never claimed solely from an empty query.

### G. Lab-Specific Checklist

- [ ] `docker compose config` and both `promtool check config` commands PASS.
- [ ] RAW `127.0.0.1:9091` contains only the **fake token/email** intentionally defined in the guide.
- [ ] SAFE `127.0.0.1:9090` drops `demo_login_attempts_total` from the start.
- [ ] `demo_build_info` on SAFE no longer carries `debug_session` while keeping `service`/`version`.
- [ ] `demo_service_requests_total` and `demo_service_queue_depth` remain intact across both TSDBs.
- [ ] `/api/v1/series` and `/api/v1/label/customer_email/values` demonstrate the RAW vs. SAFE difference.
- [ ] `up{job="demo-exporter"}=1` holds on both when the exporter is healthy.
- [ ] `scrape_samples_scraped`/`post_metric_relabeling` are checked without treating them as a privacy guarantee.
- [ ] Raw exporter `/metrics` still emits the fake strings, proving why source hygiene is required.
- [ ] Never test with real PII/secrets, expose demo servers publicly, or send raw metrics to remote clouds.
- [ ] Delete only volumes belonging to the demo Compose project after verifying ownership, without touching other TSDBs.

## 39. Official Documentation and Limitations to Remember

### Prometheus Security Model and HTTP API

- **Prometheus Security Model — trust assumptions, what callers can see on HTTP endpoints, SSRF/query abuse, and admin APIs:** https://prometheus.io/docs/operating/security/
- **Prometheus HTTP API — Query, Query Range, Series, Labels, Label Values, Metadata, Targets, and Status:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus HTTPS & Authentication — `--web.config.file`, TLS, Basic Auth:** https://prometheus.io/docs/prometheus/latest/configuration/https/
- **Prometheus Basic Auth guide:** https://prometheus.io/docs/guides/basic-auth/
- **Prometheus Configuration — target/metric/write relabeling, `query_log_file`, auth files, Kubernetes SD:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Metric and Label Naming — never use user IDs/emails as labels:** https://prometheus.io/docs/practices/naming/
- **Prometheus Instrumentation Best Practices:** https://prometheus.io/docs/practices/instrumentation/
- **Prometheus Data Model — time series identity via metric name + labels:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus Storage — retention/TSDB/WAL:** https://prometheus.io/docs/prometheus/latest/storage/

### Alerting, Federation, and OpenTelemetry

- **Prometheus Alerting Rules — labels/annotations templating, `ALERTS` series:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus Recording Rules — derived time series and validation:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus Federation — `/federate` and selectors:** https://prometheus.io/docs/prometheus/latest/federation/
- **Prometheus Remote Write Tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus as OpenTelemetry backend — resource attribute promotion/`target_info`:** https://prometheus.io/docs/guides/opentelemetry/
- **OpenTelemetry Collector Configuration:** https://opentelemetry.io/docs/collector/configuration/
- **OpenTelemetry Security Guidelines:** https://opentelemetry.io/docs/security/

### Grafana and Access Control

- **Grafana Data Source Management — permissions, LBAC, caching, and query rights:** https://grafana.com/docs/grafana/latest/administration/data-source-management/
- **Grafana Query Management in Explore — Query Inspector and Query History:** https://grafana.com/docs/grafana/latest/visualizations/explore/query-management/
- **Grafana Security overview:** https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/
- **Grafana Data Sources — query access and administration:** https://grafana.com/docs/grafana/latest/datasources/

### Version and Verification Scope

Pages labeled `latest` may describe features that have changed relative to the binary you actually run. Before production deployment, verify:

- `prometheus --version` and `promtool check config` for exact syntax/behavior.
- Which Web/Admin/Remote Write/OTLP receiver flags Prometheus has enabled/disabled.
- Auth configuration, reverse proxy, and RBAC/LBAC available in your actual edition.
- That `metric_relabel_configs`/`write_relabel_configs` run at the intended stage.
- Grafana Query History/snapshots/datasource permission behavior for your version and organization settings.
- Alertmanager integrations and retention across each receiver.
- That Thanos/Mimir/VictoriaMetrics backends differ in retention, query isolation, and delete APIs.

**Never conclude that any system is "fully secure" merely because it uses HTTPS or removed a label from a panel.** Official documentation confirms individual technical capabilities; security compliance assessments must rest on **data classification, actual configuration, access rights, storage copies, and your system's threat model**.

## 40. Summary and Ending the Lab

### Tear Down Containers Without Automatically Deleting Data

Inside `prometheus-sensitive-labels-lab`:

```bash
docker compose down
```

This stops and removes containers/networks while **preserving TSDB named volumes** by default. Because the RAW volume holds **fake sensitive values**, you may wish to delete **only this demo's volumes** after completing the lesson and confirming nothing needs keeping; always verify Compose project/volume ownership before running a destructive command like `docker compose down --volumes`. **Never run volume-deletion commands on any production or shared project**.

### 10 Key Takeaways

1. **Never emit secrets/PII in metric names, labels, HELP text, exemplar attributes, or values in the first place.**
2. **Raw exporter `/metrics` is a separate exposure surface**, not protected by Prometheus metric relabeling alone.
3. **Target relabeling** governs discovery metadata; **metric relabeling** blocks samples before local ingestion; **write relabeling** limits remote copies only.
4. **`labeldrop` does not aggregate values** and can create duplicate time series when removing a label that distinguishes sources.
5. **PromQL `sum` or hiding a Grafana column does not delete data already sitting in TSDB**.
6. **The Prometheus Query API exposes `/series`, `/labels`, and label-values endpoints**, not just instant/range query panels.
7. **Grafana dashboard folder permissions do not replace datasource/query authorization**.
8. **Query logs, proxy logs, Alertmanager/webhooks, snapshots, and remote storage are all copies requiring protection**.
9. **Previously exposed data may still persist**; for real credentials, revoke/rotate and execute incident remediation across all copies.
10. **Verify end-to-end from instrumentation to the Query API**, using synthetic fixtures and confirming operational metrics remain accurate after filtering.

### Short Decision Table

| Problem | Priority Handling |
| --- | --- |
| API key attached to a label | Fix source/rotate key; drop metric family, audit TSDB/remote/log copies |
| Email/ID in request path | Instrument using route template; never record raw path |
| Kubernetes Pod labels leaking | Remove broad `labelmap`, use an allowlist, and fix Pod manifests |
| OTel resource attrs carry customer info | Drop at SDK/Collector, inspect `target_info` and backend |
| Legacy metric contains PII and cannot be fixed immediately | Drop entire family before local ingestion; replace with safe aggregate metric |
| Viewers should see KPIs only | Separate datasource/backend containing only approved aggregated metrics |
| Query log records secret | Stop logging sensitive fields, restrict access, rotate/revoke, and remediate |
| Alert sends PII to chat | Disable unsafe template, inventory recipients/copies, switch to safe labels |
| Filter just added but history remains | Run incident/retention/remediation across TSDB and all remotes/backups |
| CI scanner detects sensitive label | Log policy/key/count with redacted values, fix at source |

**Conclusion:** **Preventing sensitive data exposure via labels, query results, or logs** is an **end-to-end** requirement, not a Prometheus or Grafana UI toggle. Sound design starts with **instrumentation free of PII/secrets**, followed by discovery metadata allowlists, pre-ingest metric relabeling, restricted exporter/API access, datasource/tenant isolation, controlled alert notifications, and safe query/proxy log handling. Once data enters TSDB, an aggregate query or `labeldrop` cannot erase copies across WAL, blocks, snapshots, remote stores, Grafana, or chat. Reliable systems require **data classification, negative testing with synthetic data, monitoring to verify valid metrics remain intact, copy inventories, and owned incident response**, so observability continues supporting operations without becoming a new data-leak channel.
