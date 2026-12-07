# Prometheus Text Format, OpenMetrics, and Content Negotiation

## Lesson Objectives

When Prometheus scrapes an endpoint, success does not just mean the HTTP connection returns status code 200. The response content must also be in an **exposition format** that Prometheus can understand and must be declared with an appropriate **HTTP Content-Type**. Two common text representations are **Prometheus text format** (legacy, version 0.0.4) and **OpenMetrics text format** (standardized, version 1.0.0). Prometheus and the exporter can select the format via **HTTP content negotiation**.

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson belongs to the **Scraping** chapter and connects the scrape mechanism to metric/label design, TSDB storage, PromQL queries, recording/alerting rules, Grafana integration, and performance troubleshooting. After this lesson, you will be able to:

1. Read a `/metrics` endpoint response and distinguish the metrics payload from HTTP headers.
2. Recognize Prometheus text syntax, `HELP`/`TYPE` metadata, labels, sample data, histograms, and timestamps.
3. Explain key OpenMetrics rules, including `# UNIT`, `# EOF`, metadata, and Counter representation.
4. Understand the roles of `Accept`, `Content-Type`, `Content-Encoding`, `scrape_protocols`, and `fallback_scrape_protocol`.
5. Analyze scrape errors caused by invalid formats or headers; inspect endpoints and adjust how metrics are exposed.

> **Version scope:** examples prioritize Prometheus text **0.0.4** and OpenMetrics text **1.0.0**. Prometheus also supports other protocols/variants such as Protobuf or Prometheus text 1.0.0. Configuration, validation, and default choices can change across versions; in operations, verify against the actual server and client library versions in use.

## 1. Where Does the Exposition Format Sit in the Scrape Flow?

An application or exporter opens an HTTP endpoint, usually `/metrics`. On each `scrape_interval` cycle, Prometheus sends a request to the target, receives the HTTP response, decodes the payload according to the negotiated protocol, attaches target labels, processes metric relabeling, and writes valid samples to the **TSDB**.

```mermaid
sequenceDiagram
    participant P as Prometheus
    participant E as Application / Exporter
    participant T as Local TSDB
    P->>E: GET /metrics + Accept: supported formats
    E-->>P: HTTP 200 + Content-Type + metrics body
    Note over P: Select parser based on Content-Type
    Note over P: Validate syntax, metrics/labels, limits
    P->>T: Write valid samples
    Note over P,T: PromQL, rules, and Grafana read ingested data
```

In the diagram, **Accept** is the *collector's* message stating which formats it can process; **Content-Type** is the *exporter's* commitment stating which format it **actually returns**. The same endpoint can return Prometheus text or OpenMetrics depending on library capabilities and the request.

Distinguish three easily confused layers:

| Layer | Example | Purpose |
|---|---|---|
| HTTP request | `GET /metrics`, `Accept: ...` | Prometheus queries the endpoint and proposes acceptable formats. |
| HTTP response headers | `Content-Type: text/plain; version=0.0.4` | Exporter declares how to interpret the body. |
| Response body | `http_requests_total{status="200"} 42` | Metric lines, values, labels, metadata, and optionally timestamps/exemplars. |

An error in any layer can affect `up`: a target can **return HTTP 200 yet still fail the scrape** due to a wrong `Content-Type` or a body that does not match the declared format. Conversely, `up=1` proves the most recent scrape succeeded, not that the application is serving business traffic properly.

## 2. Prometheus Text Exposition 0.0.4

### 2.1. HTTP Response and Basic Rules

An illustrative response for the traditional format:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP http_requests_total Total HTTP requests handled.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/{id}",status="200"} 142
http_requests_total{method="GET",route="/orders/{id}",status="500"} 3
# HELP worker_queue_depth Current number of queued tasks.
# TYPE worker_queue_depth gauge
worker_queue_depth{queue="priority"} 7
```

**Note:** the `HTTP/1.1` and `Content-Type` lines are headers, **not part of the body**. The endpoint must end the final metric line with a newline character `\n`; the code block above is shown only for readability.

Typical rules:

- The text payload uses **UTF-8**, split into lines terminated by LF (`\n`); the final line also requires LF.
- Lines starting with `# HELP` describe metric meaning; `# TYPE` describes the data type. Other comment lines are ignored in the traditional format.
- Each sample has a **metric name**, an optional label set, a **numeric value**, and optionally a **timestamp**.
- Lines belonging to the same metric family are grouped together, with metadata preceding samples; do not arbitrarily repeat samples with the same metric name and exact same label set in a single exposition.
- Traditional metric/label names use a character set compatible with legacy Prometheus. Newer Prometheus ecosystems also support UTF-8 names through corresponding formatting/escaping mechanisms; do not assume all older clients understand them.

