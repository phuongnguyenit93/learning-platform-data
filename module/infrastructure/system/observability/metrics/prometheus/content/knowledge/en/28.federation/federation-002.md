# The /federate Endpoint and the match[] Parameter for Selecting Series

Suppose an organization operates three Kubernetes clusters across three regions. Each cluster runs its own Prometheus collecting hundreds of thousands of time series at 15-second resolution. The SRE team wants a central Prometheus capable of viewing **error rate, request rate, and p95 latency by service/region** for Grafana dashboards and system-wide alerting. If the central server pulls all raw metrics from the three clusters, series count, HTTP payload size, CPU usage, and TSDB storage can all grow substantially. If it selects only a few aggregated recording rules per cluster, the central server still gains global visibility without copying every pod/instance label.

**Federation** is the mechanism where one Prometheus **scrapes selected time series from another Prometheus**. Its core interface is <code>GET /federate</code> with the repeatable <code>match[]</code> parameter, using instant vector selectors to specify which data to expose. Understanding selectors, labels, and sampling timestamps properly is essential so federation neither skews numbers nor triggers cardinality explosions.

This lesson belongs to the **Federation** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module: operating Prometheus across scraping/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. It focuses on the endpoint and series selection while tying everything together with architecture, labels, querying, security, testing, and real-world failures.

> **Scope:** URLs, hostnames, metrics, and data in these examples are hypothetical for lab purposes. This lesson does not instruct exposing Prometheus endpoints to the Internet. No HTTP commands in the examples were executed against a live system while authoring this material.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain federation as a **pull mechanism from a source Prometheus**, distinct from scraping exporters, Remote Write, Remote Read, querying via the Query API, and backups.
2. Call <code>/federate</code> using <code>curl</code> with properly URL-encoded <code>match[]</code> parameters.
3. Understand why **at least one** <code>match[]</code> is required and why each value must be an **instant vector selector**, not an arbitrary PromQL expression.
4. Distinguish **multiple <code>match[]</code> parameters = OR (union)** from **multiple label matchers inside one selector = AND**.
5. Select by <code>__name__</code>, <code>job</code>, <code>service</code>, <code>environment</code>, and <code>region</code> using controlled exact, regex, and negative matchers.
6. Write receiver-side <code>scrape_configs</code> with <code>metrics_path: /federate</code>, <code>params: {'match[]': [...]}</code>, and <code>honor_labels: true</code>.
7. Explain <code>job/instance</code> label collisions, external label behavior, original timestamps, and series duplication risks.
8. Distinguish **current values** returned by federation from historical queries via <code>/api/v1/query_range</code>.
9. Choose aggregated recording rules at the source to federate instead of pulling every raw pod/instance series.
10. Estimate HTTP payload cost, series count, scrape cadence, upper-tier TSDB retention, and Grafana/alerting impact.
11. Recognize federation limits and staleness, including stale source targets or failed downstream scrapes.
12. Test native histograms over federation using Protobuf scraping when supported by the version.
13. Design a safe workflow covering read-only preview, canarying, monitoring, rollback, and access control.
14. Diagnose common errors: HTTP 400 from bad selectors, No data, rewritten labels, scrape timeouts, duplicate data, missing histograms, and storage bloat.

## 2. When Is Federation Used?

~~~mermaid
flowchart TB
    A["Region A Exporters"] --> PA["Prometheus Region A<br/>raw + recording rules"]
    B["Region B Exporters"] --> PB["Prometheus Region B<br/>raw + recording rules"]
    C["Region C Exporters"] --> PC["Prometheus Region C<br/>raw + recording rules"]
    PA -->|"/federate?match[]=..."| PG["Central Prometheus<br/>selected aggregated series"]
    PB -->|"/federate?match[]=..."| PG
    PC -->|"/federate?match[]=..."| PG
    PG --> G["Grafana / global alerting"]
~~~

Two typical usage patterns are described in the Prometheus documentation:

| Pattern | Situation | What should be federated |
|---|---|---|
| **Hierarchical federation** | Multiple datacenters/clusters with regional Prometheus servers and a global Prometheus | Select recording metrics aggregated by service/region without pulling all instance labels |
| **Cross-service federation** | A service's Prometheus needs a few infrastructure metrics from another cluster's Prometheus | A limited group of metrics scoped by job/namespace/service needed for alerts or investigation |

Federation does not automatically create a long-term storage system with built-in HA, deduplication, and independent retention. If the primary requirement is storing **all raw samples for many months**, remote write to a long-term backend or a query architecture such as Thanos/Mimir may fit better, depending on your ecosystem. Do not treat federation as a “copy history from A to B” command.

## 3. What Data Does the <code>/federate</code> Endpoint Return?

A source Prometheus exposes the endpoint:

~~~http
GET /federate?match[]=up
~~~

It returns the **most recent still-valid values at query time** for the set of time series matching the selector. It is a **snapshot of current state**, not the historical samples since the series started. The response uses a **metrics exposition** format that the destination Prometheus can scrape, not the JSON <code>status/data/resultType/result</code> structure of the HTTP Query API.

An **illustrative example** of a call with selector <code>up{job="node"}</code>:

~~~text
# TYPE up untyped
up{instance="node-a:9100",job="node"} 1 1796169600000
up{instance="node-b:9100",job="node"} 0 1796169600000
~~~

The example timestamps are Unix **milliseconds** and illustrative values, not real observations. Federation exposition can include **timestamps of the source samples**, so the receiver must understand <code>honor_timestamps</code> and stale data.

### Three Common Misconceptions

- Calling <code>/federate</code> once **does not return 24 hours of raw samples**, even if the source retains 30 days of data.
- A destination scraping every 60 seconds **does not receive** all source samples if the source scrapes every 15 seconds; it only pulls the values exposed by the source at each destination scrape.
- <code>/federate</code> **does not evaluate** arbitrary PromQL expressions like <code>sum(rate(...))</code>; to expose aggregated results, typically create a **recording rule** at the source first.

## 4. What Is the <code>match[]</code> Parameter?

The endpoint requires **at least one** URL parameter named exactly:

~~~text
match[]
~~~

Each value is an **instant vector selector** selecting a set of series at the source:

~~~text
match[]=up
match[]=http_requests_total{job="checkout"}
match[]={job="prometheus"}
match[]={__name__=~"service:.*",region="ap-southeast-1"}
~~~

Here <code>[]</code> is **part of the parameter name**, not a PromQL range selector. It indicates **the parameter can be repeated multiple times** in the URL. Meanwhile, <code>{...}</code> is the list of label matchers inside **one** selector.

Do not write:

~~~text
# WRONG: parameter named match, not match[].
?match=up

# WRONG: this is a range selector rather than an instant selector.
?match[]=http_requests_total[5m]

# WRONG: a full PromQL expression, not a series selector.
?match[]=sum(rate(http_requests_total[5m]))
~~~

Each source data type is selected using an appropriate series selector. When expressions such as <code>rate</code>, <code>sum by</code>, or <code>histogram_quantile</code> are needed, compute them via recording rules or the Query API as appropriate, rather than stuffing formulas into <code>match[]</code>.

## 5. Calling <code>/federate</code> with <code>curl</code>

In a lab where the source Prometheus runs at <code>http://127.0.0.1:9090</code>:

~~~bash
# READ-ONLY: fetch current values of all series named up.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up'

# READ-ONLY: fetch up only for job node.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'

# READ-ONLY: by metric name and two labels.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=http_requests_total{service="checkout",environment="prod"}'
~~~

<code>--get</code> places <code>--data-urlencode</code> arguments into the **GET query string**; <code>--data-urlencode</code> properly encodes characters like <code>{}</code>, <code>[]</code>, quotes, commas, and regexes. <code>-g</code> disables curl's URL globbing, which helps when URLs contain square brackets; in this case, still encode the entire selector.

**Do not send POST requests** to <code>/federate</code> as if it were a Remote Write endpoint. This is a federation interface for downstream **GET scraping**, not a data-ingestion endpoint.

## 6. Multiple <code>match[]</code> Parameters Are OR, Not AND

According to the official documentation: when multiple <code>match[]</code> parameters are provided, the endpoint selects the **union** of all series matching **any** selector.

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}'
~~~

Suppose the source holds:

~~~text
up{job="prometheus",instance="prom-a:9090"}
up{job="node",instance="node-a:9100"}
process_start_time_seconds{job="prometheus",instance="prom-a:9090"}
process_start_time_seconds{job="node",instance="node-a:9100"}
~~~

The response selects only two series:

~~~text
up{job="prometheus",instance="prom-a:9090"}
process_start_time_seconds{job="prometheus",instance="prom-a:9090"}
~~~

