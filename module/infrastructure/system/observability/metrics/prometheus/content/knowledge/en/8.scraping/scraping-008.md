# Sample, Label, and Response Size Limits and Exceeding-Limit Behavior

In Prometheus, a single target can return thousands of metric samples on each call to the **/metrics** endpoint. If an exporter suddenly emits millions of series, adds per-user labels, or returns an oversized response, scraping can exhaust RAM/CPU, network bandwidth, WAL/TSDB disk space, and disrupt observability. Prometheus provides **scrape-level limits** to reject inputs exceeding thresholds, helping reduce risk before data is stored.

This lesson belongs to the **Scraping** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It situates these limits within the **service discovery → relabeling → scrape → sample processing → TSDB → PromQL/Grafana and alerting** pipeline, and explains why overly tight limits can cause dashboards to lose data right when systems fail.

The focus is on four configuration groups:

- **sample_limit**: caps accepted samples from **one target in one scrape**, after metric relabeling.
- **label_limit**: caps the number of labels on each sample after metric relabeling.
- **label_name_length_limit** and **label_value_length_limit**: cap label name/value lengths after metric relabeling.
- **body_size_limit**: caps the **uncompressed response body** size from a scrape endpoint.

**Core principle:** exceeding any of these limits fails **the entire corresponding scrape** according to each option's semantics—it does not merely trim "excess" samples and store the rest. Limits are **guardrails** to reject misbehaving scrapes; they do not fix poorly designed labels or guarantee long-term low cardinality.

## 1. What Steps Does a Scrape Pass Through?

~~~mermaid
flowchart TD
  D["Service discovery / static targets"] --> TR["Target relabeling"]
  TR --> R["HTTP GET /metrics per scrape interval"]
  R --> T{"Timeout / HTTP / body_size_limit"}
  T -->|"Error"| F["Scrape failed: up=0"]
  T -->|"Pass"| P["Parse metrics / validate format"]
  P --> MR["Attach target labels and metric_relabel_configs"]
  MR --> C{"Sample / label count / label length limits"}
  C -->|"Exceeded"| F
  C -->|"Pass"| OK["Ingest valid samples into local TSDB"]
  OK --> U["Scrape succeeded: up=1"]
  F --> S["Diagnose scrape; do not ingest partial samples from failed run"]
  U --> Q["PromQL, recording/alerting rules, Grafana"]
~~~

The diagram shows the **logical flow**, not internal source code details. Key ordering points:

1. **Discovery and target relabeling** decide which endpoints to scrape and attach target labels like **job**, **instance**, and **namespace**. If a target is dropped here, it **is not scraped**.
2. **The HTTP request** runs with its configured **scrape_timeout**, protocol, and path. A response larger than **body_size_limit** can be rejected **before metric relabeling has a chance to drop samples**.
3. Prometheus reads/parses the payload and merges target labels with metric labels per scrape rules, including collision handling.
4. **metric_relabel_configs** can keep, drop, or rewrite samples before ingestion.
5. **sample_limit**, **label_limit**, **label_name_length_limit**, and **label_value_length_limit** are evaluated against data after metric relabeling. If any limit is exceeded, **the scrape is marked failed**.
6. On success, eligible samples are written to the local TSDB and Prometheus emits **up=1**. On failure, **up=0** surfaces the problem.
7. From ingested data, PromQL, recording rules, alerting rules, and Grafana execute queries.

**Note:** how parsers and self-metrics update on scrape failure has version-dependent details. Do not deduce stored sample counts solely from a **scrape_samples_scraped** value without checking **up**, error details, and existing series.

### 1.1. A "Sample" Differs from a "Time Series"

Given these lines:

~~~text
http_requests_total{route="/checkout",method="GET"} 120
http_requests_total{route="/checkout",method="POST"} 30
http_requests_total{route="/cart",method="GET"} 50
~~~

Each line is one sample in that scrape; all three have distinct label sets, so they are **three time series**. The next scrape will produce **three new samples** for **those same three time series**.

- **sample_limit** caps **samples per scrape for a single target**, not a quota of 3 series for the whole day.
- **label_limit** caps the number of labels **on a single sample**, not total distinct label names across the job.
- **body_size_limit** measures **bytes of the response payload**, not series or sample counts.
- **Cardinality** is the number of distinct series; it also depends on target counts, dynamic labels, metric types, histogram buckets, and series churn.

For example, two targets each emitting 8,000 samples/scrape under **sample_limit=10,000** will **both pass** because the limit applies per target per scrape, even though the job yields roughly 16,000 samples per cycle. Conversely, one target emitting 10,001 samples after metric relabeling **exceeds the limit** and that scrape fails.

### 1.2. Why Limits Are Needed and What They Cannot Replace

| Risk | How a limit helps | What you still must do |
|---|---|---|
| Exporter emits too many metrics | **sample_limit** blocks scrapes exceeding the cap | Fix instrumentation, shard exporters, reduce labels/buckets |
| A sample has too many labels | **label_limit** blocks abnormal inputs | Standardize schema and drop unnecessary dimensions at the source |
| Label name or value is too long | Length limits reject oversized scrapes | Never put raw URLs, error messages, or PII in labels |
| `/metrics` payload is too large | **body_size_limit** blocks oversized responses | Trim metrics at source, protect exporters/network |
| Scrape runs too long | **scrape_timeout** prevents indefinite waiting | Optimize endpoint, network, interval, workload |
| Too many targets discovered | **target_limit** bounds targets in a job | Configure discovery and target relabeling accurately |