### 2.2. Syntax of a Single Sample

With traditional names and labels, the common shape is:

```text
metric_name{label_a="value_a",label_b="value_b"} numeric_value [timestamp_ms]
```

Where:

| Part | Meaning |
|---|---|
| `metric_name` | Measured quantity, e.g., `http_requests_total`, `process_resident_memory_bytes`. |
| `label_a="value_a"` | Analysis dimensions; there can be multiple key-value pairs or no labels. |
| `numeric_value` | Sample value, e.g., `142`, `0.25`, `1e3`; the format supports special values such as `NaN`, `+Inf`, `-Inf`. |
| `timestamp_ms` | **Optional**; if present, Unix epoch in **milliseconds** in Prometheus text 0.0.4. |

Example at the same point in time:

```text
http_requests_total{method="GET",status="200"} 142 1700000000000
worker_queue_depth 7 1700000000000
```

Both `1700000000000` timestamps above are illustrative. In normal application monitoring, **let Prometheus attach the timestamp at scrape time** rather than inserting explicit timestamps into every sample. Generating inappropriate explicit timestamps can cause stale data, duplicate timestamps, or clock skew, making `rate()` and alerting harder to evaluate reliably.

A sample without labels is still valid:

```text
worker_queue_depth 7
```

Labels matter greatly. These two lines:

```text
http_requests_total{status="200"} 142
http_requests_total{status="500"} 3
```

represent **two distinct time series** because `status` differs. Prometheus typically attaches target labels such as `job` and `instance` after scraping; you will not necessarily see those labels in the raw response body.

### 2.3. `HELP`, `TYPE`, and Character Escaping

```text
# HELP http_requests_total Total HTTP requests handled.
# TYPE http_requests_total counter
http_requests_total{method="POST",route="/checkout",status="201"} 502
```

- `# HELP <metric> <description>` provides human/tool-readable info; in 0.0.4 format, backslashes and newlines in HELP text must be escaped.
- `# TYPE <metric> <type>` declares the type. Traditional types are `counter`, `gauge`, `histogram`, `summary`, and `untyped`.
- `TYPE` must appear **before the first sample** of that metric; the same metric must not declare conflicting or repeated `HELP` or `TYPE` lines.
- Label values must be enclosed in double quotes; double quotes and backslashes must be escaped properly. For example, to represent a quote inside a label value, use `\"` in the payload rather than an unescaped `"`.

The following is usually **not an error** in text 0.0.4:

```text
queue_depth 7
```

A metric can appear without `HELP`/`TYPE`, but it will lack metadata for understanding and contract validation. When writing instrumentation, explicitly declare type, units in the name, and description; use **official/language-appropriate Prometheus client libraries** to avoid handling escaping and metadata manually.

### 2.4. Histograms and Summaries Are Multiple Samples, Not a Single Number

A **classic histogram** named `http_request_duration_seconds` is represented across multiple series:

```text
# HELP http_request_duration_seconds HTTP request duration in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 12
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 29
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 34
http_request_duration_seconds_sum{route="/checkout"} 8.7
http_request_duration_seconds_count{route="/checkout"} 34
```

The `_bucket` values are **cumulative counts** of observations not exceeding the upper bound `le`; the `le="+Inf"` bucket must be present and for the same label group equals `_count`. `_sum` is the sum of observed durations in seconds. Do not read `_bucket{le="0.5"}=29` as "29 requests fell between 0.1 and 0.5 seconds": 29 is the total number of requests **less than or equal to 0.5 seconds**, including smaller buckets.

A **Summary** can provide quantiles and always includes count and sum of observations in common usage:

```text
# HELP rpc_duration_seconds RPC duration in seconds.
# TYPE rpc_duration_seconds summary
rpc_duration_seconds{route="/checkout",quantile="0.5"} 0.12
rpc_duration_seconds{route="/checkout",quantile="0.99"} 0.82
rpc_duration_seconds_sum{route="/checkout"} 49.3
rpc_duration_seconds_count{route="/checkout"} 300
```

Summary quantiles are computed by the application (if supported/configured in the library) and cannot be arbitrarily summed or averaged across instances to get a cluster-wide p99. When you need p95/p99 across multiple replicas over flexible query windows, histograms are usually the appropriate choice.