It does **not** look for a single series named both <code>up</code> and <code>process_start_time_seconds</code> (which is impossible). This is a logical union:

~~~text
match[] A = set of series matching selector A
match[] B = set of series matching selector B

Result = A ∪ B
~~~

If a series matches both selectors, it is included via the **union**, not intentionally duplicated in a single response because two conditions matched.

## 7. Multiple Label Matchers Inside **One** Selector Are AND

Example:

~~~text
match[]={__name__="http_requests_total",service="checkout",environment="prod",region="vn"}
~~~

This means a series must satisfy **all** conditions simultaneously:

1. Metric name is <code>http_requests_total</code>.
2. <code>service="checkout"</code>.
3. <code>environment="prod"</code>.
4. <code>region="vn"</code>.

Conversely:

~~~text
match[]={service="checkout"}
match[]={environment="prod"}
~~~

returns the union: **all checkout series** plus **all prod series**; that is far broader than only checkout **in prod**.

### Budget Example from a Wrong Selector

~~~text
{service="checkout"}  →  150,000 series
{environment="prod"}  →  800,000 series
Intersection checkout AND prod → 120,000 series
Union OR                       → 830,000 series
~~~

The numbers are illustrative, but the design mistake is real: splitting two labels that should match together into **two `match[]` parameters** can force downstream to ingest many times the intended data volume.

## 8. Series Selection Cheat Sheet with <code>match[]</code>

| Goal | Selector in a single <code>match[]</code> | Notes |
|---|---|---|
| One metric | <code>up</code> | Can be very broad across all jobs |
| One metric by job | <code>up{job="node"}</code> | Compact, easy to verify |
| All metrics of one job | <code>{job="api-server"}</code> | **Broad**, matches every metric with that job |
| One metric by service and environment | <code>http_requests_total{service="checkout",environment="prod"}</code> | AND across conditions |
| A group of metric names by regex | <code>{__name__=~"service:.*"}</code> | Regex applies to metric name |
| Counters by suffix | <code>{__name__=~".*_total",job="api"}</code> | May match unintended counters |
| Group of recording rules by prefix | <code>{__name__=~"service:.*:rate5m"}</code> | Requires standardized rule naming convention |
| Exclude debug metrics | <code>{job="api",__name__!~"debug_.*"}</code> | Verify actual regex and missing labels |
| Two specific services | <code>{service=~"checkout|billing",environment="prod"}</code> | Single selector, AND with environment |
| One region | <code>{region="vn",environment="prod"}</code> | Maintain region as a consistent contract |

Do not use <code>{__name__=~".*"}</code> or an equivalent selector that **matches almost everything** as a federation default. Under vector selector rules, it can be invalid if every matcher can match the empty string; even when a very broad selector is valid, pulling all raw data causes timeouts and massive cardinality.

## 9. Regex, Anchors, and Non-Existent Labels

PromQL uses **RE2** regexes, and label regex matchers are **fully anchored**. For example:

~~~text
{__name__=~"service:.*"}
~~~

matches names starting with <code>service:</code>, whereas:

~~~text
{__name__=~".*service.*"}
~~~

matches names containing <code>service</code> anywhere. When building federation selectors, check actual prefixes/suffixes to avoid accidentally pulling thousands of metrics.

A matcher that can match an empty label value, such as <code>env=~".*"</code>, can also match **series lacking the `env` label**, because missing labels are treated as empty strings during matching. To require that the label exists and is non-empty, use <code>env=~".+"</code> alongside other appropriate matchers.

**Do not try to use a selector containing only matchers that can match the empty string** (e.g., <code>{job=~".*"}</code>) as a “match everything” filter: PromQL requires a selector to have at least one matcher that does not match an empty string or a specific metric name.

## 10. Configuring Destination Prometheus to Scrape <code>/federate</code>

A complete example of the **data path**:

~~~yaml
# prometheus.yml ON THE DESTINATION (global aggregator), sandbox illustration only.
global:
  scrape_interval: 30s
  evaluation_interval: 30s
  external_labels:
    prometheus_role: global

scrape_configs:
  - job_name: "federate-selected"
    scrape_interval: 30s
    scrape_timeout: 15s
    honor_labels: true
    metrics_path: "/federate"
    params:
      "match[]":
        - '{__name__=~"service:.*:rate5m",environment="prod"}'
        - '{__name__=~"service:.*:error_ratio5m",environment="prod"}'
    static_configs:
      - targets:
          - "source-prometheus-vn:9090"
          - "source-prometheus-sg:9090"
~~~

Meaning of each field:

| Field | Effect |
|---|---|
| <code>job_name</code> | Scrape job name **on the destination Prometheus**, not the series's original job name |
| <code>scrape_interval</code> | How often the destination calls <code>/federate</code> |
| <code>scrape_timeout</code> | Response wait limit; must not exceed scrape interval |
| <code>honor_labels: true</code> | **Preserves labels** exported by the source, preventing overwrites of existing <code>job/instance</code> |
| <code>metrics_path: "/federate"</code> | Uses the federation endpoint instead of <code>/metrics</code> |
| <code>params."match[]"</code> | List of instant selectors, sent as repeated <code>match[]</code> URL parameters |
| <code>static_configs.targets</code> | **Source Prometheus servers**, not exporter pods |
| Destination <code>external_labels</code> | Used when communicating with external systems; not automatically added as a series label on all local samples |

Example source/target hostnames are **hypothetical** and must be replaced with real DNS, TLS, and auth. Before promoting to production, verify that the recording rule names exist on the source Prometheus and carry the <code>environment</code> label; otherwise, the selector returns empty.

### Why Write the YAML Key as <code>"match[]"</code>?

In YAML, quoting special keys helps readers recognize this is the **exact HTTP parameter name**. Prometheus builds a query string like:

~~~text
GET /federate?match[]=selectorA&match[]=selectorB
~~~

On the wire, characters are URL-encoded; literal characters are shown here for clarity only. Do not invent keys like <code>matches</code>, <code>match</code>, or <code>match[0]</code>, because the endpoint is designed specifically for <code>match[]</code>.

## 11. <code>honor_labels: true</code> and Preserving <code>job</code>/<code>instance</code>

A time series at the source:

~~~text
up{job="node",instance="node-a:9100"} 1
~~~

When the destination Prometheus scrapes the source as target <code>source-prometheus-vn:9090</code> via job <code>federate-selected</code>, it normally generates scrape job/instance labels from the target, which **can conflict** with labels already present in the payload.

### When <code>honor_labels: false</code> (Default)

The destination Prometheus resolves collisions by applying scrape-side <code>job</code> and <code>instance</code> labels and renaming the original labels to names like <code>exported_job</code> and <code>exported_instance</code>:

~~~text
up{
  job="federate-selected",
  instance="source-prometheus-vn:9090",
  exported_job="node",
  exported_instance="node-a:9100"
}
~~~

Result: dashboards or alerts querying <code>up{job="node"}</code> may **not see** that series; aggregations by job/instance also stop working as intended.

### When <code>honor_labels: true</code>

Preserves labels exported by the source; conflicting scrape-side labels are ignored:

~~~text
up{job="node",instance="node-a:9100"}
~~~

This is the configuration **recommended by the Prometheus Federation docs** for downstream <code>/federate</code> scrapes. Other non-conflicting target labels can still be added; therefore inspect actual results and avoid introducing labels that create duplicate identities.

**Warning:** if two source Prometheus servers expose a series with **all the same labels** to one destination, <code>honor_labels: true</code> **does not deduplicate HA replicas**. You must define `cluster`/`replica`/routing labels so series identities are accurate, rather than “fixing” collisions by blindly disabling <code>honor_labels</code>.

## 12. External Labels, Region Labels, and Avoiding Collisions

A Prometheus config has:

~~~yaml
global:
  external_labels:
    cluster: cluster-vn
    region: vn
~~~

According to configuration docs, external labels are used when communicating with external systems, **including federation**; they are added when a series lacks the corresponding label and do not overwrite existing source labels.

**One especially important distinction:** <code>match[]</code> is evaluated against **series/labels stored in the source TSDB**; <code>external_labels</code> are typically appended **after series selection, when emitting the federation response**. Therefore, a label <code>cluster="cluster-vn"</code> visible in the response may **not match** in selector <code>match[]={cluster="cluster-vn"}</code> if it exists only in <code>global.external_labels</code> and not in the local series. To select data for a cluster, scrape the **right cluster source** and match metrics using real local labels. Once the data is ingested downstream, you can query by the preserved external `cluster` label.

