# Avoiding Sensitive Data in Metric Labels and Descriptions

## 1. The Problem: Metrics Can Accidentally Become Sensitive Data Storage

A payment service wants to monitor HTTP request counts, error rates, and latency. An engineer adds `user_email`, `order_id`, and `request_path` labels to "filter dashboards more easily." In error handling, another code path accidentally injects authentication details into the metric description string. Scrapes still succeed, yet data that should never appear there has flowed through **Prometheus**, may sit inside the **TSDB**, become queryable via the **HTTP API/Grafana**, get forwarded to **remote write** backends, or leak into **alerts**.

The problem has two sides:

1. **Security and privacy:** labels, metric names, description text, and metadata can expose identities, access tokens, customer data, or internal details.
2. **Performance and correctness:** per-request labels typically cause **massive cardinality**, driving up scrape, TSDB, and query costs while making dashboards/alerting unwieldy.

This lesson belongs to the **Metric Design** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its goal is designing safe metrics from the source, understanding how sensitive data propagates across the Prometheus ecosystem, practicing proper label and description design, validating pre-release checks, and responding when a metric has already been mispublished.

After this lesson, you will be able to:

- Identify sensitive data across **metric names**, **label names/values**, `HELP`/descriptions, target metadata, exemplars, recording/alerting rules, and dashboards.
- Design a finite-value label schema answering operational questions without carrying per-request/per-user identifiers.
- Apply `route` normalization, error classification, allowlists, and data bounds right inside instrumentation.
- Explain why metric relabeling, PromQL aggregation, or hiding labels in dashboards **does not** remove data from the entire system.
- Verify metrics in a lab, design access controls, and execute a prioritized remediation plan when a leak is discovered.

## 2. Where Sensitive Data Can Appear

Prometheus metrics are structured data. For a regular float series:

~~~text
http_requests_total{service="checkout",route="/checkout",status_class="2xx"} 1240
~~~

The metric name and full label set identify the time series; `1240` is a sample value. **Label values are strings**, so placing identifiers or secrets there stores them verbatim alongside the series. Yet the scope requiring control **extends beyond labels alone**.

| Location | Risk Example | Recommended Design |
| --- | --- | --- |
| **Metric name** | Name embedding customer name or case ID | Stable quantity name, e.g., `checkout_requests_total` |
| **Label value** | `email`, client IP, `session_id`, `order_id`, tokens, URLs with query strings | Aggregated labels with bounded values such as normalized `route`, `method`, `status_class` |
| **Label name** | Field name generated dynamically from untrusted input, leaking identifiers | Fixed label keys defined in source code |
| **`HELP` / description / `UNIT`** | Description containing real examples, passwords, hostnames, or customer info | Generic description of quantity and unit; never interpolate runtime data |
| **Target metadata** | `instance`, `job`, namespace, node, endpoint, discovery labels exposing internal topology or identifiers | Standardize labels and control who can access metrics |
| **Info metrics / resource attributes** | `build_info` or resource labels containing internal repo URLs, user info, or connection strings | Publish only explicitly allowlisted fields |
| **Exemplars** | Attaching user IDs/sessions/tokens to exemplar labels | Use only approved correlation attributes; restrict access |
| **Rules/alerts** | Annotation templates broadcasting sensitive label values to chat/email/on-call | Alerts use operational labels only and link to secret-free runbooks |
| **Grafana/dashboards** | Template variables listing emails; table panels printing raw labels; shared dashboard screenshots | Expose only safe dimensions; enforce permissions and sharing rules |

**A label does not have to be named `password` to pose a risk.** For example:

~~~text
# ANTI-PATTERN — values below are placeholders only.
http_requests_total{
  route="/orders/ORDER_ID_PLACEHOLDER",
  customer_email="EMAIL_PLACEHOLDER",
  request_uri="/checkout?token=TOKEN_PLACEHOLDER"
} 1
~~~

Placeholders here merely illustrate where data gets placed mistakenly into labels; never copy real customer data into docs, tests, screenshots, or support tickets.

### 2.1. Classifying Sensitivity Levels

