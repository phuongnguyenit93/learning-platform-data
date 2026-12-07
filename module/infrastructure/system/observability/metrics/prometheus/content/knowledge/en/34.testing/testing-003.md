# Validating Metric Format and Detecting Inconsistent Labels or Types

## Lesson Objectives

An exporter can return HTTP 200 on `/metrics` while Prometheus still fails to scrape it. Conversely, an endpoint may be scraped successfully and report `up=1`, while its data contains erratically changing labels, a metric named `_total` that actually behaves as a gauge, a histogram missing buckets, or the same metric changing units across two application versions. These issues require **multiple layers of testing**: format checking (parsing), convention linting, semantic validation, and behavior observation across multiple scrape cycles.

This is a **Testing** lesson in the `OBSERVABILITY_METRICS_PROMETHEUS` module, covering Prometheus operations from metric time series, scraping/discovery/relabeling to PromQL, recording/alerting rules, TSDB, Grafana, and cardinality/performance control. Its direct focus is **validating metric format and detecting inconsistent labels or data types**, rather than merely writing a query to confirm a metric exists.

After studying this lesson, you can:

1. Distinguish Prometheus text exposition, OpenMetrics text, and protobuf exposition; read `Content-Type` and protocol versions accurately.
2. Author/read a valid `/metrics` snapshot with `# HELP`, `# TYPE`, labels, sample values, timestamps, and trailing newlines.
3. Use `promtool check metrics` via stdin, `--extended`, and `--lint=all|none` without confusing it with `promtool check config` or `promtool test rules`.
4. Separate four error classes: **HTTP/protocol**, **parse/format**, **lint/style**, and **semantic/operational**.
5. Detect duplicate series, duplicate label keys, unescaped labels, non-standard names, same-name metrics with differing units, and type/HELP drift.
6. Verify Counter, Gauge, classic Histogram, Summary, Info, and native Histogram metrics according to actual format/backend support.
7. Compare snapshots across multiple scrapes to catch unexpected counter drops, label churn, inconsistent histogram buckets, and target identity collisions.
8. Understand why `NaN`, `+Inf`, and `-Inf` can be syntactically valid yet semantically suspicious.
9. Distinguish raw exposition bugs from issues caused by target/metric relabeling and scrape limit configurations.
10. Integrate contract tests into CI, run pre-deploy canaries, and use Targets/PromQL/self-metrics to verify runtime.
11. Assess cardinality/cost when adding a label or changing a histogram schema.
12. Diagnose real-world scenarios, complete exercises, and apply a checklist to prevent regressions.

**Principle:** A tool reporting "PASS" proves only **what that tool is capable of checking**. Parse PASS does not prove Counter semantics; lint PASS does not prove streams share the same unit; `up=1` does not prove business metrics are still emitted.

## 1. Four Testing Layers That Must Not Be Conflated

### 1.1. Data Flow from Exporter to PromQL

~~~mermaid
flowchart LR
  I["Application / SDK"] --> E["Exporter GET /metrics"]
  E --> H["HTTP status, Content-Type, encoding"]
  H --> P["Exposition parser"]
  P --> L["Metric relabel / scrape limits"]
  L --> T["TSDB ingestion"]
  T --> Q["PromQL, rules, Grafana"]
  C["promtool lint / CI contract tests"] -. "Pre-deploy checks" .-> E
  O["Targets, up, logs, and self-metrics"] -. "Runtime observation" .-> T
~~~

**Layer 1 — HTTP and protocol:** Server returns the right status, content type, negotiated format, encoding, complete response body, within timeout/body limits.

**Layer 2 — Parse/exposition:** `HELP/TYPE`/sample lines follow valid grammar, labels are properly escaped, no invalid duplicate metric/label identities, and histogram families follow the required format.

**Layer 3 — Lint/metric contract:** Names follow conventions, units are clear, Counters use the right type, HELP/TYPE make sense, labels are meaningful and stable, and seconds are not mixed with milliseconds or gauges with counters.

**Layer 4 — Runtime/integration:** Multiple targets, multiple timestamps, relabeling, limits, PromQL, and rule outputs are right; no double counting, no dropped metrics, and no meaning changes during upgrades.

### 1.2. Example of a Bug Slipping Past the Parser

~~~text
# HELP queue_depth_total Current jobs in queue.
# TYPE queue_depth_total counter
queue_depth_total 12
~~~

These lines may be **syntactically valid**. Yet queue depth can decrease, so it is a **Gauge**, not a Counter. The `_total` suffix and `# TYPE counter` make a false semantic promise. If `rate(queue_depth_total[5m])` sees 12→8, it may interpret that as a counter reset rather than 4 jobs leaving the queue.

### 1.3. A Disappearing Metric Is Not Necessarily a Parse Error

Sometimes an exporter changes labels or metric relabeling drops all samples of a family. `/metrics` remains valid, `promtool check metrics` PASSes, target `up=1`, yet dashboards filtering on old labels return empty.

You need a **contract test** verifying required names and labels, and an **integration test** querying the metric after ingestion—not just parsing a single snapshot.

### 1.4. Severity and Tool Matrix

| Error type | Evidence | First tool |
|---|---|---|
| HTTP 500/404/timeout | Target `lastError`, HTTP status | `curl -i`, Targets API |
| Unsupported `Content-Type` | Response headers and scrape log | `curl -i`, `scrape_protocols` config |
| Sample line grammar error | Parser error / `promtool check metrics` | Promtool with matching format |
| Conflicting/malformed `# TYPE` | Family metadata in exposition | Promtool/parser |
| Metric violates naming convention | Lint warning | `promtool check metrics` |
| Counter drops because not a counter | Cross-time value comparison | Contract test / `resets()`, raw snapshots |
| Same family with two units | Naming+HELP contract, app instrumentation | CI snapshot diff |
| Duplicated series/labels | Label sets post-normalize/relabel | Parser/ingestion/TSDB debug |
| `user_id` label explodes cardinality | Series per target, TSDB, label stats | `--extended`, TSDB status |
| Out-of-sync histogram buckets | Bucket/count samples, raw client behavior | Semantic fixture/histogram test |
| Business metric missing while `up=1` | Raw metric query, scrape sample counters | PromQL/targets |
| Bug occurs on only one instance | Per-instance `/metrics` and labels | Multi-replica canary |

**Conclusion:** Do not start by changing `scrape_interval`/`relabel_configs` before knowing whether the fault sits before or after the parser.

## 2. Prometheus Text Exposition 0.0.4: Basic Contract

### 2.1. Expected HTTP Payload

A Prometheus text-style exporter may serve:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP api_http_requests_total Total HTTP requests processed.
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",code="200"} 128
api_http_requests_total{method="POST",code="500"} 3
~~~

This is a **response illustration** in documentation, not an executed HTTP transaction. The actual body must end with a line feed character `\n`, including after the final sample line. In Prometheus text, blank lines are ignored; comments begin with `#`.

The Prometheus Exposition Formats specification defines text protocol version `0.0.4` with UTF-8/LF. Prometheus v3 checks `Content-Type` more strictly than before: responses with missing, unparseable, or unsupported media types can fail scrapes unless fallback configs allowed by the version are configured.

### 2.2. `# HELP`

~~~text
# HELP api_http_requests_total Total HTTP requests processed.
~~~

`HELP` describes the metric family; only one HELP line per family name is allowed in an exposition, and it must match the metric's meaning. If HELP text contains newlines or backslashes, escape `\n` and `\\` per format rules.

A vague HELP like "Requests" may not be rejected by the parser, yet it hinders unit/aggregation review. Document **what, unit, and aggregation horizon** when needed.

### 2.3. `# TYPE`

~~~text
# TYPE api_http_requests_total counter
~~~

In text 0.0.4, basic types are `counter`, `gauge`, `histogram`, `summary`, and `untyped`. Only **one** TYPE line per family is allowed, and TYPE must appear before the first sample of that family. Without TYPE, the family defaults to `untyped` per the text spec, though production metrics with explicit contracts should never intentionally omit metadata.

TYPE for a histogram/summary family is written against the **base name**, not against each `_bucket`, `_sum`, or `_count` time series.

### 2.4. Sample Lines

~~~text
api_http_requests_total{method="GET",code="200"} 128
api_http_requests_total{method="POST",code="500"} 3
queue_depth 12
~~~

A sample consists of a metric name, optional labels, a numeric value, and an optional timestamp. Label order in text does not create a new series if the key/value set is equivalent; series identity rests on the **metric name and complete set of label pairs**.

If writing an explicit timestamp in Prometheus text `0.0.4`, the unit is **Unix milliseconds**, not seconds as used in many Prometheus query APIs. For most standard exporters, letting Prometheus assign the scrape timestamp by default avoids stale/out-of-order bugs.

### 2.5. Valid Float Values

Prometheus text can contain:

~~~text
process_temperature_celsius 28.5
worker_backlog 0
floating_point_debug NaN
floating_point_limit +Inf
floating_point_negative_limit -Inf
~~~

`NaN`, `+Inf`, and `-Inf` are **syntactically valid** numbers in exposition; they do not by themselves prove an exporter parse bug. Yet a request-duration SLI unexpectedly returning `+Inf` or a gauge stuck on `NaN` can indicate division by zero or missing data, requiring a specific policy.

Never unconditionally turn `NaN` into 0: 0 represents a real observation and can mislead dashboards/alerts.

### 2.6. Escaping in Label Values

~~~text
# HELP export_error_info Exporter error information.
# TYPE export_error_info gauge
export_error_info{path="C:\\DATA\\metrics.txt",message="line 1\n\"bad input\""} 1
~~~

Inside a **label value**:

- Literal backslash `\` must be serialized as `\\`.
- Double quote `"` inside a string must be serialized as `\"`.
- Literal newline must be serialized as `\n`.

Do not concatenate strings manually without escaping, especially for file paths, exception messages, and external labels. Those values may also contain sensitive data and high-cardinality strings.

### 2.7. A Valid Snapshot for Three Basic Types

~~~text
# HELP checkout_requests_total Total completed checkout HTTP requests.
# TYPE checkout_requests_total counter
checkout_requests_total{method="GET",status="200"} 100
checkout_requests_total{method="POST",status="500"} 2

# HELP checkout_queue_depth Current jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="urgent"} 4
checkout_queue_depth{queue="normal"} 12

# HELP checkout_build_info Build identity of checkout service.
# TYPE checkout_build_info gauge
checkout_build_info{version="2.4.1",commit="a1b2c3"} 1
~~~

`checkout_build_info` uses `gauge=1` as the info pattern in legacy Prometheus text. **Do not assume** the OpenMetrics Info type shares the same wire representation: always distinguish exposition formats.

## 3. OpenMetrics, Content-Type, and UTF-8 Names in Modern Prometheus

### 3.1. Do Not Mix `text/plain` and OpenMetrics Randomly

Two HTTP response header examples:

~~~http
Content-Type: text/plain; version=0.0.4
~~~

~~~http
Content-Type: application/openmetrics-text; version=1.0.0
~~~

OpenMetrics text 1.0 requires a terminating marker:

~~~text
# EOF
~~~

The `# EOF` marker is part of OpenMetrics text, **not a requirement of Prometheus text 0.0.4**. If an exporter declares OpenMetrics 1.0 yet omits EOF, scrapes may fail for violating the payload contract. If it declares `text/plain` yet sends a body only valid in OpenMetrics syntax, do not assume the parser will auto-detect it because "it's all text anyway."

OpenMetrics adds `# UNIT` metadata, start/created timestamps, exemplars, and types such as Info/StateSet/GaugeHistogram per its specification. **OpenMetrics 2.0** is in draft status in the referenced docs; do not assume production clients/servers use 2.0.

### 3.2. Content Negotiation: `Accept` and `Content-Type`

Prometheus sends scrape requests listing preferred protocols in `Accept`, controlled by `scrape_protocols` and feature settings. Exporters must respond with the actual chosen media type in `Content-Type`.

When debugging, use:

~~~bash
curl -i -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

If the application emits OpenMetrics, try:

~~~bash
curl -i -H 'Accept: application/openmetrics-text;version=1.0.0' \
  'http://127.0.0.1:9102/metrics'
~~~