### 2.5. Limitations of the Legacy Format

Prometheus text 0.0.4 is **human-readable and widely supported**, but it lacks direct support for advanced metadata/features such as unit metadata or exemplars as defined in OpenMetrics. Strictness depends on parsers and validation tools. This is why OpenMetrics standardizes additional rules while preserving the familiar look and feel of the text format.

## 3. OpenMetrics Text 1.0.0

### 3.1. Goals of OpenMetrics

**OpenMetrics** standardizes metric exchange between systems under a stricter specification. It still uses readable UTF-8 lines, but strictly regulates **metric families**, type and unit declarations, end-of-payload markers, timestamps, and advanced metadata such as **exemplars**. OpenMetrics is not PromQL, not a Pushgateway-specific push protocol, and not synonymous with OpenTelemetry/OTLP.

Example of a valid OpenMetrics text 1.0.0 response:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests counter
# HELP checkout_requests Total successful checkout requests.
checkout_requests_total{route="/checkout",status="200"} 120
# TYPE checkout_duration_seconds histogram
# UNIT checkout_duration_seconds seconds
# HELP checkout_duration_seconds Time spent processing checkout requests.
checkout_duration_seconds_bucket{le="0.1"} 8
checkout_duration_seconds_bucket{le="0.5"} 18
checkout_duration_seconds_bucket{le="+Inf"} 20
checkout_duration_seconds_sum 5.6
checkout_duration_seconds_count 20
# EOF
```

Here, the body must **end with `# EOF`**. In an actual payload, every line ends with LF; per the OpenMetrics specification, there should be an LF after `# EOF` and no CRLF. If an exporter sends `application/openmetrics-text` but forgets `# EOF`, the OpenMetrics parser can reject the entire scrape even though HTTP returned `200 OK`.

**Easy-to-confuse Counter syntax difference:** In OpenMetrics 1.0, metadata lines use the **base MetricFamily name** `checkout_requests`, whereas samples use `checkout_requests_total`. In Prometheus text 0.0.4, Counter metadata normally uses the name with the `_total` suffix directly:

```text
# Prometheus text 0.0.4
# TYPE checkout_requests_total counter
checkout_requests_total 120
```

```text
# OpenMetrics text 1.0.0 (body)
# TYPE checkout_requests counter
checkout_requests_total 120
# EOF
```

Therefore, **merely changing the header from `text/plain` to `application/openmetrics-text` does not turn a legacy payload into valid OpenMetrics**. The exporting library must properly support and serialize the metric family and body structure.

### 3.2. Metadata Blocks and `# UNIT`

OpenMetrics attaches metadata to a **MetricFamily**. Key lines:

| Metadata | Meaning | Example |
|---|---|---|
| `# TYPE` | Metric family type; `counter`, `gauge`, `histogram`, `summary`, `info`, `stateset`, ... | `# TYPE checkout_duration_seconds histogram` |
| `# HELP` | Description of the measurement's purpose | `# HELP checkout_duration_seconds Processing duration.` |
| `# UNIT` | Physical/logical unit when known; enforces corresponding naming | `# UNIT checkout_duration_seconds seconds` |
| `# EOF` | End marker for **the entire exposition**, not per metric | `# EOF` |

Unit rule: if a metric family declares a unit, its name must end with the corresponding `_<unit>` suffix. For example, `checkout_duration_seconds` with `# UNIT checkout_duration_seconds seconds` is valid; `checkout_duration` declaring unit `seconds` without the suffix violates that rule.

The specification forbids **interleaving** metric families arbitrarily. For instance, do not start `# TYPE` for one family, emit some samples, switch to another family, and then return to the first family. Metadata of the same kind for a family must not be declared multiple times. When exporting via a client library, metric grouping is normally handled automatically.

### 3.3. OpenMetrics Timestamps Use Seconds

If an explicit timestamp is emitted in OpenMetrics text, it is **Unix epoch in seconds**, optionally with a fractional decimal part:

```text
# TYPE last_event_timestamp_seconds gauge
# UNIT last_event_timestamp_seconds seconds
last_event_timestamp_seconds 1700000000 1700000000.125
# EOF
```

On the sample line above:

- The **first** `1700000000` is the **Gauge value** (representing the event time).
- The **second** `1700000000.125` is the **sample timestamp** in OpenMetrics.