| Category | Examples | Rule |
| --- | --- | --- |
| **Authentication secrets** | API keys, bearer tokens, passwords, session cookies, private keys, connection strings with credentials | Never put in metric names/labels/metadata/descriptions/exemplars |
| **Personally identifiable data** | Full names, emails, phone numbers, addresses, user identifiers | Never use to split time series |
| **Restricted business data** | Transaction IDs, order IDs, customer IDs, payment details, error messages containing payloads | Measure only approved aggregates; never emit raw values into telemetry |
| **Potentially sensitive technical data** | Hostnames, internal IPs, filesystem paths, cluster names, commit/deployment details | Evaluate against disclosure policy and access controls; never assume "internal" equals safe |
| **Suitable aggregate dimensions** | `service`, `environment`, `method` from a small set, template `route`, `status_class` | Use when needed with bounded value sets |

What counts as "safe" depends on context. For instance, `tenant` might be a public enterprise tier in one service, yet a private customer identifier with millions of values in another. Never assume an ordinary-looking field name is automatically safe to store in Prometheus.

## 3. Tracing Sensitive Data Through the Prometheus Architecture

~~~mermaid
flowchart LR
    P["Prometheus scraper"] -->|"HTTP GET /metrics"| A["Application / exporter"]
    A -->|"Exposition response"| P
    SD["Discovery / relabeling"] --> P
    P -->|"Samples + labels"| DB[("TSDB / WAL / blocks")]
    DB --> Q["PromQL / HTTP API"]
    Q --> G["Grafana dashboards / variables"]
    DB --> R["Recording / alerting rules"]
    R --> AM["Alertmanager"]
    AM --> N["Email / chat / on-call"]
    DB -.->|"Remote write if configured"| RW["External metrics backend"]
    DB --> BK["Snapshots / backups"]
~~~

When sensitive data is exposed on `/metrics`:

1. **At the source:** anyone able to reach the endpoint can read the emitted labels and metadata; dropping them later inside Prometheus **does not alter what the endpoint exposes**.
2. **During scraping:** data crosses the network between Prometheus and the target. Without proper access control and transport security in sensitive environments, this becomes an exposure surface.
3. **At storage:** metric name + labels enter series identity, and samples enter the TSDB/WAL and data blocks. Data can persist across retention windows, snapshots/backups, and remote-write backends.
4. **At query time:** Prometheus API, Grafana dashboards, dashboard variables, API clients, and series-discovery endpoints can return the raw labels.
5. **During alerting:** alerting rules can copy labels or annotations carrying sensitive values into Alertmanager and outward to notification channels.

Therefore, **the strongest safeguard is preventing sensitive data from ever being instrumented**. Downstream filters and permissions add defense in depth, but never replace emitting clean metrics.

### 3.1. Example: "Hiding It on the Chart" Solves Nothing

Suppose the underlying series carries `user_id`, and a query runs:

~~~promql
# Display only requests/sec by service.
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The query output **no longer shows `user_id`**, yet raw series in the TSDB still contain it. Anyone allowed to query the source metric or metadata APIs can still retrieve stored values. Similarly, a recording rule using that query creates **new aggregated series** without deleting the raw source series.

Likewise, hiding a column in Grafana, changing legends, removing a dashboard variable, or sharing cropped screenshots does not prove the data was scrubbed from Prometheus, Alertmanager, or remote backends.

## 4. Designing Labels Around Operational Questions

### 4.1. Choosing Dimensions from Real Needs

Suppose the checkout team needs to answer:

- Is traffic rising or falling by `service` and `environment`?
- Which route has a high HTTP 5xx error rate?
- Is p95 latency on a route anomalous?
- Did a deployment shift the overall error rate?

A sound schema might include:

| Label | Example Values | Constraint |
| --- | --- | --- |
| `service` | `checkout` | From managed service catalog |
| `environment` | `dev`, `staging`, `production` | Small, consistent value set |
| `route` | `/checkout`, `/orders/{order_id}`, `other` | **Route template**, never full URL |
| `method` | `GET`, `POST`, `PUT`, `DELETE`, `OTHER` | Allowlisted methods |
| `status_class` | `2xx`, `4xx`, `5xx` | Status classes aligned with SLIs |

