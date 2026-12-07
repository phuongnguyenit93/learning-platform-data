# Format Errors, Content-Type, and Protocol Negotiation During Scraping

## Lesson Objectives

A `/metrics` endpoint returning `200 OK` does not mean Prometheus has collected metrics. When Prometheus scrapes an exporter, it must **establish an HTTP connection**, **negotiate the format**, read `Content-Type`, **decode the body** with the right parser, and finally **write valid samples** to TSDB. Any broken link in this chain can turn a target DOWN. Especially when upgrading from Prometheus 2.x to 3.x, previously still being able to read an exporter missing `Content-Type` is no longer guaranteed.

The lesson **"Format Errors, Content-Type, and Protocol Negotiation During Scraping"** is part of the **Troubleshooting** chapter of module `OBSERVABILITY_METRICS_PROMETHEUS`: hands-on Prometheus operations from time-series data, scraping, discovery/relabeling, and PromQL to recording/alerting rules, TSDB, Grafana, performance, and cardinality.

After this lesson, learners can:

1. Clearly distinguish request `Accept` from response `Content-Type` and understand the role of quality values `q`.
2. Correctly read the five commonly configured scrape protocols: `PrometheusProto`, `PrometheusText0.0.4`, `PrometheusText1.0.0`, `OpenMetricsText0.0.1`, `OpenMetricsText1.0.0`.
3. Diagnose Prometheus 3.x changes for responses with **missing/unparseable/unsupported Content-Type**.
4. Understand `scrape_protocols` and `fallback_scrape_protocol` configuration, including why fallback cannot fix a broken **body**.
5. Distinguish HTTP/auth/proxy/redirect errors, decompression errors, exposition parser errors, and ingest/limit errors.
6. Recognize Prometheus text grammar, the OpenMetrics `# EOF` marker, and **length-delimited binary** protobuf.
7. Investigate discrepancies caused by content negotiation, exporter/client library, TLS/Ingress, ServiceMonitor/PodMonitor, and UTF-8 escaping.
8. Reproduce a scrape request using `curl` with approximate `Accept`/`Accept-Encoding`, recording evidence without leaking secrets.
9. Read `/api/v1/targets`, `lastError`, `up`, `scrape_samples_scraped`, and Prometheus logs to pinpoint the failing layer.
10. Use `promtool check metrics`, `promtool check config`, and standalone HTTP header checks in CI.
11. Assess the impact of sample/label/body limits, native histograms, and relabeling on **target DOWN** or **target UP but no data** symptoms.
12. Operate a runbook with canary, rollback, change records, exercises with answers, and production checklists.

**Scope and safety:** URLs and service names in this lesson are lab examples. Illustrative commands are for observation/configuration checks and **do not start or modify production Prometheus**. Never upload raw metrics responses containing sensitive customer info/labels to public sources.

## 1. Locating Errors Along the Scrape Pipeline

### 1.1. What Actually Happens

~~~mermaid
flowchart LR
  D["Service discovery and target relabel"] --> R["HTTP GET /metrics<br/>Accept, Accept-Encoding"]
  R --> H["HTTP response status<br/>Content-Type/Encoding"]
  H --> F["Decompress and decode<br/>text/OpenMetrics/proto"]
  F --> P["Parser + family metadata<br/>samples and labels"]
  P --> L["Metric relabel<br/>scrape limits"]
  L --> T["TSDB append"]
  T --> Q["PromQL, rules, Grafana"]
~~~

An error occurring before the `HTTP GET` step cannot be cured by changing `Content-Type`. An error at `Content-Type`/parser cannot be cured by changing PromQL `rate()`. And a target with `up=1` whose business metric disappears may be a **metric relabeling** or **query selector** issue, not HTTP.

### 1.2. Layered Diagnosis

| Layer | Symptom | Evidence source | First action |
|---|---|---|---|
| Discovery | Job/target missing from Targets | Active/dropped targets, SD config | Check selectors and target relabel |
| Network/auth | Timeout, refused, 401/403/404 | Target lastError, network/TLS logs | Check listener/path/credentials |
| Protocol negotiation | `Content-Type` missing/unsupported | Response headers, `Accept`, lastError | Compare media type and version |
| Compression | `Content-Encoding` header does not match bytes | Response headers, decoder error | Fix exporter/proxy gzip |
| Exposition parse | Wrong HELP/TYPE/labels/EOF/binary | Body sample, Prometheus parser logs | Fix serializer per format |
| Scrape limits | Body/labels/samples exceed threshold | Loaded config, lastError | Check cardinality/limits |
| Identity/ingest | Duplicate labels/samples, out-of-order | Parser/TSDB logs, target labels | Verify series identity |
| Relabel/query | `up=1` but business metric empty | Raw body vs TSDB, rules | Check metric relabel/PromQL |

**Rule:** Getting HTTP status 200 is only one checkpoint. Successful target scraping also requires a compatible body and interpretation; correct business metrics further require schema/semantics/query alignment.

### 1.3. Do Not Confuse Four Types of "Fallback"

Several terms sound similar but belong to different layers:

- **HTTP redirect**: `301/302/307/308` sends the request to another URL; can lead to login HTML and break scraping.
- **Scrape protocol negotiation**: Prometheus lists preferred formats in `Accept`; the exporter picks a supported format.
- **`fallback_scrape_protocol`**: specifies the fallback parser if the response `Content-Type` is empty, unparseable, or invalid per docs.
- **Grafana/PromQL no-data handling**: decides how to display no-data; does not change requests to the exporter.

Do not use a configuration from another layer to mask an unlocated error.

### 1.4. Incident Examples with Three Different Root Causes

Case A:

~~~text
GET /metrics -> HTTP 401
~~~

This is auth/access; there is no metrics body to parse yet.

Case B:

~~~text
GET /metrics -> HTTP 200
Content-Type: text/html
Body: <html>Sign in</html>
~~~

This is usually a proxy/auth redirect or wrong handler; not an improperly named metric family.

Case C:

~~~text
GET /metrics -> HTTP 200
Content-Type: text/plain;version=0.0.4

# TYPE worker_jobs_total counter
worker_jobs_total{queue="a"} 42
~~~

The response **can parse validly** if it ends with LF and has no other metadata errors. If Grafana does not see the metric, prioritize checking relabeling/labels/time range rather than enabling fallback.

## 2. `Accept`, `Content-Type`, and `Content-Encoding` Play Different Roles

### 2.1. HTTP Request: Prometheus States What It Can Read

During a scrape, Prometheus sends a request similar to:

~~~http
GET /metrics HTTP/1.1
Host: exporter.internal:9102
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8;q=0.5, application/openmetrics-text;version=0.0.1;q=0.4, text/plain;version=1.0.0;escaping=allow-utf-8;q=0.3, text/plain;version=0.0.4;q=0.2, */*;q=0.1
Accept-Encoding: gzip
User-Agent: Prometheus/3.x
~~~

This is an **illustration** of the structure of a negotiated request, not a guaranteed byte-for-byte copy of header bytes across every Prometheus version. The actual list and q-values vary by `scrape_protocols`, native-histogram settings, exporter, and HTTP options.

**`Accept` is a client proposal**; the exporter is not forced to return the highest-priority format if it does not support it, but it must choose a valid format matching the advertised types. The specific protocol names in `scrape_protocols` are not values placed directly into `Content-Type`.

### 2.2. HTTP Response: The Exporter Confirms What Format It Emitted

For example, the exporter chooses text format 0.0.4:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4; charset=utf-8

# HELP demo_requests_total Total demo requests.
# TYPE demo_requests_total counter
demo_requests_total 42
~~~

`Content-Type` is a **statement about the actual body format**, not simply echoing `Accept`. If the body is protobuf bytes while the response says `text/plain;version=0.0.4`, the wrong parser is chosen and the scrape fails.

### 2.3. `Accept-Encoding` and `Content-Encoding` Are the Compression Layer

~~~http
Accept-Encoding: gzip
~~~

only states that the client is ready to accept a gzip-compressed body. If the server returns gzip, the response must carry:

~~~http
Content-Encoding: gzip
~~~

and the bytes must actually be a gzip stream. If a proxy compresses the body without setting `Content-Encoding`, Prometheus will try to parse gzip bytes as text/protobuf. If `Content-Encoding: gzip` is set but the body is uncompressed or truncated, decompression fails **before** the exposition parser step.

`Content-Encoding` is distinct from `Content-Type`. Compression errors must be fixed in the exporter/proxy/middleware, not by increasing parser fallback.

### 2.4. Priority Order via Quality Factor `q`

Per the negotiation spec, Prometheus supplies protocols with descending `q`; the exporter should pick the highest-priority format it supports. An exporter that only understands Prometheus text 0.0.4 can still return:

~~~http
Content-Type: text/plain;version=0.0.4
~~~

while Prometheus also offered OpenMetrics. That is **not an error** as long as the server permits that protocol and the body is valid.

Conversely, an exporter declaring `OpenMetrics 1.0` while emitting syntax without `# EOF` cannot invoke "Prometheus also supports text 0.0.4" to treat the response as valid.

### 2.5. Comparison Table of Request vs Response Parts

| HTTP part | Set by? | Meaning | Must not infer |
|---|---|---|---|
| `Accept` | Prometheus scraper | List of acceptable formats with priorities | Response always uses first format |
| `Accept-Encoding` | Prometheus scraper | Can accept gzip/identity | Body is definitely compressed |
| `Content-Type` | Exporter/proxy response | Actual body format | HTTP 200 alone is enough |
| `Content-Encoding` | Exporter/proxy response | How to decompress bytes | Equivalent to Content-Type |
| `Content-Length`/chunked | HTTP stack/proxy | Transfer body boundary | Guarantees valid body parse/EOF |
| `Content-Security-Policy` | HTTP server | Browser policy | Can fix Prometheus scrape format |
| `Authorization` | Prometheus scraper | Authenticate with target | Fixes exporter parser |

### 2.6. Know the Actual Endpoint Before Comparing Content-Type

An exporter can have multiple HTTP handlers such as:

~~~text
/               -> UI or status HTML
/healthz        -> health JSON/text
/metrics        -> metrics exposition
/debug/metrics  -> debug text not for scraping
~~~

If `metrics_path` is wrong, Prometheus may be returned `text/html` from the UI; the root cause is **path/Ingress rewrite**, not that the application does not know metrics format.

Compare `scrapeUrl` in Targets with the URL you test via curl. In Kubernetes, `localhost` inside one Pod is not `localhost` in another Prometheus Pod.

## 3. Scrape Protocol Names and Corresponding Media Types

### 3.1. Mapping Table to Remember

| Name in `scrape_protocols` | Response `Content-Type` | Body | Check point |
|---|---|---|---|
| `PrometheusProto` | `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited` | Length-delimited binary protobuf | Decoder/schema and framing |
| `PrometheusText0.0.4` | `text/plain;version=0.0.4` | Text lines | HELP/TYPE/sample/LF |
| `PrometheusText1.0.0` | `text/plain;version=1.0.0` | Text per version 1.0.0 | Escaping/compatibility |
| `OpenMetricsText0.0.1` | `application/openmetrics-text;version=0.0.1` | Early OpenMetrics text | Version-specific rules |
| `OpenMetricsText1.0.0` | `application/openmetrics-text;version=1.0.0` | OpenMetrics text | `# EOF`, UNIT/exemplars |

Protocol names are **case-sensitive** and belong to scrape configuration; the HTTP response header must contain the appropriate MIME type rather than `Content-Type: OpenMetricsText1.0.0`.

Per the latest Prometheus docs verified on 06/12/2026, the common scrape configuration list contains the five values in the table. OpenMetrics 2.0 has a new spec/migration guide but is **experimental and version/feature-gate dependent**, not in the default list of every Prometheus or OTel Collector distribution by default.

### 3.2. Prometheus Text 0.0.4

Example body:

~~~text
# HELP service_requests_total Total requests since process start.
# TYPE service_requests_total counter
service_requests_total{method="GET",code="200"} 104
service_requests_total{method="POST",code="500"} 2
~~~

Characteristics:

- UTF-8 text, each line separated by `\n`; the final line also ends with LF.
- At most one `HELP` and one `TYPE` per metric family; TYPE must precede the first sample.
- Label values are enclosed in quotes and escape `\\`, `\"`, `\n`.
- Sample values are floats or valid special values such as `NaN`, `+Inf`, `-Inf`.
- Optional explicit timestamp in text 0.0.4 is Unix **milliseconds**, unlike query API epoch seconds.
- The same metric name + label set should not appear repeatedly in one scrape.

### 3.3. Prometheus Text 1.0.0

Do not automatically equate `text/plain;version=1.0.0` with `0.0.4`. Version 1.0.0 has new negotiation/escaping rules supported by Prometheus depending on version. When a proxy replaces `version=0.0.4` with `version=1.0.0` without changing the serializer, some constructs may differ in meaning or be invalid.

You must test the **actual body** with a compatible scraper, not just compare the `Content-Type` string against a hardcoded expected value.

### 3.4. OpenMetrics Text 1.0

Minimal example:

~~~text
# TYPE service_requests counter
# HELP service_requests Total requests since process start.
service_requests_total 104
# EOF
~~~

The snippet above illustrates the **style of OpenMetrics Counter**: the family metadata name and sample name have a suffix relationship. OpenMetrics has its own conventions for `_total`/TYPE, `UNIT` metadata, exemplars, created timestamps, and types like Info/StateSet. Do not copy an OpenMetrics sample family and arbitrarily attach a Prometheus text Content-Type.

**Important:** OpenMetrics text 1.0 requires the `# EOF` marker at the end of the stream, with line endings per spec. A response missing the marker or adding invalid bytes after EOF may fail. `# EOF` is **not required** for Prometheus text 0.0.4.

### 3.5. Length-Delimited Binary Protobuf

~~~http
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
~~~

Protobuf exposition is not JSON/`text/plain`. The body consists of a sequence of protobuf `MetricFamily` messages, each preceded by a **varint length** before its bytes. A raw protobuf blob without proper length prefixing is not necessarily a valid scrape payload.

Do not pipe a protobuf body into `promtool check metrics` to analyze as text. Use an appropriate decoder/test or a Prometheus lab scrape, alongside checking `Content-Type`/framing. When native histograms are selected or composite sample features are enabled, protobuf can become a primary choice in `Accept`.

### 3.6. OpenMetrics 2.0: Distinct from "Latest Available"

The OpenMetrics 2.0 migration docs currently describe it as **experimental/release candidate** with syntax/metadata changes. If an exporter emits:

~~~http
Content-Type: application/openmetrics-text;version=2.0.0
~~~

while the running Prometheus/Collector receiver **does not support that version**, an unsupported content type error is legitimate. Do not force a fallback to parse OM2 as OM1 or Prometheus 0.0.4 and expect composite histogram/UNIT metadata to be preserved.

Before testing OM2, verify support across **exporter, scraper, parser, and downstream** by version/feature gate, and maintain a rollback to OM1.

## 4. Prometheus 3.x Changes: Strict `Content-Type`

### 4.1. Why Upgrades Cause Incidents

The Prometheus 3.0 migration docs state that Prometheus 2.x in some cases **defaulted to guessing Prometheus text** when `Content-Type` was missing or wrong. Starting in 3.0, the scraper **fails** if the header is missing, unparseable, or the media type is not a supported format, unless the operator configures an appropriate `fallback_scrape_protocol`.

Legacy exporter example:

~~~http
HTTP/1.1 200 OK

# HELP worker_jobs_total Jobs.
# TYPE worker_jobs_total counter
worker_jobs_total 42
~~~

The body looks valid. However, a **missing Content-Type** can make Prometheus 3.x mark the target DOWN. This is an HTTP protocol contract error, not PromQL.

### 4.2. Different Header States

| Response `Content-Type` | Assessment | Action |
|---|---|---|
| `text/plain;version=0.0.4` | Valid when body matches 0.0.4 | Parse body |
| `application/openmetrics-text;version=1.0.0` | Valid when body is OpenMetrics 1.0 | Check `# EOF` |
| `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited` | Valid when bytes are valid protobuf | Binary decoder |
| Missing header | Error in Prometheus 3.x without fallback | Fix server/proxy |
| Empty/unparseable header | Error without fallback | Fix serializer/header |
| `text/html` | Not metric exposition | Check UI/login/Ingress rewrite |
| `application/json` | Not a supported scrape protocol above | Fix handler; do not parse JSON as metrics |
| `text/plain;version=9.9.9` | Unsupported version | Pin correct version |
| `application/openmetrics-text;version=2.0.0` | Use only if scraper truly supports OM2 | Verify experimental support |
| `text/plain;version=0.0.4` but body is HTML | "Pretty" header but wrong body | Fix upstream response/auth |

**Do not infer from `HTTP 200` that the format was parsed.** Sometimes a gateway injects `text/plain` onto a login HTML response, making the failure appear like a parser issue.

### 4.3. What Cases Does `fallback_scrape_protocol` Solve?

Example of a **deliberate transitional measure** for an old exporter verified to emit valid Prometheus text 0.0.4 body without sending the header:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets:
          - legacy-exporter.internal:9102
~~~

When `Content-Type` is empty, unparseable, or invalid, Prometheus can select the specified fallback parser. It **does not fix** a body with syntax errors and **does not help** if HTTP status is 401/404 or gzip bytes are corrupted.

In this example, `legacy-exporter.internal` is an illustrative hostname, not a real production target.

### 4.4. Why Not Set Cluster-Wide Fallback Indiscriminately?

If every job falls back to text 0.0.4:

- An exporter actually emitting protobuf/OM1 that lost its header will be **read by the wrong parser**.
- A reverse proxy returning HTML on timeout/auth may appear as a confusing parser error, hiding the root cause.
- Serializer/protocol regressions may go undetected early.
- Data is misinterpreted or metadata lost if a payload "accidentally" parses under another format.

Fallback configuration should be **per specific job**, with a ticket, owner, expiry, and real body testing. Prioritize fixing the exporter/Ingress to return a proper `Content-Type`, then remove the fallback once verified.

### 4.5. When Is Fallback Definitely Not the Answer?

- HTTP 401/403/404/500 or redirect to a login page.
- TCP connection refused, TLS certificate error, proxy timeout.
- Truncated body, missing LF/EOF, malformed HELP/TYPE/labels.
- Compression `Content-Encoding` mismatching bytes.
- Duplicate time series or exceeded sample/label/body limits.
- OpenMetrics 2.0 composite data forced into an incompatible parser.
- Metric relabeling dropping business metrics after a successful scrape.

These cases require fixing at the **right layer** instead of using fallback as an "accept anything" switch.


## 5. An HTTP 200 Can Carry the Wrong Body: Diagnosing Proxies, Redirects, and Middleware

### 5.1. Case: Login Page Instead of Metrics

An Ingress may enforce OAuth/SSO across all paths, causing `GET /metrics` to receive a redirect:

~~~http
HTTP/1.1 302 Found
Location: /oauth2/start?rd=%2Fmetrics
~~~

If the client follows redirects, the final response can be:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Please sign in</body></html>
~~~

Prometheus cannot use HTML as exposition. The cause is **identity/path policy** or misconfigured bearer token/Basic Auth; not that the exporter needs a `# TYPE` change.

Watch `--location` when using curl: this flag follows redirects and can **hide the initial 302 response**. Capture both the redirect chain and final URL. Do not log cookies/Authorization headers while debugging.

### 5.2. Case: Frontend Reverse Proxy Overrides Headers

The upstream exporter is correct:

~~~http
Content-Type: application/openmetrics-text;version=1.0.0
~~~

But a proxy has middleware overriding it to:

~~~http
Content-Type: text/plain;version=0.0.4
~~~

The body still contains `# EOF`/`UNIT`/exemplars from OpenMetrics. Prometheus receives the text 0.0.4 header and picks that parser; it may fail or drop metadata depending on payload/version.

**Fix** the reverse proxy configuration to preserve upstream headers for `/metrics`, or configure the exporter to serialize in the format the proxy advertises. Do not create an arbitrary "Content-Type rewrite" without checking the body bytes.

### 5.3. Case: Load Balancer Returns Different Formats

Suppose an exporter has two replicas:

~~~text
Replica A: Content-Type: text/plain;version=0.0.4
Replica B: Content-Type: application/openmetrics-text;version=1.0.0
~~~

Different formats are **not automatically an error** if each response matches `Accept` and its body. However, if two replicas have different client libraries/versions and the proxy routes randomly, the target may flap `up=1,0,1,0` because one replica mis-serializes or emits an unsupported format.

Do not fix this by increasing `scrape_timeout` or altering `rate()`. Test **each backend Pod/endpoint** with the same Accept headers, comparing `Content-Type`/body/test counts; give each target distinct source identity.

### 5.4. Case: Error Handler Returns JSON with 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"error","message":"exporter dependency unavailable"}
~~~

If an exporter attempts "graceful degradation" via JSON, the scraper receives no metrics. A proper exporter should return an appropriate HTTP status and expose self-metrics/error state in exposition format, rather than returning arbitrary content under `/metrics`.

Avoid turning a **backend dependency failure** into `HTTP 200 + empty metrics`: this masks an outage, making detection via `up` and no-data alerts harder.

### 5.5. Case: Web Server Returns Wrong Gzip Response

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4
Content-Encoding: gzip
~~~

In this case the body must be **gzip-compressed Prometheus text**. If the actual body is plain text (because a proxy decompressed it and forgot to strip the header), the decoder reports an error. Conversely, if the body is gzipped without `Content-Encoding`, the parser sees compressed bytes and reports malformed exposition.

To isolate, try a request with `Accept-Encoding: identity` and compare against `--compressed`. If only the gzip branch fails, investigate compression middleware/proxy; do not blame PromQL/parser right away.

### 5.6. Case: Truncated Response

Signs:

- `curl` reports partial file/incomplete body.
- HTTP server resets the connection mid-response.
- `Content-Length` does not match byte count.
- Chunked encoding stream is cut off.
- OpenMetrics body lacks `# EOF` at the end.
- Final Prometheus text line does not end with LF.

An exporter generating overly large metrics that hits a proxy timeout can emit half a payload. Therefore, a parser error like "unexpected EOF" is not necessarily a grammar bug; it can be **network truncation**, a limit, or the exporter OOMing mid-serialization.

### 5.7. Case: Wrong metrics_path from Kubernetes ServiceMonitor

Kubernetes model:

~~~text
Actual app:
  GET :8080/metrics -> text/plain;version=0.0.4

ServiceMonitor:
  port: http
  path: /
~~~

Prometheus hits `/` and gets the HTML UI. Because ServiceMonitor/PodMonitor renders `metrics_path`, scheme, and port in config, you must inspect the **actual Prometheus target.scrapeUrl**, not just the URL a developer curls on a laptop.

Fix the Monitor/Service port/path with review to avoid losing targets; do not rewrite `/` to `/metrics` at the proxy in a way that breaks the whole application.

### 5.8. Case: Framework Emits Two Content-Type Headers

One middleware adds `Content-Type: text/plain`, while the application appends `Content-Type: application/openmetrics-text` as a second header. HTTP libraries/proxies may merge or pick differently, causing Prometheus to fail parsing or pick the wrong type.

Send only **one deterministic Content-Type** in the final response and verify across the real network path. Do not guess behavior from in-application logs if a proxy rewrites headers.

### 5.9. First-Pass Proxy/HTTP Checklist

- [ ] `scrapeUrl` has the right scheme, hostname, port, path, and query parameters.
- [ ] No unwanted redirects.
- [ ] HTTP status is 200 with an actual metrics body, not a login/error page.
- [ ] `Content-Type` header matches the body and a supported format.
- [ ] `Content-Encoding` header matches the bytes.
- [ ] No reverse proxy rewriting/stripping headers or truncating the body.
- [ ] All backends behind a load balancer share the same contract.
- [ ] Prometheus TLS/SNI/cert and auth identity differences from laptop curl are accounted for.
- [ ] Raw response samples are redacted so bearer tokens/cookies are not leaked.

## 6. Prometheus Text 0.0.4 Parser Errors

### 6.1. How a Parser Reads a Family

A compliant exporter may return:

~~~text
# HELP payments_total Total successful payment attempts.
# TYPE payments_total counter
payments_total{method="card",result="ok"} 32
payments_total{method="bank",result="ok"} 18
~~~

Within a metric family:

- Family/metric names must be valid under the active **validation scheme**.
- `# TYPE` appears at most once and precedes the family's samples.
- `# HELP` describes the family without repeating.
- Label keys are unique within a sample; values are quoted/escaped.
- Sample values are numeric per grammar.
- The final line ends with line feed `\n`.
- Text 0.0.4 **does not require** an `# EOF` marker.
- The same name + label pairs should not emit multiple distinct samples in a single scrape.

### 6.2. Wrong: TYPE After First Sample

~~~text
payments_total 12
# TYPE payments_total counter
~~~

Even though the type comment looks right, the **metadata order is wrong**. Fix how the exporter registers/serializes families; do not fix via `fallback_scrape_protocol` since the parser is still reading the same malformed body.

### 6.3. Wrong: Duplicate TYPE or Duplicate HELP Definitions

~~~text
# HELP queue_depth Queue depth.
# HELP queue_depth Number of jobs waiting.
# TYPE queue_depth gauge
queue_depth 5
~~~

Two HELPs are a metadata conflict. Same for two TYPEs. A standard registry catches duplicate definitions, but custom exporters concatenating strings can produce this situation.

Do not concatenate two `/metrics` endpoints verbatim into one response keeping both metadata blocks without deduplicating families and series identity.

### 6.4. Wrong: Unquoted Label Value

~~~text
requests_total{method=GET,code="200"} 12
~~~

Right:

~~~text
requests_total{method="GET",code="200"} 12
~~~

Label values are strings and must be quoted, even when they look like tokens without spaces.

### 6.5. Wrong: Escaping Quotes and Newlines

~~~text
worker_error{message="path "/tmp/a" failed"} 1
~~~

Right:

~~~text
worker_error{message="path \"/tmp/a\" failed"} 1
~~~

For newlines inside values, serialize as `\n` instead of putting a literal line break inside quotes. For backslashes, serialize as `\\`. Do not hand-concatenate strings from HTTP request paths/exceptions; use a standard client library/serializer.

### 6.6. Wrong: Duplicate Label Key or Series Identity

~~~text
worker_jobs_total{queue="a",queue="b"} 2
~~~

There is no single unique value for key `queue`.

~~~text
worker_jobs_total{queue="a",result="ok"} 10
worker_jobs_total{result="ok",queue="a"} 11
~~~

The latter two lines share the **same identity** because label ordering does not create a new series. Although parser behavior may depend on version, emitting duplicate sample identities violates the contract and can cause scrape/TSDB errors.

### 6.7. Wrong: Timestamp and Numeric Format

~~~text
worker_jobs_total{queue="a"} "10"
~~~

A quoted value is not a float. Valid syntax:

~~~text
worker_jobs_total{queue="a"} 10
~~~

An optional timestamp may be included:

~~~text
worker_jobs_total{queue="a"} 10 1735689600000
~~~

The timestamp unit in text 0.0.4 is **Unix milliseconds**. If an exporter emits seconds (`1735689600`) while the parser expects ms, the sample is placed at the wrong time; it may be rejected at ingest or cause queries not to see data at the expected time.

Do not add timestamps arbitrarily; letting Prometheus assign scrape time by default is usually simplest for exporters.

### 6.8. Special Float Values Are Not Automatically Parse Errors

~~~text
sensor_temperature_celsius NaN
worker_division_debug +Inf
worker_negative_debug -Inf
~~~

These values are syntactically valid in 0.0.4. However, `NaN`/`±Inf` can indicate arithmetic/semantic bugs in the system, or intentional representation of a state. Do not replace them with 0 just to make a dashboard "look stable" without distinguishing no-data from true zero.

### 6.9. Wrong: Missing Trailing Newline at End of Body

In text 0.0.4, the **final line must end with LF**. Some handwritten exporters use `strings.Join(lines, "\n")` without appending a trailing `\n`; curl still prints text normally, yet a parser may report a format error.

Verify bytes in CI, not just terminal output. In PowerShell/.NET, string length does not prove a trailing LF exists; inspect the bytes.

### 6.10. Logic Errors Are Not Format Errors

~~~text
# HELP queue_depth_total Current pending queue jobs.
# TYPE queue_depth_total counter
queue_depth_total 17
~~~

This snippet parses PASS yet has the wrong **metric kind**: queue depth can decrease, so it is usually a Gauge. A single scrape does not prove Counter monotonicity; compare across snapshots/process restarts.

This matters when `up=1` yet `rate(queue_depth_total[5m])` looks abnormal: do not tune parser/Content-Type, fix the instrumentation/metric contract.

### 6.11. A Naming Error May Come from Validation Scheme, Not Corrupted Data

A name like `http.server.duration` contains dots disallowed by the legacy regex, yet can be valid under Prometheus 3.x UTF-8 scheme if serialization/escaping matches. If Prometheus runs with `metric_name_validation_scheme: legacy`, that name may be rejected or require escaping.

Do not "fix" all Unicode names by replacing dots with underscores without assessing `a.b` vs `a_b` collisions and impact on PromQL and recording rules.

## 7. OpenMetrics Text: `# EOF`, `UNIT`, Exemplars, and Version Errors

### 7.1. OpenMetrics 1.0 Is Not Just "text/plain with Extra Comments"

OpenMetrics 1.0 uses media type:

~~~http
Content-Type: application/openmetrics-text;version=1.0.0; charset=utf-8
~~~

Minimal conceptual valid example:

~~~text
# TYPE cache_evictions counter
# HELP cache_evictions Total cache evictions.
cache_evictions_total 7
# EOF
~~~

OpenMetrics has structural rules for family names, `_total` suffixes, `UNIT`, exemplars, and the EOF marker that a text 0.0.4 parser does not wholly substitute for. When debugging, validate against the **declared format** instead of forcing everything into Prometheus text out of habit.

### 7.2. Missing `# EOF` Is a Strong Signal

Example:

~~~text
# TYPE worker_jobs counter
# HELP worker_jobs Jobs completed.
worker_jobs_total 12
~~~

If the response has `Content-Type: application/openmetrics-text;version=1.0.0` yet lacks `# EOF`, the body is not a complete OpenMetrics text 1.0 stream. It may have been cut off by a proxy/timeout or the exporter omitted the marker.

Do not work around it by changing `Content-Type` to `text/plain` unless the serializer actually emits valid **Prometheus text 0.0.4** content after checking metadata/suffix rules.

### 7.3. `# EOF` Is Not a Decorative Comment

`# EOF` is the stream terminator marker in OpenMetrics. Another family or JSON debug text should not follow it. If a serializer appends extra debug metrics after EOF, a parser may reject or drop data depending on implementation.

Similarly, if a proxy truncates before EOF, HTTP status 200 having been sent does not prove the body is complete. Capture the raw body and inspect the body tail, Content-Length/chunk framing, and logs.

### 7.4. `# UNIT` Must Reflect Actual Units

Example:

~~~text
# TYPE worker_duration_seconds histogram
# UNIT worker_duration_seconds seconds
# HELP worker_duration_seconds Duration of completed jobs.
worker_duration_seconds_bucket{le="0.1"} 3
worker_duration_seconds_bucket{le="0.5"} 8
worker_duration_seconds_bucket{le="+Inf"} 10
worker_duration_seconds_sum 2.4
worker_duration_seconds_count 10
# EOF
~~~

Point of the example: view `# UNIT` as **metadata** and bucket bounds as seconds. If the app emits milliseconds while `UNIT`/name suffix claims seconds, the format parses cleanly while SLIs are off by a factor of a thousand; that is a semantic contract bug.

*Compatibility note:* OpenMetrics family/suffix/naming types have specific spec requirements. When writing formal tests, use fixtures accepted by a version-compatible OpenMetrics parser; do not treat an illustrative snippet as proof of compatibility across all exporters/backends.

### 7.5. Exemplar Parsing Differs from Histogram Value Parsing

OpenMetrics can attach exemplars like trace/span IDs to counter/histogram observations. An exporter upgraded to serve exemplars in OpenMetrics whose proxy rewrites Content-Type to legacy text can experience parse failures.

Do not strip exemplars merely to silence a header error: determine whether the scraper/backend supports OpenMetrics, check actual content negotiation, and verify the client library emits valid syntax/version.

### 7.6. Client Library Mismatch with Multiple Handlers

An application might use an older client library emitting Prometheus 0.0.4 for `/metrics` while framework middleware uses an OpenMetrics formatter on certain routes. On deploy, `Accept` can make the application pick an untested branch.

Test both branches using `Accept: text/plain;version=0.0.4` and `Accept: application/openmetrics-text;version=1.0.0`; **do not** only test requests without `Accept`. If one branch is broken, lowering its protocol priority in the job can temporarily restore scraping, but fix the exporter at the source.

### 7.7. Do Not Conflate Rules Across OpenMetrics 0.0.1 and 2.0

A target advertising `version=0.0.1` is a historical format; do not assume it supports all current OM1 features. Conversely, experimental OM2 adds major extensions for composite measurements.

In runbooks, explicitly record the **version in the HTTP response**, not just "OpenMetrics". Sharing the MIME base `application/openmetrics-text` with a different `version` establishes a different protocol contract.

## 8. Protobuf, Native Histograms, Gzip: Errors Hard to Spot by Eye

### 8.1. Protobuf Must Be a Delimited MetricFamily Stream

Per Prometheus docs, a response with:

~~~http
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
~~~

carries a **binary protobuf** body using length-delimited framing. If the exporter sends JSON with a protobuf media type, the parser fails. If it sends `MetricFamily` protobuf bytes without the varint length prefix, the payload also fails the scrape format.

Not seeing `# HELP` text in curl does not mean the exporter is broken; you may be receiving **valid binary data**.

### 8.2. When `scrape_native_histograms` Changes Format Priority

Current Prometheus configuration notes that default `scrape_protocols` can **start with `PrometheusProto`** when `scrape_native_histograms: true`. If an exporter has an untested protobuf code path, enabling native histogram scraping can inadvertently switch requests from text to protobuf and trigger new failures.

Diagnosis requires:

1. Checking loaded `scrape_protocols` and `scrape_native_histograms`.
2. Capturing the actual `Accept` Prometheus sends or reproducing an equivalent request.
3. Checking response `Content-Type` from the target under both options.
4. Inspecting binary protobuf serialization and client library version.
5. If lab rollback is needed, pinning text priority in the appropriate job **after assessing native histogram impact**.

Do not assume the protobuf format is deprecated; Prometheus 3.x actively uses and maintains it.

### 8.3. Protobuf Is Not Identical to Remote Write

`PrometheusProto` in scrape exposition uses `io.prometheus.client.MetricFamily`. Prometheus Remote Write uses a different endpoint/payload (snappy/protobuf per the remote-write spec). OTLP protobuf/gRPC is also a distinct protocol.

Do not reuse a Remote Write/OTLP sample as the body of `GET /metrics` with protobuf exposition Content-Type. Even when everything is "protobuf", schemas and framing/transport are **not directly interchangeable**.

### 8.4. Binary Payloads Logged as Text Cause Confusion

If a debug console prints garbled characters or replacement symbols, those may be protobuf/gzip bytes, not malformed Unicode metric names. Do not try `sed`/`grep` on binary data to inspect histogram samples.

Save response bytes to a file **only in authorized labs** and decode with a schema-aware tool; if sensitive secrets/exemplars exist, redact before sharing. For production incidents, Content-Type, byte length, checksum, and limited metadata are usually sufficient rather than copying full payloads.

### 8.5. Gzip Decompression Fails Before the Parser

A test comparing two requests (in lab):

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

And:

~~~bash
curl --fail --silent --show-error --compressed \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

`--compressed` requests compression and automatically decompresses the response. If the gzip branch fails while identity succeeds, investigate the exporter/proxy gzip implementation or data truncation, not `fallback_scrape_protocol`.

### 8.6. Large Payloads, Timeouts, and Limits

An exporter with 400,000 series can take a long time to serialize/compress, exceeding `scrape_timeout`, body size limits, or gateway timeouts. Results can be timeout/truncated body/`unexpected EOF`. This is a performance/cardinality issue, not necessarily a HELP/TYPE bug.

Correct strategies:

- Reduce unbounded label cardinality and count series per family.
- Inspect `scrape_samples_scraped`/`scrape_duration_seconds` when scrapes succeed.
- Analyze body bytes, exporter CPU/RAM/GC, and proxy timeouts.
- Apply `sample_limit`, `body_size_limit`, `label_limit` per capacity policy.
- Adjust timeouts only after analyzing volume, not to hide serializer bugs.

### 8.7. Headers/Versions Are Essential Incident Data

Minimal record:

~~~text
Exporter/client library version:
Prometheus version/config:
Actual scrape URL:
Request Accept / Accept-Encoding:
Response HTTP status:
Response Content-Type / Content-Encoding:
Body bytes received/expected:
Protocol (text0.0.4/text1.0/OM0.0.1/OM1/proto):
Parser/decoder error:
Affected target job/instance:
Observed impact on TSDB/PromQL:
~~~

A screenshot of `curl /metrics` in a browser does not contain enough information to diagnose protocol negotiation.


## 9. Configuring `scrape_protocols`: Priority and Version Constraints

### 9.1. Protocol Names Must Be Spelled Exactly

In `prometheus.yml`, a job can declare:

~~~yaml
scrape_configs:
  - job_name: payment-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - OpenMetricsText0.0.1
      - PrometheusText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets:
          - payment-exporter.internal:9102
~~~

This list is ordered from **highest to lowest priority**. It does not guarantee the exporter selected OpenMetrics; inspect the response `Content-Type`. The values are case-sensitive enum names, distinct from `text/plain`/`application/openmetrics-text`.

Before deploying, run `promtool check config` and inspect the Prometheus version/loaded config; older versions may not support `PrometheusText1.0.0` or newer settings.

### 9.2. Default Protocol Order Changes by Feature

The latest Prometheus configuration docs note:

- With `scrape_native_histograms: false` and no override, default prefers **OpenMetrics text** then **Prometheus text** versions.
- With `scrape_native_histograms: true`, default puts **`PrometheusProto` first**, followed by text formats.

Do not hardcode assumptions about default protocol order in a runbook applied across all Prometheus versions. In HA environments or rolling upgrades, two Prometheus replicas on different versions/flags can send different `Accept` headers and hit different serializer branches in the same exporter.

### 9.3. Example Pinning Text Priority for a Legacy Exporter

~~~yaml
scrape_configs:
  - job_name: legacy-node
    scrape_protocols:
      - PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-node.internal:9100"]
~~~

This only **requests** text 0.0.4; it does not fix the exporter's response header/body. If the exporter ignores `Accept` and still emits protobuf, Prometheus will not "auto-translate" it into text.

Changing priorities can **drop native histogram collection** or newer metadata; align SLI/query contracts when rolling back formats.

### 9.4. `fallback_scrape_protocol` Is a Separate Option

~~~yaml
scrape_configs:
  - job_name: legacy-without-header
    scrape_protocols:
      - PrometheusText0.0.4
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-without-header.internal:9102"]
~~~

If response `Content-Type` is invalid, fallback chooses the **text 0.0.4 parser**. If the body is actually OpenMetrics/protobuf/HTML, fallback does not guarantee success and can even produce more confusing parser messages.

**Do not** use fallback to "bypass content-type checking" across every job and allow arbitrary payloads. Document the reason, set an expiry, and test beforehand.

### 9.5. Global vs Per-Job: Blast Radius

Protocols can be defined under `global` or inside `scrape_configs`. Per-scrape job settings override matching global values.

A change to `global.scrape_protocols` can cause **thousands of targets** to switch serializer paths simultaneously. Before changing global:

1. Inventory exporter families/client library versions.
2. Test `Accept` behavior on representatives of each kind.
3. Benchmark performance/bytes and native-histogram coverage.
4. Canary a subset of jobs.
5. Roll out cleanly while retaining rollback.

Fallback should strongly be kept **per-job** when only specific exporters have non-standard legacy headers.

### 9.6. Related Variables with Different Responsibilities

| Setting | Controls | Does not handle |
|---|---|---|
| `scrape_protocols` | List/priority sent in Accept | Fixing malformed body |
| `fallback_scrape_protocol` | Parser when Content-Type blank/invalid | Fixing HTTP 401 or TLS |
| `metrics_path` | URL path requested | Exposition grammar |
| `scheme` | http/https | Metric types/labels |
| `enable_compression` | Request compression or not | UTF-8/HELP parsing |
| `scrape_native_histograms` | Prioritize/accept native histograms per version | Translating arbitrary formats |
| `metric_name_validation_scheme` | UTF-8/legacy naming rules | Fixing bad HEADER |
| `metric_name_escaping_scheme` | Escaping requested during scrape | Auth/missing target errors |
| `sample_limit` | Maximum samples | Wrong Content-Type |
| `body_size_limit` | Maximum body size | Wrong TYPE/HELP |
| `honor_labels` | How target/exported label conflicts resolve | HTTP negotiation |

### 9.7. Valid Config Does Not Prove Correct Runtime Behavior

`promtool check config prometheus.yml` only checks syntax/schema/validation rules available locally. It does not perform HTTP GETs against all targets, check exporter `Content-Type` responses, or detect servers A/B running different libraries emitting different formats.

After reload/rollout, read Prometheus's loaded `/api/v1/status/config` and inspect Targets/`up`, rather than assuming runtime matches the local YAML you just edited.

## 10. Prometheus Operator and Kubernetes: The Protocol Control Path

### 10.1. ServiceMonitor/PodMonitor Can Set Scrape Protocols

Per the current Prometheus Operator API reference, `ServiceMonitorSpec`/`PodMonitorSpec` include fields such as `scrapeProtocols` and `fallbackScrapeProtocol` (depending on CRD and Prometheus versions).

Illustrative ServiceMonitor snippet:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: legacy-exporter
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: legacy-exporter
  namespaceSelector:
    matchNames:
      - workloads
  scrapeProtocols:
    - PrometheusText0.0.4
  fallbackScrapeProtocol: PrometheusText0.0.4
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

This is an **intentional example** for a legacy exporter known to serve valid 0.0.4 bodies without Content-Type; do not apply blindly to all ServiceMonitors. Labels/namespaces/service ports must exist and the Prometheus CR must select the Monitor for targets to appear.

**Version check:** Operator API docs note `scrapeProtocols` requires Prometheus ≥2.49, `PrometheusText1.0.0` requires ≥3.0, and `fallbackScrapeProtocol` requires ≥3.0. Verify actual Operator/CRD versions, not just latest docs.

### 10.2. `fallbackScrapeProtocol` Is Not Under Endpoint Items in Every CR

In the API reference, `scrapeProtocols`/`fallbackScrapeProtocol` for ServiceMonitor typically live under Monitor **`spec`**, not manually placed inside `spec.endpoints[0]` unless declared in the CRD. PodMonitor uses `spec.podMetricsEndpoints` for path/port selection.

Do not rely on YAML that "looks reasonable": inspect the CRD OpenAPI schema, rendered configs, and Operator reconcile logs before confirming a change took effect.

### 10.3. From ServiceMonitor to Actual Scrape Config

~~~mermaid
flowchart LR
  SM["ServiceMonitor/PodMonitor<br/>spec.scrapeProtocols"] --> O["Prometheus Operator"]
  O --> C["Generated Prometheus scrape_config"]
  C --> P["Prometheus runtime + reloader"]
  P --> E["Exporter HTTP GET<br/>Accept/Content-Type"]
  E --> T["Targets health/lastError"]
~~~

A CR accepted by the Kubernetes API **does not prove** the Operator selects it, renders the right protocol, Prometheus reloaded, or the target returns a valid Content-Type.

Verify end-to-end: Monitor selected → generated config → loaded runtime config → target HTTP response.

### 10.4. Port Name and Path Are Common Errors Before Negotiation

ServiceMonitor `endpoints.port` usually references a **Service port name** (e.g., `metrics`), while PodMonitor `podMetricsEndpoints.port` references a **Pod container port name**. Picking the wrong port can omit targets or accidentally scrape the application HTTP port and receive HTML.

When `Content-Type: text/html`, cross-check `scrapeUrl` against Service/Pod/ServiceMonitor paths/ports and reverse proxy routes. Do not assume the exporter fails to support OpenMetrics.

### 10.5. Helm Chart Values May Not Map 1:1

The `kube-prometheus-stack` chart and Operator CRDs have independent versions; keys in `values.yaml` may be renamed, chart templates may omit passing fields through, or CRD upgrades may not have occurred yet.

Do not guess a key and assume Prometheus changed `Accept`. Inspect the **rendered Prometheus CR/ServiceMonitor and loaded scrape config**, recording commit/chart versions.

### 10.6. When Multiple Prometheus Instances Select a Monitor

A Monitor can be selected by two Prometheus CRs with different configs/versions. A target may return OpenMetrics to Prometheus A and legacy text to Prometheus B due to differing `Accept` headers; if one serializer branch has a bug, only one instance sees `up=0`.

Do not fix an exporter based on a single query endpoint. Inspect all replicas/Prometheus instances, SLO impact, and coordinate version/feature rollouts deliberately.

### 10.7. Canary Instead of Changing All ServiceMonitors

When a legacy exporter group needs fallback protocol:

1. Open a PR modifying only the targeted Monitor/jobs (never edit all CRs).
2. Verify CRD fields/Prometheus version.
3. Validate rendered config and rollback path.
4. Apply canary per cluster change policy.
5. Check `scrapeUrl`/`lastError`/`up` and raw metric presence.
6. Track an issue to fix the exporter Content-Type at the source.
7. Remove the fallback once fixed and add an anti-regression test.

If fallback makes `up=1` while business metrics are dropped or units drift, do not close the incident.

## 11. Targets API and Self-Metrics: Observing Evidence from Prometheus

### 11.1. Reading Target State via HTTP API

In an environment with read-only access:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Key fields:

| Field | Meaning | During troubleshooting |
|---|---|---|
| `activeTargets` | Targets currently scraped | Does the target actually exist? |
| `droppedTargets` | Dropped targets if retained by config | Discovery/relabel |
| `discoveredLabels` | Metadata labels from service discovery | Check `__address__`, `__metrics_path__` |
| `labels` | Target labels after target relabel | Check job/instance/namespace |
| `scrapeUrl` | URL Prometheus calls | Actual path/port/scheme |
| `lastError` | Error of last scrape if any | Header/parser/network/limit |
| `lastScrape` | Timestamp of last scrape | Freshness |
| `lastScrapeDuration` | Duration of scrape | Timeouts/proxy bottleneck |
| `health` | UP/DOWN/unknown | Current failure state |

Do not hardcode exact wording of `lastError`: messages vary by parser/version. Save **verbatim relevant excerpts** while redacting sensitive paths/URLs.

### 11.2. Sample `lastError` Messages as Diagnostic Examples

~~~text
lastError: server returned HTTP status 401 Unauthorized
~~~

→ Check client auth/authorization.

~~~text
lastError: unsupported Content-Type: application/json
~~~

→ Check response protocol, exporter/proxy handler.

~~~text
lastError: decoding of text format failed ...
~~~

→ Check body bytes, HELP/TYPE/labels/newline/schema.

~~~text
lastError: sample limit exceeded ...
~~~

→ Check cardinality/scrape config, not Content-Type.

These strings **illustrate error categories**, not guaranteed exact log text across every Prometheus build.

### 11.3. `up` and Auto-Generated Series

Prometheus stores per-scrape self-metrics such as:

~~~promql
up{job="legacy-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="legacy-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="legacy-exporter"}
~~~

~~~promql
scrape_duration_seconds{job="legacy-exporter"}
~~~

~~~promql
scrape_series_added{job="legacy-exporter"}
~~~

Meanings:

- `up=1`: scrape considered successful.
- `up=0`: scrape failed, whether due to HTTP, parser, or another limit.
- Sample counts before/after metric relabeling distinguish what the exporter emitted from what TSDB retained.
- `scrape_duration_seconds` reveals proximity to timeouts and performance.
- `scrape_series_added` estimates new series introduced by the scrape.

If a target was **dropped prior to scraping**, there may be no `up` series for it; inspect discovery.

### 11.4. Version-Dependent Extra Scrape Metrics

Current documentation describes metrics like `scrape_timeout_seconds`, `scrape_sample_limit`, and `scrape_body_size_bytes` when supporting config `extra_scrape_metrics`/features are enabled (Operator API notes Prometheus ≥3.10 for `extraScrapeMetrics`). Do not assume they always exist.

During troubleshooting, check the server's `/metrics`/loaded config to verify names and enablement rather than alerting on series absent due to version. For `scrape_body_size_bytes`, a response exceeding `body_size_limit` may use a sentinel value different from other failure types per docs.

### 11.5. When a Target Is DOWN, Queries May Lack Fresh Samples

When scrapes fail, application metrics in TSDB retain history yet become stale/no-data after lookback or staleness handling. A dashboard briefly still showing historical samples does not mean the Content-Type error is fixed.

Alert on `up` or missing-target inventory alongside **business metric freshness**; do not let an `or vector(0)` rule hide missing metrics.

### 11.6. When Target Is UP but Business Metrics Vanish

Possible causes:

- Exporter changed format successfully yet renamed the **metric name** via UTF-8 escaping.
- `metric_relabel_configs` drops names/labels.
- ServiceMonitor/PodMonitor target labels/`honor_labels` changed.
- App has not emitted the metric due to lazy initialization.
- Grafana queries the wrong Prometheus datasource/tenant.
- Recording rules reference old labels/names.
- Remote write pipeline differs from local TSDB.

Fixing Content-Type or forcing fallback targets the wrong layer here. Compare raw exporter sample names against ingested series, loaded relabel config, and PromQL.

### 11.7. Minimal Evidence Chain

~~~text
Prometheus build/version:
Affected scrape pool/job:
Target scrapeUrl:
Targets health,lastScrape,lastError:
Actual Accept:
HTTP response status/Content-Type/Content-Encoding:
Raw body sample, length, EOF/framing:
Parsed samples/body limits:
PromQL up, scrape_samples_scraped, post_metric_relabeling:
Metric name/labels observed in TSDB:
Query/rule/dashboard impact:
~~~

Record UTC timestamps to correlate with exporter rollouts, Prometheus upgrades, or Ingress changes.

## 12. Reproducing Requests with `curl` Without Altering Conditions

### 12.1. Why `curl /metrics` Can Differ from Prometheus

A default curl request:

~~~bash
curl 'http://127.0.0.1:9102/metrics'
~~~

may not send `Accept` and `Accept-Encoding` matching Prometheus. A client library may choose legacy text when `Accept` is empty, yet select OpenMetrics/protobuf when the scraper prefers them. Thus "curl looks clean" only proves **one negotiation branch** works.

The goal is reproducing the **exact URL and request headers** in an authorized environment as closely as possible to the real scrape.

### 12.2. Capture Headers and Body **with GET**, Not Just HEAD

~~~bash
curl --fail --silent --show-error \
  --dump-header /tmp/metrics.headers \
  --output /tmp/metrics.body \
  'http://127.0.0.1:9102/metrics'
~~~

HTTP HEAD is sometimes rejected by exporters or handled differently by middleware than GET. Because Prometheus scrapes with **GET**, capture a GET response.

On a lab machine, `/tmp/metrics.headers` and `.body` are temporary artifacts. Ensure paths are permitted, set proper file permissions, and clean up afterward. Never attach raw artifacts to public tickets if they contain sensitive labels/metadata.

### 12.3. Explicitly Test Prometheus Text 0.0.4

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  --dump-header /tmp/metrics-text.headers \
  --output /tmp/metrics-text.body \
  'http://127.0.0.1:9102/metrics'
~~~

Lab expectation: response `Content-Type` is text 0.0.4 or another format permitted by policy. If the exporter emits an OM1/protobuf body while claiming `text/plain;version=0.0.4`, fix the exporter.

**Do not treat this command as mimicking the exact** q-value list Prometheus sends in production; it isolates one response branch.

### 12.4. Test OpenMetrics 1.0

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8' \
  --dump-header /tmp/metrics-om.headers \
  --output /tmp/metrics-om.body \
  'http://127.0.0.1:9102/metrics'
~~~

If receiving `Content-Type: application/openmetrics-text;version=1.0.0`, inspect the body tail for `# EOF` formatting and proper HELP/TYPE/UNIT naming.

If the exporter does not support OM1, returning text 0.0.4 can still be valid; do not treat ignoring OM1 as an error if text 0.0.4 is acceptable and configured in the Prometheus job.

### 12.5. Test Gzip and Non-Gzip

~~~bash
curl --fail --silent --show-error \
  --compressed \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

If only one branch fails, inspect `Content-Encoding`/proxy compression. Never tweak parser formats to cure invalid gzip bytes.

### 12.6. Test Protobuf Properly

To trigger the protobuf branch in lab:

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited' \
  --dump-header /tmp/metrics-proto.headers \
  --output /tmp/metrics-proto.body \
  'http://127.0.0.1:9102/metrics'
~~~

Then inspect the actual header. If the response is protobuf, **do not print binary bytes directly to the terminal** and do not pipe them into text `promtool check metrics`. Use a delimited `MetricFamily` decoder or a Prometheus lab scrape to verify round-trip parsing.

### 12.7. With Authentication, Never Log Credentials

For authorized HTTPS Basic Auth endpoints, use an interactive prompt (never hardcode passwords in scripts):

~~~bash
curl --fail --silent --show-error \
  --user metrics-reader \
  'https://exporter.example.invalid/metrics'
~~~

`exporter.example.invalid` is a placeholder. Real environments require a valid CA/certificate/SAN and metrics read permissions. For bearer tokens, inject secrets via approved mechanisms rather than pasting tokens into shell history/logs or replies.

### 12.8. Compare from the Right Vantage Point

A curl from a laptop:

- Has a different DNS/Service mesh route than the Prometheus Pod.
- May have or lack auth/mTLS identity.
- May traverse a corporate proxy while the Prometheus Pod connects directly.
- Sends a different `Accept` header.
- Faces different network policies/timeouts.

If laptop curl succeeds while Prometheus reports DOWN, test from an **approved diagnostic context sharing the network path** (or inspect proxy logs) rather than spinning up unauthorized privileged debug Pods or production port-forwards.

### 12.9. Use Raw Evidence, Not Just Text Screenshots

Minimal comparison matrix:

~~~text
Run A: Accept text/plain;version=0.0.4
  HTTP status:
  Content-Type:
  Content-Encoding:
  Size:
  Body valid?:
Run B: Accept application/openmetrics-text;version=1.0.0
  HTTP status:
  Content-Type:
  EOF:
  Body valid?:
Run C: Accept protobuf delimited
  HTTP status:
  Content-Type:
  Binary framing valid?:
Prometheus actual target:
  Accept/config:
  LastError:
  LastScrape:
~~~

If Run A passes, Run B fails, and Prometheus prioritizes B, you may have isolated the discrepancy, but still confirm via target/proxy logs and canary before altering config.


## 13. `promtool`, HTTP Contract Testing, and Linter Limits

### 13.1. `promtool check metrics` Reads Body via Stdin

Lab example:

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Per docs, this command checks/lints Prometheus metrics via **standard input**. Use a `promtool` version matching Prometheus and the exporter's exposition scheme. If the response is binary protobuf or OpenMetrics constructs unsupported by that validator version, do not conclude the endpoint is broken merely because a **text-oriented linter** cannot parse the format.

Specifically, `promtool` **does not inspect HTTP response headers** in this pipeline; it does not check Content-Type, redirect chains, or Content-Encoding. Therefore, a body passing lint does not prove Prometheus 3.x scrapes will pass.

### 13.2. Linting and Parsing Are Distinct Steps

~~~bash
cat metrics.prom | promtool check metrics --lint=all
~~~

~~~bash
cat metrics.prom | promtool check metrics --lint=none
~~~

- `--lint=all` enables convention/consistency checks provided by the tool.
- `--lint=none` disables **convention linting**; it does not disable core parser/format requirements.
- `--extended` outputs additional cardinality statistics for the payload.

Do not pass `--lint=none` in CI just to silence a non-standard metric name without identifying an owner/migration plan; conversely, do not confuse convention warnings with **parser errors that turn targets DOWN**.

### 13.3. `promtool check metrics --extended` Spots Cardinality Spikes in an Exporter

~~~bash
cat metrics.prom | promtool check metrics --extended
~~~

This command helps detect abnormally high series counts in a single snapshot. However, it cannot see:

- All 200 replicas of a deployment.
- Series churning over days.
- Labels dropped post-scrape by metric relabeling.
- Samples/labels rejected by `sample_limit` on Prometheus.
- Prometheus negotiating a different body format.

Thus `--extended` adds supporting evidence, not a substitute for TSDB cardinality/limit monitoring.

### 13.4. `promtool check config` Is a Different Tool

~~~bash
promtool check config prometheus.yml
~~~

This checks syntax/schema/config references without issuing HTTP GET requests to exporters. A config containing:

~~~yaml
scrape_protocols:
  - OpenMetricsText1.0.0
  - PrometheusText0.0.4
~~~

can pass config validation even when the live exporter always returns `Content-Type: application/json` or OpenMetrics missing `# EOF`. A separate **staging scrape test** is still needed.

### 13.5. Test Headers with Live Requests, Bodies with Matching Parsers

A lab CI script might run:

~~~bash
set -euo pipefail

curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  --dump-header /tmp/metrics.headers \
  --output /tmp/metrics.prom \
  'http://127.0.0.1:9102/metrics'

promtool check metrics < /tmp/metrics.prom
~~~

Then dedicated tests verify:

- `Content-Type` header is present and matches `text/plain;version=0.0.4`.
- Body is not HTML/JSON error output.
- Trailing LF at the end of the body.
- Expected metric families exist.
- No duplicate identities/labels.
- No PII/cardinality explosion.

Files under `/tmp` here are purely CI/lab examples. If internal data is involved, lock permissions and remove artifacts per policy; never publish raw metrics to public CI logs.

### 13.6. Layer-Appropriate Test Fixtures

| Fixture | Text body linter | HTTP/staging contract |
|---|---|---|
| Valid text 0.0.4, valid header | PASS | PASS |
| Valid text, missing Content-Type | May PASS | FAIL on Prometheus 3.x without fallback |
| Valid text, `text/html` header | May PASS | FAIL |
| OpenMetrics 1 missing EOF | Cannot infer from generic text linter | FAIL OM1 |
| Valid binary protobuf | Do not run text linter | PASS with matching decoder/protocol |
| Protobuf missing delimited framing | Do not run text linter | FAIL protobuf |
| Misdeclared gzip | If externally decompressed may PASS | FAIL HTTP decoding |
| Text with duplicate TYPE | FAIL/diagnostic depending on parser | FAIL |
| Counter emitting delta instead of cumulative | Individual snapshot may PASS | FAIL semantic SLI |
| Per-request `request_id` label | May PASS | FAIL cardinality policy |
| Response exceeding `body_size_limit` | Standalone body parser may PASS | FAIL Prometheus scrape |
| Metric dropped by relabeling | Raw body PASS | Business metric no-data |
| Login HTML HTTP 200 | FAIL body | FAIL protocol/auth |

### 13.7. Watch Return Codes and `pipefail`

A pipeline like:

~~~bash
curl -s 'http://127.0.0.1:9102/metrics' | promtool check metrics
~~~

can mislead if curl fails and the downstream command receives empty stdin. Use `--fail --show-error` and `set -o pipefail` in supporting shells so upstream errors are not masked.

Do not assume every `promtool` warning shares identical exit codes across versions; define CI gates against `promtool --help`/actual implementation and deliberate failing fixtures.

### 13.8. Testing HTTP Contracts Sometimes Needs Mock Servers

A dedicated test suite can spin up a mock HTTP server in a **test environment** returning:

- Status 200 + missing header.
- Status 200 + JSON Content-Type.
- OM1 header + missing EOF.
- Gzip header mismatched with bytes.
- Protobuf Content-Type + invalid framing.
- Truncated mid-stream body.
- Header/format varying by `Accept`.
- Two divergent backend replicas.

During Prometheus upgrades, point a staging scrape at these fixtures and record expected `up`/`lastError`. Never mount mock handlers or alter production `/metrics` responses to test negative cases.

## 14. Distinguishing Format Errors from Limits, Relabeling, and Ingestion

### 14.1. `sample_limit`/`body_size_limit` Fail Scrapes Even with Valid Bodies

A config with limits:

~~~yaml
scrape_configs:
  - job_name: checkout-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-exporter.internal:9102"]
~~~

These are **illustrative values**, not recommended baselines. Per docs, exceeding certain scrape limits causes **the entire scrape to fail**. An exporter emitting 80,000 valid samples past `sample_limit: 20000` has valid Content-Type/text parsing, yet the target remains DOWN.

`body_size_limit` applies to the **uncompressed** body size per docs; a small compressed wire response can still breach the limit after decompression.

### 14.2. Label Limits Count Bytes, Not Just Characters

`label_name_length_limit` and `label_value_length_limit` measure UTF-8 **bytes**. Labels containing Vietnamese text or emojis use multiple bytes per visible character. Do not compare UTF-16 string length or Unicode code-point counts directly against byte limits.

Also, label length limits and UTF-8 name validation are **distinct mechanisms**: a name valid under the UTF-8 scheme can still exceed length limits.

### 14.3. `target_limit` Can Fail Before HTTP Scraping

`target_limit` applies to the count of targets after target relabeling in a scrape config; exceeding it can mark targets errored before an exporter ever sends an HTTP response. If Targets suddenly explodes to tens of thousands of endpoints after a ServiceMonitor selector edit, the problem is not Content-Type.

Inspect `active/dropped targets` and generated config rather than curling every target blindly.

### 14.4. Metric Relabeling Can Hide Business Metrics

Example:

~~~yaml
scrape_configs:
  - job_name: checkout-exporter
    static_configs:
      - targets: ["checkout-exporter.internal:9102"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

`/metrics` contains `debug_queue_depth`, the parser passes, `up=1`, yet TSDB does not store that metric. That is expected **metric relabeling** behavior if intentional, not a scrape protocol failure.

If a rule accidentally drops all application metrics while keeping `up=1`, compare `scrape_samples_scraped` against `scrape_samples_post_metric_relabeling` and query specific families.

### 14.5. Staleness/Lookback Causes No-Data After Scrape Failure

A scrape failure makes application series vanish from instant-vector queries after staleness handling, while historical range queries still show the past. Do not immediately blame Grafana timezones when a panel goes blank; check when `up` dropped to 0, last successful scrape, and exporter rollouts.

Conversely, if querying `up` returns nothing for the target, discovery may have dropped it, so check active/dropped targets.

### 14.6. Duplicate Series/Label Collisions Are Ingest Errors, Not Format Errors

Two exporters emitting the same metric name/labels are valid as **two separate targets** with distinct `instance` labels. However, if relabeling drops distinguishing source labels or scraping goes through a load balancer mixing replicas, Prometheus may see duplicate/out-of-order samples and false Counter resets.

Tweaking `fallback_scrape_protocol` will not fix **series identity**. Preserve unambiguous `instance`/`pod` labels and aggregate rates in PromQL/recording rules.

### 14.7. Native Histogram Migration Changes Downstream Data

Toggling `scrape_native_histograms` can cause an exporter to return protobuf and Prometheus to store native histogram samples instead of/alongside classic `_bucket` histograms. Target `up=1`, yet:

~~~promql
rate(http_request_duration_seconds_bucket[5m])
~~~

loses series if classic buckets are no longer scraped. Inspect sample representations and update queries accordingly:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

The latter query is only valid when metrics are **cumulative native histograms** with matching `service` labels; do not blindly apply it to Gauges, Summaries, or raw OTLP deltas.

### 14.8. Related Performance Signals

| Signal | Question | Misinterpretation risk |
|---|---|---|
| `up` | Did the scrape succeed? | Does not confirm business metrics are valid |
| `scrape_duration_seconds` | How long did scraping take? | Higher duration alone does not prove a parsing issue |
| `scrape_samples_scraped` | How many samples did the scraper receive? | Not equal to long-term TSDB series count |
| `scrape_samples_post_metric_relabeling` | How many remain after filtering? | Does not capture every reason a series is absent |
| `scrape_series_added` | Roughly how many new series? | Does not measure historical full cardinality/churn |
| `prometheus_tsdb_head_series` | Head series count? | Not isolated to a single exporter |
| `scrape_body_size_bytes` | Response size if supported | May be absent depending on version/extra metrics |

When errors recur every few minutes after rolling deployments, correlate time series with Pod restarts, memory/GC, Ingress error rates, and config changes.

## 15. UTF-8, Escaping, and Metric Names "Changing" After Negotiation

### 15.1. Prometheus v3 Accepts UTF-8 Names by Scheme

Prometheus UTF-8 docs state v3 can accept metric/label names containing characters outside the legacy regex when producer and consumer negotiate matching escaping.

For example, the name:

~~~text
http.server.request.duration
~~~

should not be assumed **always invalid** simply for containing dots. However, if a target/consumer still uses legacy validation, that name needs escaping/translation, and not every exporter knows how to serve both branches.

### 15.2. `escaping` in `Accept`

Example:

~~~http
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8
~~~

Schemes documented:

| Scheme | Idea | Risk |
|---|---|---|
| `allow-utf-8` | Preserve UTF-8 names when both sides support it | Older tooling/backends incompatible |
| `underscores` | Replace legacy-invalid chars with underscores | Collisions between `a.b` and `a_b` |
| `dots` | Encode dots/underscores specially | Query names change; requires decoding/contract |
| `values` | Encode invalid chars as Unicode value sequences | Long names; dashboards need migration |

An exporter should honor the client's requested escaping strategy if it advertises support. If response Content-Type/escaping mismatches actual emitted names, Prometheus may reject samples or store unexpected names.

### 15.3. Distinct Names Merging After Escaping

Suppose the source emits:

~~~text
http.server.duration
http_server_duration
~~~

If both pass through `underscores` escaping, both can become `http_server_duration`. That is a **name collision**, distinct from missing Content-Type. Some parsers/registries error on duplicates; others overwrite partially and skew SLIs.

Before enabling `metric_name_escaping_scheme: underscores`, audit post-escaping names rather than merely checking HTTP status.

### 15.4. Quoted Metric Names in PromQL

In PromQL, a name outside legacy syntax can be queried using quoted form:

~~~promql
{"http.server.duration"}
~~~

and non-legacy label names also require appropriate quoted syntax. If the exporter translated it to `http_server_duration` via escaping, queries targeting the raw UTF-8 name will not match. When Grafana shows no-data despite `up=1`, inspect **actual metric names in TSDB**, not only raw `/metrics`.

### 15.5. `metric_name_validation_scheme` Differs from `metric_name_escaping_scheme`

- **Validation scheme** controls whether parsed names are accepted (e.g., `utf8` or `legacy`).
- **Escaping scheme** controls what name translation is requested from exporters during negotiation for legacy-incompatible names.

These two settings interact, and per-scrape overrides can differ from global. Changing one setting can alter stored names/labels or break PromQL queries even when exporter bodies parse without error.

### 15.6. Unit/Type Metadata Can Also Shift When Formats Change

An exporter might serve OpenMetrics with `UNIT`/exemplars while text 0.0.4 lacks identical metadata; changing format priority can alter metadata visible downstream without necessarily altering numeric sample values.

If names shift from `http_server_duration_seconds` to `http.server.duration`, legacy rules still query the old name and see no-data. Establish a **contract/migration plan** instead of assuming fallback makes all formats equivalent.

### 15.7. Caution in OpenTelemetry Collector Environments

OTel Collector `prometheus` exporters/receivers have their own versions and OTel → Prometheus mappings (names, labels, temporality, histogram representation). On Content-Type errors after a Collector upgrade, inspect:

- Receiver/exporter/client library versions.
- What text/OM/proto format it returns for given `Accept` headers.
- Whether it normalizes UTF-8/units/type suffixes.
- Whether it converts delta temporality to cumulative accurately.
- Which name Prometheus queries post-translation.

A series with valid numbers yet wrong temporality (raw delta labeled as cumulative Counter) **is not fixed** by a valid `Content-Type`. That is metric data semantics.

## 16. Troubleshooting Runbook from DOWN to Recovery

### 16.1. Decision Flow

~~~mermaid
flowchart TD
  A["Dashboard no-data or up=0"] --> B{"Target present in<br/>activeTargets?"}
  B -- "No" --> D["Discovery/Monitor selection/target relabel"]
  B -- "Yes" --> C{"health=up?"}
  C -- "Yes" --> H["Metric relabel/names/labels/PromQL"]
  C -- "No" --> E{"Which lastError category?"}
  E -- "HTTP/TLS" --> F["URL/port/path/proxy/auth/network"]
  E -- "Content-Type" --> G["Accept/Response MIME/fallback policy"]
  E -- "Parser/EOF/proto" --> P["Body/format/framing/encoding"]
  E -- "Limits/TSDB" --> L["Sample/body/label limits/identity"]
  F --> V["Canary, verify up + business metrics"]
  G --> V
  P --> V
  L --> V
~~~

Do not jump straight from `up=0` to "Prometheus is broken" or "bump timeouts." Follow the branches and re-verify after each change.

### 16.2. Step 1 — Scope the Incident Window and Blast Radius

Record:

~~~text
Incident UTC start / last known good:
Prometheus Server version, instance, namespace:
Exporter application/client library versions:
Affected jobs/targets, cardinality/criticality:
Prometheus/Operator/Ingress changes in window:
SLO/alerting impact:
Owner/incident channel:
~~~

If only one exporter fails, do not modify global `scrape_protocols`. If all targets fail immediately after an upgrade, check shared config/proxy/Prometheus protocol changes before editing individual exporters.

### 16.3. Step 2 — Check Targets and `lastError` Before Changing Anything

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Read `scrapeUrl`, `health`, `lastError`, `lastScrape`, and `labels`. If the target is absent, check discovery. If error is 401/timeout, do not start with parsers. If Content-Type error, record the exact observed header before testing fallback.

### 16.4. Step 3 — Record Runtime Protocol Configuration

Verify `scrape_protocols`, `fallback_scrape_protocol`, `scrape_native_histograms`, `metric_name_escaping_scheme`, `metric_name_validation_scheme`, and `enable_compression` from **loaded config** or rendered Operator config.

Also record `metrics_path`, `scheme`, `params`, and relevant TLS/auth settings. Never assume a developer's local YAML file matches what Prometheus actually runs.

### 16.5. Step 4 — Reproduce the Request Over the Real Network Path

Use GET with `Accept`/`Accept-Encoding` close to Prometheus's request, capturing response status/headers/body. If you only have access outside the cluster, note the limitation and collaborate with an owner using approved diagnostic paths; never spin up privileged Pods to bypass policy.

Keep only a small body snippet/metadata when sensitive labels exist. Never paste bearer tokens, HTTP cookies, or full internal topology into public issues.

### 16.6. Step 5 — Classify Root Cause Before Implementing Fixes

| Investigation finding | Permanent fix |
|---|---|
| Missing/invalid Content-Type, valid text body | Fix exporter/proxy header |
| Header claims OM1, body lacks `# EOF` | Fix exporter serializer or truncation |
| Header claims protobuf, bytes not delimited | Fix binary framing/client library |
| Gzip header/body mismatch | Fix reverse proxy/compression middleware |
| URL returns HTML/login | Fix metrics_path/Ingress/auth route |
| Protocol variant fails when Accept changes | Fix code path/negotiation or canary preference |
| UTF-8 name escaping collision | Pick appropriate scheme/naming contract |
| HELP/TYPE/label parser error | Fix instrumentation/serialization |
| Parser PASS, exceeded sample/label/body limits | Reduce cardinality/response size or capacity-plan |
| Target UP, business metric vanished | Inspect metric relabel/labels/query/format migration |

### 16.7. Step 6 — Select Least-Invasive Mitigation

Priority order:

1. Fix exporter/Ingress to emit accurate `Content-Type` and bytes.
2. If immediate fix is blocked and body is **proven** valid legacy text 0.0.4, consider scoped per-job `fallback_scrape_protocol` with change approval.
3. If an OM1/protobuf branch has a bug, temporarily prefer text on that specific job after assessing native histogram/exemplar impact.
4. Use a canary Prometheus/ServiceMonitor rather than abruptly changing global settings.
5. If a new release caused regression, roll back to the verified exporter/client library version.
6. Once permanently fixed, remove temporary workarounds per owner/expiry and add regression tests.

**Never** set `insecure_skip_verify: true`, disable all auth, or expose metrics endpoints publicly to fix 401/403 responses.

### 16.8. Step 7 — Validate Before and After Rollout

Pre-change:
- `promtool check config`/rendered CRD.
- Exporter HTTP negotiation test.
- Compatible body parser test.
- Staging target `up` and known metric names.
- Query/rule canaries, especially histogram/UTF-8 cases.

Post-change:
- `lastError` empty, `health=up` across all relevant replicas.
- `up=1` sustained across multiple scrape cycles, not once.
- `scrape_samples_scraped` and post-metric-relabel samples match baseline.
- Business metrics/recording rules/alerts behave accurately.
- Error rates, queue/TSDB metrics, and sample freshness look normal.
- Logs show no corresponding decode/content-type errors.
- Rollback procedure and residual issues documented.

### 16.9. Step 8 — Remember Rollback Does Not Recover Missed Data

If an exporter failed scrapes for 15 minutes, rolling back brings `up` back to 1 but cannot backfill 15 minutes of uncollected metrics. Time series will have gaps and rule evaluations/alerts may have been missed.

Document data gaps/SLO impact in the incident report, review alert behavior, and use backups/remote ingestion only through approved recovery workflows with clear data provenance.

### 16.10. After-Action Report Template

~~~text
Incident ID:
UTC timeline:
Affected Prometheus/exporters/namespace:
Actual request Accept/Accept-Encoding:
Actual response Content-Type/Content-Encoding:
HTTP status, body framing, parser diagnostics:
Discovery vs scrape vs ingest impact:
Metric/query/alerting impact:
Root cause layer:
Mitigation (fallback? protocol preference? exporter patch?):
Canary/readback evidence:
Rollback and data gaps:
Permanent fix + owner + deadline:
~~~

Reports must contain both **protocol evidence** and **business-metric evidence**; never close an incident solely on HTTP status 200.


## 17. Safe Lab: Reproducing Negotiation Errors and Verifying Fixes

### 17.1. Lab Objectives

Suppose we have a non-production **test exporter** at `127.0.0.1:9102` and a separate lab Prometheus at `127.0.0.1:9090`. The lab verifies:

- Which `Content-Type` the exporter selects as `Accept` varies.
- Whether the response header matches body grammar and version.
- Why Prometheus v3 fails when headers are missing.
- When text 0.0.4 fallback works and when it cannot.
- What `promtool` validates and why HTTP headers require separate checks.
- How to confirm both `up` and business metrics post-fix.

Never run negative fixtures against production exporters backing real alerts. Commands below are **illustrative only**; no processes/servers are launched during authoring.

### 17.2. Dataset A — Valid Prometheus Text 0.0.4

Expected response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4; charset=utf-8

# HELP lab_events_total Total lab events since process start.
# TYPE lab_events_total counter
lab_events_total{kind="ok"} 17
lab_events_total{kind="error"} 2
~~~

The body must end with LF after `lab_events_total{kind="error"} 2`. Assuming valid grammar and Prometheus is configured to accept text 0.0.4, the target passes format/parsing; end-to-end success still depends on scrape limits, identity, and TSDB ingest.

### 17.3. Dataset B — Missing Header, Unchanged Body

~~~http
HTTP/1.1 200 OK

# HELP lab_events_total Total lab events since process start.
# TYPE lab_events_total counter
lab_events_total 19
~~~

This represents a legacy exporter. In Prometheus 3.x without fallback, the target goes DOWN due to **missing Content-Type**. Adding:

~~~yaml
scrape_configs:
  - job_name: lab-legacy
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["127.0.0.1:9102"]
~~~

inside an **isolated lab Prometheus** resolves the **missing header** failure if the body is valid text 0.0.4. Still, the proper fix is returning an accurate `Content-Type` from the exporter; never treat fallback as blanket permission for arbitrary responses.

### 17.4. Dataset C — OpenMetrics Header Missing EOF

~~~http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text;version=1.0.0

# HELP lab_events Total lab events.
# TYPE lab_events counter
lab_events_total 19
~~~

Without trailing `# EOF`, this is an **incomplete OpenMetrics stream**, which fallback cannot fix while the valid OM1 header is present. Fix the exporter to emit EOF properly, or fix proxy truncation if the stream is cut off.

### 17.5. Dataset D — Request Accept Triggers Different Serializer Branches

Against the same test exporter:

| Request | Response | Expected |
|---|---|---|
| `Accept: text/plain;version=0.0.4` | Text body + matching Content-Type | PASS |
| `Accept: application/openmetrics-text;version=1.0.0` | OM1 body + EOF | PASS |
| `Accept: application/vnd.google.protobuf;...` | Delimited protobuf with matching header | PASS if exporter supports |
| No Accept | Exporter picks default format | Needs verification |
| Accept with q-values favoring OM1 | Exporter picks OM1 if supported | Must test OM1 code path |

A test running plain `curl /metrics` without `Accept` may pass while Prometheus favors OM1/protobuf and hits an untested serializer branch.

### 17.6. Step 1 — Capture GET Status and Headers

~~~bash
curl --fail --silent --show-error \
  --dump-header /tmp/lab-metrics.headers \
  --output /tmp/lab-metrics.body \
  'http://127.0.0.1:9102/metrics'
~~~

Inspect MIME, version, encoding, redirects, and byte count. If HEAD returns 405, do not treat it as failure while GET succeeds—Prometheus uses GET.

### 17.7. Step 2 — Check 0.0.4 Body with `promtool`

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Inspect warnings and exit code. Separately verify response `Content-Type` via GET, since `promtool` only inspects the body. A payload containing a per-request `request_id` label may pass the parser yet violate cardinality policy.

### 17.8. Step 3 — Check the OM1 Branch

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8' \
  --dump-header /tmp/lab-om.headers \
  --output /tmp/lab-om.body \
  'http://127.0.0.1:9102/metrics'
~~~

If OM1 is returned, inspect the body tail to verify `# EOF`, TYPE/UNIT, expected metric families, and labels. If text 0.0.4 is returned because the exporter lacks OM1 support, confirm the configured protocol list allows it and the body matches its declared format.

### 17.9. Step 4 — Compare Gzip vs Identity

~~~bash
curl --fail --silent --show-error \
  --compressed \
  'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:9102/metrics'
~~~

If only one response fails, record byte sizes/headers and investigate compression middleware. HTTP/gzip failures happen before the exposition parser.

### 17.10. Step 5 — Query Lab Prometheus After Scrape

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

~~~promql
up{job="lab-legacy"}
~~~

~~~promql
scrape_samples_scraped{job="lab-legacy"}
~~~

~~~promql
lab_events_total
~~~

~~~promql
rate(lab_events_total[5m])
~~~

`rate()` requires enough samples in the window and true cumulative counter data. With only one scrape, `rate()` returns no-data; this is **not evidence of protocol failure**.

### 17.11. Step 6 — Test Verified Fallback in Lab

With a test exporter intentionally missing `Content-Type`:

1. Confirm raw body is valid text 0.0.4.
2. Run lab Prometheus without `fallback_scrape_protocol`; record target `lastError`.
3. Update **only lab config** to add text 0.0.4 fallback, validate/rollout.
4. Verify `up` and business metrics, not just HTTP status.
5. Remove fallback and patch the exporter to return a standard header.
6. Re-verify `up`/body/parser with fallback disabled.
7. Save a regression test case for future Prometheus upgrades.

No destructive admin/lifecycle APIs, TSDB deletions, or production config edits are needed in this lab.

### 17.12. Lab Report Template

~~~text
Date UTC:
Prometheus version / promtool version:
Exporter version / client library:
Target URL, auth and network vantage point:
Actual Accept, Accept-Encoding:
HTTP status, Content-Type, Content-Encoding:
Body format/version, LF/EOF, byte count:
Parser/linter result:
Fallback setting, if any:
Targets health/lastError:
Business metric presence and type:
PromQL/rules impact:
Result PASS / FAIL / UNKNOWN:
Owner / next actions:
~~~

A lab passes when the learner accurately identifies the **failing layer**, **fixes the right layer**, and provides proof of both **successful scraping and accurate business data**. Having only a browser text screenshot yields **UNKNOWN**.

## 18. Operational Scenarios: Identical Dashboard Symptoms, Different Root Causes

### 18.1. Scenario A — Massive Legacy Exporters Go DOWN After Prometheus v2→v3 Upgrade

**Symptom:** Grafana shows no-data, Targets `lastError` cites Content-Type, yet exporters still return text metrics via curl.

**Root Cause:** Prometheus v3 no longer defaults to guessing text when HTTP `Content-Type` is missing/invalid.

**Remediation:** Inspect/fix headers at exporter or proxy. If unpatchable immediately, apply reviewed text 0.0.4 fallback on jobs whose bodies are verified valid; add Content-Type tests and an expiry date to remove the workaround.

### 18.2. Scenario B — Pod A UP, Pod B DOWN After Client-Library Update

**Symptom:** Same Kubernetes Service, yet targets hitting Pod B fail parsing when negotiating OM1, while Pod A on text 0.0.4 stays up.

**Root Cause:** Differing serializer versions; Pod B omits `# EOF` or emits malformed OpenMetrics metadata.

**Remediation:** Test each Pod under the same `Accept`/headers, roll back Pod B or patch the library; canary before full rollout. Do not alter global protocols solely to save B.

### 18.3. Scenario C — Target Goes DOWN After Enabling Native Histogram Scraping

**Symptom:** Text path previously passed; enabling `scrape_native_histograms` causes protobuf decoding failures.

**Root Cause:** Protocol priority places `PrometheusProto` first, activating a protobuf branch lacking proper length-delimited framing or hitting a client bug.

**Remediation:** Check response `Content-Type`/protobuf bytes and exporter version; fix framing. Meanwhile, you may deliberately prefer text on that job after assessing native histogram impact.

### 18.4. Scenario D — Ingress Returns Login Page with HTTP 200

**Symptom:** Curl sees HTML; Prometheus reports unsupported media type.

**Root Cause:** Auth proxy redirect or error page replacing metrics.

**Remediation:** Verify `scrapeUrl` and redirect chain; configure proper identity/mTLS/routing. Never expose unauthenticated endpoints publicly just "so Prometheus can scrape."

### 18.5. Scenario E — Gzip Fails, Identity Succeeds

**Symptom:** `--compressed` returns a decompression error, while `Accept-Encoding: identity` returns valid text.

**Root Cause:** Broken gzip middleware/truncated body or mismatched `Content-Encoding`.

**Remediation:** Fix compression/proxy and check chunked/Content-Length/timeouts. Do not alter `fallback_scrape_protocol`.

### 18.6. Scenario F — Valid OpenMetrics Body, Rewritten Header

**Symptom:** Upstream serves OM1 + `# EOF`; behind the gateway, `Content-Type: text/plain;version=0.0.4`.

**Root Cause:** Header rewrite in reverse proxy.

**Remediation:** Preserve upstream `Content-Type` or align serializer/negotiation. Test along the **actual path Prometheus scrapes**, not only upstream localhost.

### 18.7. Scenario G — Protobuf Header, JSON Body

**Symptom:** Binary decoder fails; inspecting the body reveals a JSON error payload.

**Root Cause:** Catch-all exporter HTTP error handler or wrong endpoint attaching a protobuf Content-Type to JSON.

**Remediation:** Fix the handler to return appropriate HTTP status/media type rather than faking protobuf. Verify URL/headers/routing afterward.

### 18.8. Scenario H — Target UP, Error-Rate Alert Shows No-Data

**Symptom:** `up=1`, `scrape_samples_scraped` rises, yet `http_requests_total{status="500"}` disappears.

**Root Cause:** SDK renamed `status` → `status_code`, or metric relabeling dropped it. **Not Content-Type**.

**Remediation:** Compare raw vs ingested labels, update metric contracts/rules via a migration plan, and canary alerts.

### 18.9. Scenario I — Target DOWN Due to `sample_limit` on Cardinality Growth

**Symptom:** `/metrics` body parses PASS; target `lastError` cites sample limit.

**Root Cause:** A `request_id` or `raw_path` label exploded sample counts after rollout.

**Remediation:** Fix instrumentation/label policy before raising limits with capacity approval. A valid `Content-Type` cannot bypass `sample_limit`.

### 18.10. Scenario J — UTF-8 Escaping Makes Metric Name Disappear

**Symptom:** Exporter emits `http.server.duration`, yet TSDB stores `http_server_duration` after changing validation/escaping schemes. Dashboards querying the old name show no-data.

**Root Cause:** Name translation/escaping and possible collision, not parser/HTTP failure.

**Remediation:** Inspect actual TSDB metric names, configure verified schemes, check for name collisions, and migrate PromQL/rules. Never mask missing names with `or vector(0)`.

### 18.11. Scenario K — Error Occurs on Only One Prometheus HA Replica

**Symptom:** Grafana querying server 1 shows everything up; server 2 shows failing targets.

**Root Cause:** Two Prometheus instances run differing versions/`scrape_protocols`/native histogram configs, sending different `Accept` headers to the same exporter.

**Remediation:** Inspect runtime config/versions on both instances, test all exporter protocol branches, execute controlled upgrades, and protect SLOs during migration.

### 18.12. Scenario L — Target Missing Entirely While Operator Edits Content-Type

**Symptom:** `/api/v1/targets?state=any` does not list the exporter.

**Root Cause:** ServiceMonitor/PodMonitor selector, namespace/port/path, or target relabeling; Prometheus may never have sent an HTTP GET to the exporter.

**Remediation:** Check discovery, CRD/Service/Pod selectors, and Operator generated config. Do not tweak exporter headers before traffic even reaches it.

### 18.13. Scenario M — Explicit Timestamps Trigger TSDB Errors

**Symptom:** Text parser passes, yet Prometheus reports out-of-order/out-of-bounds errors; samples fail to show at current time.

**Root Cause:** Exporter writes epoch **seconds** where Prometheus text 0.0.4 expects **milliseconds**, or multiple writers collide on a series.

**Remediation:** Drop explicit timestamps if unnecessary; otherwise use milliseconds and enforce ordering/identity. This is ingest semantics, not a `Content-Type` mismatch.

### 18.14. Scenario N — OpenMetrics 2.0 Parsed by 0.0.4 Fallback

**Symptom:** Exporter upgrades to experimental OM2, scraper lacks support, and 0.0.4 fallback drops metadata or fails on composite histograms.

**Root Cause:** Incompatible format, not merely a missing header.

**Remediation:** Revert to supported OM1/Prometheus text, or align versions/OM2 feature gates in lab. Never claim fallback converts OM2 into 0.0.4.

### 18.15. Scenario O — `promtool` PASSES While Prometheus 3.x Scrape Is DOWN

**Symptom:** `cat metrics.txt | promtool check metrics` succeeds, yet Targets reports unsupported `Content-Type`.

**Root Cause:** `promtool` reads the **body**, not HTTP response headers; the header may be missing or rewritten by a proxy.

**Remediation:** Test live HTTP GET + headers and loaded scrape config. Parse PASS only validates the body within tool capabilities.

### 18.16. Error → Root Cause → Approach Table

| Observation | Primary suspect | Avoid doing |
|---|---|---|
| Missing Content-Type | Exporter/proxy header | Disabling all scrape limits |
| Content-Type text/html | Login/error/path routing | Editing histogram buckets |
| OM1 header, missing EOF | Serializer/truncation | Forcing proto parser |
| Proto header, invalid bytes | Framing/client-lib | Piping binary to text linter |
| Gzip checksum/header mismatch | Compression middleware | Using `rate()` to compensate |
| Parse HELP/TYPE/label error | Exposition grammar | Bumping default timeout |
| Fails only on v3, worked on v2 | Strict Content-Type upgrade | Changing PromQL |
| Fails only on native hist scrape | Protocol priority/proto | Wiping TSDB |
| `up=1`, metric name changed | Escaping/translation | Enabling fallback |
| `up=1`, low count | Metric relabel/lazy init | Making metrics public |
| `up=0`, `sample_limit` exceeded | Cardinality/limits | Changing MIME type |
| Missing target | Discovery/Monitor selection | Editing exporter HELP |
| Load balancer flaps | Replica/version drift | Dropping `instance` label |
| Timestamp out-of-order | Ingest/identity/time | Deleting `# EOF` |

### 18.17. What On-Call Engineers Should Remember

The exact same `up=0` or Grafana no-data symptom can stem from **headers, body, network, compression, limits, or ingest**. The only reliable diagnostic method is correlating **actual request → actual response → parser/TSDB diagnostics → PromQL impact** before touching configs. Whenever evidence is incomplete, record **UNKNOWN** rather than PASS just because curl printed a few numbers.


## 19. Comprehension Exercises (24 Questions with Answers)

### Exercise A — Who Sets Accept vs Content-Type?

During a scrape, Prometheus sends `Accept` listing OpenMetrics and text. Who decides the response `Content-Type`?

**Answer:** The exporter/HTTP server (potentially altered by a proxy) emits `Content-Type` matching the **actual** body it chooses to serve. `Accept` is a prioritized proposal; it does not force returning the first listed element.

### Exercise B — Is HTTP 200 Enough?

An exporter returns `200 OK` and `Content-Type: application/json` containing a valid JSON object. Can Prometheus scrape it as Prometheus text?

**Answer:** No. JSON is not among the scrape exposition formats in the table. Fix the endpoint/handler to return a valid media type and body rather than tweaking PromQL.

### Exercise C — Prometheus v3 Fails Where v2 Worked

An exporter emits valid text 0.0.4 without `Content-Type`. Why does Prometheus 3.x mark the target DOWN?

**Answer:** Prometheus 3.x enforces stricter response `Content-Type` checking; missing/invalid/unsupported headers fail scrapes unless an appropriate `fallback_scrape_protocol` is configured. Fixing the exporter/proxy header is the long-term solution.

### Exercise D — Conditions for Using Fallback

A legacy exporter omits the header yet its body is verified to be valid Prometheus text 0.0.4. Which setting can be considered?

**Answer:** A narrowly scoped per-job `fallback_scrape_protocol: PrometheusText0.0.4`, subject to validation/testing/approval. This is a temporary workaround; it does not cure malformed bodies, 401s, or gzip failures.

### Exercise E — Can Fallback Parse JSON?

A target returns `Content-Type: application/json` with a JSON body. Will setting `fallback_scrape_protocol: PrometheusText0.0.4` automatically convert JSON into metrics?

**Answer:** No. Fallback only selects a parser when `Content-Type` is invalid; the body must still conform to the chosen parser. JSON is not Prometheus text 0.0.4.

### Exercise F — Choosing Protocol via q-Values

`Accept` contains `application/openmetrics-text;q=0.9` and `text/plain;q=0.5` (with appropriate version params). The exporter only supports text 0.0.4. Can it return text?

**Answer:** Yes, provided text 0.0.4 is among the client's permitted choices and the exporter serves a valid header and body. A higher `q` does not force a server to support that format.

### Exercise G — Protocol Names in YAML

In `scrape_protocols`, should you write `application/openmetrics-text` or `OpenMetricsText1.0.0`?

**Answer:** `OpenMetricsText1.0.0` is the config enum name. `application/openmetrics-text;version=1.0.0` is the HTTP response `Content-Type`. Never interchange them directly.

### Exercise H — OpenMetrics Missing `# EOF`

The response header is `application/openmetrics-text;version=1.0.0` without `# EOF` at the end. Where is the fault?

**Answer:** Incomplete or truncated OpenMetrics body; fix the serializer/proxy/network. `# EOF` is not optional for OM1, and fallback cannot fix a body missing EOF.

### Exercise I — Does Prometheus Text 0.0.4 Require `# EOF`?

An exporter returns `text/plain;version=0.0.4` ending with LF, without `# EOF`. Is it broken?

**Answer:** Not solely for lacking `# EOF`. Prometheus text 0.0.4 **does not require** that marker. All other HELP/TYPE/labels/sample/trailing-LF rules still apply.

### Exercise J — Is Content-Encoding Different from Content-Type?

Response shows `Content-Type: text/plain;version=0.0.4` and `Content-Encoding: gzip`, yet the body is uncompressed plaintext. What is wrong?

**Answer:** Header encoding/body mismatch; decompression fails before parsing. Fix server/proxy compression rather than changing `# TYPE` or fallback.

### Exercise K — Which Framing Does Protobuf Need?

An exporter emits `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited`, yet the body is a protobuf message lacking a length prefix. Is it valid scrape format?

**Answer:** No. Prometheus protobuf exposition uses varint **length-delimited** `MetricFamily` messages. Proper framing must be serialized.

### Exercise L — Are Protobuf and OTLP the Same?

An app serves OTLP HTTP/gRPC protobuf bytes at `GET /metrics` and swaps `Content-Type` to `PrometheusProto`. Can the scraper parse it?

**Answer:** No. OTLP, Remote Write, and Prometheus `MetricFamily` exposition have distinct schemas/transports; sharing the word "protobuf" does not make them compatible.

### Exercise M — Why Did Enabling Native Histograms Switch Serializers?

With `scrape_native_histograms: false`, the target used text; after setting true, it prioritized protobuf and failed. What should be investigated?

**Answer:** Default `scrape_protocols` can put `PrometheusProto` first when scraping native histograms; check actual `Accept`, `Content-Type`, binary framing, and client library. Fix the protobuf branch or weigh native-histogram impact before pinning text.

### Exercise N — Bare Curl Succeeds, Prometheus Fails

`curl http://exporter/metrics` looks right, yet Prometheus scrapes report a parser error. Why?

**Answer:** Default curl sends different `Accept`/`Accept-Encoding`. Prometheus may trigger an untested OM/protobuf/gzip branch; reproduce with actual `Accept`/q/encoding and inspect headers/body.

### Exercise O — HEAD vs GET Behavior

`curl -I /metrics` returns 405, yet Prometheus GET scrapes pass. Should the exporter be marked DOWN?

**Answer:** No; `curl -I` sends HEAD whereas scraping uses GET. An exporter may reject HEAD and still operate properly; verify GET.

### Exercise P — Duplicate Help/Type

~~~text
# TYPE worker_jobs_total counter
# TYPE worker_jobs_total gauge
worker_jobs_total 7
~~~

Will adding `fallback_scrape_protocol` fix this?

**Answer:** No. This is a duplicate/type conflict inside the exposition body; fix the exporter's registry/serializer.

### Exercise Q — Wrong Timestamp Still Passes Parser

An exporter outputs explicit timestamp `1735689600` assuming Unix seconds in Prometheus text 0.0.4. What happens?

**Answer:** This format expects Unix **milliseconds**; the timestamp lands at the wrong time, triggering out-of-bounds/stale rejections or no-data. Not a Content-Type error.

### Exercise R — UTF-8 Escaping Collision

Source metrics are `a.b` and `a_b`; under `underscores` escaping both turn into `a_b`. What bug is this?

**Answer:** Name translation collision requiring schema/naming/escaping fixes. Distinct from missing HTTP Content-Type; causes duplicate series or wrong queries.

### Exercise S — Target UP but Business Metric Gone

`up=1` and `scrape_samples_scraped` is positive, yet `api_requests_total` is missing from TSDB. Should fallback be enabled?

**Answer:** Not right away. Check metric relabeling, lazy metric family init, renamed labels/names, and datasource/queries. Fallback only governs invalid headers, while the scrape already succeeded.

### Exercise T — `sample_limit` Exceeded

Target outputs 40,000 valid text metrics against job `sample_limit: 20000`, giving `up=0`. Will switching `Content-Type` to OM1 guarantee a fix?

**Answer:** No. The error is sample count exceeding the limit, not format. Audit labels/cardinality before raising limits after capacity review.

### Exercise U — Multi-Replica Exporter

Pod A serves valid text 0.0.4; Pod B serves OM1 missing EOF. Load balancing across them causes flapping. What is the fix?

**Answer:** Test each Pod under identical `Accept`, patch/roll back Pod B's serializer, and scrape per-instance/preserve target identity. Never tweak PromQL to mask `up` flapping.

### Exercise V — Target Absent from `activeTargets`

The Operator has not selected the ServiceMonitor, so Prometheus never sends GET to the exporter. Should `Content-Type` be edited?

**Answer:** Not yet. Check selectors/namespace/port/path and generated config first, since the failure is in discovery.

### Exercise W — Query Name Changed After Migration

Exporter/Prometheus migrated from underscores to UTF-8 names; `rate(http_server_requests_total[5m])` is empty while `{"http.server.requests"}` has data. Did the parser break?

**Answer:** Not necessarily. Names changed due to escaping/naming; update metric contracts/PromQL/rules, verify type/temporality, and prevent collisions. UTF-8 queries must use exact syntax and actual names.

### Exercise X — Choosing the First Action

Targets reports `lastError` mentioning "unsupported Content-Type" right after exporter/Ingress edits. One engineer wants to increase timeout, another wants to adjust metric relabeling, and a third wants to capture live GET response headers/body along the real network path. Who is right?

**Answer:** The third engineer. Confirm HTTP status, actual `Content-Type`, `Accept`, and body format before editing exporter/proxy or scoping fallback. Check sample/label limits and business metrics afterward; there is no initial evidence pointing to timeouts or metric relabeling.


## 20. Production Checklists, Decision Matrix, and References

### 20.1. Before Upgrading Prometheus/Exporter

- [ ] Know the running **Prometheus version** and target upgrade version.
- [ ] Inventory exporter/client library versions, including two versions coexisting during rolling deployments.
- [ ] Document actual support per exporter across `PrometheusText0.0.4`, `PrometheusText1.0.0`, `OpenMetricsText0.0.1`, `OpenMetricsText1.0.0`, and `PrometheusProto`.
- [ ] Test HTTP GET `/metrics` and ensure **Content-Type** is always present and accurate.
- [ ] For OM1, verify the serializer emits `# EOF` and proper metadata/counter naming.
- [ ] For protobuf, verify decoders validate length-delimited `MetricFamily`.
- [ ] Never assume experimental OpenMetrics 2.0 is supported by both exporter and scraper.
- [ ] Review Prometheus 3.x migration notes on stricter `Content-Type` compared to v2.
- [ ] Capture baseline `up`, sample counts, business metric names, labels, and rule/alert state.
- [ ] Canary-test text/OM/proto paths; never rely solely on default curl without `Accept`.
- [ ] Keep rollback paths ready for exporter/client library versions and Prometheus config.
- [ ] Never alter global `scrape_protocols` abruptly across all jobs.

### 20.2. Protocol Negotiation and HTTP Headers

- [ ] Verify `scrape_protocols` priority order in **loaded config**, not merely Git/YAML.
- [ ] Inspect actual `Accept` sent by Prometheus or reproduce closely in an authorized context.
- [ ] Confirm exporter respects valid choices and pairs `Content-Type` with actual body bytes.
- [ ] Ensure `Content-Type` is not `text/html`/`application/json` from a login/error handler.
- [ ] Verify `Content-Type` version params; never emit config enum `OpenMetricsText1.0.0` as MIME.
- [ ] For `PrometheusProto`, verify `proto=io.prometheus.client.MetricFamily;encoding=delimited`.
- [ ] Ensure `Content-Encoding` matches actual body compression (gzip/identity).
- [ ] Confirm proxies do not rewrite/strip/inject multiple conflicting `Content-Type` headers.
- [ ] Observe HTTP status and redirect chains via GET, not just HEAD.
- [ ] Verify scheme, host, port, `metrics_path`, and query params.
- [ ] Test both gzip/identity branches and individual backend replicas on intermittent failures.
- [ ] Verify TLS/auth/certs/Service mesh routes from Prometheus's network vantage point.
- [ ] Never hardcode bearer tokens/cookies in logs, shell history, or CI artifacts.

### 20.3. Body Format and Parsing

- [ ] Text 0.0.4 is UTF-8 ending with a trailing LF.
- [ ] `# HELP`/`# TYPE` do not repeat and TYPE precedes samples.
- [ ] Label values are quoted and escape `\\`, `\"`, `\n`.
- [ ] No duplicate label keys within a sample.
- [ ] No duplicate metric name + normalized label pairs within one scrape.
- [ ] Sample values and optional explicit timestamps conform to grammar/units.
- [ ] `NaN`/`+Inf`/`-Inf` are semantically reviewed rather than blindly assumed parse errors.
- [ ] OpenMetrics 1 ends with `# EOF` without proxy truncation.
- [ ] OpenMetrics `UNIT`, created timestamps, and exemplar metadata match version and type.
- [ ] Protobuf bodies are not logged as text and maintain length-delimited framing.
- [ ] Native histograms/encodings are verified on supporting stacks.
- [ ] UTF-8 escaping/validation schemes align between exporter and scraper.
- [ ] No name collisions occur when converting UTF-8 ↔ legacy names.
- [ ] `promtool check metrics` runs on appropriate **text body formats**, not as an HTTP header validator.
- [ ] Negative fixtures (missing header/EOF/TYPE/proto/gzip) are tested on staging.

### 20.4. Config, Fallback, and Operator

- [ ] Enable `fallback_scrape_protocol` only when truly needed for missing/invalid headers with verified body syntax.
- [ ] Assign every fallback an owner, ticket, expiry, and removal test.
- [ ] Never use fallback to fix 401, 404, timeouts, malformed bodies, or scrape limits.
- [ ] Review `scrape_native_histograms`/proto priority before altering formats.
- [ ] Inspect `enable_compression` on gzip bugs; never permanently disable compression as a workaround.
- [ ] Set `body_size_limit`/`sample_limit`/label limits per capacity plans rather than "as high as possible."
- [ ] Never toggle `metric_name_validation_scheme: legacy` or `metric_name_escaping_scheme: underscores` without migration tests.
- [ ] Confirm ServiceMonitor/PodMonitor `scrapeProtocols`/`fallbackScrapeProtocol` match Operator CRD schema and Prometheus version.
- [ ] Verify field placement inside Monitor `spec` and rendered scrape config.
- [ ] Check ServiceMonitor/PodMonitor target selection, namespaces, named ports, paths, and relabeling.
- [ ] Inspect rendered Helm/chart templates; never confuse values files with loaded runtime config.
- [ ] Validate all changes via `promtool`, approval, and canary.
- [ ] Prevent unplanned version/protocol preference drift across HA replicas.

### 20.5. Runtime and Post-Fix Verification

- [ ] `/api/v1/targets?state=any` shows the expected target with sound `health`/`lastError`.
- [ ] `scrapeUrl` matches the tested endpoint, distinguishing laptop URLs from Pod routes.
- [ ] `up=1` persists across **multiple scrape cycles**, not just once.
- [ ] `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` align with baseline.
- [ ] Business series exist in TSDB with expected names/labels/units.
- [ ] Recording/alerting rules and Grafana dashboards query accurately.
- [ ] Histogram queries match classic/native representations.
- [ ] No spurious Counter resets caused by load balancers or identity collisions.
- [ ] Series cardinality does not spike from escaping or duplicate scraping.
- [ ] Prometheus logs show no remaining decode/protocol/ingestion errors.
- [ ] Remote write queues and downstream freshness confirmed where applicable.
- [ ] Full UTC incident evidence, remediation layer, and rationale recorded.
- [ ] Data gaps/SLO impact logged; rollbacks do not auto-backfill missed scrapes.
- [ ] Every production edit carries a rollback plan, reviewer/owner, and workaround expiry.
- [ ] Raw metrics/protobuf/test artifacts redacted with compliant permissions/retention.

### 20.6. On-Call Quick Decision Matrix

| If you observe… | Check immediately | Avoid rushing to |
|---|---|---|
| Prometheus 3.x missing Content-Type | Raw HTTP GET headers, exporter/proxy | Bumping scrape timeout |
| Content-Type `text/html` | Auth/redirect/path/Ingress | Editing TYPE/HELP |
| OM1 Content-Type missing EOF | Serializer or truncated body | Forcing 0.0.4 fallback |
| Protobuf Content-Type, invalid bytes | Varint framing/client library | Piping to text promtool |
| Only gzip fails | Encoding/compression middleware | Changing PromQL |
| `up=0`, sample limit exceeded | Cardinality/labels/limits | Changing MIME type |
| `up=1`, series name changed | UTF-8 escaping/OTel translation | Enabling fallback |
| `up=1`, low post-relabel count | Metric relabeling/filter | Changing proxy |
| One HA replica fails | Version/config/Accept drift | Changing global settings |
| Target missing from Targets | Discovery/Monitor selection | Editing exporter body |
| TYPE/HELP/labels parser error | Exposition serializer | Wiping TSDB |
| OpenMetrics 2.0 rejected | Version/feature support | Treating experimental as stable |
| Native histogram query empty | Proto/client + classic/native type | Blaming HTTP immediately |
| Laptop curl OK, Prometheus DOWN | Vantage point/Accept/auth | Concluding exporter is flawless |

### 20.7. Core Principles to Remember

**1. `Accept` is a proposal; `Content-Type` is a confirmation.** Both must match the actual serializer and bytes.

**2. Prometheus 3.x does not automatically guess text when `Content-Type` is missing.** `fallback_scrape_protocol` is a scoped workaround, not a "disable format validation" mode.

**3. OpenMetrics 1.0 requires `# EOF`; Prometheus text 0.0.4 does not.** Protobuf uses binary framing; gzip is a compression layer independent of MIME.

**4. `up=0` alone does not name the cause.** Inspect Targets `lastError` and verbatim requests/responses before editing configs.

**5. `up=1` does not prove SLO accuracy.** Beyond parsing lie metric relabeling, limits, naming/labels, TSDB, PromQL, and alerts.

**6. Fix the root cause at the right layer and verify via canary.** When using fallback, record owner/expiry and patch the exporter/proxy so the workaround can be retired.

## Official References

1. [Prometheus — Scrape Protocol Content Negotiation: Accept, q-values, MIME/version mapping](https://prometheus.io/docs/instrumenting/content_negotiation/)
2. [Prometheus — Exposition Formats: text 0.0.4, OpenMetrics, protobuf, Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
3. [Prometheus — Prometheus 3.0 Migration Guide: stricter Content-Type for scrape](https://prometheus.io/docs/prometheus/3.14/migration/)
4. [Prometheus — Configuration: scrape_protocols, fallback_scrape_protocol, scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
5. [Prometheus — UTF-8 in Prometheus: escaping and metric_name_validation_scheme](https://prometheus.io/docs/guides/utf8/)
6. [Prometheus — UTF-8 Escaping Schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
7. [Prometheus — OpenMetrics 2.0 Migration Guide for Client Libraries](https://prometheus.io/docs/guides/open_metrics_2_0_migration/)
8. [Prometheus — OpenMetrics 1.0 Specification](https://prometheus.io/docs/specs/om/open_metrics_spec/)
9. [Prometheus — OpenMetrics 2.0 Specification](https://prometheus.io/docs/specs/om/open_metrics_spec_2_0/)
10. [Prometheus — promtool check metrics and check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — HTTP API: targets, status/config, series and querying](https://prometheus.io/docs/prometheus/latest/querying/api/)
12. [Prometheus — Jobs and Instances: up, scrape_samples_scraped, scrape duration](https://prometheus.io/docs/concepts/jobs_instances/)
13. [Prometheus — Metric Types: Counter, Gauge, Histogram, Summary](https://prometheus.io/docs/concepts/metric_types/)
14. [Prometheus — Data Model: metric name/labels identity](https://prometheus.io/docs/concepts/data_model/)
15. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
16. [Prometheus — Writing Exporters: proper metric semantics and exposition](https://prometheus.io/docs/instrumenting/writing_exporters/)
17. [Prometheus — Writing Client Libraries: naming/registration/serializing](https://prometheus.io/docs/instrumenting/writing_clientlibs/)
18. [Prometheus — Naming Best Practices](https://prometheus.io/docs/practices/naming/)
19. [Prometheus — Histograms and Summaries: buckets, quantiles and rate](https://prometheus.io/docs/practices/histograms/)
20. [Prometheus — PromQL Basics: selectors/lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
21. [Prometheus Operator — API Reference: ServiceMonitor/PodMonitor scrapeProtocols and fallbackScrapeProtocol](https://prometheus-operator.dev/docs/api-reference/api/)
22. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/)
23. [OpenTelemetry Collector — Prometheus Receiver: scrape compatibility and exporter protocols](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/prometheusreceiver)
24. [Prometheus — Command-line flags: release-specific Prometheus options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)

**Version and verification note:** Content checked against Prometheus/Prometheus Operator/OpenMetrics documentation as of 06/12/2026. Values for `scrape_protocols`, default ordering, flags/schemes related to native histograms, `PrometheusText1.0.0` support, and OpenMetrics 2.0 may change across releases; always verify **`prometheus --version`, `promtool --help`, loaded config, actual Accept/Content-Type, and CRD/schema** in your operating cluster. Configurations, commands, and responses in this lesson are illustrative; no changes to production Prometheus, TSDB, Kubernetes clusters, or remote systems were performed while authoring this lesson.