~~~text
Source local series:       up{job="node",instance="node-a:9100"}
Source external_labels:    cluster="cluster-vn"

/federate?match[]=up{job="node"}:
  selects local series → response includes cluster="cluster-vn"

/federate?match[]={cluster="cluster-vn"}:
  may be EMPTY if cluster is not a label stored in the local TSDB
~~~

A straightforward design:

~~~text
Source VN:
  http_requests_total{service="checkout",cluster="cluster-vn",region="vn"}

Source SG:
  http_requests_total{service="checkout",cluster="cluster-sg",region="sg"}
~~~

The destination Prometheus stores two distinct time series thanks to <code>cluster/region</code>, which can then be aggregated with PromQL:

~~~promql
sum by (service, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

**Do not add a <code>region</code> label at the source with a wrong default value** just to make a dashboard work. If the label already exists on the series, an external label with the same name does not override it; inspect the actual labels after scraping.

### Two Pitfalls When Merging Data

1. Two sources both emit <code>service="checkout"</code>, but one uses <code>region="vn"</code> while the other has no `region`, breaking grouping in aggregations and risking collisions.
2. When federating from **HA replicas**, two sources may emit the same raw series with different `replica` labels; if downstream pulls both without a deduplication strategy, <code>sum</code> can **double-count traffic**.

In hierarchical federation, designate **one authoritative source** per cluster/region or use a query tier with deduplication semantics; do not conclude data isn't duplicated just because two scrape targets are UP.

## 13. <code>honor_timestamps</code> and Original Timestamps

When <code>/federate</code> exposes samples, they typically carry the **timestamp recorded on the source Prometheus**. <code>honor_timestamps</code> determines whether the destination Prometheus respects the timestamp included in the metric exposition:

~~~yaml
scrape_configs:
  - job_name: "federate"
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true   # default is true in current Prometheus configs
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Key points:

- With <code>honor_timestamps: true</code>, downstream records the sample's **original timestamp** rather than pretending it was measured at the federation scrape second.
- With <code>honor_timestamps: false</code>, downstream **ignores the exposition-provided timestamp** and uses the destination scrape timestamp; this alters time semantics and can make stale values look fresh.
- Upstream recording rule schedules, original scrapes, federation schedulers, and network latency may not align.
- If the source has no new sample, a federation call can still return an older value within the lookback window. Downstream must not interpret an HTTP 200 response as proof that every series just received a **fresh raw measurement**.

**Do not use <code>honor_timestamps: false</code> to hide a stale source**. When changing it is unavoidable for business compatibility, explicitly document that charts/queries may drift from actual source measurement times and test alert behavior.

## 14. Federation Is a Current Snapshot, Not Historical Transfer

Suppose a source scrapes a Counter every 15 seconds:

~~~text
Upstream timestamps:  12:00:00, 12:00:15, 12:00:30, 12:00:45,
                      12:01:00, 12:01:15, 12:01:30 ...
~~~

And downstream calls <code>/federate</code> every 60 seconds:

~~~text
Downstream GET /federate at: 12:00:05, 12:01:05, 12:02:05 ...
Selected current samples:    12:00:00, 12:01:00, 12:02:00 ...
~~~

Most upstream samples **are not reproduced downstream**. Even when downstream queries history, it only has data scraped via federation since the configuration became active, **not** older data from before the link was established.

Visualization:

~~~mermaid
flowchart TD
    A["Source TSDB: many samples over time"] --> B["At GET /federate time"]
    B --> C["Selects at most one current sample per matching series"]
    C --> D["Downstream scrapes and writes sample with applicable timestamp"]
    D --> E["Downstream TSDB: history from completed federation scrapes"]
    A -. "Does not automatically transfer full history" .-> E
~~~

If **every 15-second point in history** is needed, Federation is **not a backfill solution**. Use Remote Write, storage backup/restore, or a controlled backfill workflow depending on infrastructure capabilities.

## 15. How Federation Differs from <code>/api/v1/query</code> and <code>/api/v1/query_range</code>

| Interface | Input accepted | Output | Best fit |
|---|---|---|---|
| <code>GET /federate</code> | One or more <code>match[]</code> (instant series selectors) | Current metrics exposition | One Prometheus **selectively scraping** another Prometheus |
| <code>GET /api/v1/query</code> | <code>query=</code> PromQL expression, optional <code>time</code> | JSON instant query result | Point-in-time evaluation |
| <code>GET /api/v1/query_range</code> | PromQL + <code>start/end/step</code> | JSON matrix/range query result | Historical charts, time-series analysis |
| <code>GET /api/v1/series</code> | <code>match[]</code> with optional time range | JSON list of **labelsets** | Metadata preview/series discovery, not raw samples |

Examples:

~~~bash
# Federation: returns exposition, near-current values.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'

# Instant query: returns JSON, supports PromQL aggregation.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(up{job="node"})'

# Series metadata: returns JSON labelsets, not historical values.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'
~~~

**Two APIs using the name <code>match[]</code> do not return the same output**: <code>/api/v1/series</code> returns labelsets, while <code>/federate</code> returns metrics exposition. Do not confuse <code>match[]</code> with <code>query=</code>, and do not add <code>start/end</code> to <code>/federate</code> expecting historical selection like <code>/api/v1/series</code>.

## 16. Choosing Raw Metrics or Recording Rules?

Federation **only selects series**, so the chosen data model directly impacts load and result correctness.

| Strategy | Benefits | Risks |
|---|---|---|
| Federate raw <code>http_requests_total</code> by <code>instance/pod/route</code> | Retains partial drill-down capability | Many series, heavy bandwidth/TSDB, requires proper reset handling |
| Federate recording metrics aggregated by <code>service,region</code> | Few series, lightweight global queries, stable labels | Cannot reconstruct dropped pod/route detail; depends on source rules |
| Federate both raw and recorded metrics of the same kind | Easy comparison during canarying | Higher cost; dashboards can easily double-count if both are selected |
| Federate only <code>up</code> | Easy per-target health view | No error/latency SLIs; large target counts still consume resources |

### A Source Recording Rule for Selective Federation

~~~yaml
# Rule file on source Prometheus, illustrative:
groups:
  - name: service-federation
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

If a source has 1,000 pods × 100 routes × multiple codes, aggregation can reduce series counts from tens of thousands down to a few dozen per service–region. **Actual numbers depend on post-aggregation labels**; recording rules do not replace retaining raw metrics at the source for debugging.

The destination Prometheus then selects only:

~~~yaml
scrape_configs:
  - job_name: federate-service-slis
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:http_requests(_5xx)?:rate5m",environment="prod"}'
    static_configs:
      - targets: ["prometheus-source:9090"]
~~~

Place recording rules at the **source** so calculations run against full 15s/30s raw samples and accurately detect per-pod counter resets. The destination receives only **one pre-recorded result series** per service/region; it does not run <code>rate()</code> over raw series that were never sent.

## 17. Preserving Valid Math When Aggregating Globally

Suppose two regions produce these recorded values:

~~~text
service:http_requests:rate5m{service="checkout",region="vn"} 120
service:http_requests:rate5m{service="checkout",region="sg"} 80

service:http_requests_5xx:rate5m{service="checkout",region="vn"} 6
service:http_requests_5xx:rate5m{service="checkout",region="sg"} 2
~~~

On the central Prometheus:

~~~promql
# Total request rate by service:
sum by (service) (service:http_requests:rate5m)

# System-wide 5xx ratio from summed numerator and denominator:
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
~~~

Expected results with the illustrative numbers:

~~~text
Global requests/s = 120 + 80 = 200
Global 5xx/s      =   6 +  2 =   8
Global error ratio = 8 / 200 = 4%
~~~

**Do not** take a simple average of the two regional ratios:

~~~text
VN 6/120=5%
SG 2/80=2.5%
(5%+2.5%)/2=3.75%  ← not the system-wide ratio
~~~

If federation duplicates data from HA replicas, both numerator and denominator can be wrong from the start. **Deduplication and region labels** must be sound before aggregating.

### Histograms and Quantiles

You cannot **average per-region p95 values** to get a global p95. With classic histograms, federate **bucket rates** aggregated by <code>le,service,region</code>, sum bucket rates across regions, and only then call <code>histogram_quantile</code> centrally:

~~~yaml
- record: service:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (service, environment, region, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
~~~

Ensure bucket boundaries match across regions. If using native histograms, verify compatibility and bucket schemas before calling <code>sum</code>/<code>histogram_quantile</code>; do not force native histograms into <code>le</code> if they lack classic <code>_bucket</code> series.

## 18. An Anti-Pattern: Directly Federating All Raw Histogram Buckets

Suppose a source has:

~~~text
80 services
20 pods/service
10 routes/pod
6 status values
20 classic histogram buckets
~~~

Estimated bucket series count:

~~~text
80 × 20 × 10 × 6 × 20 = 1,920,000 bucket series
~~~

That excludes <code>_sum</code>, <code>_count</code>, request counters, JVM metrics, and region/environment labels. If the destination config uses:

~~~yaml
params:
  "match[]":
    - '{__name__=~".*_bucket"}'
~~~

that single selector alone can pull **millions of series**, forcing <code>/federate</code> to serialize massive payloads and causing downstream scrape timeouts or TSDB/remote-write overload. Instead, aggregate bucket rates by service/region/`le` at the source and federate only the required recorded metrics.

**Important:** destination-side <code>metric_relabel_configs</code> run **after the response is downloaded and parsed**. If upstream emits millions of series only for downstream to drop them, serialization, network, and parsing costs have already been paid; optimizing **<code>match[]</code> at the source** is the first priority.

## 19. What Components Make Up Federation Resource Costs?

A federation scrape consumes:

1. CPU/IO on the **source Prometheus** to find current matching series, serialize Protobuf/text exposition, and serve HTTP.
2. Network egress/ingress between source and destination.
3. CPU on the **destination** to parse, apply relabeling, validate, and append samples.
4. RAM/index/TSDB WAL/chunks/storage for the extra series stored at the destination.
5. CPU for recording/alerting rules and Grafana queries over federated data.
6. Outbound remote-write bandwidth at the destination if it forwards data to a long-term backend.

A rough model:

~~~text
F = number of series returned by /federate per source
I = federation job scrape interval in seconds
N = number of sources/targets
B = average HTTP payload bytes per response

Scrape HTTP requests/s ≈ N / I
Federated sample rate/s ≈ Σ F_source / I_source
Network payload bytes/s ≈ Σ B_source / I_source
~~~

Example with three sources, each returning 20,000 series at a 30s interval:

~~~text
Total selected series = 3 × 20,000 = 60,000
Destination receives ≈ 60,000/30 = 2,000 samples/s
HTTP requests        ≈ 3/30 = 0.1 requests/s
~~~

Compare that to each source returning 300,000 raw series:

~~~text
900,000/30 = 30,000 samples/s
~~~

That is roughly a **15× difference in sample ingestion rate**. Still, <code>60,000 selected series</code> carries head cardinality overhead; if labels change constantly, churn can push newly created series far higher than estimated.

## 20. Federation Cadence and Data Resolution

The source scrapes raw metrics every 15s and writes recording rules every 30s. The destination calls <code>/federate</code> every 60s. As a result:

- Downstream receives no intermediate recording points between two federation scrapes.
- If the source rule evaluates every 30s, downstream captures some points, **not every 30s point**.
- A central alert calling <code>rate()</code> on a federated raw Counter can become unstable due to sparse data, timestamp skew, and missing samples.
- With precomputed recorded rates from the source, central dashboards/alerts can query the recorded value directly without running <code>rate()</code> a second time.

Example:

~~~promql
# Correct: this metric is ALREADY a rate/second; do not call rate() again.
service:http_requests:rate5m

# Semantically wrong: rate(rate) is the derivative of requests/second.
rate(service:http_requests:rate5m[5m])
~~~

Similarly, <code>service:http_requests:rate5m</code> is a **computed Gauge**, so calling <code>increase()</code> on it does not count events like it would on a raw Counter.

## 21. Staleness, Lookback, and Stale Values

PromQL instant vector selectors search for the **most recent valid sample** within the lookback window—commonly **5 minutes** by default—unless a staleness marker hides the series sooner.

At the source:

~~~text
12:00:00  service:http_requests:rate5m = 120
12:00:30  service:http_requests:rate5m = 118
12:01:00  rule evaluation fails / sample stops updating
12:01:15  downstream calls /federate
~~~

Depending on staleness, rule evaluation, and timestamps, federation may **omit the series** or return the most recent valid value within lookback if not yet marked stale. Do not assume “it always returns 118” or “it always returns empty” without checking the source's staleness and target mechanics.

A major risk: a dashboard panel may continue showing a value from an **old upstream sample** if downstream reuses the same timestamps or overwrites timestamps. Therefore, you should:

- Monitor **source scrapes and federation targets**, not only whether a metric exists.
- Inspect actual sample timestamps, age relative to now, `up`/health, and rule evaluation failures.
- For critical alerts, include **No data/absent** signals rather than converting empty vectors to 0 and assuming the system is safe.
- Do not blindly tweak <code>honor_timestamps</code> or <code>lookback_delta</code> to mask gaps.

### Source <code>up</code> Differs from Federation Job <code>up</code>

The destination Prometheus can have two distinct meanings:

~~~text
# Federated metric from the source:
up{job="checkout",instance="checkout-pod-a:8080"} 0

# Metric self-generated for the destination's federate scrape:
up{job="federate-selected",instance="source-prometheus-vn:9090"} 1
~~~

These two metrics describe **two different connection paths**. Federation job <code>up=1</code> only indicates that the source endpoint responded cleanly to the scrape; it **does not guarantee** that every original target on the source has <code>up=1</code>.

## 22. Native Histograms via Federation Require Protobuf Scraping

Official Federation and Native Histograms documentation notes that to **federate native histograms**, the destination Prometheus must enable:

~~~yaml
scrape_configs:
  - job_name: "federate-native-hist-lab"
    metrics_path: "/federate"
    scrape_interval: 30s
    scrape_timeout: 10s
    honor_labels: true
    scrape_native_histograms: true
    params:
      "match[]":
        - '{__name__="http_request_duration_seconds",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

When <code>scrape_native_histograms</code> is enabled, Prometheus prefers or negotiates an appropriate **Protobuf exposition** format to carry histogram samples, depending on version and <code>scrape_protocols</code>. Native histograms cannot be preserved over an exposition format that supports only float samples.

### Conditions That Must Still Be Verified

1. The exporter is properly instrumented for histograms and the source Prometheus **is ingesting native samples**.
2. Source <code>/federate</code> selects the histogram metric.
3. The running destination version supports native histograms and Protobuf scraping.
4. The <code>scrape_native_histograms: true</code> setting actually applies to the **federation job**.
5. <code>honor_labels</code>, timestamps, collisions, and histogram schemas do not drop data.
6. The downstream query engine/Grafana understands the ingested histogram type.

Do not infer from classic <code>_bucket</code> metrics being federated that native histograms are also being federated.

## 23. Mixed Float and Histogram Samples Can Share a Metric Name

A dataset may contain **both float samples and native histogram samples** under the same metric name (for example, during instrumentation migration). Federation documentation notes that responses may contain **multiple metric families with the same name but different types**. For technical reasons, float samples are federated as <code>untyped</code>, while histogram samples retain histogram type information.

This **does not strictly conform to standard Protobuf exposition rules**, but Prometheus handles and ingests the documented cases properly.

Implications:

- A custom parser or gateway expecting **only one metric family/type per name** may throw errors.
- An intermediate exporter or converter may silently drop histogram or float samples.
- A dashboard looking only at metric name cannot tell whether a series at a given timestamp is float or histogram.
- Not every PromQL operation for floats works on native histograms.

To handle this, use **tested compatible source and destination Prometheus versions**, and do not route federation responses through type-converting middleware without testing both sample types.

### NHCB (Native Histogram with Custom Buckets)

Native Histograms documentation also describes how **NHCBs can be rendered as classic float histogram series on <code>/federate</code>**. If the destination is configured to convert classic histograms back to NHCB on scrape, the native representation can be recovered, but verify:

- Consistency of <code>_bucket/_sum/_count</code> after conversion.
- Not ingesting both classic and NHCB simultaneously into conflicting metric identities.
- Schema/quantile support in your Prometheus version.
- Identity/label mismatches if data has mixed types.

**Do not treat NHCB over federation as a “byte-for-byte identical” guarantee** across all histogram representations. Test with synthetic data and compare quantiles, counts, and sums before using it for SLOs.

## 24. Securing the <code>/federate</code> Endpoint

A Federation endpoint can expose metric names and labels detailing services, environments, topology, cloud regions, internal hostnames, and even sensitive data if unsafe labels were instrumented. Even though it is an HTTP GET, it is still **reading operational data**.

Recommendations:

1. Do not expose Prometheus web endpoints to the public Internet without strong justification and protection layers.
2. Use internal networks, TLS, authentication, and proper authorization between downstream and upstream.
3. Restrict access by service account/namespace/tenant identity; do not reuse unnecessary admin privileges.
4. Do not let downstream scrape all jobs via broad <code>match[]</code> selectors just because TLS is enabled; **least data** is as important as least privilege.
5. Never put tokens or passwords in URLs, Git, or Markdown; use a secret provider or credentials files.
6. Review series limits, timeouts, network firewalls, query limits, and access-auditing policies.
7. If the source sits behind a proxy, verify that the <code>/federate</code> route, repeated <code>match[]</code> query params, and URL encoding are not broken by the proxy/WAF.

### TLS/Auth Configuration on the Destination Prometheus

~~~yaml
# Example in a managed environment; TLS CA and bearer token are internal files.
scrape_configs:
  - job_name: federate-secure
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*:rate5m"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/source-token
    tls_config:
      ca_file: /etc/prometheus/certs/source-ca.pem
    static_configs:
      - targets: ["source-prometheus.internal:9090"]
~~~

This is an **example config** showing where auth belongs, not permission to expose endpoints or alter production TLS. Filesystem paths must exist inside the **destination Prometheus process/container**. Do not use <code>insecure_skip_verify: true</code> as a permanent workaround for CA errors.

## 25. Match Selectors and Regex Cost

When using:

~~~text
match[]={__name__=~"service:.*"}
~~~

Prometheus must look up all series whose names match the regex. If metric names or label value cardinality are large, selecting too many series can generate a **massive HTTP response**, hit timeouts, or spike source CPU.

Choose tighter selectors:

~~~text
match[]={__name__=~"service:http_requests(_5xx)?:rate5m",environment="prod",cluster=~"cluster-vn|cluster-sg"}
~~~

And consider explicit metric name lists:

~~~yaml
params:
  "match[]":
    - 'service:http_requests:rate5m{environment="prod"}'
    - 'service:http_requests_5xx:rate5m{environment="prod"}'
~~~

In both cases, **knowing the expected series count and labelsets upfront** matters more than writing a shorter regex. Regex cost varies with TSDB postings, matcher count, active series, and churn; benchmark before deploying to large topologies.

### Do Not Use <code>metric_relabel_configs</code> as the Primary Filter

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "debug_.*"
    action: drop
~~~

This rule prevents writing certain samples to the downstream TSDB **after scraping the source**, but does not make the source return a smaller response. **Narrow <code>match[]</code> first**, and only use metric relabeling for remaining local filtering needs.

## 26. Not Every Endpoint Should Be Scraped at the Same Cadence

A federation job has:

~~~yaml
scrape_interval: 30s
scrape_timeout: 15s
~~~

If upstream takes 18 seconds to return 100,000 series, downstream can experience repeated **scrape timeouts**; <code>up{job="federate-selected",...}=0</code> and no samples are ingested even though original source targets remain healthy.

Raising <code>scrape_timeout</code> to 30 seconds while keeping a 30s interval will not solve underlying source/destination overload. Consider:

- Reducing the number of series selected via <code>match[]</code>.
- Federating pre-aggregated recording rules.
- Splitting sources/jobs with different workloads if the data contract allows.
- Scaling source/destination or adjusting intervals to match freshness requirements.
- Monitoring <code>/federate</code> endpoint latency and CPU/network on both sides.
- Evaluating payload size, native histogram overhead, and intermediate proxy/LB timeouts.

With native histograms, one histogram sample can consume more bytes than a float sample; **do not multiply series count solely by float byte size** when sizing bandwidth.

## 27. Signals to Monitor on the Destination Prometheus

Automatically generated per-scrape-target metrics:

~~~promql
# Is the source /federate endpoint scraping successfully?
up{job="federate-selected"}

# Duration of the most recent federation scrape.
scrape_duration_seconds{job="federate-selected"}

# Number of samples in the most recent successful scrape response.
scrape_samples_scraped{job="federate-selected"}

# Number of samples remaining after metric relabeling.
scrape_samples_post_metric_relabeling{job="federate-selected"}

# Number of newly added series (churn) per scrape.
scrape_series_added{job="federate-selected"}
~~~

Availability of these gauges/counters depends on Prometheus version and target presence. Some versions also expose:

~~~promql
scrape_body_size_bytes{job="federate-selected"}
scrape_timeout_seconds{job="federate-selected"}
~~~

Extended metrics may require enabling <code>extra_scrape_metrics</code> and checking your version. <code>scrape_body_size_bytes</code> reflects the uncompressed response body size per its semantics, not necessarily compressed bytes over the wire when HTTP compression is enabled.

### Downstream TSDB Ingestion Rate

~~~promql
# Total sample append rate into the destination Prometheus head.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Total head series.
prometheus_tsdb_head_series

# Series created in head per second (churn estimate).
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

These are **destination self-metrics**, not isolated to federation; if the destination scrapes other exporters, break down by job/target to isolate federation impact. Widening <code>match[]</code> can drive up <code>scrape_samples_scraped</code>, head cardinality, and disk growth simultaneously.

## 28. Verifying Freshness with `timestamp()`

When downstream preserves original timestamps:

~~~promql
# Current sample age of the federated metric, in seconds.
time() - timestamp(service:http_requests:rate5m{service="checkout"})
~~~

An abnormally high value can indicate stalled source recording rules, infrequent federation scrapes, clock skew, rule evaluation delays, or stale samples. Evaluate this alongside:

- <code>up</code> of the federation job and source targets.
- Source rule evaluation duration/failures.
- <code>scrape_duration_seconds</code> and <code>lastScrape</code> at the destination.
- Actual timestamps in instant/range queries.

**Do not assume one universal freshness threshold for all metrics**. A 1-minute recording rule combined with a 2-minute federation job has different natural latency than a 15-second job. Set alert thresholds from the full pipeline latency and test losing a scrape.

## 29. Lab A — Inspecting <code>/federate</code> Using GET Only

**Goal:** inspect the endpoint, selectors, and output **without modifying configs or writing data**. This lab can run on a sandbox Prometheus or one where you have **read** permission; replace <code>127.0.0.1:9090</code> with an authorized endpoint.

### Step 1 — Running Version and Loaded Config

~~~bash
# READ-ONLY: check version before choosing options.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: inspect loaded config; keep sensitive details private.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Do not paste outputs containing secret references or internal URLs into public tickets. If you lack permission to view status/config, you can still run the <code>/federate</code> steps alone within your permissions.

### Step 2 — Previewing Labelsets Before Federation

~~~bash
# READ-ONLY: /series returns labels only and may include historical series.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

# READ-ONLY: instant query returns samples currently present at query time.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

**Difference:** <code>/series</code> may return old labelset metadata that no longer has active samples in an instant query. Therefore, do not treat the labelset count from <code>/series</code> as an exact guarantee of how many series <code>/federate</code> will return at another moment.

### Step 3 — Calling Federation with a Proper Selector

~~~bash
# READ-ONLY:
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}'
~~~

Verify:

- HTTP 2xx status and response is metrics exposition, not JSON.
- Series with <code>job="prometheus"</code> have expected identities and labels?
- Sample timestamps are present and reasonable?
- One or more metric families returned, or empty due to selector mismatch?

### Step 4 — Using Two <code>match[]</code> Parameters for Union

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}'
~~~