Fields that **must not** become labels: `user_id`, `email`, `session_id`, `request_id`, `authorization`, `cookie`, `access_token`, full URL query strings, raw request bodies, parameterized SQL queries, raw exception messages, or user-entered error text.

For routes containing dynamic IDs:

~~~text
Actual request:
GET /orders/125789?access_token=TOKEN_PLACEHOLDER

Safe route label:
route="/orders/{order_id}", method="GET", status_class="2xx"
~~~

Ideally, capture the route template from the **framework's router** (matched route), since it reflects the path pattern declared by the application. Do not take `request.url.path` or `request.url` and try to strip digits with regexes, as IDs may be UUIDs, Unicode strings, or variable structures. Whenever the router provides no valid template, assign a generic fallback like `other`.

### 4.2. Safe Labels Must Also Bound Cardinality

For a metric with:

- 5 services.
- 20 instances per service.
- 30 route templates.
- 4 HTTP methods.
- 3 status classes.

The theoretical combination count is **5 × 20 × 30 × 4 × 3 = 36,000 series** if every combination occurs. Scraped every 15 seconds, those series produce roughly **144,000 samples/minute** before counting other metrics, churn, and overhead.

Not every combination occurs, yet this math evaluates schemas prior to rollout. Adding a per-request `request_id` turns a small label domain into millions of values. **High cardinality both wastes resources and often correlates with storing sensitive identifiers.** Conversely, low cardinality alone does not guarantee safety: a single shared password has cardinality 1 and still must never be put in a label.

### 4.3. Avoid Dynamic Metric Names

Never construct metric names from request or customer values, such as `checkout_requests_CUSTOMER_ID_PLACEHOLDER_total`. That still leaks data and creates unbounded metric names even without labels. Keep one stable name like `checkout_requests_total` with allowlisted dimensions.

## 5. Writing Safe `HELP`/`UNIT` Descriptions and Metadata

### 5.1. Descriptions Must Describe the Quantity, Not a Session

Text exposition typically includes metadata:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{service="checkout",route="/checkout",status_class="2xx"} 450
~~~

`HELP` describes the **stable meaning** and measurement scope of the metric; `TYPE` states the metric type. With OpenMetrics, `UNIT` can also declare the unit. Never use them to store per-request debug messages.

An anti-pattern **to avoid** in application code:

~~~python
# DO NOT DO THIS: interpolating untrusted runtime data into descriptions.
Counter(
    "checkout_requests",
    f"Requests from {customer_email} using {api_token}",
)
~~~

Safe pattern:

~~~python
from prometheus_client import Counter

CHECKOUT_REQUESTS = Counter(
    "checkout_requests",
    "Total completed checkout requests, grouped by route template and status class.",
    ["service", "route", "status_class"],
)
~~~

**Good descriptions** answer: what does the metric represent, when does it update, what unit is it in, and what do the aggregate labels mean? Never put customer names, confidential hostnames, internal URLs with credentials, exception stack traces, payloads, or active user details into descriptions.

### 5.2. Info Metrics and Target Labels Need Review Too

Metrics like `build_info{version="...",revision="..."} 1` can be helpful, yet labels like `source_url`, `build_user`, `branch`, `pod`, `node`, or `instance` must be checked against disclosure policies. Technical metadata that is not PII can still expose infrastructure topology, repositories, deployment pipelines, or operator usernames.

Service discovery generates numerous temporary `__meta_*` labels. Target relabeling should **explicitly opt in** only the operational labels to promote into persistent series labels like `service` or `environment`, rather than copying all metadata onto series.

Never put secrets into `static_configs` static labels: those secrets attach to every scraped series and become queryable from the TSDB.

## 6. Safe Instrumentation from the Source

The Python example below simulates an instrumented checkout endpoint. It emits only **normalized** routes, status classes, and allowlisted methods, never accepting or storing emails, tokens, user IDs, or raw URLs.

~~~python
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "http_server_requests",
    "Total completed HTTP requests, by safe route template, method and status class.",
    ["service", "route", "method", "status_class"],
)