Compare this with `1700000000125` **milliseconds** in Prometheus text 0.0.4 for the same instant. Putting milliseconds in the OpenMetrics timestamp slot is a dangerous bug that can place samples far in the future or cause them to be rejected.

By default, exporters measuring **current** values usually do not need to attach explicit timestamps; let the scraper attach timestamps. When you need to know when an event occurred, use a Gauge whose value is a timestamp such as `last_event_timestamp_seconds` rather than trying to overload the scrape timestamp as the event time.

### 3.4. Exemplars: Linking from Histograms to Traces

OpenMetrics can attach an **exemplar** to an eligible sample to store an example of a specific observation, often accompanied by a `trace_id`. This is diagnostic trace-linking metadata, **not a normal series label**.

```text
# TYPE checkout_duration_seconds histogram
# UNIT checkout_duration_seconds seconds
checkout_duration_seconds_bucket{le="0.1"} 8
checkout_duration_seconds_bucket{le="0.5"} 18 # {trace_id="a1b2c3d4"} 0.31
checkout_duration_seconds_bucket{le="+Inf"} 20
checkout_duration_seconds_sum 5.6
checkout_duration_seconds_count 20
# EOF
```

In the example above, the exemplar `trace_id="a1b2c3d4"` accompanies the observed value `0.31` seconds. An exemplar does not turn each trace into a new time series the way putting `trace_id` directly into sample labels would. Exemplar support also depends on the client library, Prometheus configuration, remote storage, and Grafana visualization; verify actual support in your environment.

### 3.5. `_created` and Additional Information

OpenMetrics also supports **created/start** timestamps depending on metric type, such as `_created`, to provide extra context about Counter/Histogram/Summary lifecycle when emitted by a producer. Whether this field appears **depends on the client** and must not be assumed just because a Counter has `_total`. Do not treat missing `_created` as proof that an exporter is broken.

The OpenMetrics 1.0 specification also defines advanced types such as `Info`, `StateSet`, and `GaugeHistogram`; however, ingestion, mapping to series, and querying behavior in Prometheus depend on version and implementation details. The initial operational priority remains useful metrics, bounded label cardinality, and reliable scraping.

## 4. Comparing the Two Text Formats

| Criterion | Prometheus text 0.0.4 | OpenMetrics text 1.0.0 |
|---|---|---|
| HTTP `Content-Type` | `text/plain; version=0.0.4` | `application/openmetrics-text; version=1.0.0` |
| Encoding | UTF-8, LF line endings | UTF-8, LF line endings; stricter format rules |
| End of body | Final line needs LF | **Requires** `# EOF` marker, followed by LF |
| Metadata | `HELP`, `TYPE` | `HELP`, `TYPE`, `UNIT`, `EOF` |
| Counter | Type metadata normally uses `requests_total` | Family metadata uses `requests`; samples use `requests_total` |
| Explicit sample timestamp | Unix **milliseconds** | Unix **seconds**, optionally fractional |
| Histogram/Summary | `_bucket`, `_sum`, `_count` series and quantiles per legacy rules | Similar semantics, structured/metadata per OpenMetrics spec |
| Exemplars, extra metadata | No full OpenMetrics 1.0 representation in legacy text | Formally specified, subject to practical support |
| Typical use case | Legacy endpoints, broad compatibility, visual debugging | Modern endpoints, standardized metadata, trace correlation |

Both formats represent **metrics**; neither independently dictates alert rules, retention, federation, or how Grafana queries data. Once ingested as valid time series, the same PromQL query for requests/second normally carries the same meaning regardless of which text format transported the original samples.

Example with an ingested Counter `checkout_requests_total`:

```promql
sum(rate(checkout_requests_total{job="checkout"}[5m]))
```

This expression computes the average requests/second over the last five minutes across matching series. Do not add `trace_id`, `request_id`, or `user_id` as Counter labels to "add detail": that creates high series counts and wastes TSDB RAM/disk regardless of exposition format.

## 5. How Does HTTP Content Negotiation Work?

### 5.1. `Accept` Is Prometheus's Request

When sending GET, Prometheus can include the list of media types it can read in the `Accept` header. A **simplified** example:

```http
GET /metrics HTTP/1.1
Host: checkout-1:8080
Accept: application/openmetrics-text;version=1.0.0;q=1.0, text/plain;version=0.0.4;q=0.5
```

In this example, the collector prefers OpenMetrics 1.0 (`q=1.0`) and accepts Prometheus text 0.0.4 at lower priority (`q=0.5`). `q` is an HTTP quality weight—**not a version**, not metric quality, and not scrape speed.