Compare the response with the two individual requests. There is no “AND across two metric names”; what is demonstrated is the **union**.

**Lab A PASSES** when you can explain the three distinct outputs of <code>/series</code>, <code>/query</code>, and <code>/federate</code>, and verify that <code>match[]</code> is URL-encoded and behaves as OR. **Do not call TSDB-mutating endpoints** or enable lifecycle/admin flags for this lab.

## 30. Lab B — Practicing OR vs. AND on a Synthetic Table

Suppose the source holds:

| Series | Metric name | service | environment | region |
|---|---|---|---|---|
| A | <code>http_requests_total</code> | checkout | prod | vn |
| B | <code>http_requests_total</code> | checkout | staging | vn |
| C | <code>http_requests_total</code> | billing | prod | vn |
| D | <code>http_requests_total</code> | billing | staging | sg |
| E | <code>service:http_requests:rate5m</code> | checkout | prod | vn |
| F | <code>service:http_requests:rate5m</code> | checkout | prod | sg |

Count manually:

~~~text
Set X: {service="checkout"}            → A, B, E, F
Set Y: {environment="prod"}           → A, C, E, F

X ∪ Y (two match[] URL params)        → A, B, C, E, F
X ∩ Y (one selector, two matchers)    → A, E, F
~~~

Compare:

~~~bash
# OR: checkout series OR all prod series.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={service="checkout"}' \
  --data-urlencode 'match[]={environment="prod"}'

# AND: only checkout in prod.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={service="checkout",environment="prod"}'
~~~

The example illustrates **logic over a hypothetical dataset**; actual output on a lab server depends on what series exist there. You should be able to explain why the two requests are **not equivalent** and estimate the cardinality savings of combining conditions properly.

## 31. Lab C — Canary Federation Between Two Sandbox Prometheus Servers

**Prerequisites:** prepare **two authorized sandbox Prometheus servers**. The source has synthetic data; the destination uses a dedicated TSDB path receiving no production traffic. Do not add experimental federation configs on a shared production cluster.

### Step 1 — Source Prepares Labeled Metrics

For example, the source holds:

~~~text
lab_requests_total{service="checkout",environment="lab",region="vn"}
lab_requests_total{service="billing",environment="lab",region="vn"}
lab_queue_depth{service="checkout",environment="lab",region="vn"}
~~~

To observe reliable results, ensure continuous samples across multiple scrape cycles. If the fixture has no counter resets or is missing labels, document that in your baseline.

### Step 2 — Preview via GET

~~~bash
curl -g -fsS --get 'http://SOURCE_HOST:9090/federate' \
  --data-urlencode 'match[]=lab_requests_total{service="checkout",environment="lab"}'