KNOWN_ROUTES = {"/checkout", "/orders/{order_id}", "/health"}
KNOWN_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def observe_request(route_template: str, method: str, status_code: int) -> None:
    # route_template comes from the router's matched route name, NEVER raw URLs.
    route = route_template if route_template in KNOWN_ROUTES else "other"
    safe_method = method if method in KNOWN_METHODS else "OTHER"
    status_class = (
        f"{status_code // 100}xx"
        if 100 <= status_code <= 599
        else "unknown"
    )

    REQUESTS.labels(
        service="checkout",
        route=route,
        method=safe_method,
        status_class=status_class,
    ).inc()


start_http_server(8000, addr="127.0.0.1")  # Local lab use only.

while True:
    observe_request("/orders/{order_id}", "GET", 200)
    observe_request("/checkout", "POST", 200)
    time.sleep(1)
~~~

Python's client library exports the Counter as `http_server_requests_total`. Emitted series carry fixed labels like:

~~~text
http_server_requests_total{
  service="checkout",
  route="/orders/{order_id}",
  method="GET",
  status_class="2xx"
} 10.0
~~~

This is **wrapped onto multiple lines for readability**; real text exposition places each complete sample on a single line. The Counter increments by 1 each time `observe_request` is called. In production apps, call it only once the request completes and the status code is known.

### 6.1. Allowlists Over Denylists

**Allowlists** guarantee every value outside the safe set falls back to `other`/`unknown`. A denylist that merely tries to block emails and digit sequences can miss UUIDs, string tokens, parameterized URIs, or unexpected identifier formats.

If a framework supplies route templates that incorporate third-party dynamic values, still verify trustworthiness. The route set should be updated cleanly through application development reviews.

### 6.2. Do Not Rely on Hashing or Encryption as a Default Way to "Sanitize" Labels

The following approaches **do not solve the problem**:

- Hashing `email` or `user_id` into another string for a label: linkage and reversal risks can remain, and **cardinality does not drop**.
- Encrypting an ID and placing ciphertext in a label: still creates per-user/per-request identifiers, adds overhead, and risks exposure via keys or side channels.
- Truncating a few characters or partially masking a token: fails to guarantee removal of secret material or identifiability.
- Renaming the label to `opaque_id` while keeping unique values: privacy and cardinality issues persist.

For aggregate questions, switch to **approved publishable groupings**. If per-transaction lookup is genuinely required, use a log/trace store with proper access control, retention, and data handling.

## 7. Relabeling and Filtering: Limited Defense in Depth

### 7.1. Target Relabeling

`relabel_configs` runs before scraping, deciding **which targets to scrape** and which labels to attach. When discovery metadata contains fields that must not become labels, map only approved operational fields.

Example grouping a target by environment in static config:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
        labels:
          service: checkout
          environment: staging
~~~

Here `service` and `environment` are operator-controlled labels. In production with service discovery and relabeling, review metadata mapping rules carefully so dynamic/sensitive Pod annotations, tags, owner fields, or resource names never leak into the TSDB.

### 7.2. Metric Relabeling to Block Ingesting a Risky Metric Family

When a metric family is discovered exposing sensitive data, you can temporarily **drop the entire metric family** at Prometheus ingestion:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_unsafe_requests_total"
        action: drop
~~~

This is a **standalone illustrative job**; in real configs, merge the rule into the active job. Samples named `checkout_unsafe_requests_total` will stop being written to the TSDB on scrapes using this rule.

However, **the endpoint still emits the data and Prometheus still fetches/parses it before filtering**. The new rule **does not delete historical data** from the TSDB, snapshots, backups, Alertmanager, or downstream remote backends. Priority one remains fixing instrumentation and stopping exposure at the source.

### 7.3. Never Blindly Apply `labeldrop`

~~~yaml
# Syntax illustration; DO NOT apply broadly without checking series collisions.
metric_relabel_configs:
  - regex: "user_id"
    action: labeldrop
~~~

This drops `user_id` pre-ingest, yet if thousands of series differed only by `user_id`, they collapse onto **the exact same label set**. That creates sample collisions and untrustworthy values instead of legitimately summing Counters. Dropping a label also leaves historical copies in other systems untouched.