Sample and response limits do not automatically enforce a total RAM/series cap across Prometheus. Every target can stay under **sample_limit**, yet scraping thousands of targets can still push total TSDB series past infrastructure capacity.

## 2. Configuring Limits on a Scrape Job

Example Prometheus configuration file:

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scheme: http
    scrape_interval: 15s
    scrape_timeout: 8s

    # Illustrative values only for an environment with measured baselines.
    sample_limit: 10000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 2048
    body_size_limit: 8MB

    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: production
~~~

**This is not a universal recommended configuration.** Numbers like 10,000, 30, 128, 2048, and 8MB are chosen **for illustration and testing**, not as Prometheus defaults. Sizing must be grounded in actual measurements, reasonable growth headroom, and available system capacity.

These options are normally set per job under **scrape_configs**; whether global or hierarchical defaults are supported depends on your Prometheus version—verify against the docs for the running release. Do not assume a setting inside one job limits any other job.

For the limit fields described here, **0 typically means unlimited for that specific field**, not rejecting all samples. Do not leave **0** unconsciously and assume Prometheus is protecting itself from runaway exporters.

### 2.1. Behavior Table for Each Field

| Setting | Unit / scope | Semantics when exceeded | Processing stage |
|---|---|---|---|
| **sample_limit** | Samples/target/scrape | Entire scrape fails if post-relabel samples exceed cap | After metric relabeling |
| **label_limit** | Labels on a single sample | Entire scrape fails if any sample has more labels than limit | After metric relabeling |
| **label_name_length_limit** | Bytes in a label name | Entire scrape fails if any label name is too long | After metric relabeling |
| **label_value_length_limit** | Bytes in a label value | Entire scrape fails if any label value is too long | After metric relabeling |
| **body_size_limit** | Uncompressed HTTP body size | Entire scrape fails if body exceeds limit | Response read path |
| **scrape_timeout** | Max time allowed for a scrape | Scrape fails on timeout | HTTP and scrape handling |
| **target_limit** | Targets in scrape job after target relabeling | Affected targets fail to scrape cleanly when job limit exceeded | Discovery / target relabeling |

**A measurement equal to the limit is valid**; "exceeding" happens when the measured value is **strictly greater than** the limit, not equal. To avoid surprises at the threshold, alert below the limit and leave headroom rather than operating right at the ceiling.

### 2.2. Distinguishing Timeout from Size Limits

**scrape_timeout: 8s** requires the scrape to finish within 8 seconds and must not exceed the applicable `scrape_interval`. A tiny response that is too slow still fails with timeout. A fast response with a 12MB body fails **body_size_limit: 8MB**. A 100KB body can fail **sample_limit** if it packs too many short sample lines.

One threshold cannot substitute for the others.

## 3. `sample_limit`: Sample Cap After Metric Relabeling

**sample_limit** caps samples for **one scrape of one target** after metric relabeling. Its purpose is preventing an exporter from suddenly flooding the TSDB with samples.

Example:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

If the endpoint returns and post-relabel count is:

- **4,900 samples:** limit is not exceeded.
- **5,000 samples:** at the ceiling, not exceeded.
- **5,001 samples:** exceeded; **the entire scrape fails**.
- **10,000 samples, of which metric relabeling drops exactly 6,000**, leaving **4,000 samples:** `sample_limit` itself is not exceeded.

A target whose sample count fluctuates with request volume or sub-instances needs reasonable **headroom**. Setting a cap of 5,000 when the baseline is already 4,950 can easily turn a harmless rollout into **up=0**.

### 3.1. Not a Truncation Filter

A common misconception:

> "If an exporter returns 5,001 samples with sample_limit=5,000, Prometheus stores the first 5,000 samples and drops the last 1."

**False.** When exceeded, the scrape is marked **completely failed**—there is no policy of keeping "the first 5,000 samples" as a valid dataset.

This matters for dashboards and alerting: if Prometheus silently stored a partial slice, Counter totals and Histogram semantics could break. Failing the whole scrape alerts operators that data from that collection attempt is **unreliable**.

### 3.2. Metric Relabeling Runs Before `sample_limit`

Example dropping unnecessary debug metrics:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout-1:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_experimental_.*'
        action: drop
~~~

Suppose the exporter emits 7,000 samples/scrape, including **3,000 samples** under **debug_experimental_***. After metric relabeling only **4,000 samples** remain; the 5,000 limit is not exceeded.

**However:** the exporter still had to generate and transfer 7,000 samples over HTTP, and Prometheus still had to read and parse the payload before dropping them. A cleaner approach, when debug metrics carry no value, is **not emitting them in the application/exporter at all**.

If a drop filter removes metrics used by dashboards or rules, those queries will lose data. Document the use cases before dropping metrics.

### 3.3. Relation to Self-Generated Scrape Metrics

A Prometheus scrape typically produces self-generated status series such as **up**, **scrape_duration_seconds**, **scrape_samples_scraped**, **scrape_samples_post_metric_relabeling**, and others depending on version.

Scrape status metrics are created by Prometheus and are not filtered the same way as exporter-emitted metrics. When comparing an exporter's sample count against **sample_limit**, do not mechanically add Prometheus's own scrape status series as though they were exposition lines from the exporter. Check actual counts from Prometheus and verify against your exact version.

## 4. `label_limit`: Capping Labels on a Single Sample

A time series is identified by metric name and label pairs. Limiting labels per **sample** helps catch exporters emitting overly wide or dynamically expanding label sets.

Example:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_limit: 20
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

A metric with **route**, **method**, **status_class**, **team**, and **environment** can be completely reasonable. Yet if an exporter copies dozens of HTTP headers or deployment metadata into labels on **every request**, total labels per sample can cross 20.