These commands apply only to **lab endpoints**; never send auth tokens/sensitive headers into public output. A `curl` does not necessarily reproduce Prometheus's full negotiated `Accept` header or relabeling behavior; compare with actual target scrape config and headers when needed.

### 3.3. Prometheus v3 and `Content-Type`

Per current docs, starting in Prometheus 3.0, targets must return a **parseable and supported Content-Type**. An exporter that previously returned HTML/plain JSON or omitted the header—yet happened to scrape on older Prometheus—may fail after upgrading.

Some versions support fallback settings like `fallback_scrape_protocol` when a target has a missing/invalid Content-Type, but that is an **intentional compatibility measure**, not something to mask exporter bugs indefinitely. Fix the exporter to return the proper media type at the source whenever possible.

### 3.4. UTF-8 Names and Escaping Schemes

Prometheus supports **UTF-8 metric/label names** depending on scheme/protocol, beyond just the legacy character set. Names with dots like `http.server.duration` should not be dismissed as "always invalid syntax" across every Prometheus v3 setup.

However:

- Legacy names typically follow `[a-zA-Z_:][a-zA-Z0-9_:]*` for metrics, with corresponding character constraints for labels (avoiding double-underscore prefixes).
- Non-legacy names may require **quoted metric name** syntax in exposition and the proper escaping scheme.
- `metric_name_validation_scheme` and `metric_name_escaping_scheme` across scrape config, client negotiation, exporter, and backend version must be compatible.
- Schemes like `allow-utf-8`, `underscores`, `dots`, `values` can alter **metric identity**, forcing dashboards/recording rules to query the new name.
- Replacing every dot with an underscore is not guaranteed injective: `a.b` and `a_b` can collide in name after translation.

**Recommendation for CI contracts:** fix the scheme/translation strategy and check for post-escape collisions; do not hardcode a legacy parser for an endpoint intentionally serving UTF-8 names.

### 3.5. Protobuf Exposition and Native Histograms

Prometheus also supports protobuf exposition per `io.prometheus.client.MetricFamily` with appropriate Content-Type/encoding, which can carry **native histograms** as composite samples. Binary data is **not plain text to pipe directly** into `promtool check metrics` like a text snapshot.

If enabling native histograms/protobuf scraping, you need client libraries and tools supporting the actual wire protocol, plus round-trip parse tests, histogram schema/zero-bucket/count/sum checks, and TSDB/PromQL behavior verification. Never assume every native histogram has `_bucket{le=...}` lines; that is the representation of a **classic histogram**.

### 3.6. Format Comparison Table

| Aspect | Prometheus text 0.0.4 | OpenMetrics text 1.0 | Protobuf exposition |
|---|---|---|---|
| Content-Type | `text/plain;version=0.0.4` | `application/openmetrics-text;version=1.0.0` | `application/vnd.google.protobuf` with proto/encoding params |
| Readable body | Yes | Yes | No, binary |
| EOF marker | `# EOF` not required | Mandatory | No text marker |
| HELP/TYPE | Yes | Yes, plus extended metadata | In schema |
| Classic histogram | `_bucket`/`_sum`/`_count` | Yes per spec | Yes |
| Composite native histogram | Not in classic text | Support varies by spec/version | Yes per schema |
| UTF-8 names | Version/scheme-dependent, quoted syntax | Standard spec support | UTF-8 fields |
| Validation | Corresponding parser/linter | OpenMetrics parser/spec checker | Protobuf decoder/semantic checker |

## 4. Checking Metric Types: What the Parser Sees vs What Operators Must Check

### 4.1. Counter

~~~text
# HELP jobs_completed_total Total jobs completed since process start.
# TYPE jobs_completed_total counter
jobs_completed_total{queue="critical"} 150
~~~

**Semantic invariant:** Does not decrease within the same epoch, except on reset/restart. `rate()`/`increase()` assume counter semantics, which cannot be fixed by a `# TYPE` line if the actual instrumentation emits a per-minute delta.

Testing **multiple snapshots** is necessary, because from a single sample 150 you cannot tell whether the metric drops to 140 on the next scrape.

### 4.2. Gauge

~~~text
# HELP jobs_running Currently running jobs.
# TYPE jobs_running gauge
jobs_running{queue="critical"} 8
~~~

A Gauge is allowed to increase/decrease and can be negative when meaningful (temperature delta, balance, etc.). Do not flag a drop as an error, and do not apply `rate(jobs_running[5m])` as if it were counter throughput.

### 4.3. Classic Histogram

~~~text
# HELP api_request_duration_seconds Request latency in seconds.
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{le="0.1"} 3
api_request_duration_seconds_bucket{le="0.5"} 8
api_request_duration_seconds_bucket{le="+Inf"} 10
api_request_duration_seconds_sum 2.4
api_request_duration_seconds_count 10
~~~

This is **one metric family**, yet it produces multiple time series. With count=10:

- Bucket `le="0.1"` has 3 observations ≤0.1 s.
- Bucket `le="0.5"` has 8 observations ≤0.5 s, which **already includes** the 3 observations from bucket 0.1.
- Bucket `+Inf` has 10 observations, which must equal `_count`.

Do not sum `3+8+10` to find the count; buckets are **cumulative by threshold**. Over time, the `_bucket`/`_count` series of a classic counter histogram are also increasing counters except on reset.

### 4.4. Summary

~~~text
# HELP api_request_duration_seconds_summary Request latency summary in seconds.
# TYPE api_request_duration_seconds_summary summary
api_request_duration_seconds_summary{quantile="0.5"} 0.15
api_request_duration_seconds_summary{quantile="0.9"} 0.40
api_request_duration_seconds_summary_sum 24.5
api_request_duration_seconds_summary_count 200
~~~

Quantile label values must be within `[0,1]`, and by convention samples are sorted numerically ascending. `_count` is total observations and `_sum` is total values; quantiles represent estimates over an application-chosen window and are **not additive across instances** like histogram bucket counters.

A parser can accept `quantile=0.9` without verifying whether the percentile estimation algorithm is sound; test instrumentation/series with data of a known distribution.

### 4.5. Untyped and Type Metadata Drift

In Prometheus text, omitting `# TYPE` makes the metric `untyped` per spec. An exporter deployed in release A with `# TYPE cache_hits_total counter` and release B with `# TYPE cache_hits_total gauge` creates a **contract conflict** on the shared name, even if both payloads parse individually.

Notably, Prometheus TSDB **does not always persist static type metadata for every float series**; one target emitting a gauge and another emitting a counter under the same name may not be immediately rejected at ingestion. Users can end up querying both together and producing nonsense numbers.

### 4.6. Data Type and Proper Query Table

| Type | Can value decrease? | Common PromQL | Bugs to look for |
|---|---|---|---|
| Cumulative Counter | Only on reset | `rate`, `increase`, `resets` | Value is actually a delta or disguised gauge |
| Gauge | Yes | `avg_over_time`, `max_over_time` | Misnamed `_total` / wrong TYPE counter |
| Classic Histogram | Bucket/count counters | `rate(_bucket)`, `histogram_quantile` | Missing `+Inf`, non-monotonic buckets |
| Native Histogram | Composite sample, counter/gauge flavor | `rate(metric)` and histogram functions when compatible | Schema/count/reset/mixed sample kinds |
| Summary | Quantile gauges + cumulative sum/count | `rate(_sum/_count)`, read quantile directly | Aggregating quantiles across instances like buckets |
| Untyped | No guarantee | Depends on contract | Missing HELP/TYPE and ambiguous semantics |

**Boundary:** For histograms with negative observations, `_sum` can decrease even while count rises; when using `rate(_sum)`, check assumptions about observation sign. Native histograms also have dedicated counter/gauge sample semantics that should not be equated with float series.

## 5. Which Format Errors Must Be Caught Before Deployment?

### 5.1. Missing Trailing Newline in Response

In Prometheus text format 0.0.4, **the final line must end with LF**. This bug commonly appears when hand-crafting an exporter via string concatenation with a single sample. A browser still displays the text normally, yet a format-compliant parser may reject it.

Do not assume "looks like a new line" in a terminal means the final byte is `0x0A`. CI should check bytes/encoding, not just run a regular expression looking for metric names.

### 5.2. TYPE After Sample

Invalid ordering example:

~~~text
checkout_requests_total 42
# TYPE checkout_requests_total counter
~~~

Per specification, a metric's `TYPE` must appear **before its first sample** in exposition. Catch this via parser/contract tests; do not try fixing it by tweaking HELP comments while the exporter continues streaming samples before metadata.

### 5.3. Duplicate or Conflicting TYPE

~~~text
# TYPE queue_depth gauge
# TYPE queue_depth counter
queue_depth 12
~~~

One family cannot have multiple TYPE lines. Having one code path register a Gauge and another register a Counter under the same name in a registry is also broken design, even if the framework catches it at registration time.

Fix the **instrumentation name/type at the source**; never use metric relabeling to rename `__name__` and pretend two distinct semantics are one.

### 5.4. Multiple HELP Lines or Description Drifting Per Request

~~~text
# HELP task_errors_total Errors counted so far.
# HELP task_errors_total Number of errors in latest minute.
# TYPE task_errors_total counter
task_errors_total 7
~~~

Two HELP lines for the same name violate the format. Worse, the two descriptions contradict each other on **cumulative vs time window**, which must be unified in the metric contract.

### 5.5. Unquoted or Unescaped Label Value

Invalid:

~~~text
checkout_requests_total{method=GET,status="200"} 7
~~~

Label values must be quoted:

~~~text
checkout_requests_total{method="GET",status="200"} 7
~~~

Invalid when double quotes inside a value are unescaped:

~~~text
exporter_error{message="file "abc" not found"} 1
~~~

Valid:

~~~text
exporter_error{message="file \"abc\" not found"} 1
~~~

If metric names or label names contain non-legacy characters, use the proper **quoted syntax/escaping scheme** rather than assuming any Unicode character can appear unquoted.

### 5.6. Duplicate Label Key

Problematic example:

~~~text
http_requests_total{method="GET",method="POST"} 9
~~~

A single sample cannot carry two different values for the same label key and retain a clear identity. Fix the emitter to emit each label once; do not arbitrarily pick "the last value" because tools/runtimes may apply different behavior.

### 5.7. Duplicate Metric Name + Label Set

~~~text
http_requests_total{method="GET",code="200"} 9
http_requests_total{code="200",method="GET"} 10
~~~

These two lines share the **exact same identity** regardless of label ordering, yet hold different values. The spec requires a unique combination of metric name and labels per sample; ingestion behavior can be undefined or vary by parser.

A frequent cause is concatenating text expositions from two collectors onto the same endpoint without separating target identity. Do not try fixing by reordering labels; enforce proper ownership/registration.

### 5.8. Inconsistently Interleaved Family Lines

~~~text
# HELP worker_jobs_total Completed jobs.
# TYPE worker_jobs_total counter
worker_jobs_total{queue="a"} 5

# HELP worker_queue_depth Current queue.
# TYPE worker_queue_depth gauge
worker_queue_depth 2

worker_jobs_total{queue="b"} 7
~~~

The Prometheus text spec requires **all lines of a family to be grouped together**. Do not use a stream generator that emits family A, then family B, then returns to family A. Standard client libraries handle grouping automatically; custom text builders need ordering tests.

### 5.9. Invalid Numeric Values or Timestamps

Invalid:

~~~text
worker_jobs_total{queue="a"} "12"
~~~

Sample values must use floating-point syntax, not JSON strings. Explicit timestamps (if present) must be integer Unix **milliseconds** in Prometheus text 0.0.4; sending a seconds timestamp can place the sample decades off or get rejected by ingestion rules.

Syntactically valid grammar example:

~~~text
worker_jobs_total{queue="a"} 12 1735689600000
~~~

However, this illustrative timestamp should never be copied into a runtime exporter: stale/old timestamps will be dropped for out-of-bounds/staleness. For standard exporters, **omit explicit timestamps unless truly required**.

### 5.10. HTTP Response Is HTML/JSON Instead of Text/Protobuf

A reverse proxy may return an HTML login page with status 200, or an exporter handler may return a JSON error while setting `Content-Type: text/plain`. `curl` sees output, yet the Prometheus parser finds zero valid samples.

Check **status, Content-Type, and body**; if the client is redirected to login, inspect auth/Ingress. Never just grep for a metric name and conclude the endpoint speaks the right protocol.