~~~

Proceed only if the selector returns the expected series with sample timestamps and exposes no sensitive data.

### Step 3 — Destination Configuration

~~~yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: "fed-checkout-lab"
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: "/federate"
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - 'lab_requests_total{service="checkout",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

This is a **lab config file**, not a replacement for production jobs. Use the proper DNS/port of the source sandbox reachable from the destination.

### Step 4 — Validate and Deploy

~~~bash
# SANDBOX: use a promtool version matching your Prometheus binary.
promtool check config /etc/prometheus/prometheus.yml
~~~

Apply/reload through your sandbox's authorized management workflow. If using <code>POST /-/reload</code>, the lifecycle endpoint must be enabled and protected; do not enable it carelessly in production. You do not need to enable the TSDB Admin API to practice federation.

### Step 5 — Readback via Destination API

~~~bash
# READ-ONLY: inspect federation target.
curl -fsS 'http://DEST_HOST:9090/api/v1/targets?state=active'

# READ-ONLY: query series ingested via federation.
curl -fsS --get 'http://DEST_HOST:9090/api/v1/query' \
  --data-urlencode 'query=lab_requests_total{service="checkout",environment="lab"}'
~~~

Record <code>lastScrape</code>, <code>lastError</code>, <code>health</code>, actual labels, timestamps, and sample rate. Wait through several source/destination cycles to verify periodic sample ingestion.

### Step 6 — Verify Exact Scope

- Checkout lab series are present.
- Billing and queue depth series from the source are absent under this selector, **unless scraped by the destination from another source**; verify provenance cleanly.
- Source and destination are not accidentally writing to the same TSDB path.
- <code>up{job="fed-checkout-lab"}</code> is present and scraping cleanly.
- Downstream raw sample rate matches expectations, with no duplicate target jobs.

**Lab C PASSES** when downstream preserves expected labels/timestamps and selected series appear without pulling out-of-scope series, and you have a rollback plan for the destination config. A metric not appearing instantaneously after reload does not prove a bug; check readiness, scrape cycles, and timestamps.

## 32. Lab D — Federating a Recording Rule Instead of Raw Counters

At the source, raw Counters exist:

~~~text
lab_requests_total{service="checkout",environment="lab",instance="a"}
lab_requests_total{service="checkout",environment="lab",instance="b"}
lab_requests_total{service="billing",environment="lab",instance="a"}
~~~

Create a **recording rule in the source sandbox**:

~~~yaml
groups:
  - name: federation-lab
    interval: 30s
    rules:
      - record: service:lab_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(lab_requests_total[5m])
          )
~~~

After the rule evaluates successfully with sufficient raw Counter samples:

~~~bash
# READ-ONLY: check recorded series at the source.
curl -g -fsS --get 'http://SOURCE_HOST:9090/federate' \
  --data-urlencode 'match[]=service:lab_requests:rate5m{service="checkout",environment="lab"}'
~~~

Downstream selects this recorded metric in <code>params.match[]</code> instead of raw Counters to reduce labels and series. Query <code>service:lab_requests:rate5m</code> directly on the destination; **do not call <code>rate</code> again** on a metric that is already a request rate.

**Lab D PASSES:** you have measurements explaining the cardinality drop from removing <code>instance</code>, preserving <code>requests/second</code> units, and avoiding double-rate errors. If a 5xx ratio is needed, record two series (numerator and denominator) with matching windows and labels to divide accurately.

## 33. Lab E — Conditional Native Histograms over Federation

Perform this only when both Prometheus sandboxes support native histograms, the exporter/fixture actually emits native samples, and <code>scrape_protocols</code> are configured appropriately.

### Two Approaches

~~~yaml
# Approach A: requires native histograms, Protobuf scrape.
scrape_configs:
  - job_name: "fed-native-hist"
    metrics_path: /federate
    scrape_native_histograms: true
    honor_labels: true
    params:
      "match[]":
        - '{__name__="lab_request_duration_seconds",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

~~~yaml
# Approach B: versions without native histogram support;
# do not expect identical fidelity when receiving classic float buckets only.
scrape_configs:
  - job_name: "fed-classic-hist"
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"lab_request_duration_seconds_(bucket|sum|count)",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Run **each approach in an isolated environment** with its corresponding dataset; do not run them side-by-side writing into overlapping series labelsets before evaluating quantiles.

### Comparison

~~~promql
# Native histogram:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(lab_request_duration_seconds{environment="lab"}[5m])
  )
)

# Classic buckets:
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_request_duration_seconds_bucket{environment="lab"}[5m])
  )
)
~~~

**Do not expect the two p95 results to match identically**: bucket layouts/estimation and underlying data may differ. Verify histogram sample type, count/sum, bucket coverage, warning annotations, and labels. Remember NHCB constraints and mixed float/histogram same-name cases covered in section 23.

**Lab E PASSES** when results match each type's semantics and you have evidence of Protobuf negotiation/scrape path. If the **source** lacks native histograms, that is an unmet lab prerequisite, not evidence that federation is broken.

## 34. Case Study — Two <code>match[]</code> Parameters Multiply Cardinality Several-Fold

A team wants to ship **checkout production** metrics from a regional Prometheus to central. Initial configuration:

~~~yaml
params:
  "match[]":
    - '{service="checkout"}'
    - '{environment="prod"}'
~~~

The team assumed the two list entries acted as two simultaneous requirements. In reality, the endpoint selects:

~~~text
(all series with service="checkout")
OR
(all series with environment="prod")
~~~

The result pulls metrics for every production service, including JVM, node, exporter, and raw histogram bucket metrics. The source burns extra CPU serializing responses, downstream <code>scrape_samples_scraped</code> jumps abruptly, HTTP scrapes take many seconds, central WAL/head cardinality grows, and timeouts or No data can follow.

### Remediation Workflow

1. **Do not immediately raise timeouts** and do not wipe TSDB data with the Admin API.
2. Capture baselines from the source via GET/instant queries for both selectors; count expected labelsets.
3. Confirm the actual requirement is **checkout AND prod**.
4. Fix into **one** selector:

   ~~~yaml
   params:
     "match[]":
       - '{service="checkout",environment="prod"}'
   ~~~

5. Better yet, select **specific metric names or recording rules** if all checkout metrics are not needed.
6. Run <code>promtool check config</code>, canary, and check response size, series count, and ingestion at the destination.
7. Note that previously created series age out according to **retention**; fixing the selector stops new unintended ingestion but **does not delete history** already written.

**Lesson:** repeated <code>match[]</code> parameters mean **OR**, while matchers inside one <code>{...}</code> mean **AND**. This is both a correctness issue and a TSDB cost issue.

## 35. Case Study — Wrong <code>honor_labels</code> Breaks Grafana and Alerts

Source has:

~~~text
up{job="node",instance="node-vn-1:9100"} 1
~~~

Destination configures:

~~~yaml
- job_name: federate-node
  metrics_path: /federate
  honor_labels: false
  params:
    "match[]":
      - 'up{job="node"}'
  static_configs:
    - targets: ["source-prometheus-vn:9090"]
~~~

After scraping, the destination sees:

~~~text
up{
  job="federate-node",
  instance="source-prometheus-vn:9090",
  exported_job="node",
  exported_instance="node-vn-1:9100"
}
~~~

Dashboards querying <code>up{job="node"}</code> go empty, even though <code>up{job="federate-node"}</code> for the federation scrape itself stays at 1.

### Analysis and Fix