When **any single sample** exceeds the label limit after metric relabeling, **the entire scrape fails**, not just that sample. Remember to count labels after combining application labels, target labels, and relabeling; **job**, **instance**, or retained discovery labels also count toward the series label total.

### 4.1. Many Labels vs. High-Cardinality Labels

Two distinct risks:

**Scenario A — too many labels on a sample:**

~~~text
service_metric{
  method="GET",
  route="/checkout",
  status="200",
  region="vn",
  team="payments",
  label_6="x",
  ...
  label_31="x"
} 1
~~~

With **label_limit: 20**, such a sample will fail the scrape.

**Scenario B — few labels, unbounded values:**

~~~text
http_requests_total{route="/checkout",request_id="rq-1000001"} 1
http_requests_total{route="/checkout",request_id="rq-1000002"} 1
...
~~~

Only **two labels** appear here, so **label_limit: 20** does nothing to stop millions of time series created by distinct **request_id** values. That is a **cardinality** risk requiring fixes to instrumentation, series budgets, and infrastructure protections. **label_limit is not a cardinality limit**.

### 4.2. Should You Use `labeldrop` as a Fix?

You might see a config like:

~~~yaml
metric_relabel_configs:
  - regex: 'trace_id|request_id'
    action: labeldrop
~~~

Because metric relabeling runs before label limits are checked, dropping labels reduces the label count on samples. **However, do not treat this as a default solution.**

If samples originally differed **only by `request_id`**, dropping that label collapses them into **the exact same time series within the same scrape**. That can trigger duplicate sample errors, data loss, or broken Counter semantics. The best fix is **never emitting `request_id` from the application**. In an emergency, dropping **the entire unsafe metric family** is usually cleaner and safer than arbitrarily stripping labels.

## 5. `label_name_length_limit` and `label_value_length_limit`

These two limits constrain **the length of a label**, distinct from **label_limit**, which constrains **the number of labels**.

### 5.1. Label Name Length Limit

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_name_length_limit: 128
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Normal label names like **method**, **route**, and **status_class** are very short. Yet an exporter generating label names from abnormally long metadata strings can breach a 128-byte limit.

Label names must also obey Prometheus syntax rules; a label name with invalid syntax fails parsing/validation even if it sits well below the length cap.

### 5.2. Label Value Length Limit

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_value_length_limit: 2048
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Label values should stay short and stable, like **route="/checkout"** or **status_class="2xx"**. Values likely to breach limits include:

- Full URLs with query strings containing request data;
- Multi-line exception messages or stack traces;
- Large JSON strings stuffed into a label;
- Tokens, headers, or payloads mistakenly attached as labels.

**Never put secrets or personal data into labels.** While a 2048-byte cap catches oversized values, it **does not protect** sensitive strings shorter than the limit, nor does it stop a label with millions of short unique values.

### 5.3. Length Is Measured in Bytes, Not Visual Characters

Label name and value length limits are enforced in **bytes**. In UTF-8, accented characters or emojis take multiple bytes. For example:

~~~text
"checkout"          : 8 ASCII bytes
"môi_trường"        : more bytes than visible characters
"🚀"                : multiple bytes for a single emoji character
~~~

Do not count visible UI characters to assume a payload fits under a byte cap. With Unicode data, test against actual UTF-8 byte lengths.

### 5.4. Processing Order and Label Rewriting Risks

Length limits are checked **after metric relabeling**. A valid rule can map dynamic inputs into bounded classification codes. Still, if a relabel rule collapses multiple distinct values onto the same label value, verify it does not cause samples to **collide on identical label sets** or distort semantics.

Avoid mechanically truncating label values (such as taking the first 128 characters) to "fix" limits: truncation can cause collisions and mislead operators with incomplete strings.

## 6. `body_size_limit`: Response Size Independent of Sample Count

**body_size_limit** caps the **uncompressed response body size** Prometheus accepts during a scrape.

~~~yaml
scrape_configs:
  - job_name: checkout-api
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

A payload with just **500 samples** can still exceed 8MB if labels, HELP text, or unusual values are huge. Conversely, thousands of compact samples can stay well below 8MB. Thus **body_size_limit** and **sample_limit** protect different dimensions.

### 6.1. Why Measure Size After Decompression?

An exporter can return compressed HTTP responses when supported by the client. A small compressed response on the wire can expand into a huge uncompressed payload. **body_size_limit** caps the **uncompressed** body size, protecting against responses that expand excessively upon decompression.

Illustrative example:

| Payload | Compressed HTTP size | Uncompressed body | `body_size_limit=8MB` |
|---|---:|---:|---|
| X | 0.2MB | 2MB | Within limit |
| Y | 0.7MB | 9MB | **Exceeded, scrape fails** |
| Z | 9MB uncompressed | 9MB | **Exceeded, scrape fails** |

This limit is not equivalent to an HTTP reverse proxy cap or network bandwidth quota. Even when a scrape fails `body_size_limit`, the endpoint/exporter may still have spent resources generating the payload before Prometheus rejected it.

### 6.2. Why Can `metric_relabel_configs` Not Rescue an Oversized Body?

Suppose an exporter returns 12MB, of which 9MB are debug metrics intended to be dropped via:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
~~~

With **body_size_limit: 8MB**, the response can be rejected **while reading the response**, before samples ever reach relabeling or TSDB ingestion. You cannot rely on drop rules to shrink an **already-transmitted HTTP body**.