### 5.11. Format Error Summary

| Example | Error layer | Fix |
|---|---|---|
| Missing trailing LF | Wire/format | Emit newline |
| `# TYPE` after sample | Exposition grammar | Move TYPE before samples |
| Two TYPE/HELP lines for one family | Metadata | Register a single metric definition |
| Unquoted label value | Sample grammar | Escape/serialize properly |
| Duplicate label key | Identity/grammar | Fix emitter |
| Two samples with same identity | Uniqueness | Single owner per sample |
| Interleaved family A/B/A | Grouping | Serialize grouped by metric family |
| Value is JSON string | Sample grammar | Float number |
| Timestamp confuses seconds/milliseconds | Temporal semantics | Omit or use exact ms |
| OpenMetrics header missing EOF | Protocol | Emit EOF per format |
| HTTP 200 body is HTML | Content negotiation/proxy | Fix endpoint/auth |

## 6. Labels and Metric Names: Detecting Identity Inconsistencies

### 6.1. How Is a Time Series Identified?

Under the Prometheus data model, series identity is **metric name + key/value label set**. Example:

~~~text
api_http_requests_total{service="checkout",method="GET",status="200"} 120
api_http_requests_total{service="checkout",method="POST",status="200"} 32
~~~

These are **two valid time series** in one family. However:

~~~text
api_http_requests_total{method="GET",service="checkout",status="200"} 120
api_http_requests_total{status="200",method="GET",service="checkout"} 122
~~~

emitted in the same scrape is a **duplicate identity**, not two distinct series because label order changed.

### 6.2. Absent Label Key vs Empty-String Label Value

A metric family can have:

~~~text
api_http_requests_total{method="GET",status="200"} 120
api_http_requests_total{method="GET",status="200",zone="a"} 40
~~~

The parser may treat these as two distinct series by labels; not every series having `zone` is **not necessarily a syntax error**. However, if a dashboard runs `sum by(zone)` and one group lacks `zone`, you may lose the desired partitioning.

An absent label and a label present with an empty string value have special PromQL semantics: matcher `zone=""` typically selects series missing `zone` as well under empty-label matching rules. Do not use empty strings as fake identifier values thinking you can separate labeled and unlabeled sources.

### 6.3. Schema Drift Across Versions

Release A:

~~~text
http_requests_total{method="GET",status="200"} 100
~~~

Release B:

~~~text
http_requests_total{method="GET",status_code="200"} 110
~~~

Both are valid, yet a query `sum by(status)(rate(http_requests_total[5m]))` causes the `status` group to miss B. This is a **contract regression** requiring testing across multiple instances/versions. Migrations should use dual-read or compatible recording rules during transition, never creating an "alias" by emitting duplicate samples and double counting.

### 6.4. Do Not Mix Units Under the Same Metric Name

Semantic error:

~~~text
# Instance A: unit seconds
checkout_latency_seconds 0.25

# Instance B: unit milliseconds under the same name
checkout_latency_seconds 250
~~~

Each instance can individually PASS the parser; PromQL `avg(checkout_latency_seconds)` mixes two units into nonsense. Fix B to report seconds at the source or apply consistent naming/translation. Conventions like `_seconds`, `_bytes`, and `_ratio` make behavior auditable, not an automatic type-enforcement engine.

### 6.5. Choosing Names That Reflect Quantity/Type

| Quantity | Reasonable name/type | Common mistake |
|---|---|---|
| Requests since startup | `api_requests_total` Counter | `api_requests_current` yet still a Counter |
| In-flight requests | `api_requests_in_flight` Gauge | Adding `_total` even though it decreases |
| Memory currently in use | `process_resident_memory_bytes` Gauge | Value in MB with `_bytes` suffix |
| Total CPU seconds consumed | `process_cpu_seconds_total` Counter | Taking CPU% gauge and naming it `_total` |
| Duration distribution | `api_request_duration_seconds` Histogram | Emitting only sum/count yet labeling TYPE gauge |
| Error ratio as fraction | `api_error_ratio` Gauge/recorded expression | Emitting 85 instead of 0.85 while calling it ratio |
| Response size | `api_response_size_bytes` Histogram | Mixing KiB with bytes |
| Build/revision | `api_build_info` gauge=1 or Info | `commit` label holding unbounded data |

A suffix naming convention is only a **human-readable contract**; tests must compare against real measurements rather than treating pretty names as valid numbers.

### 6.6. Reserved Labels and Target Labels

Label names starting with `__` are generally reserved for Prometheus internals (e.g., `__name__`, `__address__`, `__meta_*`); avoid emitting or relabeling into them from an exporter outside supported technical contexts.

`job` and `instance` are usually attached by Prometheus per target. If an exporter emits labels with the same names or enables `honor_labels`, identity can be altered or collide. A test piping raw `/metrics` does not check **labels after target/metric relabeling**, so staging scrapes/Targets and TSDB labels are required.

### 6.7. Dynamic Labels Cause Series Explosion

A label like `request_id` on `api_requests_total` creates a new series for nearly every request:

~~~text
api_requests_total{request_id="r-001"} 1
api_requests_total{request_id="r-002"} 1
api_requests_total{request_id="r-003"} 1
~~~

The exposition passes parsing and linting cleanly, yet cardinality scales linearly with traffic. Replace with bounded dimensions such as `method`, `route` (template `/users/:id` instead of raw `/users/123`), and `status_class`. Send request IDs to logs/traces.

### 6.8. Checking Labels Against a Contract

For each critical metric family, agree on:

~~~text
Metric: api_http_requests_total
Type: Counter
Unit: requests
Mandatory labels: service, method, status_class
Optional labels: region
Forbidden labels: user_id, email, request_id, raw_path
Allowed values:
  method in GET/POST/PUT/DELETE/OTHER
  status_class in 2xx/3xx/4xx/5xx
Owner: checkout-observability
Query contract: sum by (service, status_class) (rate(...[5m]))
~~~

Maintaining required and forbidden label lists lets CI catch **data contract drift** that `promtool` lint alone cannot know.

### 6.9. Do Not Synthesize Metrics by Dropping Labels

If two raw series differ:

~~~text
api_requests_total{pod="a",method="GET"} 100
api_requests_total{pod="b",method="GET"} 80
~~~

and `metric_relabel_configs` drops the `pod` label, both collapse into `api_requests_total{method="GET"}` within **one target**, causing collisions/duplicate samples. You must understand post-relabeling target identity/labels rather than "reducing cardinality" by merging labels without proper aggregation.

Aggregation should be done with PromQL/recording rules where semantics are explicit—for instance `rate` each counter then `sum`—rather than stripping source-identifying labels before ingestion.

## 7. Testing Semantics Across Multiple Scrapes

### 7.1. One Snapshot Does Not Prove a Counter

Suppose the exporter reports:

~~~text
t=00:00 jobs_processed_total 100
t=00:30 jobs_processed_total 130
t=01:00 jobs_processed_total 119
~~~

If the process did **not** restart and processed job counts cannot shrink, point 119 indicates violated counter semantics. If the process restarted at 00:45, a counter reset is valid and post-restart values can be lower than before.

Tests must incorporate **process start time/epoch metadata** rather than flagging a Counter bug every time a reset occurs. For native histogram counters, reset semantics also involve buckets/schemas.

### 7.2. Testing a Validly Decreasing Gauge

~~~text
t=00:00 queue_depth 10
t=00:30 queue_depth 5
t=01:00 queue_depth 12
~~~

If TYPE is gauge and data represents queue depth, this is normal behavior. If TYPE is counter, it is a contract bug even though all three numbers are non-negative.

### 7.3. Counter = Disguised Raw Delta

An exporter emits `requests_total` equal to requests **in the past 30 seconds**:

~~~text
t=00:30 requests_total 8
t=01:00 requests_total 5
t=01:30 requests_total 12
~~~

The exporter passes parsing. Yet `rate(requests_total[5m])` interprets the drop 8→5 as a reset, yielding wrong throughput. This is a **temporal aggregation/metric type** error, not a formatting error.

Fix instrumentation to emit a cumulative Counter; if an OTel pipeline uses delta temporality, apply proper conversion/backend query semantics. Do not rename `_total` to "hide" the problem.

### 7.4. A Counter Reset Does Not Automatically Mean a Broken Exporter

Causes of a Counter decrease that must be distinguished:

- Legitimate process restart/rollout.
- State lost because an exporter builds totals non-persistently.
- An endpoint/load balancer alternating scrapes between two replicas with different counter values.
- Dropped `instance`/`pod` labels causing two sources to mix identities.
- Exporter emitting deltas tagged with TYPE Counter.
- Application bug calling `set(value)` on an internal Counter.
- Out-of-order samples or broken explicit timestamps.

Never conclude the cause from `resets()` alone. Compare `process_start_time_seconds`, Pod lifecycle, target endpoints, raw samples, and relabel configs.

### 7.5. Consistency of HELP/TYPE Across Replicas

Release A:

~~~text
# HELP api_payload_bytes Size of most recent payload in bytes.
# TYPE api_payload_bytes gauge
api_payload_bytes 512
~~~

Release B:

~~~text
# HELP api_payload_bytes Total payload bytes sent since process start.
# TYPE api_payload_bytes counter
api_payload_bytes 123456
~~~

Same metric name, different quantity/type; each target scrapes cleanly on its own. Querying both together yields meaningless data. A CI contract test must compare **metric family metadata across all concurrently running versions**, not just HEAD on a single Pod.

### 7.6. Consistency Over Time and Across Labels

One family can hold different values across labels like status/method, yet **unit and metric kind** must match. Do not use `result="duration"` and `result="size"` to cram two different quantities into one family. If `sum()`/`avg()` across all label values stops making physical sense, the family design is likely wrong.

### 7.7. Detecting Data Drift Before/After Deployment

Record a baseline:

~~~text
Metric family present?:
HELP/TYPE/unit unchanged?:
Mandatory label keys unchanged?:
Cardinality per metric family:
Active targets and expected job labels:
Sample counts after metric relabeling:
Counter reset frequency:
Histogram buckets/count/sum:
Business PromQL canaries and alerting rules:
~~~

If you only compare total metric count, a critical family might vanish while a new debug family adds series, leaving the total "unchanged."

## 8. Histogram/Summary: Testing Structure and Mathematical Invariants

### 8.1. Histogram Buckets Must Increase with Threshold

A valid classic histogram for 10 observations:

~~~text
api_duration_seconds_bucket{le="0.1"} 3
api_duration_seconds_bucket{le="0.5"} 8
api_duration_seconds_bucket{le="+Inf"} 10
api_duration_seconds_sum 2.4
api_duration_seconds_count 10
~~~

Within the same label set excluding `le`, bucket values must satisfy:

\[
0 \le b_{0.1} \le b_{0.5} \le b_{+\mathrm{Inf}} = \mathrm{count}.
\]

And for a classic counter histogram, `_bucket`/`_count` values must be non-decreasing **over time** except on reset. Both axes (threshold, time) require tests.

### 8.2. Histogram Missing `+Inf` or Differing from `_count`

Semantic bug examples:

~~~text
api_duration_seconds_bucket{le="0.1"} 3
api_duration_seconds_bucket{le="0.5"} 8
api_duration_seconds_count 10
~~~

Missing `+Inf` bucket in the classic histogram representation. Or:

~~~text
api_duration_seconds_bucket{le="+Inf"} 9
api_duration_seconds_count 10
~~~

violating the `+Inf == _count` invariant. Parsers/linters may catch some structural bugs, yet **do not assume every tool verifies all histogram math**. Write tests with fixture expectations.

### 8.3. Bucket Values Decreasing as le Increases

~~~text
api_duration_seconds_bucket{le="0.1"} 8
api_duration_seconds_bucket{le="0.5"} 3
api_duration_seconds_bucket{le="+Inf"} 10
~~~

Violates cumulative bucket semantics by threshold: at `0.5` there cannot be fewer observations than at `0.1`. `histogram_quantile()` may slightly repair/adjust monotonicity depending on implementation, but that is not license for an exporter to emit invalid data.

### 8.4. Dimensions Must Group Properly

~~~text
api_duration_seconds_bucket{service="checkout",le="0.5"} 8
api_duration_seconds_bucket{service="billing",le="+Inf"} 10
api_duration_seconds_count{service="checkout"} 10
~~~