When a metric leaks sensitive data, **dropping the entire metric while remediating** is usually safer than trying to "merge" incompatible series, once temporary loss of the metric is accounted for. Never make unapproved config changes without assessing operational impact.

### 7.4. Remote Write and Recording Rules Are Not Data Scrubbing Tools

- `write_relabel_configs` filters data **before remote write**, yet the source metric may already sit in the **local TSDB**.
- Recording rules produce aggregated series carrying safe labels, yet raw source series remain queryable while retained.
- PromQL `sum without (user_id)(...)` or `sum by (service)(...)` strips labels from **query results**, without touching stored labels.
- Deleting dashboards, tightening Grafana view rights, or renaming metrics **does not** erase history across backups and downstream stores.

Always track **where filtering happens**, **where raw data still resides**, and **who can still read it**.

## 8. Preventing Sensitive Data from Reaching Alerts and Grafana

### 8.1. Recording Rules Aggregating Along Safe Labels

Suppose the app emits a properly designed `http_server_requests_total` Counter:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_server_requests:rate5m
        expr: |
          sum by (service, route, status_class) (
            rate(http_server_requests_total[5m])
          )
~~~

This rule records requests/s along selected dimensions, saving repeated heavy queries on dashboards/alerts while keeping output labels bounded. Still, if the source metric previously held sensitive labels, the recording rule **does not scrub the source TSDB**.

### 8.2. Alerting Rules Must Never Copy User Data into Annotations