The fix is trimming data at the exporter, splitting endpoints sensibly, fixing instrumentation generating useless output, or raising the limit only after measuring and provisioning adequate resources. Raising `body_size_limit` does not address cardinality driven by dynamic labels.

### 6.3. Do Not Confuse with `scrape_timeout` or `sample_limit`

| Symptom | Likely cause |
|---|---|
| Endpoint returns 15MB, modest sample count | Likely exceeded `body_size_limit` |
| Endpoint returns 200KB but 100,000 tiny samples | Likely exceeded `sample_limit` |
| Endpoint returns 200KB, 500 samples yet HTTP takes 20s | Likely exceeded `scrape_timeout` |
| Endpoint returns 50KB yet one sample has 40 labels | Likely exceeded `label_limit` |
| Endpoint returns 50KB with a 10,000-byte label value | Likely exceeded `label_value_length_limit` |

Multiple issues can occur simultaneously. When diagnosing, inspect **the scrape error reported by Prometheus** and real measurements rather than guessing a single cause from **up=0**.

## 7. What Happens to Prometheus and Data When a Limit Is Exceeded?

### 7.1. `up=0` Does Not Automatically Mean the Application Is Dead

Prometheus generates the **up** metric for each scraped target:

- **up=1:** the most recent scrape succeeded.
- **up=0:** the most recent scrape failed. Causes include network errors, HTTP errors, timeouts, invalid payloads, or **exceeded limits**.
- **Missing `up`:** the target may have been dropped by discovery/relabeling, not yet scraped, or the query source has an issue.

A **/metrics** endpoint can return **HTTP 200 OK** while Prometheus records **up=0** because the response body was too large or post-relabel samples/labels exceeded limits. So never jump from **up=0** straight to concluding the application stopped serving traffic.

### 7.2. What Does "Entire Scrape Fails" Specifically Mean?

Suppose the scrape at **12:00:00** succeeded, **12:00:15** exceeded **sample_limit**, and **12:00:30** succeeded:

~~~text
12:00:00  scrape OK   -> up=1; metric samples ingested
12:00:15  over limit  -> up=0; failed scrape's sample set rejected
12:00:30  scrape OK   -> up=1; new samples resume ingestion
~~~

For application time series, the failed scrape at 12:00:15 **does not erase history already written** at 12:00:00. However, no valid application samples exist for the failed run; staleness handling and query behavior can cause series to disappear from instant queries until the next successful scrape. Never treat data from a failed scrape as a partial dataset.

**TSDB retention still applies to previously stored blocks**. Once the target scrapes cleanly again, subsequent samples continue those series; Prometheus does not synthesize fake data to fill gaps. Interpret `rate`/`increase` carefully across sparse windows or gaps.

### 7.3. Dangerous Mistake: Seeing Old Dashboard Lines and Assuming the Target Is Healthy

In charting systems, aggregations and line-connection modes sometimes bridge across points, or queries continue returning historical points within a range. That does not prove current scrapes are succeeding.

How to verify:

~~~promql
up{job="checkout-api"}
~~~

And alongside it:

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

If **up=0**, inspect **Status → Targets** in Prometheus and the scrape error message instead of trusting only a Grafana latency curve.

### 7.4. Impact on Recording Rules and Alerting Rules

A recording rule like:

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

will receive **fewer or insufficient data points** when target scrapes fail. Never automatically treat "missing samples" as **0 real requests**. Likewise, error-rate alerts may stop evaluating properly when the measurement source disappears. Maintain **scrape-health alerts** independent of application-health alerts.

Never use **up=0** as the sole evidence to classify an incident as product vs. infrastructure. Scrape error messages must distinguish **over-limit**, **timeout**, **HTTP error**, **DNS/network error**, and **parse error**.

## 8. Observing Limits via PromQL, Internal Metrics, and Targets UI

Scrape self-metrics let you watch for approaching limits. Keep in mind that **metric names and availability can vary across Prometheus versions**, so verify against the **/metrics** endpoint, **Status → Targets**, and live metrics on your deployed version.

| Metric / source | Question it answers | Caution when interpreting |
|---|---|---|
| **up** | Did the last scrape succeed? | Does not pinpoint failure reason |
| **scrape_duration_seconds** | Is a scrape approaching timeout? | Duration does not confirm body validity |
| **scrape_samples_scraped** | How many samples did the scrape return before metric relabeling? | Not identical to samples ingested into TSDB |
| **scrape_samples_post_metric_relabeling** | How many samples remained after metric relabeling? | May be missing or differ when scrapes fail |
| **scrape_series_added** | How many new series did recent scrapes create? | Evaluate churn alongside head series |
| **prometheus_tsdb_head_series** | How many series is the TSDB tracking in head? | Global TSDB total, not per target |
| **prometheus_tsdb_head_series_created_total** | Is the rate of new series creation rising? | Churn can be high even if head series stays flat |
| **Status → Targets / scrape error** | Which limit triggered failure? | Read the exact error message |
| **scrape_body_size_bytes** (if supported) | How large was the scrape response? | Check units/meaning in your running version |

### 8.1. Essential Operational Queries

**Failing scrape targets:**

~~~promql
up{job="checkout-api"} == 0
~~~

**Failed target count by job:**

~~~promql
sum by (job) (
  up{job="checkout-api"} == bool 0
)
~~~

**Targets with the most post-relabeling samples:**

~~~promql
topk(
  10,
  scrape_samples_post_metric_relabeling{job="checkout-api"}
)
~~~

**Watch for approaching a 10,000-sample per-target cap:**

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"} > 8000
~~~