In practice, Prometheus's `Accept` header can be longer and include Prometheus text 1.0.0, OpenMetrics 0.0.1, OpenMetrics 1.0.0, or protobuf; protocol order and selection depend on **server version, configuration, and native histogram settings**.

### 5.2. The Exporter Selects and Returns `Content-Type`

If the exporter supports OpenMetrics, it can return:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
```

If only Prometheus text is supported, the exporter can return:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

The crucial requirement is that **Content-Type must match the actual body**. The parser relies on this declaration to decode metrics. Never declare OpenMetrics while returning a payload missing `# EOF`; likewise, never return binary Protobuf while declaring `text/plain`.

```mermaid
flowchart TB
    A["Prometheus sends GET with Accept"] --> B{"Which formats does the exporter support?"}
    B -->|OpenMetrics selected| C["Content-Type: application/openmetrics-text;version=1.0.0"]
    B -->|Prometheus text selected| D["Content-Type: text/plain;version=0.0.4"]
    C --> E["Valid OpenMetrics body, ending with # EOF"]
    D --> F["Valid Prometheus text body"]
    E --> G["Prometheus parses + ingests"]
    F --> G
```

If the exporter does not support the top preferred format, it must pick a **mutually supported format** and declare it accurately. Where negotiation fails, follow the endpoint's HTTP/protocol contract explicitly; do not assume all Prometheus versions will guess the right format automatically.

### 5.3. `Content-Type` vs. `Content-Encoding`

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
Content-Encoding: gzip
```

In this example, the **logical format** is OpenMetrics text, while the **wire payload** is gzip-compressed. Prometheus decompresses the body and then parses according to `Content-Type`. `Accept-Encoding: gzip` in the request negotiates **compression**, not Prometheus text vs. OpenMetrics. If the headers are right but the compressed body is corrupted, the scrape still fails.

### 5.4. Name Escaping and UTF-8

Starting in Prometheus 3.0, support for UTF-8 metric and label names was expanded, while older components may only accept the legacy character set. Newer text protocols allow negotiating name representation/escaping via the `escaping` parameter, for example:

```http
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8;q=0.9, text/plain;version=0.0.4;q=0.5
```

Several modes:

| Value | Meaning |
|---|---|
| `allow-utf-8` | Preserve UTF-8 names when both exporter and collector support them. |
| `underscores` | Convert characters outside the legacy name set into underscores. |
| `dots` | Encode dots according to dedicated rules to distinguish them from existing underscores. |
| `values` | Encode incompatible characters into a Unicode-codepoint-based form to preserve name uniqueness. |

This concerns **metric/label names**, not forbidding UTF-8 inside **label values**. If using older libraries or custom exporters, the lowest-risk approach is to keep metric/label names following traditional conventions, standardize units like `_seconds`, `_bytes`, `_total`, and use a library that emits valid formats.

## 6. `scrape_protocols` and `fallback_scrape_protocol` in `prometheus.yml`

Prometheus can configure the ordered list of preferred protocols at the job level (and globally depending on schema version). Example of a job configured to support two text formats:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
```

This configuration specifies the list and priority **Prometheus advertises in negotiation**; it **does not force** an exporter to transform its payload into OpenMetrics if the exporter cannot emit that format. Enum names are case-sensitive, such as `OpenMetricsText1.0.0`, `PrometheusText0.0.4`, and `PrometheusProto`.

### 6.1. Why Is Prometheus 3.0 Stricter?

In Prometheus 2.x, an endpoint lacking an explicit `Content-Type` could be read assuming legacy Prometheus text. **Starting in Prometheus 3.0, if `Content-Type` is missing, unparseable, or unsupported, the scrape fails by default.** This prevents the parser from guessing the wrong format.

For a legacy exporter where you have **verified** the body is genuinely Prometheus text 0.0.4 yet it fails to send the right header, a temporary compatibility setting is available:

```yaml
scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["old-exporter:9100"]
```

Precise explanation:

1. `fallback_scrape_protocol` applies when the **response `Content-Type` is empty, unparseable, or invalid** according to version support rules.
2. It explicitly specifies a parser instead of guessing; it **does not fix** corrupted bodies, HTTP 500s, timeouts, authentication errors, or a wrong `/metrics` path.
3. Do not use fallback merely to mask an endpoint emitting OpenMetrics while declaring `text/plain`: fix the exporter and its headers first.
4. Remove the fallback once the exporter is upgraded. After fixing, verify each target and the ingested series count.