You cannot compare billing's bucket against checkout's count. Invariant tests must **group by all labels other than `le`**. Labels copied from Kubernetes/OTel resources must follow a consistent schema across all components of the same family.

### 8.5. Bucket Schema Drift Across Replicas

Replica A uses bounds `[0.1,0.5,1.0]`, while Replica B uses `[0.2,0.6,2.0]`. Both produce valid histograms individually, yet when aggregating classic histogram buckets by `le`, series with mismatched boundaries may drop out or become incomparable.

Standardize the bucket policy before deployment, or migrate to native histograms with proper merge semantics if your ecosystem supports them. Never drop the `le` label to "merge buckets."

### 8.6. Summary Quantiles Are Not Additive

~~~text
# TYPE checkout_latency_seconds summary
checkout_latency_seconds{quantile="0.5",instance="a"} 0.2
checkout_latency_seconds{quantile="0.5",instance="b"} 0.4
checkout_latency_seconds_sum{instance="a"} 10
checkout_latency_seconds_sum{instance="b"} 20
checkout_latency_seconds_count{instance="a"} 50
checkout_latency_seconds_count{instance="b"} 50
~~~

`0.2+0.4=0.6` **is not an aggregated median**. A Summary can parse cleanly while PromQL `sum by(service)(metric{quantile="0.5"})` is semantically wrong. You can use `sum(rate(_sum))/sum(rate(_count))` to compute the **mean** when observations allow, yet you cannot reconstruct a fleet-wide quantile from individual quantiles alone.

### 8.7. Quantile Bounds and Count Consistency

Summary quantile labels must represent fractions in `[0,1]`; `quantile="1.2"` is anomalous/violates the contract. A Summary with `_count=0` may omit quantile values or report missing/NaN depending on implementation. Do not assign "0th percentile = 0 seconds" when there are zero observations.

Count and sum can also reset across snapshots; if instrumenting negative durations, `_sum` can decrease even as `_count` rises.

### 8.8. Native Histograms Differ from Classic Histograms

A native histogram is a **composite sample** with schema, zero bucket, positive/negative buckets, and count/sum, typically delivered over protobuf exposition. Tests must match the actual client library/protocol; do not run a "must have `_bucket{le=...}`" check on a native histogram.

Possible issues include:

- Counter histogram changing schema/zero threshold incompatibly across merges.
- Count/buckets out of sync.
- Same metric name mixing float samples and native histogram samples over time.
- Backend/query version lacking full native histogram support.
- Switching from classic to native altering query contracts (e.g., `histogram_quantile(rate(...))`).

End-to-end tests must check sample types on the backend and PromQL functions, not just grep raw `/metrics`. Verify content negotiation/`scrape_native_histograms` and client/server versions.

### 8.9. Set of Invariants for CI

| Metric family | Invariant | Context |
|---|---|---|
| Counter | Non-decreasing except valid resets | Per series over time |
| Gauge | Can rise or fall | Test quantity/unit, not just monotonicity |
| Classic histogram | Buckets non-decreasing with `le` | Within a snapshot, same labels |
| Classic histogram | `+Inf == _count` | Per label group |
| Classic histogram | `_count`/buckets rise over time except resets | Same target/epoch |
| Histogram | Stable bounds/schema or planned migration | Across versions/replicas |
| Summary | `0≤quantile≤1` | Quantile label |
| Summary | Never sum quantiles across instances | Query contract |
| All | Consistent unit/name/type | Cross-version/tenant |
| All | No duplicate identity | Per scrape + post-relabeling |

## 9. Using `promtool check metrics` for Its Intended Purpose

### 9.1. This Is an **Exposition** Checker, Not a Rule Tester

Per Prometheus command-line documentation, `promtool check metrics` reads **metrics over standard input** and lints consistency/conventions, with optional cardinality analysis.

Example on a lab machine with a snapshot file:

~~~bash
cat metrics.prom | promtool check metrics
~~~

Fetching text response from an authorized exporter:

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Viewing additional cardinality info:

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Temporarily disabling **convention linting** to focus on tool-supported parsing:

~~~bash
cat metrics.prom | promtool check metrics --lint=none
~~~

**Do not interpret `--lint=none` as "skip all parsing/validity checks"**; it mainly turns off lint rules, while the parser still must read the data. Conversely, parser PASS **does not** guarantee all semantic/type/identity invariants across multiple snapshots.

### 9.2. What Cardinality Does `--extended` Inspect?

`promtool check metrics --extended` prints statistics about metric series/cardinality for the provided payload. It helps catch an exporter jumping from 500 to 50,000 series after a deploy.

However:

- A single snapshot does not reflect all series that ever existed during retention.
- One exporter on one target does not represent 200 replicas.
- Labels dropped/renamed by relabeling after scraping can make TSDB cardinality differ from raw exposition.
- A metric with 2 labels of 100 values each does not always create exactly 10,000 series; that is a **combinatorial upper bound** if every pair appears.
- The tool does not know which series are "correct per SLO contract"; a reviewed baseline is needed.

### 9.3. `--lint=all|none` and Exit Codes

`--lint=all` is the lint option documented in docs; `none` turns off linting. CI should capture **exit status + stderr/stdout** and define which warnings fail builds per the actual version. Do not hardcode "every warning always exits 1" or "every convention violation is a parser error."

Example CI shell:

~~~bash
set -euo pipefail
curl --fail --silent --show-error \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

`set -o pipefail` ensures a failing `curl` is not masked by a zero exit at the end of the pipeline. An empty snapshot might still pass some parser checks: add **contract assertions** for required families.

### 9.4. Do Not Confuse promtool Subcommands

| Command | What does it check? | What does it not guarantee? |
|---|---|---|
| `promtool check metrics` | Exposition text via stdin and lint | SLO semantics, time behavior, multiple targets |
| `promtool check metrics --extended` | Payload cardinality stats | System-wide TSDB retention cardinality |
| `promtool check config prometheus.yml` | Prometheus config syntax/references | Exporter returning valid `/metrics` |
| `promtool check rules rules.yml` | Rule syntax | Rules matching real metric contracts |
| `promtool test rules tests.yml` | Rule evaluation on simulated input | Exporter HTTP/content-type validity |
| `promtool tsdb analyze <db-path>` | Series/churn in real TSDB | New exposition before deploy |
| `promtool check service-discovery ...` | Discovery/relabeling for job | Real exporter instrumentation |

Subcommands and options may change across versions. Verify:

~~~bash
promtool --version
promtool check metrics --help
~~~

Do not use a very old `promtool` version to declare a new UTF-8 naming scheme invalid. The CI version should match the running Prometheus cluster.

### 9.5. Never Test Binary Protobuf as Plain Text

If an exporter returns `application/vnd.google.protobuf`, piping the binary body into text-oriented `promtool check metrics` **is not a valid protocol test**. Use a supported parser/protobuf decoder or test via a real lab Prometheus scrape alongside client library tests.

For OpenMetrics text, confirm your `promtool` version handles that specific format properly. A command linting Prometheus text 0.0.4 does not automatically verify OpenMetrics 1.0 `# EOF`/UNIT/exemplar semantics.

### 9.6. HTTP Headers Must Also Be Tested Separately

`promtool check metrics` reads **body via stdin**, so with regular `curl -s`, the tool **never sees `Content-Type`**. A Prometheus text body that parses cleanly while production sends `Content-Type: application/json` will still fail scraping.

Standard test procedure consists of two steps:

~~~bash
curl -fsSI 'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Some exporters do not support HTTP HEAD; if `curl -I` returns 405, use GET with `--dump-header` to a temporary file **in the lab** or `curl -i` with bounded/redacted output. Do not declare the endpoint broken just because HEAD is unsupported.

### 9.7. Snapshot Testing with Expected Failures

A useful CI strategy stores both **good fixtures** and **bad fixtures**:

- Good: Counter/Gauge/Histogram/Summary with valid metadata and labels.
- Bad parse: duplicate TYPE, bad quotes, duplicate label keys, Content-Type/body mismatch.
- Bad lint: vague HELP, names missing suffix/type per policy.
- Bad semantic: Counter emitting deltas, unit mismatch, broken histogram bucket/count, dynamic `request_id` labels.
- Bad runtime: missing target, post-relabel identity collision, `sample_limit` exceeded.

In particular, bad semantic fixtures may **PASS in promtool**. CI must have **separate tests** to catch those bugs. Do not write a test expecting `promtool` to fail on a condition outside `promtool`'s scope.

## 10. Observing on Prometheus: From Target to TSDB

### 10.1. A Scrape Error Must Be Localized

Inspection flow:

~~~text
Target discovery
   → HTTP response/negotiation
   → Exposition parser
   → Metric relabeling
   → Scrape/label/sample limits
   → TSDB append
   → PromQL/rules/Grafana
~~~

A failure at step 2 can show `up=0`. A failure at step 4 can make business metrics vanish while `up=1`. If a target is dropped **before scraping**, there may not even be an `up` series to query. Therefore debugging starts at **Targets/Service Discovery**, not just PromQL.

### 10.2. Step 1 — Inspect Targets via API

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

In the response, examine:

- `activeTargets` and `droppedTargets` (if Prometheus retains dropped targets).
- `scrapeUrl` / `discoveredLabels` / `labels`.
- `health`, `lastScrape`, `lastError`.
- Job/instance/namespace and which relabel rules applied.

`/api/v1/targets` is a Prometheus API, **not the exporter**. If the expected job is missing, the bug likely sits in `scrape_configs`, ServiceMonitor/PodMonitor selection, or target relabeling, rather than malformed `/metrics`.

### 10.3. Step 2 — Inspect Real Exporter Response

~~~bash
curl --fail --silent --show-error --include \
  'http://127.0.0.1:9102/metrics'
~~~

Check status/Content-Type/body; supply appropriate credentials and TLS. In Prometheus 3.x, an endpoint returning `Content-Type: text/html` from a login proxy is a protocol failure even if the HTML looks like it "contains metrics."

In Kubernetes, the target endpoint may be a Pod IP:port rather than a ClusterIP Service as you might guess. Check `scrapeUrl` and the Prometheus Pod's network policy; a `curl` from your laptop does not prove the Prometheus Pod can reach the target.

### 10.4. Step 3 — Inspect Scrape Self-Metrics

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

`up=1` indicates scrape success per the engine; `up=0` indicates scrape failure (HTTP, parser, limit, timeout, etc.). Comparing sample counts before and after metric relabeling reveals intentional or accidental sample drops.

If a metric is dropped by `metric_relabel_configs`, `up` does not necessarily disappear because scrape self-metrics are generated by Prometheus itself and do not go through the same metric relabeling as application samples. Never use `up=1` to confirm a business metric still exists.

### 10.5. Step 4 — Inspect Actually Ingested Labels

~~~promql
api_http_requests_total
~~~

~~~promql
count by (job, instance) (api_http_requests_total)
~~~

~~~promql
count by (method, status) (api_http_requests_total)
~~~

If after a deploy the `status` label changed to `status_code`, the third query no longer groups as expected. Before editing Grafana, inspect **raw series labels** in Prometheus to learn the actual new metric contract.

Do not run an overly broad selector `{__name__=~".*"}` on a large TSDB just to explore: the query can consume heavy CPU/memory. Prefer targeting a known family/job and using `/api/v1/series` with constrained matchers and time ranges when needed.

### 10.6. Step 5 — Compare Data Points Over Time

~~~promql
resets(api_http_requests_total[1h])
~~~

~~~promql
rate(api_http_requests_total[5m])
~~~

~~~promql
changes(checkout_build_info[1h])
~~~

`resets()` only shows Counter decreases across samples; it does not determine root cause. `changes()` on a build-info gauge can hint at rollouts or label/version switches, though only if series identity stays constant and the value changes; if build info puts `version` in a label, a new version creates a **new series**, so `changes` on the old series may miss the switch.

Combine Kubernetes rollout events, process start time, raw samples, and exporter logs to determine the exact cause.

### 10.7. Step 6 — Diagnose from Prometheus Logs

When a parser error or sample limit occurs, Targets `lastError` and Prometheus logs often record specific details. Do not guess fixed error message strings across versions. Record:

~~~text
Prometheus version:
Target scrapeUrl, job, instance:
HTTP status/content type:
Last scrape and lastError:
Prometheus log message:
Sample before/after metric relabeling:
Problematic metric line/family (redacted):
Observed impact on rules/dashboard:
~~~

Do not attach an entire `/metrics` dump if it contains sensitive labels, bearer tokens, or internal topology; extract a small redacted sample.

## 11. Scrape Limits and Config: Errors Not Inside the Parser

### 11.1. Limits Supported by Prometheus

In `scrape_configs`, fields include:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-exporter:9102"]
~~~

**Thresholds are illustrative only**, not universal best defaults. When a scrape exceeds `sample_limit` or corresponding label limits, Prometheus can treat **the entire scrape as failed** (not just drop a few series) per configuration spec. `sample_limit` and label limits apply after metric relabeling per docs.

`body_size_limit` caps the uncompressed response body size; if an exporter emits an oversized metrics payload, HTTP 200 and valid grammar will not save the scrape.

### 11.2. Label Count vs Label Length

- `label_limit`: total number of labels on a sample.
- `label_name_length_limit`: maximum **byte** length of a label name.
- `label_value_length_limit`: maximum **byte** length of a label value.
- `sample_limit`: accepted samples per scrape.
- `body_size_limit`: body size.
- `target_limit`: number of targets after target relabeling in a scrape config (typically not a single-exporter error).

With UTF-8, one character can occupy multiple bytes, so do not use `String.length` in code units or displayed character counts to measure byte limits without encoding.

### 11.3. Parse PASSes Yet Exceeds Limit

For instance, a new exporter adds 50,000 label combinations; `promtool check metrics` still parses the body. Yet `sample_limit: 20000` fails scrapes after deployment.

Proper remediation:
1. Identify the metric family driving the spike.
2. Inspect label cardinality (request ID, raw path, tenant ID).
3. Fix instrumentation/labels or filter unnecessary metrics.
4. Estimate ingestion/TSDB cost.
5. Only raise limits with approved capacity evidence.

Never raise limits indefinitely just to get a target back to UP; doing so can cause Prometheus OOMs or disk exhaustion.

### 11.4. Relabeling Making a Metric Vanish

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-exporter:9102"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

This example intentionally drops debug metrics. `promtool check metrics` run directly on the exporter still sees them, yet TSDB does not store them. If a label selector is wrong and the regex matches business metrics, you get no-data while the parser still PASSes.

**Order matters:** target relabeling affects endpoints/target labels pre-scrape; metric relabeling affects scraped samples pre-ingestion; self-metrics like `up` are generated separately. Tests must compare raw exposition against actual TSDB labels.

### 11.5. Use Sample Limits as Blast-Radius Control, Not as a Linter

Limits protect ingestion, yet they cannot tell whether a "Counter has the wrong unit" or "histogram buckets are malformed." Format/semantic checks still belong at the producer/CI. Conversely, lint PASS cannot replace scrape limits when an exporter unexpectedly emits millions of series.

### 11.6. Forecasting Impact of a New Label

Suppose an endpoint has:

~~~text
methods = 4
status_classes = 5
regions = 3
instances = 20
~~~

Theoretical combinatorial ceiling:

\[
4 \times 5 \times 3 \times 20 = 1200\text{ series},
\]

if every combination occurs for a single metric family. Adding `user_id` with 10,000 values could raise the ceiling to 12 million series. Actual counts may be lower or higher depending on metric families, endpoints, and churn; measure `--extended` and TSDB status before/after.

## 12. Duplicate Series from Relabeling/Target Identity, Not Exporter Text

### 12.1. Two Valid Exporters Yet Ingestion Collisions

Exporter A:

~~~text
# TYPE requests_total counter
requests_total{method="GET"} 100
~~~

Exporter B:

~~~text
# TYPE requests_total counter
requests_total{method="GET"} 50
~~~

Two endpoints having identical raw payloads is **normal** when Prometheus attaches distinct `job`/`instance` target labels. However, if config/relabeling strips the source-distinguishing labels, both can collapse into one logical series written by multiple writers; values interleave, creating bogus counter resets or duplicate timestamp conflicts.

### 12.2. `honor_labels` and Source Collisions

If an exporter intentionally emits `job="prod-payment"` while the real target is `job="staging-debug"`, `honor_labels`/conflict policies govern which label wins or gets renamed. In multi-tenant environments, never blindly enable `honor_labels: true` on untrusted exporters due to identity spoofing risk.

Tests must inspect **final target labels and series labels** after relabeling, not just the text body. Kubernetes ServiceMonitor/PodMonitor CRs can generate additional relabel rules via the Operator; inspect the loaded Prometheus config.

### 12.3. Wrong `labeldrop` Can Create Duplicate Series

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "pod"
~~~

If two metrics inside the same target previously differed only by `pod`, this action can merge them into the same identity. There is no automatic `sum` at ingestion; to aggregate, use PromQL or proper instrumentation-side aggregation.

### 12.4. Same Keys Across Metrics with Different Naming Conventions

Team A uses `status="200"`, while Team B uses `status_code="200"`. A general query cannot group by both as a single dimension without deliberate normalization.

Better: standardize metadata schemas and enforce in CI; during migrations, maintain new recording rules or dual-queries over a transition window rather than emitting duplicate series and double counting.

### 12.5. Cardinality "Under Limit" Can Still Cause Severe Churn

An exporter might stay at 100 active series per scrape yet rotate `build_id` every deploy and `session_id` every minute, forcing TSDB to create many series identities across the retention window. `promtool --extended` on one snapshot sees 100, while TSDB head/cardinality and churn counters show severe pressure.

Compare **multiple snapshots** and TSDB metrics/trends; a single snapshot cannot evaluate churn.

## 13. Testing Across Versions, SDKs/Collectors, and Content Negotiation

### 13.1. A Team Needs at Least Three Compatibility Levels

1. **Wire format:** endpoint Content-Type/Accept/encoding/protobuf schemas compatible with the Prometheus version.
2. **Metric family contract:** stable HELP/TYPE/units/labels and histogram bucket representations.
3. **Runtime behavior:** scrape labels, query naming, recording rules/alerts, and downstream Grafana/remote storage still make sense.

A client library or OTel Collector upgrade can change **metric names and labels** while the HTTP exporter still returns 200. Likewise, migrating from classic histograms to native histograms can change sample types/query forms in ways a text linter cannot fully catch.

### 13.2. Mixed-Version Rollout Contract Testing

A canary rollout model:

~~~text
Replica A version 1.9:
  api_requests_total{method,code}
  api_duration_seconds_bucket{le,...}

Replica B version 2.0:
  api_requests_total{method,status_code}
  api_duration_seconds (native histogram)
~~~

Do not conclude "both are UP" is good enough. You need schema mappings and dashboard/rule compatibility, knowing when two versions coexist and avoiding blindly aggregating classic and native histograms together.

### 13.3. UTF-8 Translation/Escaping Collisions

Prometheus 3.x allows UTF-8 schemes, though legacy backends/tooling may translate names. For example, `my.metric` and `my_metric` can collide under `underscores` escaping; test names **post-translation** before persisting.

Do not change `metric_name_escaping_scheme` or `translation_strategy` without a migration plan: all alert/rule/dashboard selectors using the old name may return empty.

### 13.4. Collector Changing Temporality

If an OTel Collector exports delta Sum/Histogram and a downstream translator maps them into Prometheus cumulative Counter format without converting, `promtool check metrics` can PASS because sample lines are numbers. Yet `rate()`/`increase()` apply the wrong semantics.

Tests must verify **temporality at the producer/OTLP payload** and final TSDB series form; never rely solely on a `_total` suffix added by a translator.

### 13.5. Client Libraries Are Better Than String Concatenation

A standard Prometheus client library helps:

- Register metric families and prevent conflicting duplicate names/HELP/TYPE.
- Serialize escaping and metadata accurately.
- Attach labels per schema.
- Generate histogram/summary components properly.
- Support content negotiation and protobuf/native histograms per version.

Still, a library does not know queue depth must be a Gauge if you mistakenly registered a Counter, nor whether an SDK's real unit is ms or s. **Unit testing instrumentation logic** remains mandatory.

### 13.6. Versioned Schema and Migration Contracts

A contract file might contain:

~~~yaml
metric: api_http_requests_total
type: counter
unit: requests
required_labels: [service, method, status_class]
forbidden_labels: [user_id, request_id, raw_path]
allowed_label_values:
  status_class: ["2xx", "3xx", "4xx", "5xx"]
exposition_protocols: ["PrometheusText0.0.4"]
compatibility:
  previous_name: null
  previous_label_mapping: null
owner: observability-checkout
~~~

This is a **team-managed schema template**, not a built-in `promtool` input or Prometheus CRD. CI needs custom code or a policy engine to verify these fields. Keep contracts in source control alongside instrumentation code so reviewers see semantic changes.

## 14. Designing Automated Tests for Exporters

### 14.1. Combining Golden Snapshots with Semantic Assertions

A fixed snapshot helps catch serializer bugs, yet flakes easily when PIDs, process start times, timestamps, or build versions change. Conversely, merely grepping for `requests_total` fails to verify metric type, label keys, or units.

A well-rounded suite has seven layers:

1. **HTTP protocol:** status, Content-Type, encoding, body boundaries, and EOF.
2. **Parser/lint:** `promtool check metrics` or a wire-format-appropriate parser.
3. **Family contract:** name, `# HELP`, `# TYPE`, unit, required/forbidden labels.
4. **Semantic invariants:** Counter/Gauge behavior, histogram buckets/count, Summary quantiles.
5. **Cardinality/size budget:** sample count, series per family, body bytes.
6. **Cross-time/version:** resets, schema/label drift across replicas, unit changes.
7. **Integration:** staging Prometheus scrapes, relabeling, PromQL/rule canaries.

### 14.2. A Good Fixture

~~~text
# HELP checkout_requests_total Total checkout requests since process start.
# TYPE checkout_requests_total counter
checkout_requests_total{method="GET",status_class="2xx"} 10
checkout_requests_total{method="POST",status_class="5xx"} 2
# HELP checkout_queue_depth Number of jobs currently waiting.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="default"} 3
~~~

For this fixture, assert: parser PASS; one HELP/TYPE per family; Counter/Gauge valid; `method`/`status_class` present on the request counter; no `user_id`/`request_id`; no duplicate identities; appropriate series count.

Do not hardcode real production counts like 10/2. Numeric tests use fake clocks, fake workloads, and isolated metric registries; runtime contract tests verify shape/labels/limits.

### 14.3. Running Parser Tests via Stdin in CI

~~~bash
cat <<'PROM_METRICS' | promtool check metrics
# HELP demo_events_total Total events since startup.
# TYPE demo_events_total counter
demo_events_total{kind="success"} 4
# HELP demo_queue_depth Current queue depth.
# TYPE demo_queue_depth gauge
demo_queue_depth 2
PROM_METRICS
~~~

This is a valid fixture. Add broken fixtures expecting diagnostics or non-zero exit codes, yet **do not hardcode exact error text** across `promtool` versions. Dedicated semantic tests can FAIL even when `promtool` on individual snapshots PASSes.

### 14.4. Capturing Staging Responses and Checking Headers Separately

~~~bash
set -euo pipefail

curl --fail --silent --show-error \
  --dump-header /tmp/checkout-metrics.headers \
  --output /tmp/checkout-metrics.prom \
  'http://127.0.0.1:9102/metrics'

promtool check metrics --extended \
  < /tmp/checkout-metrics.prom
~~~

Verify `Content-Type`/version/encoding and trailing LF with separate assertions. Never pipe binary protobuf into the text linter. These commands describe a **lab**, never to be run against production when authoring; raw metrics artifacts can be sensitive and require proper cleanup/retention.

### 14.5. Matrix of Good and Bad Fixtures

| Fixture | Parser/lint | Contract/semantic |
|---|---|---|
| Good Counter + Gauge | PASS | PASS |
| Duplicate TYPE | FAIL/diagnostic | FAIL |
| Broken label value quote | FAIL/diagnostic | FAIL |
| Wrong HTTP Content-Type | Body may parse | HTTP contract FAIL |
| Gauge queue depth tagged `_total`/counter | May parse | FAIL semantic |
| Counter drops 100→80 without restart | Both snapshots may parse | FAIL temporal |
| Counter reset due to restart | May parse | PASS if epoch confirms |
| Histogram `+Inf != _count` | Parser/version-dependent | FAIL invariant |
| Summary `quantile="1.2"` | Parser/version-dependent | FAIL bounds |
| Per-event `request_id` label | May parse | FAIL cardinality/policy |
| Two replicas with different units | Each payload may parse | FAIL shared contract |
| Relabeling strips source identity | Raw exporter parses | FAIL integration |
| Too many series exceeding `sample_limit` | Text may parse | Scrape FAIL |