The **8,000** threshold here corresponds to **80% of `sample_limit=10,000`** in our example, **not a Prometheus default**. When multiple jobs have different limits, do not apply a single global alert threshold without accounting for each job's config.

**Monitor TSDB new series creation rate:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Monitor series count in the TSDB head:**

~~~promql
prometheus_tsdb_head_series
~~~

Point to remember: **scrape_samples_scraped** is measured per target per scrape, whereas **prometheus_tsdb_head_series** is a TSDB-wide statistic. Hundreds of thousands of active series can accumulate across many targets even if no single target breaches **sample_limit**.

### 8.2. Alerts for Failed Targets and Near-Limit Sample Counts

Illustrative alerting rules:

~~~yaml
groups:
  - name: scrape-guardrails
    interval: 30s
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"
          description: "Check error in Status/Targets: timeout, HTTP, parse, or scrape limit."

      - alert: CheckoutScrapeSamplesNearLimit
        expr: |
          scrape_samples_post_metric_relabeling{job="checkout-api"} > 8000
          and on (job, instance)
          up{job="checkout-api"} == 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Scrape sample count near limit: {{ $labels.instance }}"
          description: "Exceeded 80% of 10000 sample cap; inspect growing metric families."
~~~

This example assumes the **job,instance** label pair uniquely identifies each target. If your system scrapes multiple targets sharing job/instance across namespaces, clusters, or other distinguishing labels, adjust **on(...)** accordingly. Also verify **scrape_samples_post_metric_relabeling** is available and `sample_limit` is indeed 10,000.

The first alert **does not distinguish limit errors** from other scrape failures. To classify the cause, check target error messages, logs, or supporting telemetry. Never hardcode a label like **reason="sample_limit"** in a rule without underlying data proving it.

### 8.3. Why Is an Independent Prometheus Health Monitor Needed?

If the Prometheus process itself crashes, it cannot fire its own alerts. In critical systems, a second Prometheus or external monitor should check the running Prometheus's health endpoint. Two HA Prometheus instances scraping the same target can disagree on limit violations if their limit configs are out of sync; keep policies identical across HA replicas if signals must remain comparable.

## 9. Designing Thresholds from Real Capacity Budgets

Do not copy example numbers verbatim into production. Establish **baseline**, **peak**, **headroom**, and a **change process**.

### 9.1. Workflow for Choosing `sample_limit`

Example measuring a job over several days:

- Normal level: **2,800–4,000 samples/target/scrape**.
- Traffic and rollout peak: **5,500 samples**.
- Projected additions for upcoming metrics: **6,500 samples**.
- Operations chooses **sample_limit=8,000**, with early warning at **6,500**.

An 8,000 limit makes sense when tested in a production-like environment and Prometheus's total ingestion capacity is verified. Setting **5,000** merely because it looks tidy risks rejecting scrapes right during a 5xx outage when the exporter emits new error label combinations you need most.

**Adding `sample_limit` to an unmeasured job** can hurt observability more than it protects. Roll out via canary or a single test job before wider adoption.

### 9.2. Workflow for Choosing `label_limit`

Inventory the metric schema first:

- Mandatory labels added by Prometheus/target, such as **job**, **instance**, **environment**.
- Application labels, such as **route**, **method**, **status_class**.
- Exporter or service discovery labels, which may be more numerous in production.
- Unbounded, sensitive, or non-actionable labels, which should be removed at source.

If most metrics carry 5–10 labels, setting **label_limit=15** helps catch an exporter suddenly injecting dozens of labels. Test the threshold across **every metric family in the job**, not just a few spot-checked lines. A valid infrastructure metric can carry more labels than an application metric.

### 9.3. Workflow for Choosing Label Length Limits

Standardize policy:

- Short label names following Prometheus naming conventions.
- Label values drawn from enums or normalized route templates.
- Never emit JSON, trace IDs, stack traces, emails, secrets, or raw query URLs.
- Measure real label-value byte distributions before picking byte caps.
- Test multi-byte Unicode and error/edge cases.

**Short length does not mean low cardinality**: a 16-byte request ID can still produce millions of unique values. Value length limits are **a separate guardrail**, not a substitute for label governance and series budgets.

### 9.4. Workflow for Choosing `body_size_limit`

Payload size grows with:

1. Number of samples in the response.
2. Length of metric names and label sets.
3. Bucket counts on classic histograms.
4. **HELP/TYPE/UNIT** lines and other exposition metadata.
5. Changes in metric families across releases or exporter states.
6. HTTP transport compression and encoding.

Measure **uncompressed size**, not just bytes transferred over the wire. Set the threshold above valid peaks with comfortable headroom. An unusually huge exporter may need to be **split across multiple jobs/endpoints** or refactored at instrumentation rather than indefinitely bumping limits on one target.

### 9.5. Per-Target Limits Do Not Guarantee System-Wide TSDB Budgets

Suppose there are **200 targets**, each emitting 7,000 post-relabel samples with **sample_limit=8,000**:

~~~text
200 targets × 7,000 samples/target
= 1,400,000 samples per scrape cycle (if sharing interval)
~~~

With a **15-second** scrape interval, roughly:

~~~text
1,400,000 / 15 ≈ 93,333 samples/second
~~~

**Every target passes its limit**, yet total ingestion rate remains very high. Two HA Prometheus instances scraping the same targets create **two independent ingestion streams**. Monitor **TSDB head series, series churn, WAL/disk, RAM/CPU, and remote write backlog** alongside scrape limits.

Native histograms typically use fewer **series** than classic histograms, yet **each histogram sample** can carry many buckets; fewer series does not guarantee a proportional drop in body/bytes/sample volume. Evaluate sample limits and byte limits together.