> **Operational note:** Prometheus flags and protocol lists have evolved across versions. Always run `promtool check config` matching the deployed Prometheus version and check the corresponding configuration documentation, especially when upgrading from v2 to v3.

## 7. Direct Observation Examples with `curl`

### 7.1. Inspect Default Headers and Payload

When an exporter runs on `localhost:8080`:

```bash
curl -sS -i http://localhost:8080/metrics
```

`-i` shows both HTTP status/headers and the body. Record three items: **status code**, **actual Content-Type**, and **body contents**. Do not look only at the first lines of the body; for OpenMetrics, check whether the end of the response contains `# EOF`.

### 7.2. Request Prometheus Text 0.0.4

```bash
curl -sS -i \
  -H 'Accept: text/plain;version=0.0.4' \
  http://localhost:8080/metrics
```

If the exporter supports the legacy format, expect the matching `Content-Type` and a body using `# TYPE requests_total counter` metadata for Counter `requests_total`; **no `# EOF` is needed**. Inspect the actual response, as an exporter may behave differently or not support the requested format.

### 7.3. Request OpenMetrics 1.0.0

```bash
curl -sS -i \
  -H 'Accept: application/openmetrics-text;version=1.0.0' \
  http://localhost:8080/metrics
```

If the exporter supports OpenMetrics, the response should declare `application/openmetrics-text; version=1.0.0`, optionally with `charset=utf-8`, and **end the body with `# EOF`**. For Counters, cross-check the family `TYPE` against the `_total` sample.

### 7.4. Run the Linter on Prometheus Text

For an endpoint returning standard Prometheus text format:

```bash
curl -fsS \
  -H 'Accept: text/plain;version=0.0.4' \
  http://localhost:8080/metrics | promtool check metrics
```

`promtool check metrics` reads metrics data from standard input to check consistency and linter recommendations. Use the matching `promtool` version and ensure the exporter actually returns the expected format. Do not treat this command as a replacement for testing real scrapes, especially when verifying **HTTP Content-Type, OpenMetrics negotiation, or protobuf encoding**.

### 7.5. Verify from the Prometheus Side

Example scrape configuration:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout-1:8080"]
```

Validate the config file before applying:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

After reloading/restarting Prometheus, open **Status → Targets**, check `Last Scrape`, `Last Error`, and the expression:

```promql
up{job="checkout"}
```

If the target remains in configuration while scraping fails, `up` will be **0** at the most recent scrape timestamp. Inspect the detailed error message to see whether it was caused by headers, body, HTTP status, timeout, or TLS. If the target **is not in the list** due to service discovery or relabeling, you cannot infer its state solely from the absence of `up`.

Several self-monitoring scrape metrics give deeper visibility:

```promql
# Samples from the endpoint before metric relabeling
scrape_samples_scraped{job="checkout"}

# Samples remaining after metric relabeling
scrape_samples_post_metric_relabeling{job="checkout"}

# Scrape duration
scrape_duration_seconds{job="checkout"}
```

These metrics show load, sample counts, and scrape latency. They **do not by themselves indicate** whether the payload was OpenMetrics or Prometheus text: check the response `Content-Type` and logs/`lastError` when diagnosing protocol issues.

## 8. Common Errors: Distinguishing Protocol, Parser, and Data Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| HTTP 200 but `up=0` | Missing/wrong `Content-Type` header or body parse failure | Check `Last Error`, `curl -i`, compare MIME type and body |
| Scraped fine before Prometheus upgrade, fails on v3 | Legacy exporter omits valid `Content-Type` | Fix exporter; use `fallback_scrape_protocol` only temporarily after verifying body |
| `Content-Type: application/openmetrics-text` but parser reports missing EOF | Body lacks `# EOF` or EOF is not at the end | Use a compliant OpenMetrics encoder; do not just change the header |
| Counter `_total` handled/displayed strangely after format change | Confusing OpenMetrics family metadata name with legacy sample name | Compare `# TYPE requests counter` and `requests_total`; inspect exporter |
| Metrics emit invalid timestamps | Confusing legacy milliseconds with OpenMetrics seconds, or clock skew | Usually omit explicit timestamps; if required, use the right unit |
| Parser reports duplicate samples or duplicate metrics | Two lines share metric name + label set, or label removal caused series collision | Check instrumentation and relabeling; ensure each sample is uniquely identified |
| Parser rejects label values | Unescaped quotes/backslashes, literal newlines breaking samples | Use a client library and inspect raw body |
| `Content-Encoding: gzip` yet uncompressed bytes returned | Compression header and payload mismatch | Fix compression middleware; do not alter `Content-Type` to work around it |
| Metrics missing despite `up=1` | App not instrumented, dropped by filters, renamed metric, exporter emits fewer series | Inspect endpoint, metric relabeling, `scrape_samples_*` |
| High sample count, sudden TSDB growth after exporter change | Added dynamic labels or histogram buckets, rather than a format error | Control cardinality, labels, metric types, and scrape volume |