- Distinguish **source <code>up</code>** from **destination scrape <code>up</code>**.
- Inspect <code>exported_job/exported_instance</code> on ingested metrics.
- Set <code>honor_labels: true</code> on the **federation scrape job** per Prometheus docs.
- Review external labels and verify no collisions/duplicates occur across source HA replicas.
- Update panels/alerts to match the proper labels and compare local vs. destination queries.
- Do not blindly flip all Prometheus scrape jobs globally to <code>honor_labels: true</code>; apply it specifically to federation use cases.

**Lesson:** an endpoint returning valid data can still break **label semantics** if downstream overwrites <code>job/instance</code>.

## 36. Case Study — Filtering by <code>external_labels</code> Produces an Empty Response

Source config has:

~~~yaml
global:
  external_labels:
    cluster: cluster-vn
~~~

However, series in the local TSDB only carry:

~~~text
up{job="node",instance="node-vn-1:9100"}
~~~

An engineer notices <code>cluster="cluster-vn"</code> in a federation response and changes the selector to:

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={cluster="cluster-vn"}'
~~~

The response suddenly comes back empty. The likely cause is that **external labels are added after local series selection occurs**. Selector <code>cluster="cluster-vn"</code> searches labels stored in the source TSDB and finds none.

### How to Verify

~~~bash
# READ-ONLY: verify actual local labels.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'

# READ-ONLY: inspect source response and external labels appended on export.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'
~~~

Instead of matching an external-only cluster label, target the <code>cluster-vn</code> source directly in <code>static_configs.targets</code> and match metrics/labels actually stored locally. Once downstream ingests the external label, Grafana can query <code>up{cluster="cluster-vn"}</code> at the **destination**, provided labels are preserved.

**Do not modify all instrumentation to add a cluster label to every raw metric unnecessarily**; doing so can raise costs or cause label confusion. Preserve labels through your contract and preview results.

## 37. Runbook When <code>/federate</code> Does Not Return Expected Results

| Symptom | Questions to check | Action |
|---|---|---|
| HTTP 400 from source | Missing <code>match[]</code>, invalid selector, range/expression used? | Call a valid instant selector, URL-encoded |
| HTTP 404 | Are <code>metrics_path</code>, proxy route, or base path right? | Check upstream route and HTTP logs |
| HTTP 401/403 | Are token/TLS/auth/tenant valid? | Request proper permissions; never bypass auth |
| HTTP 200 but empty body | Does source have current series? Selector too tight or external-only label? | Compare <code>/query</code> and <code>/series</code>; check external labels |
| Body too large | Broad <code>match[]</code>, raw histograms, dynamic labels? | Select recording rules and narrow metric names |
| Destination <code>up=0</code> | Source timeout, protocol mismatch, error response? | Check <code>/api/v1/targets</code>, `lastError`, and duration |
| <code>exported_job</code> appears | Is <code>honor_labels</code> false? | Enable true only on the federation job |
| Duplicate series | Two sources/HA/labels causing collisions? | Check `cluster`/`region`/`replica` contract and jobs |
| Grafana sees different labels than source | Downstream target labels or metric relabeling? | Read back labelsets and pipeline |
| Raw `rate` empty | Federation interval too long for window? | Widen window or federate recorded rate |
| Nonsensical `rate` spike | Calling `rate` on a recorded rate, or resets/duplicates? | Check units and series lineage |
| Native histogram missing | Protobuf scrape and <code>scrape_native_histograms</code> enabled? | Test sample types locally and at destination |
| NHCB becomes classic | Version-specific federation rendering/conversion? | Verify buckets/count/sum and query semantics |
| Delayed timestamp | Source rule delay, scrape cadence, source stale? | Check <code>time()-timestamp(...)</code>, `up`, and rule health |
| Metric drops between scrapes | Source target stale/label churn or scrape timeout? | Check source and destination target health |
| Central disk bloating | Too many selected series, insufficient retention/capacity? | Narrow `match[]`, measure head/append rate |
| Source CPU spikes | Selecting many series, serializing large payloads | Benchmark `/federate` and reduce load |
| Global alert inaccurate | Bad ratio/quantile math or HA double-counting | Sum numerator/denominator, bucket rates, dedup |
| Present in source raw, missing at destination | Config not reloaded, wrong selector, federation scrape failed? | Inspect runtime config and target health |
| <code>/series</code> has metric, <code>/federate</code> empty | Metadata exists but no current instant sample | Query instantaneously, check staleness and timestamps |

**Diagnostic order:** endpoint/permissions → selector/instant data → exposition/protocol → target scrape config → labels/timestamps → TSDB ingestion → PromQL/Grafana → capacity. Do not tweak <code>honor_labels</code>, timeouts, selectors, and relabeling all at once or you will lose root-cause visibility.

## 38. Self-Assessment Questions with Answers

**1. Is Federation a mechanism where Prometheus pushes all raw data to a backend?**

**Answer:** No. The **destination Prometheus pulls** selected current series from the source's <code>/federate</code>; it does not replicate the full historical TSDB.

**2. What is the primary endpoint for federation?**

**Answer:** <code>GET /federate</code>.

**3. At least how many <code>match[]</code> parameters are required?**

**Answer:** At least **one**.

**4. Can a <code>match[]</code> value accept a full PromQL expression like <code>sum(rate(...))</code>?**

**Answer:** No; it must be an **instant vector selector**. Computed results must be written via source recording rules or queried via the Query API.

**5. What does <code>match[]=up</code> mean?**

**Answer:** Selects time series named <code>up</code> that currently have valid values at the source, regardless of job/instance (unless further constrained).

**6. Do two <code>match[]</code> parameters combine with AND or OR?**

**Answer:** **OR (union)**. A series matching **any** selector is selected.

**7. How do you express “checkout AND production”?**

**Answer:** Write **one** selector <code>{service="checkout",environment="prod"}</code>, not two separate <code>match[]</code> parameters.

**8. Which matcher selects only metric names starting with <code>service:</code>?**

**Answer:** <code>{__name__=~"service:.*"}</code> (anchored RE2 regex).

**9. Is <code>match[]</code> a range selector like <code>metric[5m]</code>?**

**Answer:** No. The <code>[]</code> in <code>match[]</code> is part of the query parameter name indicating it can repeat; its value remains an instant selector.

**10. Why is <code>{job=~".*"}</code> inappropriate for selecting everything?**

**Answer:** Every matcher can match the empty string, so the selector violates PromQL rules; moreover, federating all metrics is unsafe for cost.

**11. How should curl encode a <code>match[]</code> containing braces and quotes?**

**Answer:** Use <code>curl -g --get --data-urlencode 'match[]=...'</code>.

**12. Why is <code>metrics_path: /federate</code> needed on the destination scrape job?**

**Answer:** Scraping the default <code>/metrics</code> on a source Prometheus only retrieves **Prometheus self-metrics**, not selected source TSDB series for federation.

**13. In YAML, is <code>params."match[]"</code> with two strings equivalent to two repeated HTTP params?**

**Answer:** Yes; Prometheus emits repeated <code>match[]</code> URL parameters, and the endpoint computes their union.

**14. Why is <code>honor_labels: true</code> recommended?**

**Answer:** It preserves <code>job/instance</code> and existing source labels instead of overwriting them with the destination's scrape job/target, avoiding unintended <code>exported_job/exported_instance</code> labels.

**15. Does <code>honor_labels: true</code> handle duplicate HA replicas automatically?**

**Answer:** No. You need a `cluster`/`replica` label contract and an authoritative source or deduplication architecture.

**16. Will an external label <code>cluster="vn"</code> visible in a federation response always match <code>match[]={cluster="vn"}</code> at the source?**

**Answer:** No. If it exists only in <code>global.external_labels</code> and is not stored in the TSDB, it may be **added after series selection**, so the source selector will not find it.

**17. What is the usual default for <code>honor_timestamps</code>?**

**Answer:** <code>true</code>; the destination Prometheus uses the exposition-provided timestamp rather than recording the scrape timestamp.

**18. Why should you not set <code>honor_timestamps: false</code> to hide a stale source?**

**Answer:** It replaces the original timestamp with the destination scrape timestamp, making stale samples look fresh and skewing queries/alerts.

**19. Source scrapes every 15s, destination federates every 60s: does the destination get all 15s samples?**

**Answer:** No. <code>/federate</code> returns only each series's current value at GET time, not intermediate points between federation scrapes.

**20. Does setting destination retention to 90d backfill 90d of history from the source?**

**Answer:** No. Retention only governs how long **destination-ingested** samples are kept; it does not recover points the source never federated.