## 10. Runbook When a Target Suddenly Transitions to `up=0`

### 10.1. Step 1 — Verify the Target and Error Category

1. Open **Status → Targets** on the right Prometheus, job, and instance.
2. Check **UP/DOWN** status, last scrape time, **last error**, and scrape duration.
3. Identify whether the reported error is **sample limit**, **label limit**, **body size limit**, **timeout**, **HTTP 5xx**, **TLS/DNS**, or **parse error**.
4. Even if the endpoint returns HTTP 200, do not conclude the target is healthy for scraping; limits can still trigger **up=0**.

### 10.2. Step 2 — Inspect Active Configuration Scope

Check the configuration file loaded by Prometheus, limits on **the exact `scrape_configs` job**, `metric_relabel_configs` order, and discovery/relabeling rules.

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

**`promtool check config`** catches many syntax and structural issues, yet **cannot verify that a live exporter will stay under runtime limits**. Check actual scrape telemetry once Prometheus scrapes.

You can inspect loaded configuration via **Status → Configuration** or the appropriate API when authorized. Avoid exposing configuration details containing infrastructure internals or secret references.

### 10.3. Step 3 — Cross-Check Sample Counts and Body Size

Query available metrics such as:

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

If the failure is **sample_limit**, look for a new metric family or expanded bucket/label combinations introduced in a deploy. If it is **body_size_limit**, inspect the uncompressed payload; changing `sample_limit` or `metric_relabel_configs` **cannot shrink an HTTP response body that was already sent**.

In a **test environment**, you can measure uncompressed payload size with:

~~~bash
curl --compressed -sS http://checkout-1:8080/metrics | wc -c
~~~

This downloads the entire payload to the machine running the command and can consume RAM/bandwidth; do not run it carelessly against an exporter actively returning gigantic responses. Measurements can vary between calls, so never treat a single sample run as the absolute peak.

### 10.4. Step 4 — Pinpoint the Upstream Change Causing the Error

Review recent deployments:

- Added metrics or classic histograms with many buckets?
- Created labels from raw URLs, user IDs, session IDs, or error messages?
- Did an exporter begin enumerating every connection, file, or workload object?
- Did discovery expand endpoint counts via autoscaling or changed service selectors?
- Did target/metric relabeling introduce more combinations or long strings?
- Did a newer Prometheus/client library version alter exposition output?

A dashboard losing data after a deploy may be **a protective limit working as intended**, while the new instrumentation is the actual bug to fix.

### 10.5. Step 5 — Remediate Root Cause Instead of Raising Every Limit Immediately

| Cause | Preferred remediation |
|---|---|
| `sample_limit` exceeded due to debug metrics | Remove debug metrics in exporter; in an emergency, drop the family via metric relabeling |
| `sample_limit` exceeded due to many buckets | Right-size buckets to SLOs, trim dimensions, or evaluate native histograms where supported |
| `label_limit` exceeded due to too many labels | Fix label schema in client/exporter, intentionally remove redundant dimensions |
| `label_name_length_limit` exceeded | Fix exporter generating overly long/non-standard label names |
| `label_value_length_limit` exceeded | Normalize values to enums/route templates; never store payloads/traces/PII |
| `body_size_limit` exceeded | Trim payload at source, split exporters/jobs if suitable; raise limit only after verifying capacity |
| `scrape_timeout` exceeded | Optimize endpoint, network path, reasonable scrape interval/timeout |
| `target_limit` exceeded | Tune discovery/target relabeling or shard jobs/scrapers deliberately |

Raising a limit can serve as a short-term mitigation **only after confirming the new samples are valid and sufficient capacity exists**. If sample counts grew because of unbounded labels, raising the ceiling merely pushes the risk onto RAM, the TSDB, and remote backends.

### 10.6. Step 6 — Post-Fix Verification

1. Confirm targets return to **up=1** over consecutive scrape cycles.
2. Verify **post-relabeling samples** sit below the cap with headroom.
3. Verify **key business PromQL queries** return data without new gaps.
4. Inspect **head series** and series creation rate to confirm no abnormal cardinality or churn.
5. Check recording/alerting rules and Grafana; restore any dashboards/rules impacted by temporary drops.
6. Document the baseline, guardrail policy, ticket, and pre-deploy checks to prevent recurrence.

You do not need and should not delete the WAL or TSDB just to make a limit stop failing; limits evaluate **newly arriving data** regardless of stored history.

## 11. Test Matrix: Which Limit Determines the Outcome?

To verify understanding, consider a lab job configured with:

~~~yaml
scrape_configs:
  - job_name: limit-lab
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 80
    label_limit: 10
    label_name_length_limit: 64
    label_value_length_limit: 128
    body_size_limit: 10KB
    static_configs:
      - targets: ["limit-exporter:8080"]
~~~

Assume no network, HTTP, or parse errors, and that the figures below are measured **after metric relabeling** for samples/labels and **after decompression** for body size. Rows A–H are independent scenarios:

| Scenario | Body | Samples post-relabel | Max labels | Longest label name | Longest label value | Outcome |
|---|---:|---:|---:|---:|---:|---|
| **A** | 6KB | 70 | 8 | 40 bytes | 100 bytes | **Pass** |
| **B** | 6KB | 81 | 8 | 40 bytes | 100 bytes | **Fail sample_limit** |
| **C** | 6KB | 70 | 11 | 40 bytes | 100 bytes | **Fail label_limit** |
| **D** | 11KB | 30 | 8 | 40 bytes | 100 bytes | **Fail body_size_limit** |
| **E** | 10KB | 80 | 10 | 64 bytes | 128 bytes | **Pass if all other checks succeed** |
| **F** | 6KB | 70 | 8 | 40 bytes | 129 bytes | **Fail label_value_length_limit** |
| **G** | 6KB | 70 | 8 | 65 bytes | 100 bytes | **Fail label_name_length_limit** |
| **H** | 4KB on wire, 11KB uncompressed | 70 | 8 | 40 bytes | 100 bytes | **Fail body_size_limit** |