### 8.1. Three Faulty Responses to Analyze

**Case A — Missing Content-Type:** HTTP 200, valid legacy body, but no `Content-Type`. In Prometheus 3.x, scrapes fail by default because the protocol cannot be determined. Fix the endpoint to return:

```http
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

**Case B — Header Claims OpenMetrics, Body Is Legacy:**

```http
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests_total counter
checkout_requests_total 12
```

The body above **lacks `# EOF`** and uses legacy-style Counter `TYPE`; it is not a complete OpenMetrics response. Do not force Prometheus to ignore errors; swap in an OpenMetrics encoder or return `text/plain;version=0.0.4` if only legacy format is supported.

**Case C — Wrong Timestamp Unit:**

```text
# TYPE worker_queue_depth gauge
worker_queue_depth 7 1700000000000
# EOF
```

If this body is declared as **OpenMetrics 1.0**, the trailing timestamp `1700000000000` is interpreted as **seconds**, not milliseconds. Change it to `1700000000` or omit the timestamp to let Prometheus assign it.

### 8.2. Diagnose in a Consistent Order

1. Identify the **actual target**, `metrics_path`, `scheme`, and port in Prometheus.
2. Check HTTP status and headers **from Prometheus's environment** (DNS, TLS, auth, and timeouts can differ from a personal machine).
3. Inspect the request `Accept` and response `Content-Type`: MIME type, version, and `escaping` parameter if present.
4. Check the body **against the declared response format**: LF, HELP/TYPE, labels, time series, EOF, timestamps, duplicate samples.
5. Fix the application using a standard client library/encoder, then run `promtool check metrics` on legacy text if appropriate.
6. Observe `up`, `Last Error`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, and cardinality after reloading configuration.

If metrics still do not appear in Grafana, separate **scrape/ingest issues** from **query issues**: verify whether the metric and labels exist in Prometheus before inspecting the Grafana datasource or PromQL.

## 9. Practice Exercise: Testing a Dual-Format Exporter

**Context:** You operate a checkout API and want to support both legacy Prometheus and newer Prometheus versions. The API needs to expose Counter `checkout_requests_total` by label `result` and Gauge `worker_queue_depth`. Ensure test endpoints are running and return actual metrics.

### 9.1. Expected Response for Prometheus Text

When sending `Accept: text/plain;version=0.0.4`, illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP checkout_requests_total Total checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{result="success"} 168
checkout_requests_total{result="error"} 4
# HELP worker_queue_depth Current queued work.
# TYPE worker_queue_depth gauge
worker_queue_depth 3
```

Two Counter series share the metric name but differ by the `result` label. The endpoint must actually end with LF; `# EOF` is not needed in this format.

### 9.2. Expected Response for OpenMetrics

When sending `Accept: application/openmetrics-text;version=1.0.0`, illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests counter
# HELP checkout_requests Total checkout requests.
checkout_requests_total{result="success"} 168
checkout_requests_total{result="error"} 4
# TYPE worker_queue_depth gauge
# HELP worker_queue_depth Current queued work.
worker_queue_depth 3
# EOF
```

Notice the Counter **differs in its metadata name**, while the samples still carry `_total`. The business metric values are identical. After ingestion, the same PromQL works for both cases:

```promql
sum by (result) (rate(checkout_requests_total{job="checkout"}[5m]))
```

### 9.3. Tests You Can Perform

1. **Request both formats** with `curl -i -H 'Accept: ...'`; record HTTP status, `Content-Type`, and the last 10 lines of the body.
2. **Compare the Counter** in `# TYPE` and sample names between the two responses. Locate and explain `# EOF`.
3. **Temporarily remove `# EOF`** in a test OpenMetrics response; observe the scrape/parser error and restore it.
4. **Temporarily return a mismatched Content-Type** in the lab (e.g., OpenMetrics body with legacy header); examine the error and do not push this change to production.
5. **Temporarily strip Content-Type** on a legacy endpoint; observe the difference when scraped by Prometheus 3.x and confirm the proper fix is returning a valid header.
6. **Increment the Counter** by calling the API and use `rate()` to check the rate of change; confirm that changing formats does not alter measurement semantics.
7. **Simulate adding a dynamic per-request label** in a mock setup, estimate the generated series count, and explain why neither format solves bad cardinality.