Example alert firing when a service has high 5xx error ratio **and** sufficient traffic:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum by (service) (
              rate(http_server_requests_total{status_class="5xx"}[5m])
            )
            /
            sum by (service) (
              rate(http_server_requests_total[5m])
            )
          ) > 0.05
          and
          sum by (service) (
            rate(http_server_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "HTTP 5xx error ratio for {{ $labels.service }} exceeds 5%"
          description: "Inspect service dashboard and runbook to diagnose root cause."
~~~

Expression labels are grouped by `service`, and annotations include only approved operational details. Avoid templates that dump all labels (like printing the entire `$labels` map) unless schemas are strictly controlled: any sensitive label can leak out to email/chat/paging integrations beyond Prometheus.

**Alertmanager** handles grouping, routing, silencing, and delivery; it does not inspect or redact sensitive data inside alerts. When alerts go to external channels, keep notification text minimal and link to access-controlled dashboards/runbooks.

### 8.3. Grafana and Query APIs

Useful features like label-backed dashboard variables, Explore, query inspector, CSV export, and snapshot/dashboard sharing can surface stored label values outside their original context. Even if a panel shows only an aggregate, anyone permitted to query the underlying data source can inspect individual series.

Enforce permissions at **Prometheus/API access points**, Grafana data sources/dashboards, and downstream metric stores. Never assume `/metrics` endpoints or the Prometheus HTTP API are "harmless numbers" safe to leave public. Depending on architecture, apply TLS, authentication, network segmentation, access policies, and data source separation by sensitivity tier. Forward only necessary metrics to remote storage/federation.

### 8.4. Exemplars and Correlation IDs

**Exemplars** link a histogram observation to a corresponding trace, such as via `trace_id`. That field can also propagate and be queried across telemetry systems. **Never place tokens, emails, session IDs, or request payloads inside exemplar labels.**

When using trace IDs for correlation, define clearly who can access the trace backend, permissions, and retention. A trace ID is not automatically PII, yet it can link to sensitive records elsewhere; follow your organization's tracing governance policies.

## 9. Hands-On Lab: Creating Safe Metrics and Auditing Output

### 9.1. Running the Python Lab

Requires Python and `prometheus_client`. Save the code from Section 6 as `safe_metrics_demo.py` **in a dedicated lab directory** and run:

~~~bash
python -m pip install prometheus-client
python safe_metrics_demo.py
~~~

In a browser on the **same host**, open `http://127.0.0.1:8000/metrics`. Verify:

1. Counter `http_server_requests_total` appears with `service`, `route`, `method`, and `status_class` labels.
2. `route` holds templates like `/orders/{order_id}` with no query strings.
3. No `email`, `user_id`, `request_id`, `token`, `authorization`, `cookie`, or per-transaction identifiers appear.
4. `HELP` describes the quantity's meaning; no runtime data, secrets, or raw error messages appear.
5. Only the label combinations created by the example appear; no series spawn per individual request.

**Never use real production data to test for leaks.** Use placeholders or synthetic non-personal test data whenever testing bad scenarios.

### 9.2. Adding the Lab to Prometheus

If Prometheus runs **on the same host**, add this job to `scrape_configs`:

~~~yaml
scrape_configs:
  - job_name: safe-metrics-demo
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          environment: lab
~~~

This illustrates an independent job; keep existing jobs when merging into an active config. If Prometheus runs in a container, `127.0.0.1:8000` points to the **Prometheus container**, so replace the target with an address reachable from the container. Never open endpoints to the public internet just to run a lab.

In the Prometheus UI, verify target `safe-metrics-demo` has `up = 1`, then run:

~~~promql
# Inspect raw labels and Counter series.
http_server_requests_total{job="safe-metrics-demo"}

# Requests/sec aggregated along allowlisted dimensions.
sum by (service, route, status_class) (
  rate(http_server_requests_total{job="safe-metrics-demo"}[5m])
)

# Check current series count for the lab metric (one series per label combination).
count(http_server_requests_total{job="safe-metrics-demo"})
~~~

Wait for at least two samples in the window so `rate()` returns values. When plotting in Grafana, point the Prometheus data source to the address reachable from Grafana, set unit to **requests/second**, and use only allowlisted labels.

### 9.3. Practicing Schema Review

Before promoting a metric to production, teams can run a **schema review** using this table:

| Review Question | Acceptance Criterion |
| --- | --- |
| What does the metric measure? | Clear operational purpose, metric type, and unit |
| Who generates each label? | Fixed owner/definition, never copying raw request data |
| Maximum values per label? | Estimated and reasonably bounded |
| Any identifiers or secrets? | Absent from names, labels, HELP, metadata, and exemplars |
| Which endpoint exposes metrics? | Network access, auth/TLS verified as required |
| Where does the data flow? | Documented across Prometheus, Grafana, remote write, alerts, and retention |
| What if metric is missing or labels change? | Queries/rules interpret missing data clearly |
| Who reviews schema changes? | Assigned owner and pre-release review gate |

Never dump extra fields into labels "just in case we need to query them later." High-uniqueness labels are hard to retract once written to the TSDB and fanned out to downstream tools.

## 10. Monitoring Cardinality and Spotting Anomalous Trends

Sudden series growth often signals dynamic labels, schema drift, or an exporter emitting too many combinations. Watch Prometheus health:

~~~promql
# Head series count in the local TSDB.
prometheus_tsdb_head_series

# Samples scraped and post metric relabeling (when metrics are exposed).
scrape_samples_scraped
scrape_samples_post_metric_relabeling
~~~

These metrics detect **series/sample growth**, yet **do not identify by themselves** which label holds sensitive data. Use series-exploration tools, TSDB Status/API pages, or exporter schema audits under appropriate access permissions.

Never dump millions of label values into logs, paste full value lists into chat, or export public CSVs to hunt for sensitive data; that diagnostic step itself spreads the leak further. Check **label keys, cardinality stats, and safe synthetic samples** first. Whenever live values must be inspected, follow approved security procedures and access controls.

Note: `prometheus_tsdb_head_series` reflects series in the head of the Prometheus server being measured, not long-term totals across remote backends. Lengthening `scrape_interval` cuts sample rate, yet **never fixes high cardinality** caused by bad labels.

## 11. Incident Response Playbook When Metrics Leak Sensitive Data

Suppose Counter `checkout_requests_total` is discovered carrying `customer_email` or `access_token` in production. Respond in this order:

1. **Scope and contain spread:** classify the leaked data; identify source endpoints, affected metrics/labels, Prometheus servers, remote-write targets, dashboards, alerts, and everyone/everything with access.
2. **Stop bad emission at the source:** update instrumentation/exporter to strip sensitive labels/metadata; tighten access to endpoints and APIs as needed.
3. **Audit pipelines and receivers:** check recording/alerting rules, Alertmanager receivers, Grafana variables, exports, snapshots, and configured downstream consumers.
4. **For secrets:** trigger credential rotation/revocation and assess access exposure by severity; removing a label never makes an exposed secret safe again.
5. **Assess stored data:** identify historical copies in TSDB/WAL/blocks, backups/snapshots, remote backends, and replicas; remediate per retention, security, and data-governance policies.
6. **Verify non-recurrence:** inspect endpoints post-fix, audit labels and HELP text, watch cardinality, test dashboards/alerts, and add pre-release schema checks/tests.

When stored data must be deleted, use **procedures tailored to each storage system**. Randomly deleting TSDB files or calling series-deletion APIs can destroy operational history without necessarily scrubbing every copy (WAL, snapshots, backups, remote stores). Coordinate with data-governance/security teams and system owners before irreversible deletions.

**Never treat tweaking PromQL or Grafana legends as completing remediation.** Verification must cover the source, ingestion pipeline, stored data, and every export path.

## 12. Common Mistakes and How to Fix Them

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Adding `user_id` to filter dashboards per user | Exposes identities, explodes cardinality, metrics suit aggregates not single-request debugging | Use access-controlled logs/traces; keep metrics aggregated |
| Using raw request path as `route` | URLs contain IDs, tokens/query strings, unbounded values | Use framework route templates with `other` fallback |
| Putting exception message in `error` label | Messages may contain request payloads or secrets | Map to allowlisted `error_type` enum |
| Injecting API keys/customer IDs into `HELP` | Metadata is readable from endpoints and APIs | Use static descriptions of quantity and unit |
| Hashing emails and assuming safety | Linkage/reversal risks remain, cardinality stays high | Never identify individuals in metrics |
| Bulk `labeldrop` to merge series | Causes label collisions or corrupted counts | Fix at source; in emergencies, drop the entire risky metric |
| `sum by (service)` to "strip sensitive data" | Hides label only in query output | Fix source and handle stored/downstream data |
| Hiding sensitive columns in Grafana | Raw data sources/variables/APIs remain exposed | Fix schema, enforce access controls on all export paths |
| Leaving `/metrics` publicly exposed | Outsiders can read topology, labels, and metadata | Restrict network access, enforce auth/TLS as appropriate |
| Using production data samples in lab tests | Secondary leaks via screens, terminals, shell history, docs | Use synthetic data and placeholders |

## 13. Self-Check Questions

1. Why is `route="/orders/{order_id}"` better than `route="/orders/123456?token=..."` when measuring request rates?
2. A `customer_id` label has only 500 values. Can you conclude it is safe solely because cardinality is low?
3. Contrast the risk of `HELP` containing an email vs. a label `email` containing an email. Which systems can the data reach?
4. Why doesn't `sum by (service)(rate(metric[5m]))` remove sensitive data from the TSDB?
5. When does `metric_relabel_configs` run? Why does it fail to protect `/metrics` from direct reads?
6. Why can running `labeldrop` on a unique identifier label cause series to collide? What is the safer alternative?
7. Every request creates a distinct `request_id` label. What happens to series count, ingestion rate, and query cost?
8. Describe a safe alert annotation: which dimensions should it include, and what must it never copy?
9. Is a trace exemplar carrying `trace_id` automatically harmless? What constraints should be checked?
10. When a secret is found in a label that was already remote-written, why is patching instrumentation alone insufficient?
11. A Gauge measuring active connections carries `db_user` with real usernames. How would you redesign its dimensions to still observe service saturation?
12. Design a pre-release review process for new metrics: what are at least five checks covering schema, HELP, labels, cardinality, transport, and downstream systems?

**Core takeaway:** both metadata and labels can carry sensitive data; the best defense is preventing it at instrumentation using route templates and bounded aggregate dimensions. Once scraped, data spreads to the TSDB, APIs, Grafana, alerts, and remote backends; "hiding in a query" changes only presentation, never existing stored records.

**Learning conclusion:** good metrics must be **semantically accurate, operationally useful, cardinality-controlled, and content-safe**. Design metric names, labels, descriptions, and data pipelines like an owned public interface. Doing so protects both users and systems while keeping Prometheus, TSDB, PromQL, Grafana, and alerting rules running smoothly.