**Exact-threshold condition** in E does not exceed the limits; however, syntax errors or timeouts can still fail the scrape. If multiple limits are breached at once, **the error message may only report the first failure encountered**—do not assume the remaining limits are safe. Evaluate the full payload in a test environment.

### 11.1. Does Changing Relabeling Help?

Suppose a target returns **120 samples**, of which 50 are debug metrics, with a **7KB** response body:

~~~yaml
scrape_configs:
  - job_name: limit-lab
    sample_limit: 80
    body_size_limit: 10KB
    static_configs:
      - targets: ["limit-exporter:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

- **Before relabeling:** 120 samples.
- **After relabeling:** 70 samples.
- **Uncompressed body:** 7KB.
- **Outcome for the limits above:** passes, provided labels and other checks also pass.

Now change the scenario to a **12KB** response body: metric relabeling would still leave 70 samples, yet `body_size_limit` of 10KB is exceeded, so the scrape fails. This is why knowing **which stage enforces each limit** matters, not just the final sample count.

### 11.2. Low Sample Counts Do Not Guarantee Safe Cardinality

Suppose a target returns 20 samples per scrape, yet every scrape replaces all **session_id** labels with 20 brand-new values. Over one hour at a 15-second interval:

~~~text
60 × 60 / 15 = 240 scrapes/hour

20 new series/scrape × 240 scrapes
= 4,800 distinct series identities/hour
~~~

With **sample_limit=80**, the target stays well under the cap on every scrape. Yet the TSDB records thousands of new series per hour and suffers churn pressure. **Control label values at the source** and monitor head-series-created metrics; never mistake `sample_limit` for a series budget.

### 11.3. Incident When Two HA Prometheus Instances Have Out-of-Sync Limits

Suppose Prometheus A has **sample_limit=5,000**, B has **sample_limit=10,000**, and the exporter emits **7,000 samples**:

- A: **up=0** due to exceeding `sample_limit`.
- B: **up=1** if all other checks pass.
- Alertmanager may receive **scrape failure alerts from A** while B reports the exporter healthy.
- Grafana pointing at A loses metrics, while Grafana pointing at B still shows data.

This does not mean the exporter has two contradictory application states. The two scrapers are enforcing **different data-acceptance policies**. Synchronize scrape limits and relabeling rules across HA replicas if consistent signals are expected.

## 12. Hands-On Exercise: Protecting an Exporter Prone to Metric Explosion

### 12.1. Context

The Checkout team has an exporter emitting:

- Request rate counter by **route**, **method**, **status_class**.
- Classic latency histogram with multiple buckets.
- New debug metrics per connection state.
- **instance**, **job**, and **environment** labels attached per target or scrape.

Normally the exporter returns **3,000 samples** and a **1.2MB** body per scrape. In one release, debug metrics spike to **12,000 samples**, the uncompressed body grows to **9MB**, and an **error_message** label can grow thousands of bytes long.

The goal is maintaining observability of key metrics without uncontrolled Prometheus resource expansion.

### 12.2. Task 1 — Design Caps with Headroom

Propose a configuration for a test job having:

- **sample_limit=5,000**;
- **label_limit=20**;
- **label_name_length_limit=128**;
- **label_value_length_limit=1024**;
- **body_size_limit=4MB**;
- **scrape_interval=15s**, **scrape_timeout=10s**.

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 5000
    label_limit: 20
    label_name_length_limit: 128
    label_value_length_limit: 1024
    body_size_limit: 4MB
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
~~~

Question: with a payload of **12,000 samples**, **9MB**, and overly long `error_message` labels, does the scrape pass? **No.** Never rely on a single reported error message to assume everything else is fine; verify **sample count, body size, and label value length**.

### 12.3. Task 2 — Fix Instrumentation First, Not Just Limits

Remove unnecessary debug metrics in the application or exporter. Replace **error_message** with a bounded **error_class** code from a fixed list, and log detailed error messages to structured logs.

After fixing, suppose the endpoint returns:

~~~text
3,200 samples per scrape
1.5MB uncompressed body
Max 12 labels on a sample
Longest label name 32 bytes
Longest label value 80 bytes
~~~

Under Task 1's limits, considering these values alone, the scrape **passes**. You must still verify that the endpoint returns HTTP success, valid format, and completes before timeout.

If the exporter cannot be changed immediately, you can try **metric_relabel_configs** to drop the entire debug metric family, yet **if the body remains 9MB**, **body_size_limit=4MB** will still fail the scrape. Do not raise `body_size_limit` blindly to mask risk without measuring CPU/RAM/network and identifying the root cause.

### 12.4. Task 3 — Verify on Prometheus

1. Validate config with **promtool check config**.
2. Apply config on a **lab/canary Prometheus** and confirm the job appears in **Status → Targets**.
3. Have the exporter emit a normal payload and check **up=1**.
4. Simulate **excess samples**, **too many labels**, **long labels**, and **oversized body** one by one and observe **up=0** along with the last error.
5. Restore valid exporter output, confirm subsequent scrapes succeed, and inspect TSDB data to confirm no complete records were ingested for the failed scrapes.
6. Check **scrape_samples_scraped** and **scrape_samples_post_metric_relabeling** where available.
7. Check **prometheus_tsdb_head_series** and **prometheus_tsdb_head_series_created_total** while simulating dynamic labels to distinguish sample limits from churn.
8. Inspect Grafana and checkout recording/alerting rules after applying metric relabeling.
9. Record measured uncompressed body size, sample counts, max label counts, headroom, and rollback criteria in the change proposal.

Never run intentional payload-flooding or millions-of-series tests on a production Prometheus. Use a resource-bounded environment with exporter shutdown and rollback procedures ready.

### 12.5. Review Questions

**Question 1.** A target returns 7,000 samples, reduced to 4,000 after `metric_relabel_configs`, with `sample_limit=5,000`. Considering `sample_limit` alone, what happens?

**Answer:** Not exceeded, because `sample_limit` is evaluated after metric relabeling. However, the scrape can still fail due to `body_size_limit`, overly long labels, timeout, or other errors.

**Question 2.** A target emits 100 samples yet a 15MB body, with `body_size_limit=8MB`. Are the 100 samples accepted?

**Answer:** No. Exceeding the uncompressed body size limit fails **the entire scrape**, regardless of the low sample count.

**Question 3.** With `label_limit=15`, one sample has 16 labels after metric relabeling while all others have 5 labels. Does the scrape "drop only the 16-label sample"?

**Answer:** No. **The entire scrape is treated as failed**.

**Question 4.** A sample has 3 labels, where `request_id` changes on every request. Does `label_limit=20` prevent cardinality issues?

**Answer:** No. The label count per sample is low, yet the set of `request_id` values is unbounded. Remove `request_id` from metrics and use logs/traces instead.

**Question 5.** Can you configure `metric_relabel_configs` to drop metrics in order to pass `body_size_limit`?

**Answer:** No. Metric relabeling runs after the response is read/parsed and **cannot shrink the HTTP body already returned**. Shrink the payload at the source or provision controlled capacity.

**Question 6.** Why is `up=0` insufficient to conclude the application crashed?

**Answer:** Because the HTTP/metrics endpoint may still be responding while Prometheus rejects it for exceeding limits or format errors; it could also be a timeout or network issue. Always check the last scrape error.

**Question 7.** Prometheus scrapes 100 targets, each emitting 4,000 samples, with `sample_limit=5,000`. Is `sample_limit` exceeded in total?

**Answer:** Not as defined for per-target limits: all 100 targets pass. Yet total volume reaches 400,000 samples per cycle, requiring separate TSDB capacity planning.

**Question 8.** When a scrape exceeds a limit, does Prometheus delete previously stored metric history?

**Answer:** No, it does not wipe stored history. The new scrape fails and does not ingest that run's samples; existing TSDB data remains governed by retention/staleness and queries may show gaps.

**Question 9.** With `label_value_length_limit=128`, is a UTF-8 string with 100 visible characters guaranteed to pass?

**Answer:** No. You must count **UTF-8 bytes**, not just visible characters.

**Question 10.** Two HA Prometheus instances scrape the same exporter, yet one sees `up=0` and the other sees `up=1`. Before blaming the network, what should you check?

**Answer:** Compare limit configurations, metric relabeling, scrape interval/timeout, discovery, and the last scrape error on each server.

### 12.6. Completion Criteria

Learners have mastered this topic when they can:

- Accurately distinguish **sample_limit**, **label_limit**, **label_name_length_limit**, **label_value_length_limit**, and **body_size_limit**.
- Explain **metric relabeling order** relative to sample/label limits versus the HTTP body read path.
- Explain **whole-scrape failure**, **up=0**, and why partial data from failed runs is not accepted.
- Author and validate job configs with sensible limits, compute headroom, and alert ahead of thresholds.
- Use **Status → Targets**, scrape metrics, and TSDB metrics to separate limit errors from network, timeout, and exporter failures.
- Recognize that **a per-target limit does not equal a TSDB-wide cardinality budget**.
- Execute a **fix-at-source, canary, verify, and rollback** plan rather than blindly raising limits.

## Key Takeaways

- **sample_limit** evaluates post-relabel samples of **one target in one scrape**; exceeding it fails **the entire scrape**.
- **label_limit**, **label_name_length_limit**, and **label_value_length_limit** check sample label sets after metric relabeling; a single violating sample fails the whole scrape.
- **body_size_limit** checks the **uncompressed HTTP response body**; metric relabeling cannot shrink an already-transferred body.
- **up=0** can stem from limit violations even when the endpoint returns HTTP 200. Check **last scrape error** and telemetry to determine the cause.
- **Prometheus does not store "the first N" samples when a limit is exceeded**; failed scrapes never produce partial valid datasets.
- **Limits do not replace cardinality budgets**: large target counts, dynamic labels, churn, and native histogram sizes still drive heavy load.
- **Set thresholds from baseline and peak**, alert before hitting ceilings; prioritize fixing instrumentation/exporters, canary testing, and keeping a rollback path.

## References

1. [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, `body_size_limit`, and timeouts.
2. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of `up`, `scrape_duration_seconds`, and scrape-generated metrics.
3. [Prometheus – Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): ordering, `drop`/`keep`/`replace` actions, and relabeling scope.
4. [Prometheus – Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): designing metrics to avoid unnecessary load and cardinality.
5. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): conventions for labels, metric names, units, and bounded-cardinality labels.
6. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention, and storage sizing estimates.
7. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and interpreting data with gaps.
8. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): designing alerts on `up`, `for` clauses, and handling loss of scraping.