**Never force `promtool` to catch every semantic bug**; assign expectations to the proper testing layer.

### 14.6. Smart Snapshot Diffing

- Normalize legitimately changing fields (PID/start time/build version).
- Preserve differences in **names, TYPE, units, and label keys**.
- Require a core set of families to be present after upgrades.
- Compare histogram bucket boundaries and representations.
- Compare per-family cardinality under equivalent workloads.
- Run query/rule canaries against a real staging Prometheus.
- Check coexisting versions A/B before completing a rollout.

If an SDK initializes metrics lazily (only after the first request), tests must **deliberately generate an event** before taking snapshots rather than treating a missing family at zero traffic as a bug.

### 14.7. Security and Release Gate

Never upload raw `/metrics` to public CI artifacts if it contains sensitive IDs/topology; never store Basic Auth passwords in logs; never use `curl -k` for production. Contracts should forbid raw paths, emails/user IDs, and request IDs in metric labels.

Sample release gate:

~~~text
HTTP/protocol: PASS
Promtool parser/lint: PASS
Required type/unit/family: PASS
Label keys/identity: PASS
Counter/histogram tests: PASS
Cardinality budgets: PASS
Multi-replica/version comparison: PASS
Staging scrape + PromQL/alerts: PASS
Known exceptions documented: YES
~~~

If an item has not been tested, record `UNKNOWN`; never bundle unchecked items into PASS just because HTTP returned 200.

## 15. Hands-On Lab: Checking an Exporter Without Touching Production

### 15.1. Prerequisites

Assume in a **test environment**, an exporter at `127.0.0.1:9102` exposes `lab_jobs_total` Counter, `lab_queue_depth` Gauge, and `lab_request_duration_seconds` classic Histogram. Learners have `promtool`, read access to the endpoint, and optionally an isolated lab Prometheus.

No TSDB Admin API enabled, no production restarts, no ConfigMap patching, and no real user data sent to the lab exporter.

### 15.2. Step A — HTTP Status, Content-Type, and EOF

~~~bash
curl --fail --silent --show-error --include \
  'http://127.0.0.1:9102/metrics'
~~~

Record:

~~~text
HTTP status:
Content-Type:
Content-Encoding:
Body protocol:
HELP/TYPE present?:
Last line ends with LF?:
Has login HTML or JSON error?:
~~~

If the body is OpenMetrics 1.0, check for `# EOF`. For Prometheus text 0.0.4, that marker **is not required**. If the body is protobuf binary, use the corresponding decoder instead of grepping sample lines.

### 15.3. Step B — Using promtool Lint and Extended

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Record warnings, exit code, and series per family. On naming warnings, decide whether to fix the convention or document a justified exception; never disable `--lint` globally for the entire project.

### 15.4. Step C — Checking Histogram Invariants

Given a snapshot:

~~~text
# HELP lab_request_duration_seconds Lab request duration histogram.
# TYPE lab_request_duration_seconds histogram
lab_request_duration_seconds_bucket{le="0.1"} 2
lab_request_duration_seconds_bucket{le="0.5"} 7
lab_request_duration_seconds_bucket{le="+Inf"} 10
lab_request_duration_seconds_sum 2.6
lab_request_duration_seconds_count 10
~~~

Checks:

1. `2 ≤ 7 ≤ 10`: buckets monotonic by threshold.
2. `+Inf=10` matches `_count=10`.
3. `_sum=2.6s` over 10 observations gives mean `0.26s`, consistent with the illustrative buckets.
4. In the next snapshot, `_count`/buckets must not decrease except on reset if this is a classic counter histogram.

If `service` labels vary across buckets and count, group each family by all labels excluding `le` before comparing.

### 15.5. Step D — Intentionally Creating a Semantically Broken Fixture

~~~text
# HELP lab_queue_depth_total Current queue depth.
# TYPE lab_queue_depth_total counter
lab_queue_depth_total 8
~~~

Later the number of waiting jobs drops to 3 while the process did not restart. This is a **type/meaning bug**: queue depth is a Gauge and can decrease, not a Counter. Parsing individual snapshots still PASSes; multi-timestamp tests and instrumentation verification are required.

### 15.6. Step E — Intentionally Creating a Duplicate Identity

~~~text
# TYPE lab_jobs_total counter
lab_jobs_total{queue="critical",result="ok"} 10
lab_jobs_total{result="ok",queue="critical"} 11
~~~

Both lines share the exact same metric name + label pairs; reordering labels does not create a new series. Tests must detect/reject duplicates; fix at the emitter/registry rather than reordering labels.

### 15.7. Step F — Verifying Staging Prometheus Scrape

If a lab Prometheus exists:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Queries:

~~~promql
up{job="lab-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="lab-exporter"}
~~~

~~~promql
lab_jobs_total
~~~

~~~promql
rate(lab_jobs_total[5m])
~~~

The job name is set by the lab, not a Prometheus default. `rate()` needs enough samples in the window; a single scrape can yield an empty result.

### 15.8. Step G — Changing Labels and Comparing Cardinality

Suppose you add `route` with three fixed route **templates**, avoiding raw paths. Compare `promtool --extended` and `prometheus_tsdb_head_series`/series creation trends if available. Check new metric labels, dashboard/rule grouping, and behavior while old/v2 versions coexist.

### 15.9. Lab Report

~~~text
Exporter version/client library:
Prometheus/promtool versions:
Endpoint / HTTP status / Content-Type:
Negotiated format and EOF:
Parser/lint result:
Expected/found metric families:
Counter/Gauge semantic tests:
Histogram buckets/count/sum:
Required/forbidden label keys:
Duplicate identities:
Cardinality/body/sample counts:
Staging Target health/lastError:
PromQL/rules verification:
PASS / FAIL / UNKNOWN:
~~~

The lab passes only with evidence across **format + labels/type + behavior**, not merely a screenshot of PromQL returning a number.

## 16. Runbook: Exporter Serves /metrics Yet Grafana Shows No Data

### 16.1. Collect Initial Evidence

When dashboards show no-data after a deploy, record:

- UTC time window of the incident.
- Exporter/Prometheus/Operator/client versions.
- Target `scrapeUrl` and job/instance labels.
- Raw exporter status/Content-Type and a redacted snippet of the body.
- `promtool check metrics` output/exit status.
- Prometheus Targets `health`/`lastError`.
- Raw `up`/`scrape_samples_scraped` and the business metric.
- Any changes to metric names, label schemas, histogram buckets, units, or relabeling.
- Impact on alerts/recording rules and other replicas.

### 16.2. Step 1 — Is There a Target to Scrape?

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

**Target missing:** prioritize debugging Service Discovery/ServiceMonitor/PodMonitor/target relabeling/permissions. Do not jump to blaming exporter format.

**Target present yet DOWN:** inspect `lastError`, protocol/status, limits. **Target UP:** proceed to checking business metrics, schemas, and relabeling.

### 16.3. Step 2 — Classify the Error Type

| Observation | Where to check |
|---|---|
| Connection refused | Exporter listener/port |
| Timeout | NetworkPolicy/timeout/scrape duration |
| 404 | `metrics_path` |
| 401/403 | Auth/TLS/permissions |
| Unsupported Content-Type | Response headers / `scrape_protocols` |
| Parse failure | HELP/TYPE/label escaping/sample lines |
| Duplicate samples | Identical name/labels post-serializer/relabel |
| Sample/label/body limit | Cardinality, config limits |
| Out-of-order timestamp | Explicit timestamps, multi-writer, clock |
| `up=1` yet missing metric | Metric relabel/schema/query/datasource |

Never raise `scrape_timeout` to cure a TYPE error, never turn on `honor_labels` to "fix" the parser, and never disable `sample_limit` immediately upon seeing a single failing target.

### 16.4. Step 3 — When Target Is UP Yet Metric Is Missing

Check:

1. Is the metric exported in a snapshot after the workload generates an event?
2. Is the metric lazily initialized so it stays absent before the first event?
3. Did `metric_relabel_configs` drop/rename it?
4. Did label `status` change to `status_code`?
5. Was the metric name altered by UTF-8 escaping/OTel translation?
6. Is the dashboard querying the wrong `job`/`instance`/namespace/tenant?
7. Is there a duplicate scrape/colliding identity?
8. Does `rate()`'s range have enough samples, or is the query too close to rollout time?
9. Is remote storage / Grafana datasource reading a different source than local Prometheus?

### 16.5. Step 4 — When Metric Exists Yet Values Are Wrong

Verify:

- Is the Counter cumulative and free of unexpected resets?
- Does the Gauge have the proper TYPE?
- Are units consistent (seconds/ms, bytes/KiB, ratio 0–1)?
- Are histogram `+Inf/_count`, buckets, and bounds correct?
- Are Summary percentiles being summed across replicas?
- Is data duplicated by `labeldrop` or two jobs scraping the same endpoint?
- Are recording rules correctly using `sum(rate(...))` instead of `rate(sum(...))` in reset scenarios?
- Are unbounded labels causing series churn and making queries look "empty" under old filters?

A synthetic workload with a known count verifies throughput far better than comparing two dashboards against each other.

### 16.6. Step 5 — Remediate at the Proper Layer

- Fix serializer/instrumentation in the exporter for grammar/type bugs.
- Fix Content-Type/Accept negotiation for protocol errors.
- Keep a verified rollback version of the exporter and client library ready.
- When schemas change unintentionally, use a migration contract instead of aliasing two copies and double counting.
- Curb unbounded label values before raising sample limits.
- Run multi-replica canaries and test alerting queries.
- Re-verify `promtool`, raw `/metrics`, Targets/`up`, and business metrics after fixing.

Never backfill uncollected samples manually; document data gaps and alert/SLO impact in the incident record.

### 16.7. Incident Report Template

~~~text
Incident ID / UTC:
Affected exporters and versions:
Content-Type/exposition format:
Promtool parse/lint:
Metric family/type/unit drift:
Labels before/after relabeling:
Target health/lastError:
Sample/cardinality/limit effect:
Counter/histogram semantic findings:
Business SLI/rule/dashboard impact:
Fix at source and rollback version:
Regression tests added:
Owner and next actions:
~~~

Do not close an incident merely on HTTP 200. Completion requires **valid metric contracts, sample freshness, and semantically sound downstream queries/rules**.

## 17. Real-World Diagnostic Scenarios and Commonly Missed Bugs

### 17.1. A — Exporter HTTP 200, Prometheus 3.x Reports Invalid Content-Type

**Symptom:** `curl` prints plenty of metric lines, yet Targets show `up=0` after upgrading Prometheus.

**Likely cause:** Proxy/exporter returns `Content-Type: application/octet-stream` or omits the header, whereas Prometheus 3.x requires a supported media type. A text linter fed via stdin sees only the body and still PASSes.

**Check:** GET response headers, `scrape_protocols`/fallback policy, Prometheus `lastError`. Fix the header in the exporter; only use reviewed fallbacks during transitional compatibility.

### 17.2. B — One Metric with Two Different TYPEs

~~~text
# TYPE jobs_total counter
# TYPE jobs_total gauge
jobs_total 5
~~~

**Symptom:** Parser/lint reports an error or collector registry fails.

**Likely cause:** Two modules share a metric name while registering different types, or text from multiple exporters is concatenated outside a standard registry.

**Fix:** Give the two quantities distinct names and unify the metric contract; do not merely delete one TYPE line while values still carry conflicting semantics.

### 17.3. C — Metric Disappears After Adding/Renaming a Label

Old version `requests_total{method,status}`, new version `requests_total{method,status_code}`. Target remains UP with normal sample count.

**Cause:** Dashboard/recording rule filtering `status` stops matching. This is a **label schema migration**, not a parser error.

**Fix:** Add contract tests, migrate queries/rules, and document owner and compatibility window.

### 17.4. D — Bogus Counter Resets Due to a Load Balancer

Prometheus scrapes through a Service/load balancer alternating between two Pods, each maintaining its own `requests_total`. If target labels do not distinguish the Pod, values can read `100,55,140,65` across scrapes.

**Cause:** One logical series has multiple writers; `rate()` interprets drops as resets.

**Fix:** Scrape per Pod/endpoint individually and retain `instance`/`pod` identity; aggregate rates in PromQL. Never put a load balancer in front of a Counter exporter as a single cumulative source without proper stateful aggregation.

### 17.5. E — Abnormal Histogram P95 After Deployment

Old release uses bounds `0.1,0.5,1`, new release uses `0.2,0.6,2`; both replicas coexist.

**Cause:** Classic histogram bucket schema drift; aggregation on `le` loses compatibility.

**Fix:** Pin bucket policies or migrate to native histograms when the stack supports them, comparing outputs/canary SLIs. Never drop `le` to manufacture a fake series.

### 17.6. F — `promtool` PASSes Yet `sample_limit` Marks Target DOWN

New exporter adds `request_id`, inflating a single scrape from 3,000 to 80,000 samples; `sample_limit` is 20,000.

**Cause:** Parser reads the payload cleanly, yet Prometheus rejects the scrape due to the limit. **Fix instrumentation/cardinality**, rather than merely raising the threshold.

### 17.7. G — Gauge Recorded as Counter Because of Suffix Name

Metric `worker_tasks_running_total` has TYPE Counter yet tracks active tasks, dropping 20→15 next scrape.

**Cause:** Confusing "current" count with "total events." Causes `rate()`/`increase()` to produce nonsense.

**Fix:** Use a Gauge like `worker_tasks_running`, and add `tasks_started_total`/`tasks_completed_total` if throughput is needed.

### 17.8. H — Duplicate Series in Exposition Despite Different Label Ordering

~~~text
jobs_total{queue="a",status="ok"} 100
jobs_total{status="ok",queue="a"} 102
~~~

Both lines share the same identity despite differing serialization order. **Fix:** consolidate under one metric registration source; test uniqueness using normalized label maps rather than literal string comparison.

### 17.9. I — Metric Omitted by Default at Zero Events

`http_5xx_total` is initialized lazily upon the first error, so in a healthy environment `/metrics` lacks any 5xx line.

**Not necessarily** an exporter format bug. Yet alerts/queries computing zero error rate need a clear data contract. With bounded labels, pre-initialize expected series or use a tested recording rule/absence policy. Avoid `or vector(0)` for every missing-data case because it can mask scrape outages.

### 17.10. J — One Instance Reports Duration in Milliseconds

One instance exports `request_duration_seconds_sum 1000` when the underlying value is ms; another exports `1.0`s.

**Cause:** Unit drift after SDK/translation changes; the parser cannot detect physical quantities. **Fix:** normalize at the source, align metric names/units, and verify latency SLIs.

### 17.11. K — Summary Medians of Two Pods Added Together

Team writes `sum(checkout_latency_seconds{quantile="0.5"})` and calls it fleet-wide P50.

**Cause:** Summary quantiles are per-stream estimates and non-additive. **Fix:** use histogram buckets/native histograms to aggregate quantiles; or compute mean via `sum(rate(_sum))/sum(rate(_count))` when appropriate, never calling the mean P50.

### 17.12. L — Exporter Emits Dotted Metric Name, Older Tool Errors

`http.server.duration` is valid under newer schemes on a stack supporting UTF-8/quoted names; older `promtool` or legacy backends may fail to understand it.

**Cause:** Validator/escaping mismatch, not necessarily faulty instrumentation. **Fix:** pin the version matrix, protocol/escaping scheme, test translation collisions and query contracts, without banning Unicode on every project automatically.

### 17.13. M — `NaN` Appears While Endpoint Stays UP

An error-ratio calculation at denominator=0 emits `NaN` in the exporter; grammar allows it.

**Cause:** Instrumentation/zero-denominator semantics, not a parser failure. **Fix:** emit primitive metrics (numerator/denominator) and handle no-data properly in recording rules/queries; never turn `NaN` into 0 arbitrarily.

### 17.14. N — Source Labels and Target Labels Share the Same Name

Exporter sends `job="prod"`; real Prometheus target is `job="staging"`. `honor_labels` and relabeling determine final series identity.

**Risk:** Spoofed metric labels or collisions if configuration lacks a trust boundary. **Fix:** compare raw vs ingested labels, enforce policies on exporter-controlled labels, and restrict edit access to scrape configs.

### 17.15. O — Critical Rule Loses Signal Because Metric Was Dropped

`metric_relabel_configs` drops `debug_.*` as designed, yet a new family named `debug_business_slo_total` gets dropped too.

**Cause:** Naming convention/regex filter collides with a business contract. **Fix:** inspect raw exposition → post-relabel samples → rules; include metric names in acceptance tests and review regexes.

### 17.16. Quick Troubleshooting Table

| Symptom | Issue category | Verification |
|---|---|---|
| Endpoint GET returns 200 yet scrape DOWN | Content-Type/body parser | Headers, `lastError` |
| Lint reports invalid HELP/TYPE | Metric family definition | Registry/source code |
| Label key appears twice | Malformed sample | Serializer/library |
| Two samples with same metric name + label set | Duplicate identity | Normalize label sets |
| `up=1`, business metric missing | Lazy init/relabel/schema drift | Raw vs ingested metric |
| `resets()` spikes post-rollout | Counter reset/multi-writer | Process start, target identity |
| Sample count jumps severalfold | Cardinality/duplicate scrape | `--extended`, target jobs |
| `_bucket +Inf` differs from `_count` | Invalid histogram | Group by non-`le` labels |
| v2 P95 skewed | Buckets/units/native migration | Schema diff/query |
| Parser PASSes, target DOWN | Scrape limit/body/timeouts | Config/`lastError` |
| Metric names change post UTF-8 escaping | Translation/collision | Accept/Content-Type/config |
| Grafana wrong on one cluster only | Labels/units/config drift | Per-instance snapshots |
| Frequent `NaN`/`+Inf` | Numerical semantics | Raw inputs/zero denominator |
| High TSDB churn, small snapshot | Dynamic labels over time | Trends/TSDB status |
| Query values doubled | Duplicate scrape/aggregation | Jobs/instances/series labels |

### 17.17. First Eight Questions When On-Call

1. Is the target discovered and scraped?
2. Does the HTTP response have a valid `Content-Type`/protocol?
3. What parse/lint output does `promtool check metrics` report?
4. Which families changed type, unit, HELP, or label keys?
5. Is the issue on one replica or all instances?
6. Did series/sample counts exceed limits/cardinality baselines?
7. How does raw exporter output differ from TSDB post-relabeling?
8. How are recording/alerting rules and Grafana impacted?

Record **UNKNOWN** when evidence is missing; never conclude "all good" just because an exporter body returns text lines containing numbers.

## 18. Exercises with Answers

### Exercise A — HTTP 200 Yet Content-Type Is HTML

Exporter returns `HTTP 200` with `Content-Type: text/html` and a body containing Prometheus text metric lines. After upgrading to Prometheus 3.x, the target is DOWN. Does body parser/lint PASS mean the endpoint is valid?

**Answer:** No. `Content-Type` must match the wire protocol. Prometheus 3.x requires a valid media type header; check headers/`lastError` and fix the exporter/proxy. `promtool` reading body via stdin does not check headers.

### Exercise B — Missing Trailing LF

A Prometheus text 0.0.4 payload has one sample with valid numbers/labels, yet the final byte is not LF. Is it spec-compliant?

**Answer:** No. Prometheus text format requires the last line to end with `\n`. Test the serializer's raw bytes/output rather than relying on terminal rendering.

### Exercise C — OpenMetrics Missing EOF

Exporter returns `application/openmetrics-text;version=1.0.0` without `# EOF` at the end. Conclusion?

**Answer:** Invalid OpenMetrics text 1.0. This is a format/protocol error, unlike Prometheus text 0.0.4 which does not require that marker.

### Exercise D — TYPE After Sample

~~~text
jobs_total 10
# TYPE jobs_total counter
~~~

Is this valid 0.0.4 format?

**Answer:** No. `TYPE` must appear **before the first sample** of that family.

### Exercise E — Two HELP Lines

~~~text
# HELP jobs_total Completed jobs.
# HELP jobs_total Jobs in last 5 minutes.
# TYPE jobs_total counter
jobs_total 10
~~~

What is wrong?

**Answer:** A family may have only one HELP in the same exposition. The two descriptions also conflict on cumulative vs 5-minute window; fix the metric contract and serializer.

### Exercise F — Duplicate Series Despite Different Label Ordering

~~~text
jobs_total{queue="a",result="ok"} 10
jobs_total{result="ok",queue="a"} 20
~~~

How many time series identities exist?

**Answer:** **One**. Label pair order does not create a new identity; these two lines are a duplicate sample identity and must not coexist in a single scrape.

### Exercise G — Duplicate Label Keys

A sample has `{method="GET",method="POST"}`. Should you take GET or POST?

**Answer:** Do not pick either value. This is invalid/ambiguous label encoding; fix the exporter so each key appears exactly once.

### Exercise H — Explicit Timestamp Using Seconds?

An exporter emits timestamp `1735689600` assuming Unix seconds. In Prometheus text 0.0.4, what unit do timestamps require?

**Answer:** **Milliseconds**. Using seconds places samples at the wrong time; unless specifically required, letting Prometheus assign the scrape timestamp is simpler and safer.

### Exercise I — Is NaN a Parser Error?

~~~text
temperature_celsius NaN
~~~

Does `promtool` always report invalid syntax whenever `NaN` appears?

**Answer:** No. `NaN` is a valid float value in text format. It may reflect an instrumentation/semantic issue requiring root-cause review and missing-data policy.

### Exercise J — Dotted UTF-8 Name

An exporter in a Prometheus v3 stack uses `http.server.duration` with a proper escaping scheme. Can you claim this name is always invalid because legacy regex forbids dots?

**Answer:** No. Modern Prometheus supports UTF-8/quoted names/escaping schemes; check negotiation/versions/validators accordingly. On older backends or legacy policies, names may need escaping/translation.

### Exercise K — Tool to Check `/metrics`

Select the right command to lint body text saved in `metrics.prom`:

~~~bash
cat metrics.prom | promtool check metrics
~~~

Does it check recording rule syntax?

**Answer:** It lints/parses metric exposition via stdin; recording/alerting rule files use `promtool check rules`, and unit testing uses `promtool test rules`.

### Exercise L — What Does `--extended` Measure?

`promtool check metrics --extended` runs on one exporter snapshot. Does it accurately measure total unique series created over a 30-day retention?

**Answer:** No. It analyzes cardinality for that payload at that instant; long-term TSDB churn, all targets, and relabeling can differ.

### Exercise M — Parser PASSes, `sample_limit` Fails

An exporter has 60,000 valid samples after metric relabeling, while `sample_limit=20000`. Does the scrape succeed because grammar is valid?

**Answer:** No. Exceeding `sample_limit` causes the entire scrape to fail per config. Reduce cardinality/samples or capacity-plan before changing the limit.

### Exercise N — `up=1` While Metric Is Dropped

`metric_relabel_configs` drops `api_debug_.*`. Raw exporter has `api_debug_total`, TSDB does not; `up=1`. Is this a parser error?

**Answer:** No. Metric relabeling drops happen after the scrape parser and before ingestion; `up` is generated by Prometheus itself. Check raw vs post-relabel sample counters and loaded config.

### Exercise O — Queue Depth Drops

`queue_depth_total` TYPE Counter goes 20→15 without a process restart. What is this?

**Answer:** Semantic/type bug. Queue depth is a Gauge, never a Counter `_total`. Individual snapshots can still pass parsing.

### Exercise P — Counter Drops After Process Restart

`requests_total` drops from 200 to 8, while `process_start_time_seconds` shows the process just restarted. Is the exporter definitely broken?

**Answer:** No. Counter resets on process restart are normal. Distinguish legitimate resets from disguised deltas, load-balancer multi-writers, or lost state.

### Exercise Q — Histogram Monotonicity

A histogram has `le="0.1":8`, `le="0.5":3`, `le="+Inf":10`. Is this valid?

**Answer:** No. Classic histogram buckets are cumulative by threshold, so `b_0.1 ≤ b_0.5 ≤ b_+Inf`. This violates `8 ≤ 3`.

### Exercise R — Histogram `+Inf`/Count

A histogram has `_bucket{le="+Inf"} 12` and `_count 13` for the same label group. Is this acceptable?

**Answer:** Not under the classic histogram contract; the `+Inf` bucket must equal `_count`.

### Exercise S — Summary Quantile Aggregation

Two replicas report summary P50s of 0.2s and 0.4s. Is `sum(P50)=0.6s` the system-wide P50?

**Answer:** No. Summary quantiles are not additive across instances. Use histograms/mergeable distributions for aggregated quantiles, or compute the mean from count/sum if the mean is desired.

### Exercise T — Is a Missing Label a Format Error?

One sample is `requests_total{method="GET"}`, another is `requests_total{method="POST",region="apac"}`. Must the parser fail because label keys are non-uniform?

**Answer:** Not necessarily. These can be two valid series with different label sets. However, if the contract requires `region` on every series, semantic/schema tests must FAIL.

### Exercise U — Schema Drift

Version A uses `status`, Version B uses `status_code` for the same `requests_total`. If both scrape UP, should the production SLI PASS right away?

**Answer:** Not yet. Queries/rules using `status` can miss Version B. Verify contract/mixed-version migration and query compatibility.

### Exercise V — Unit Mismatch

Replica A emits `http_latency_seconds=0.25`; B emits `http_latency_seconds=250` while actually measuring milliseconds. Is the data valid if the parser PASSes?

**Answer:** No. The same family must share the same quantity/unit; B must convert 250ms to 0.25s or use a consistent metric name/translation.

### Exercise W — Cardinality Growth

A metric has 4 methods, 5 status classes, and 20 pods (all combinations real). How many series? If adding 1,000 users as a new label, what is the upper bound?

**Answer:** `4×5×20=400` series; adding 1,000 users yields an upper bound of `400,000` series for a single family. Never use user IDs as metric labels; move them to logs/traces.

### Exercise X — Choosing Remediation Order When `up=0`

After rollout, a target is DOWN with `lastError` pointing to invalid Content-Type. One person wants to raise `scrape_timeout`, another wants to change `rate()` to `sum_over_time()`. Reasonable next step?

**Answer:** Inspect response headers/body and fix the **protocol/exposition mismatch**, run parser/`promtool`, and verify target UP; there is no evidence of timeouts or wrong temporality justifying changing timeouts/PromQL. Once scraping succeeds, still verify labels/types/semantics/SLIs.

## 19. Production Checklist: Validating Format, Labels, and Metric Types

### 19.1. HTTP and Exposition Protocol

- [ ] Exporter `/metrics` returns valid HTTP status, not HTML/JSON errors or login redirects.
- [ ] Actual `Content-Type` matches emitted format and Prometheus version/scrape protocol negotiation.
- [ ] Prometheus text `0.0.4` uses UTF-8 and proper trailing LF/EOF rules.
- [ ] OpenMetrics text `1.0` sends `application/openmetrics-text` and ends with `# EOF`.
- [ ] If using protobuf, parser/testers understand wire schema; never pipe bytes into text linters.
- [ ] `Accept`/`Content-Type`, `scrape_protocols`, and preferences verified against real targets.
- [ ] UTF-8 metric/label names use matching escaping schemes/versions.
- [ ] No name collisions occur after UTF-8 escaping/OTel translation.
- [ ] Timeouts, TLS/auth, body size, and gzip/encoding verified.
- [ ] Do not rely solely on a laptop `curl` if the Prometheus Pod has different network/auth rules.

### 19.2. Parsing and Metadata

- [ ] Every metric family has appropriate name, HELP, and TYPE when required by instrumentation contract.
- [ ] `# HELP` and `# TYPE` are never duplicated within one family.
- [ ] `# TYPE` appears before the family's samples.
- [ ] Lines of one family are not improperly interleaved.
- [ ] Label values properly escape `"`, `\`, and newlines.
- [ ] No duplicate label keys within a single sample.
- [ ] No duplicate metric name + normalized label pairs within a single scrape.
- [ ] Sample values are valid floats; `NaN/±Inf` reviewed for meaning.
- [ ] Explicit sample timestamps, if used, match unit/epoch/ingestion policy.
- [ ] No credentials/PII leaked via HELP/labels/timestamps or debug fixtures.
- [ ] `promtool check metrics` runs with a compatible version and output is saved in CI.
- [ ] Parser/lint warnings are not suppressed with `--lint=none` without justification.

### 19.3. Metric Types and Semantic Contracts

- [ ] Counters use cumulative data, `_total` suffix, and matching TYPE per chosen conventions.
- [ ] Counters only decrease on valid resets; verified across snapshots/instances.
- [ ] Gauges are never instrumented as Counters if the quantity can decrease.
- [ ] A metric family represents **one quantity and unit** across all replicas/versions.
- [ ] `_seconds`, `_bytes`, `_ratio` verified against actual source values.
- [ ] Required, optional, and forbidden labels declared in a versioned contract.
- [ ] Do not mix `status` vs `status_code`, or `route` vs raw `path` outside migrations.
- [ ] Target-identifying labels `job`/`instance`/`pod` are never dropped causing multi-writer collisions.
- [ ] `honor_labels` and target/metric relabeling reviewed for untrusted sources.
- [ ] Lazy-initialized metrics have event-generating tests or an absence policy.
- [ ] Metric name/label schema changes checked against dashboards and recording/alerting rules.
- [ ] Never treat `up=1` as sole proof of business metric correctness.

### 19.4. Histograms, Summaries, and Native Histograms

- [ ] Classic histograms include `_bucket`, `_sum`, `_count` per contract.
- [ ] `le="+Inf"` exists in every label group of a classic histogram.
- [ ] `+Inf` value equals `_count` for the same label group.
- [ ] Bucket values do not decrease as upper bound `le` increases.
- [ ] Bucket/count series increase over time except for valid resets.
- [ ] Histogram bounds/units consistent across versions/replicas, or migration evidenced.
- [ ] `histogram_quantile()` uses the matching classic/native query representation.
- [ ] Summary quantile labels lie within `[0,1]` and are never summed across instances.
- [ ] Summary `_sum/_count` semantics valid, noting negative observations when taking `rate` of sum.
- [ ] Native histograms have backend-compatible schema/count/sum/zero buckets.
- [ ] Do not run checks looking only for `_bucket{le}` and conclude native histograms are missing.
- [ ] OTel delta/cumulative temporality converted and queried accurately.

### 19.5. Cardinality and Scrape Limits

- [ ] Per-family series baseline captured from `promtool check metrics --extended`.
- [ ] Budgets defined for sample count, response body size, target count, label count, and lengths.
- [ ] No dynamic `request_id`/`email`/`raw_path`/`session_id` in labels.
- [ ] Per-user/per-request label values routed to logs/traces instead.
- [ ] `sample_limit` and label limits evaluated **post metric relabeling**.
- [ ] When limits trigger, inspect instrumentation root causes before raising thresholds.
- [ ] `body_size_limit`, `target_limit`, and discovery topology reviewed.
- [ ] TSDB head series, churn, and storage cost measured over time.
- [ ] Post-rollout series growth has an owner and valid explanation.
- [ ] Never drop source-identifying labels causing pre-TSDB collisions.

### 19.6. CI, Canary, and Runtime Verification

- [ ] Good/bad fixtures cover parsing, duplicate TYPE/labels, histograms, and unit drift.
- [ ] Contract tests beyond `promtool` cover semantics/multi-snapshots.
- [ ] CI runs `promtool check metrics` capturing stderr/stdout/exit status per policy.
- [ ] Separate HTTP Content-Type tests exist because stdin `promtool` does not see headers.
- [ ] Rule unit tests and `promtool check rules` run whenever metric names/labels change.
- [ ] Canary/mixed-release tests cover all concurrently deployed versions.
- [ ] Prometheus Targets API checked for health/`lastError`/discovered/active labels.
- [ ] `up`, `scrape_samples_scraped`, and `scrape_samples_post_metric_relabeling` reconciled.
- [ ] Raw exporter payload compared with final TSDB series post-relabeling.
- [ ] PromQL rates/SLIs/histogram quantiles match a known workload.
- [ ] Grafana datasources, alerts, and recording rules verified before full rollout.
- [ ] Rollback plan exists and data gaps are recorded if scrapes were lost.
- [ ] Never mark `PASS` for unverified layers; record `UNKNOWN`.
- [ ] Raw metric artifacts/logs redacted, retention-bounded, and access-controlled.

### 19.7. Quick Decision Table

| If you observe… | What to do first? |
|---|---|
| HTTP 200 yet target DOWN | Check Content-Type, body parse, `lastError` |
| Promtool reports TYPE/HELP error | Fix exporter registry/serializer |
| Promtool PASSes yet Counter drops | Compare multiple snapshots and process restarts |
| Promtool PASSes yet `sample_limit` exceeded | Trim unbounded labels/samples and capacity-plan |
| `up=1` yet metric missing | Check metric relabeling, lazy init, label/name drift |
| Abnormal Histogram P95 | Test buckets/`+Inf`/count/units/schema and queries |
| Wrong summed Summary P50 | Never sum quantiles; switch to histogram |
| Two versions share metric name with differing TYPE/unit | Versioned metric contract/migration |
| High TSDB churn, small single snapshot | Test labels over time, not just `--extended` |
| Broken dashboards after UTF-8/OTel migration | Check escaped names/translation/collisions and queries |

**Summary:** Validating metrics properly requires progressing from **wire response → parser/lint → family type/unit/label contract → multiple snapshots → relabeling/limits/TSDB → PromQL/rules**. `promtool check metrics` is highly useful yet does not replace semantic testing; `up=1` confirms partial scrape success rather than contract compliance; naming conventions do not automatically fix histograms, Counters, or cardinality. An exporter change should only reach production when these layers have clear evidence.

## Official References

1. [Prometheus — Exposition formats: text 0.0.4, OpenMetrics, protobuf, and Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
2. [Prometheus — Command-line promtool: check metrics, lint, extended cardinality](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
3. [Prometheus — UTF-8 metric and label escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
4. [Prometheus — Content negotiation of scrape protocols](https://prometheus.io/docs/instrumenting/content_negotiation/)
5. [Prometheus — Metric and label naming, units, and cardinality](https://prometheus.io/docs/practices/naming/)
6. [Prometheus — Metric types: Counter, Gauge, Histogram, Summary, native Histogram](https://prometheus.io/docs/concepts/metric_types/)
7. [Prometheus — Data model: series identity and label semantics](https://prometheus.io/docs/concepts/data_model/)
8. [Prometheus — Histograms and summaries: aggregation, count/sum, and quantiles](https://prometheus.io/docs/practices/histograms/)
9. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
10. [Prometheus — Writing Exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)
11. [Prometheus — Writing Client Libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/)
12. [Prometheus — Configuration: scrape_protocols, relabeling, sample/body/label limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
13. [Prometheus — HTTP API: targets, series, query, and status](https://prometheus.io/docs/prometheus/latest/querying/api/)
14. [Prometheus — PromQL functions: rate, resets, changes, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
15. [Prometheus — Querying basics: selectors, lookback, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
16. [Prometheus — Query operators: aggregation and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
17. [Prometheus — Storage: TSDB series/churn and retention](https://prometheus.io/docs/prometheus/latest/storage/)
18. [Prometheus — Unit testing recording and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
19. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
20. [Prometheus — Prometheus command-line flags and scrape features](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
21. [Prometheus — Using Prometheus as an OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)

**Version Note:** This lesson is based on current Prometheus, OpenMetrics, and tooling documentation reviewed on 2026-12-06. Prometheus 3.x changes `Content-Type` requirements and supports UTF-8/escaping schemes and protobuf/native histograms per version/config; `promtool` lint flags and parser scope vary by release. Before applying, verify **Prometheus version, `promtool --help`, client library, negotiated `Content-Type`, loaded scrape config, parser/runtime diagnostics, and your team's metric contracts**. Endpoints, metrics, and commands in this lesson are illustrative lab data; no changes or test operations were executed on a production Prometheus system when authoring this lesson.