**21. How does <code>/api/v1/series?match[]=...</code> differ from <code>/federate</code>?**

**Answer:** <code>/series</code> returns JSON **label metadata**, potentially including older series; <code>/federate</code> returns **metrics exposition of current samples**.

**22. How do you federate <code>sum(rate(...))</code>?**

**Answer:** Create a **recording rule** at the source and select the recorded metric name with <code>match[]</code> once it exists.

**23. Destination receives <code>service:http_requests:rate5m</code>. Should it call <code>rate(metric[5m])</code> again?**

**Answer:** No. It is already a rate/second; taking a second rate alters units and meaning.

**24. To compute a system-wide error ratio across regions, is averaging regional ratios accurate?**

**Answer:** Generally no. You need **sum(error-rate) / sum(request-rate)** with aligned labels and coverage, avoiding HA double counting.

**25. To compute global p95 from classic buckets, can you average regional p95 values?**

**Answer:** No. Aggregate **bucket rates** by <code>le</code> and relevant labels, then call <code>histogram_quantile</code>.

**26. Where is <code>scrape_native_histograms: true</code> configured when federating native histograms?**

**Answer:** In the **destination-side scrape config** to prefer/receive Protobuf exposition; the source must also have ingested native histograms.

**27. Why does <code>up{job="federate"} == 1</code> not guarantee all source targets are healthy?**

**Answer:** It only reflects a successful scrape of <code>/federate</code>; federated <code>up</code> metrics from the source may have different <code>job</code> labels and down targets.

**28. What issue can a custom downstream parser hit when a metric has both float and histogram samples under the same name?**

**Answer:** The federation response can contain multiple metric families with the same name but different types; an incompatible parser may reject or drop data.

**29. Do NHCBs always keep their native representation through federation?**

**Answer:** No. Prometheus docs note NHCBs are rendered as classic floats in federation, and the scraper may optionally convert back to NHCB depending on config/version.

**30. What problems can a broad <code>match[]={job="api"}</code> cause?**

**Answer:** It pulls all metrics for that job, including buckets and high-cardinality labels; HTTP payloads and downstream TSDB size surge, risking timeouts.

**31. Does <code>metric_relabel_configs</code> at the destination reduce HTTP payload from the source?**

**Answer:** No; it runs after the response is downloaded and parsed. Narrowing <code>match[]</code> upfront is better.

**32. When <code>/federate</code> returns empty, can you conclude the source never had the series?**

**Answer:** No. Historical metadata may exist, yet there may be no current sample, the series may be stale, the label may be external-only, or the selector/permissions may be wrong.

**33. If you get HTTP 400 from a bad selector, should you increase <code>scrape_timeout</code>?**

**Answer:** No. Fix instant selector syntax, URL encoding, and <code>match[]</code>.

**34. If destination head series spike sharply after expanding <code>match[]</code>, what is the first step?**

**Answer:** Roll back/narrow the selector, adopt recording rules or selective metrics, and review source/destination capacity and series identities.

**35. What is a core security principle for federation?**

**Answer:** Use HTTPS, authentication, internal networking/least privilege, and expose only the **necessary series**, never leaving Prometheus endpoints public.

## 39. Pre-, During-, and Post-Operation Checklist for Federation

| Phase | Check | PASS criteria |
|---|---|---|
| **Pre** | Correct source Prometheus, hostname, port, protocol, tenant? | No cluster/HA replica mix-up |
| Pre | Clear rationale for federation over Remote Write / remote query? | Clear global/cross-service need |
| Pre | Target metric families/recording rules identified? | List is small and has owners |
| Pre | Every <code>match[]</code> is a valid instant selector? | <code>curl -g --get --data-urlencode</code> returns right data |
| Pre | Multiple selectors intentionally **OR**? | No confusion with AND across service/environment |
| Pre | Label matchers in selectors actually exist in **local source TSDB**? | No filtering on external-only labels |
| Pre | Source timestamps, lookback, rule schedules understood? | No promise of full history copying |
| Pre | Series cardinality/payload/timeout sized? | Baseline and budget defined |
| Pre | `job`/`instance`, `cluster`/`region`/`replica` contracts clear? | No collisions or HA double-counting |
| Pre | TLS/auth/secrets and network access properly configured? | Not public / no CA bypass |
| Pre | Need native histograms or NHCB? | Version, Protobuf scrape, and conversion tested |
| Pre | Source recording rules apply `rate` before `sum`? | Correct units/math, no double rate |
| **During** | Changes made via GitOps/Operator/config owner? | No ad-hoc edits inside containers |
| During | <code>promtool check config</code> passes? | Valid YAML on compatible binary |
| During | Canaried one small job/source first? | Response labelsets/samples within scope |
| During | Destination <code>/api/v1/targets</code> shows source healthy? | Empty `lastError`, duration within budget |
| During | <code>scrape_samples_scraped</code>, head series, append rate stable? | No unexpected cardinality jump |
| **Post** | Destination has only expected metrics? | Queried raw/recorded labelsets |
| Post | <code>honor_labels</code> preserves labels? | No unintended <code>exported_job</code> |
| Post | Timestamps/freshness accurate? | Compared source/destination via <code>timestamp()</code> |
| Post | Global error ratio/quantiles accurate? | Sum numerator/denominator, bucket math |
| Post | Not pulling duplicate HA replicas? | Dedup/authoritative policy enforced |
| Post | Grafana/alerting handles No data properly? | Missing telemetry not treated as healthy |
| Post | Disk/WAL/CPU/network headroom on both source and destination? | No timeouts or resource exhaustion |
| Post | Rollback restores scrape config cleanly? | Owner, diff, and incident notes ready |

**Mandatory rollout stop conditions:** unexplained matched series sets, sudden response growth, label collisions/double counting, source or destination timeouts, lost histograms, or wrong SLO alerts. Narrow scope and restore a safe config before continuing.

## 40. Official References

The references below were verified against **current Prometheus docs** when authoring this lesson. For systems pinned to a fixed release, prioritize docs matching that release, especially for native histograms, Protobuf, and scrape configuration:

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service patterns, <code>/federate</code> endpoint, required <code>match[]</code>, union across selectors, <code>honor_labels</code>, and scrape config examples.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, <code>metrics_path</code>, <code>params</code>, <code>honor_labels</code>, <code>honor_timestamps</code>, external labels, auth/TLS, <code>scrape_native_histograms</code>, and <code>metric_relabel_configs</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, label matching, anchored regexes, lookback, staleness, and PromQL structure.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code>, <code>/api/v1/series</code>, status/config, target health.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): native histograms over federation/Protobuf, mixed float/histogram types, and NHCB rendering/conversion.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): classic text/Protobuf exposition, labels, and timestamps.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): <code>rate</code> expressions, aggregations, labels, and evaluation intervals.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, No data, and impact of missing samples.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>histogram_quantile</code>, <code>timestamp</code>, and range functions.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB chunks, WAL, retention, and limits of ingesting extra series.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): data exposure risks via HTTP endpoints and access restriction principles.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric/label standards and cardinality control.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configs before reload/rollout.

In all examples, <code>source-prometheus</code>, <code>checkout</code>, timestamps, and values are **illustrative data**; mutating lab exercises are strictly for **authorized sandboxes**. No TSDB admin API calls or production changes were executed while writing this documentation.

## 41. Conclusion

<code>/federate</code> is the endpoint allowing one Prometheus to **retrieve current values of selected time series** from another Prometheus. At least one <code>match[]</code> parameter is mandatory, with each value being an **instant vector selector**; **multiple <code>match[]</code> parameters form an OR (union)**, whereas **multiple label matchers inside one selector form an AND**. Mastering this prevents both pulling excessive data and missing required metrics.

A well-configured federation job uses <code>metrics_path: /federate</code>, <code>params: {"match[]": [...]}</code>, and typically <code>honor_labels: true</code> to preserve source labels. You must understand <code>honor_timestamps</code>, staleness, external labels **appended after local series selection**, and the risk of double-counting HA replicas. Federation does not replace capturing **full history** via Remote Write or long-term storage: downstream records only the snapshots it scrapes at each point in time.

To operate effectively, **build aggregated recording rules at the source**, federate only service/region-level metrics, budget series counts/responses/TSDB capacity, enforce TLS/auth, and monitor health at **both source and destination**. Native histograms require Protobuf support on the destination scraper and dedicated testing; classic, NHCB, and mixed types cannot be treated as identical. By previewing selectors with GET, starting with small canaries, reading back labels and timestamps, and validating PromQL/Grafana queries, you can scale monitoring hierarchically while preserving **data accuracy, traceability, and resource budgets**.