### 9.4. Self-Assessment Questions

**Question 1.** Why can an HTTP 200 response cause `up=0`?

**Answer:** A successful HTTP code is only one requirement. If `Content-Type` is invalid, the payload fails to parse, duplicate samples exist, or scrape limits are violated, the scrape still fails.

**Question 2.** Do `Content-Type: text/plain;version=0.0.4` and `Content-Encoding: gzip` conflict?

**Answer:** No. `Content-Type` specifies the format after decompression; `Content-Encoding` specifies wire compression. The gzip body must actually be validly compressed.

**Question 3.** Does OpenMetrics 1.0 require `# EOF`?

**Answer:** Yes. It is the end-of-exposition marker and should be followed by LF.

**Question 4.** Is Counter `checkout_requests_total` in OpenMetrics described with `# TYPE checkout_requests_total counter` like in legacy?

**Answer:** Per OpenMetrics 1.0 rules, metadata uses the base family name `checkout_requests`, while samples carry the `_total` suffix.

**Question 5.** Does an explicit timestamp `1700000000` have the same meaning in both text formats?

**Answer:** No. In Prometheus text 0.0.4 it is **milliseconds** since epoch; in OpenMetrics 1.0 it is **seconds** since epoch.

**Question 6.** What should you do when an old exporter lacks `Content-Type` after upgrading to Prometheus 3.x?

**Answer:** Fix the exporter to return the right `Content-Type`. You can use `fallback_scrape_protocol: PrometheusText0.0.4` as temporary compatibility **only when the body is genuinely legacy text 0.0.4**, then remove the fallback after upgrading.

**Question 7.** Does switching from text 0.0.4 to OpenMetrics make a high-cardinality `request_id` metric cheap?

**Answer:** No. Cardinality depends on the metric name and the set of ingested label values. Design labels properly and restrict dynamic values at the source.

## 10. Operational Takeaways

- **Prometheus text 0.0.4** and **OpenMetrics text 1.0.0** are both **HTTP metric transport formats**, not two different TSDB engines or query languages.
- `Accept` declares **what Prometheus can receive**; `Content-Type` declares **what the exporter actually sends**. `Content-Encoding` handles compression, not metric protocol selection.
- Legacy text has `# HELP`, `# TYPE`, samples, and **millisecond** timestamps if present. OpenMetrics uses `# UNIT` when units are known, the **`# EOF`** end marker, and **second** timestamps.
- For **OpenMetrics 1.0 Counters**, family metadata omits the `_total` suffix, while samples retain `_total`.
- **Prometheus 3.x checks Content-Type more strictly**; `fallback_scrape_protocol` should only be a temporary compatibility measure when the true format is known for certain.
- **Client libraries** should handle formatting and negotiation; hand-written endpoints must comply with escaping, metric grouping, metadata, EOF, and timestamps. Correct formatting never substitutes for bounded label cardinality.
- Verify **HTTP response → parser → scrape status → TSDB → PromQL → Grafana** in order to avoid misdiagnosing a protocol failure as a dashboard bug.

## References

- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): descriptions of Prometheus text, OpenMetrics, metadata, timestamps, histograms, and Protobuf.
- [Prometheus — Scrape protocol content negotiation](https://prometheus.io/docs/instrumenting/content_negotiation/): rules for `Accept`, `Content-Type`, quality values, and protocol negotiation.
- [OpenMetrics specification 1.0](https://github.com/prometheus/OpenMetrics/blob/main/specification/OpenMetrics.md): MetricFamily rules, units, timestamps, exemplars, UTF-8, and `# EOF`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_protocols`, `fallback_scrape_protocol`, and scrape options.
- [Prometheus — Migration to 3.0](https://prometheus.io/docs/prometheus/latest/migration/): changes when `Content-Type` is missing and compatibility with legacy exporters.
- [Prometheus — UTF-8 name escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/): `escaping` parameter and metric name representations.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check metrics` and `check config`.
