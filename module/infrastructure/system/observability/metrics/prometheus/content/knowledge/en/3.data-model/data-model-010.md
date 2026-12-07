# Naming Rules, Unicode, and Version-Dependent Format Compatibility

## 1. Metric and Label Names Directly Affect Compatibility

In Prometheus, **a time series is identified by its metric name and complete set of labels**. When a metric name or a label's name/value changes, Prometheus can treat the data as a different series, even when it still measures the same quantity. Therefore, naming rules affect more than dashboard authoring: they also govern the stability of recording rules, alerting rules, PromQL queries, TSDB storage, and Grafana integrations.

Starting in **Prometheus 3.0**, metric names and label names are permitted to use valid UTF-8 characters. Previously, they had to adhere to a restricted character set, while **label values could already contain UTF-8**. Even though newer versions support more flexible names, exporters, client libraries, remote storage services, and query tools may roll out support at different times. In mixed-version environments, choose traditionally compatible names unless there is a clear reason to use Unicode or dots. [Source: Prometheus Data Model](https://prometheus.io/docs/concepts/data_model/) and [UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/).

This lesson focuses on three layers to distinguish:

1. **Naming rules in the data model:** which metric names, label names, and label values are valid?
2. **Wire transport format over HTTP scrape:** how are Unicode names represented or translated when producers and Prometheus negotiate formats?
3. **Query syntax and version compatibility:** which names must PromQL, recording rules, exporters, and dashboards reference?

```mermaid
flowchart LR
    A["Instrumented app / exporter<br/>Metric name + label names/values"] --> B["HTTP /metrics<br/>Content negotiation"]
    C["Prometheus 2.x / 3.x<br/>Validation & escaping"] --> B
    B --> D["Actual names and labels after scrape"]
    D --> E["TSDB<br/>Series identity"]
    E --> F["PromQL, rules, Grafana"]
    G["OTLP receiver<br/>Translation strategy"] --> E
```

Names **emitted at the source**, names **transmitted over the endpoint**, and names **ultimately stored** can differ when escaping, translation, or relabeling is involved. What must be verified operationally is **the name that actually exists in TSDB**.

## 2. Traditional (Legacy) Rules: Readable and Widely Compatible

Prior to Prometheus 3.0, metric names and label names were constrained by the regular expressions below. In Prometheus 3.x, this remains the **recommended** character set for broad compatibility across systems.

| Target | Traditional Compatible Regex | Valid Examples |
| --- | --- | --- |
| **Metric name** | `[a-zA-Z_:][a-zA-Z0-9_:]*` | `http_requests_total`, `process_cpu_seconds_total`, `job:http_requests:rate5m` |
| **Label name** | `[a-zA-Z_][a-zA-Z0-9_]*` | `job`, `instance`, `route`, `response_code` |
| **Label value** | May contain UTF-8; not restricted by the two regexes above | `region="Hà Nội"`, `route="/orders/:id"`, `environment="staging-us"` |

Per the table, `metric.total`, `api-request-total`, and `đơn_hàng_total` **do not conform to legacy naming rules**, yet can be valid in Prometheus 3.x systems supporting UTF-8. The label value `region="Đà Nẵng"` does not require v3; it was already valid in earlier versions.

### Special Prefixes and Reserved Names

- The colon `:` is valid in **legacy metric names**, yet Prometheus reserves it by convention for **recording rules**. Avoid putting colons into metric names emitted directly by applications/exporters. For example, `job:http_requests:rate5m` is a valid recording rule name.
- Label names starting with `__` are **reserved by Prometheus**. For example, `__name__` represents the metric name; internal labels such as `__address__` and `__meta_*` are used in discovery/relabeling. Do not create arbitrary business labels starting with double underscores.
- `job` and `instance` are commonly attached by Prometheus during scraping, becoming part of series identity; avoid creating conflicting values unintentionally.
- Label names `le` (classic histogram bucket) and `quantile` (summary quantile) have specialized meanings. Do not use them for other semantics in the same metric type.

### Proper Metric Exposition Example

```text
# HELP api_http_requests_total Total API requests processed.
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",route="/orders/:id",status="200",region="Hà Nội"} 921
api_http_requests_total{method="POST",route="/orders",status="500",region="Hồ Chí Minh"} 12
```

Metric name and label names use legacy-compatible ASCII; **label values** still carry Unicode. Proper rendering of Vietnamese diacritics depends on the endpoint and client using consistent UTF-8 encoding.

## 3. Naming Conventions for Business Meaning, Metric Type, and Units

A syntactically valid name is not automatically a good name. Prometheus documentation recommends names with a **domain prefix**, describing **one quantity**, using **base units**, and carrying an appropriate suffix.

| Use Case | Recommended Name | Explanation |
| --- | --- | --- |
| Cumulative HTTP requests | `api_http_requests_total` | `_total` for event-counting counters |
| HTTP processing duration | `api_http_request_duration_seconds` | Use seconds rather than milliseconds |
| Data size sent | `api_response_size_bytes` | Use bytes, describing a single unit |
| Memory currently in use | `process_resident_memory_bytes` | Instantaneous gauge, do not add `_total` |
| Resource utilization ratio | `worker_utilization_ratio` | Ratio convention from 0 to 1 |
| Timestamp of latest event | `pipeline_last_success_timestamp_seconds` | Unix timestamp expressed in seconds |

Names such as `response_time` or `api_size`, while character-valid, **omit units**. If dashboard authors assume milliseconds while producers emit seconds, charts and alerts can be off by 1,000x.

**Practical principles:**

1. A metric should measure **one kind of quantity with one consistent unit**, regardless of label values.
2. Names should represent the quantity; use labels to categorize. For instance, use `api_http_requests_total{method="GET"}` instead of separate metrics `api_get_requests_total` and `api_post_requests_total` when they share the same semantics.
3. Avoid putting dynamic IDs or timestamps into **metric names**; constantly changing metric names spawn new series just like high-cardinality labels.
4. `_bucket`, `_sum`, and `_count` are used for classic histogram output series; do not mimic those suffixes manually unless using the corresponding metric type.
5. Keep public names stable: renaming a metric affects both producers and consumers, much like an API schema change.

Reference convention: [Metric and label naming](https://prometheus.io/docs/practices/naming/).

## 4. What Changed from Prometheus 2.x to 3.x?

The most significant change is that **Prometheus 3.0 allows metric and label names to contain valid UTF-8**. Prometheus 3.x itself can store and query such names; however, scrape endpoints and downstream receivers must support how those names are represented.

| Aspect | Prometheus Prior to 3.0 | Prometheus 3.0 and Later |
| --- | --- | --- |
| Metric/label names | Constrained by legacy regex | Accepts valid UTF-8 names under the new data model |
| Label values | Already supported UTF-8 | Continues supporting UTF-8 |
| Names with dots, spaces, or Vietnamese | Fail legacy name validation if kept as-is | Can be used with proper encoding/scraping |
| Querying legacy names | `api_http_requests_total{job="api"}` | Traditional syntax continues to work |
| Querying non-legacy names | Must translate name to compatible form before storing/querying | Use quoted-name syntax for compatibility |
| When producer/consumer disagree | Usually requires conversion to legacy | Can negotiate escaping at scrape time |

Server UTF-8 support **does not guarantee every client library, exporter, proxy, remote storage, or PromQL-compatible engine supports it**. Verify each specific component in your stack. [Source: UTF-8 migration guide](https://prometheus.io/docs/guides/utf8/).

### Example of a Dotted Metric Name

Suppose an application defines a metric named:

```text
http.server.request.duration
```

In systems accepting only legacy names, dots are invalid. The producer can translate it into a compatible name like `http_server_request_duration` via escaping/normalization. On Prometheus 3.x, if both producer and Prometheus support UTF-8 and negotiate `allow-utf-8`, the dotted name can be preserved verbatim.

**Consequence:** a dashboard querying `http_server_request_duration` may stop finding new data if after an upgrade the data is stored under `http.server.request.duration`. This is a **metric identity change**, not just a display change.

## 5. PromQL Syntax When Metric and Label Names Use Unicode

For names in the traditional character set, syntax is familiar:

```promql
api_http_requests_total{job="api",region="Hà Nội"}
```

For metric names with dots or Unicode outside the legacy set, for compatibility across Prometheus 3.x versions, **place the metric name in double quotes inside the `{...}` selector**. If a label name is also outside the legacy set, quote that label name too:

```promql
{"http.server.request.duration", "service.name"="checkout"}

{"nhiệt_độ_celsius", "địa_điểm"="Hà Nội"}
```

Metric names can also be selected using the special `__name__` label:

```promql
{__name__="http.server.request.duration", "service.name"="checkout"}
```

For legacy metrics, these two forms are equivalent in the set of series they select:

```promql
api_http_requests_total{job="api"}
{__name__="api_http_requests_total",job="api"}
```

**Distinction:** the quotes around `"service.name"` enclose a **label name**, whereas `"checkout"` is a **label value**. Label values are strings and are always written in quotes in standard selectors even when purely ASCII.

Some newer Prometheus releases add support for **unquoted** Unicode or dotted names in PromQL input, depending on version and feature flags such as `--enable-feature=promql-unquoted-utf8-names`. When writing rules and dashboards shared across environments, **prefer quoted syntax** to minimize parser dependency. [Source: PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and [Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/).

### Aggregation Examples

```promql
# Compute average rate from a legacy-named metric
sum by (job) (rate(api_http_requests_total[5m]))

# Read a Gauge metric whose name contains dots
{"app.queue.depth", "service.name"="payments"}
```

Renaming metrics for compatibility without updating PromQL, recording rules, and dashboards causes old queries to **miss new series**. Treat Unicode adoption as a cross-system metric contract change.

## 6. HTTP Exposition: How Are UTF-8 Names Transmitted?

Prometheus does not read variables directly inside applications: it **scrapes the HTTP `/metrics` endpoint**. During this exchange, Prometheus and the producer can negotiate:

- **Exposition format**, via HTTP `Accept` and `Content-Type` headers, e.g., Prometheus text format or supported OpenMetrics format.
- **Name escaping scheme**, via the `escaping=...` parameter in relevant headers, governing how names containing non-legacy characters are represented.

Example response in **Prometheus text format**:

```text
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP api_http_requests_total Total API requests.
# TYPE api_http_requests_total counter
api_http_requests_total{region="Hà Nội",method="GET"} 250
```

In this example, the **body** consists of `# HELP`, `# TYPE`, and measurement lines. The `Content-Type` header above merely illustrates **HTTP response** metadata, not a line inside the `/metrics` body. Text format uses `\n` line endings and requires a trailing newline. When metric or label names go beyond legacy characters, text format supports **quoted syntax** inside the selector portion, depending on producer/consumer support and negotiation.

Example sample representation with dotted metric and label names:

```text
{"http.server.request.duration","service.name"="checkout",route="/pay"} 0.245
```

This is **text sample syntax using quoted names**, suitable only when both sides support that naming mode. Do not send it to a parser that only supports legacy names. When building an exporter, use a client library supporting the target format and content negotiation; if serializing manually, properly escape double quotes, backslashes, and newlines.

### `Content-Type` Changes When Upgrading to Prometheus 3.x

**Prometheus 3.0 validates HTTP response `Content-Type` more strictly than Prometheus 2.x.** Previously, when the header was missing or unrecognized, Prometheus 2.x would generally attempt to parse as Prometheus text format. Starting in v3, scrapes **fail by default** when `Content-Type` is missing, unparseable, or uses an unsupported media type.

Common header examples:

```http
Content-Type: text/plain;version=0.0.4
Content-Type: application/openmetrics-text;version=1.0.0
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
```

These three lines are **three separate examples**, not three `Content-Type` headers returned in one response. The server must return a single type matching the actual body. If dealing with an older exporter missing proper headers, fix the exporter. During transition, `fallback_scrape_protocol` can explicitly select a fallback format, for example:

```yaml
scrape_configs:
  - job_name: legacy-api
    static_configs:
      - targets: ["legacy-api:8080"]
    fallback_scrape_protocol: PrometheusText0.0.4
```

Fallback config only helps when **the body actually matches the selected format**; it does not fix incompatible Unicode names or malformed metric payloads. When upgrading from v2 to v3, check `Content-Type` before blaming validation/escaping. [Source: Prometheus 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/).

Source: [Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

## 7. Four Name Escaping Schemes During Scraping

When a name contains characters outside the legacy regex, producers can return a converted form per the `escaping` parameter. The official specification defines four choices:

| Scheme | Primary Behavior | Example for `metric.name` |
| --- | --- | --- |
| `allow-utf-8` | Preserves valid UTF-8 names; uses quoted syntax as needed | `metric.name` |
| `underscores` | Replaces non-legacy characters with `_` | `metric_name` |
| `dots` | Replaces `.` with `_dot_`, existing `_` with `__`; other invalid chars with `_` | `metric_dot_name` |
| `values` | Prepends `U__` and hex-encodes non-legacy characters in Unicode; escapes `_` | `U__metric_2E_name` |

These are **name-conversion rules during metric exposition**, not bulk renaming of old series already stored in TSDB. Understand the potential information loss of each scheme.

### Why Can `underscores` Cause Name Collisions?

```text
Source name A: http.server.requests
Source name B: http-server-requests

After escaping=underscores:
A -> http_server_requests
B -> http_server_requests
```

Two distinct source names map to the **exact same name**. If they share the same label set and are emitted concurrently, this causes series collisions or duplicate samples in a single scrape instead of creating two independent series. The issue is even worse if one metric counts requests and the other measures something else, yet both end up merged under one name.

**The `dots` scheme** distinguishes dots from underscores better for simple names, though it cannot guarantee lossless round-tripping for arbitrary Unicode characters. It also doubles original underscores—for instance, `metric_name` can become `metric__name` under this mode.

**The `values` scheme** aims for reversible representation of original names via character codes. In return, resulting names are longer and harder to read, making it less ergonomic for manual queries.

If a producer receives no escaping preference from the client, the recommended default is `underscores`. To request preserving UTF-8 during scraping, Prometheus sends `escaping=allow-utf-8` in `Accept`; the producer may still return escaped names if its implementation lacks full UTF-8 support. During troubleshooting, always **inspect the actual HTTP response**, not just Prometheus config. [Source: UTF-8 escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/).

## 8. Configuring Validation and Escaping in Prometheus 3.x

In Prometheus 3.x, configuration controls both **which names are accepted** and **how producers are asked to escape names**. These two settings are distinct:

- `metric_name_validation_scheme`: uses `utf8` (default in current Prometheus 3.x configs) or `legacy` to specify accepted names on scrape.
- `metric_name_escaping_scheme`: chooses `allow-utf-8`, `underscores`, `dots`, or `values` to negotiate how producers format names.

Example: one modern job supporting UTF-8, one job retaining legacy compatibility:

```yaml
global:
  scrape_interval: 15s
  metric_name_validation_scheme: utf8

scrape_configs:
  - job_name: modern-api
    static_configs:
      - targets: ["modern-api:8080"]
    metric_name_validation_scheme: utf8
    metric_name_escaping_scheme: allow-utf-8

  - job_name: legacy-exporter
    static_configs:
      - targets: ["legacy-exporter:9100"]
    metric_name_validation_scheme: legacy
    metric_name_escaping_scheme: underscores
```

This config governs how the **Prometheus 3.x server** behaves; it does not upgrade client libraries inside applications, nor does it guarantee an exporter honors the negotiated scheme. When escaping is not explicitly configured, Prometheus infers a default matching the validation scheme: `utf8` typically pairs with `allow-utf-8`, while `legacy` pairs with `underscores`.

**Post-configuration operational checks:**

1. Verify Prometheus server version, client library version, and exporter version.
2. Inspect actual `/metrics` output using the `Accept` header Prometheus sends, checking both metric names and label names after conversion.
3. Open **Status → Targets** to check for parse/scrape errors, then use PromQL to confirm the stored names.
4. Compare outputs before and after changing validation/escaping, specifically checking dotted, hyphenated, and Unicode names.
5. Verify Grafana dashboards, recording rules, and alerting rules still referencing pre-conversion names.

Enable `legacy` only for specific compatibility needs; if a producer emits names invalid under the chosen validation scheme without escaping, scraping can fail. Conversely, requesting `underscores` does not guarantee distinct source names will not collide into one name.

Config reference: [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

## 9. Unicode in Label Values, String Escaping, and Empty Labels

**Label values** are independent of metric/label naming rules. Example:

```text
orders_created_total{region="Đà Nẵng",channel="ứng dụng di động"} 42
```

Here, the metric name and label names belong to the legacy set; only **label values** contain Unicode. This works well both before and after v3, provided the data is valid UTF-8.

Special characters inside quoted strings must be escaped properly. For example, `\`, `"`, and newlines cannot be placed raw into tokens without breaking text format. When exposing metrics, let a client library serialize label values rather than concatenating strings manually.

### Empty Label Values and Absent Labels

Under the Prometheus data model, **a label with an empty value is treated as equivalent to an absent label**:

```promql
# This matcher matches series with region="" or without a region label
api_http_requests_total{region=""}
```

In metric design, do not rely on empty labels to distinguish “unknown” from “label not applicable”. If a business distinction is needed, use explicit meaningful values such as `region="unknown"`, while maintaining data consistency.

**Unicode naming caution:** two visually similar strings may be encoded using different Unicode code sequences depending on the source system. Before aggregating metrics across languages or data sources, standardize naming and normalize at the producer to avoid search difficulties and label mismatches. In particular, never use raw user input as dynamic metric/label names; that also drives cardinality growth.

## 10. OpenMetrics, OTLP, and External Ecosystem Compatibility

Name compatibility spans at least **three boundaries**:

| Boundary | What to Check | Risk If Overlooked |
| --- | --- | --- |
| Producer → Prometheus via `/metrics` | Exposition format, `Accept`/`Content-Type`, escaping | Producer and scraper disagree on names; scrape fails or renames metrics |
| OpenTelemetry/OTLP → Prometheus | Translation strategy, unit/type suffixes, UTF-8 support | Translated names differ from originals; metrics can collide |
| Prometheus → PromQL/Grafana/remote storage | Supported name syntax, backend config, Unicode ingestion | Dashboards/rules mismatch names; data missing or rejected |

**Prometheus text format** and **OpenMetrics** both expose metrics, yet have different protocol and metadata rules; do not merely swap `Content-Type` assuming their bodies are identical. For instance, OpenMetrics text 1.0.0 requires a trailing `# EOF` line, whereas Prometheus text 0.0.4 does not. Moreover, the scrape exposition format **is not the on-disk TSDB block format**.

If planning a server *downgrade*, check **TSDB format** separately: per the v3 upgrade guide, TSDB data written by Prometheus 3.x can only be read back by Prometheus **2.55 or newer**, so you cannot arbitrarily roll back to an older 2.x release while keeping the data directory.

With **OpenTelemetry**, metric and attribute names commonly use dots, such as `http.server.request.duration` or `service.name`. Prometheus 3.x supports UTF-8 in storage, yet the OTLP receiver may **still normalize names by default** using a translation strategy for legacy Prometheus compatibility. To preserve OTLP characters verbatim, select the matching strategy for your version, for example:

```yaml
# OTLP config snippet in prometheus.yml on supporting versions
otlp:
  translation_strategy: NoTranslation
```

When disabling name translation and omitting unit/type suffixes, watch for **name collisions** between metrics sharing a name with different units or types. Do not apply this setting blindly across all OTLP pipelines; consider downstream dashboards, rules, and backends.

Details: [Using Prometheus as an OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/), [Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

## 11. Upgrade Scenario: Same Metrics, Yet Grafana Stops Plotting

**Context:** an API emits a source metric named `checkout.payment.duration`. Before an upgrade, an exporter or collector translated it to `checkout_payment_duration`, and a Grafana dashboard queried:

```promql
avg_over_time(checkout_payment_duration{job="checkout"}[5m])
```

After upgrading Prometheus and the exporter, the job begins negotiating `allow-utf-8`. If the exporter now preserves the original name, new series are stored as `checkout.payment.duration`. The old dashboard query stops matching new data even though scraping succeeds (`up=1`).

**Diagnosis and Resolution:**

1. Check `up{job="checkout"}`: if 1, the basic scrape pipeline is working.
2. Query using `__name__` selectors for both old and new names:

   ```promql
   {__name__="checkout_payment_duration",job="checkout"}
   {__name__="checkout.payment.duration",job="checkout"}
   ```

3. Verify `metric_name_validation_scheme`, `metric_name_escaping_scheme`, and the actual HTTP response names. Never deduce stored names purely from application source code.
4. To support both streams, establish **one canonical name** and normalize cleanly at the source/collector, or update dashboards and recording rules on an upgrade schedule. Remember historical data still sits under the old name while post-change data carries a new identity; range queries spanning the cutover may need to handle both names.
5. Test alerting rules, recording rules, and Grafana against actual ingested names, especially queries using label matchers on dotted labels.

**Avoid the wrong fix:** stripping all dots and hyphens via arbitrary regexes without checking for collisions. Two distinct metrics can collapse into one name. When legacy names are required and source metadata must be preserved, choose an escaping scheme supported by both producer and consumer.

## 12. Pre-Production Naming Decision Checklist

| Question | Completion Criterion |
| --- | --- |
| What quantity and unit does the metric measure? | Clear name, base units, type-appropriate suffix |
| Do metric/label names really need Unicode or dots? | Concrete justification and verified support across all stack components |
| Can label values grow unboundedly? | No user IDs/request IDs/dynamic URLs in labels; cardinality controlled |
| Do Prometheus server and producer agree on escaping? | Verified HTTP negotiation and actual post-ingest names |
| Do PromQL queries need quoted-name syntax? | Rules and dashboards use compatible syntax |
| Any collisions after normalization? | Cross-checked source names against converted names |
| Any dependency on `job`/`instance`/relabeling? | Verified final identity inside TSDB |
| How is historical data handled after an upgrade? | Plan in place to handle old/new names during transition |

### Self-Check Exercises

**Question 1.** In Prometheus 2.x, is `api_orders_total{city="Cần Thơ"}` valid? What about `đơn_hàng_total{city="Cần Thơ"}`?

**Answer:** The first is valid under legacy naming rules because `city` is an ASCII label name and `"Cần Thơ"` is a UTF-8 label value. The second uses non-legacy Unicode characters in the metric name, so it violates Prometheus 2.x naming rules.

**Question 2.** In Prometheus 3.x, write a selector for metric name `http.server.request.duration` and label name `service.name` equal to `cart`.

**Answer:**

```promql
{"http.server.request.duration", "service.name"="cart"}
```

**Question 3.** Are source names `http.requests` and `http-requests` safe under `escaping=underscores`?

**Answer:** Not guaranteed. Both can become `http_requests`. Avoid collisions or choose an escaping scheme that preserves distinctions between original names.

**Question 4.** After an upgrade, `up=1` yet the old metric no longer appears. Did Prometheus delete history?

**Answer:** Insufficient evidence. Check new metric names, escaping, translation, relabeling, and query historical time ranges. A new name creates a different series; that alone does not prove historical blocks were deleted.

## 13. Key Takeaways

1. **Legacy regexes** are `[a-zA-Z_:][a-zA-Z0-9_:]*` for metric names and `[a-zA-Z_][a-zA-Z0-9_]*` for label names. This remains the most compatible choice.
2. **Prometheus 3.0 adds UTF-8 support for metric/label names**; label values already supported UTF-8 in earlier versions.
3. **Post-scrape metric names and labels determine TSDB identity.** Escaping or translation can change identity and break existing dashboards/rules.
4. **PromQL uses quoted-name syntax** for non-legacy names to work reliably across Prometheus 3.x versions: `{"metric.name", "label.name"="value"}`.
5. **`allow-utf-8`, `underscores`, `dots`, and `values`** differ in how they transform names and preserve original characters; `underscores` can cause collisions.
6. **Validation, exposition format, OTLP translation, and TSDB storage are distinct layers.** During upgrades, verify producers, servers, query backends, and rules end to end.

### Official References

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/)
- [Prometheus – UTF-8 escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
- [Prometheus – Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – OpenTelemetry integration](https://prometheus.io/docs/guides/opentelemetry/)
