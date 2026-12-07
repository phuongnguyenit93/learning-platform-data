# Missing Labels, Empty Values, and Valid Selector Conditions

## 1. Why Can a Seemingly Simple Matcher Break a PromQL Query?

In the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, labels determine which time series you select. A metric such as `http_requests_total` can be published by multiple services, instances, and HTTP methods; each combination of label values forms a distinct series identity. When writing PromQL for Grafana, recording/alerting rules, or TSDB analysis, a single misplaced label selector can make a panel show **No data**, undercount, double-count, or silently pull in unexpected targets.

Three expressions that look nearly identical have different meanings:

```promql
demo_orders_total{region=""}
```

```promql
demo_orders_total{region!=""}
```

```promql
demo_orders_total{region!="ap-southeast-1"}
```

The first selects series where `region` is **empty or absent**; the second selects `region` **having a non-empty value**; the third selects all series whose `region` differs from `ap-southeast-1`, **including series lacking a `region` label**. This is a core rule of PromQL label matching.

This lesson focuses on:

1. Structure and the four matcher operators: `=`, `!=`, `=~`, `!~`.
2. Meaning of **missing labels** and **empty-string labels** inside PromQL selectors.
3. The rule that **selectors omitting a metric name** must include a matcher that does not match the empty string.
4. Regex **full-string anchoring**, and why `.*` differs from `.+`.
5. Differences between an **empty vector**, a **zero sample**, a **target with `up=0`**, and a **vanished target**.
6. An end-to-end lab with an exporter exposing present/missing/empty labels, PromQL queries, API checks, and verification.
7. Designing queries, recording/alerting rules, and Grafana dashboards that avoid bugs caused by missing labels or empty values.

## 2. First: Metric Name, Labels, and Time Series Identity

A Prometheus time series consists of a **metric name** and a set of `label_name="value"` pairs. Sample values (such as 0, 5, or 100) vary over time; they are not part of the series identity.

Example:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  method="GET",
  code="200"
} 125
```

Looking at this:

- `http_requests_total` is the metric name.
- `job`, `instance` are common target labels supplied by scrape configuration/discovery.
- `method`, `code` are labels typically emitted by the application on `/metrics`.
- `125` is the Counter sample value at scrape time.

A value `method="POST"` creates a **different** series from `method="GET"`, assuming all other labels remain unchanged. If `method` disappears after an app release, new samples go into a different series identity; the old series ceases receiving current data once it stops being exposed.

### Which Labels Come from the App vs. Prometheus?

```mermaid
flowchart LR
    E["Exporter /metrics<br/>http_requests_total{method=\"GET\"}"] --> S["Scrape"]
    T["Service discovery + target relabeling<br/>job, instance, env, service"] --> S
    S --> M["Metric relabeling"]
    M --> D["TSDB: metric + final label set"]
    D --> P["PromQL selector / rules / Grafana"]
```

Remember: a label like `region` may be attached **at the target** or only exist on **one specific metric inside the exporter**. If an exporter adds `region` only to `demo_orders_total`, that **does not mean** the target's `up` series carries `region`. `up` primarily inherits target labels after relabeling, rather than copying arbitrary labels from individual app metrics.

This is why you should inspect actual labels inside Prometheus instead of inferring from app docs or another metric's examples.

## 3. Vector Selector Structure in PromQL

An **instant vector selector** can specify a metric name and one or more label matchers:

```promql
http_requests_total
```

```promql
http_requests_total{job="checkout",method="GET"}
```

```promql
{__name__="http_requests_total",job="checkout"}
```

```promql
{job="checkout",method=~"GET|POST"}
```

The first two specify the metric name directly. The third uses the special `__name__` label to select the metric name. The last **omits the metric name**, yet includes `job="checkout"` with a non-empty value, making it a valid selector.

### Metric Name Is a Crucial Filter

If you write only:

```promql
{job="checkout"}
```

Prometheus can return **every metric** belonging to job `checkout` with matching labels, not just request counters. On systems with many metric families, this query can be overly broad and expensive. When analyzing one signal, prefer:

```promql
http_requests_total{job="checkout"}
```

If you need multiple metric names sharing a prefix and genuinely intend multi-metric selection, use a name matcher:

```promql
{__name__=~"http_.*",job="checkout"}
```

Here `__name__` is the special label representing the **metric name**. Matching operators apply to it, though querying multiple metric names has different semantics from querying one explicitly chosen metric.

## 4. Four Label-Matching Operators: Equal, Not-Equal, Regex, Negative Regex

| Syntax | Meaning | Example |
| --- | --- | --- |
| `label="value"` | Equals string `value` exactly | `method="GET"` |
| `label!="value"` | Value differs from string `value` | `method!="GET"` |
| `label=~"regex"` | Matches regular expression | `method=~"GET\|POST"` |
| `label!~"regex"` | Does not match regular expression | `method!~"GET\|POST"` |

In PromQL, **regex matchers match the entire label string**. Therefore:

```promql
http_requests_total{method=~"GET|POST"}
```

selects `GET` or `POST`, not a longer string merely containing `GET` inside. When you genuinely need a substring, place `.*` on both sides, e.g.:

```promql
http_requests_total{route=~".*/checkout/.*"}
```

Full-string anchoring does not erase the difference between `.*` and `.+`:

- `.*`: matches **0 or more** characters, hence **matches the empty string**.
- `.+`: matches **1 or more** characters, hence **does not match the empty string**.
- `^$`: matches only the empty string; in PromQL, adding `^`/`$` is not required for full-string matching, though it helps express empty-string intent clearly.

An invalid regex, such as a missing closing parenthesis:

```promql
http_requests_total{method=~"(GET|POST"}
```

is rejected by the PromQL parser. Distinguish regex syntax errors from regexes that are **valid yet select the wrong series**.

## 5. Missing Labels and Empty Values: Distinct in Input, Identical in Empty-String Matching

Consider three synthetic series:

```text
demo_orders_total{source="a",region="ap-southeast-1"} 10
demo_orders_total{source="b",region=""} 20
demo_orders_total{source="c"} 30
```

- Series **a** has `region` with a non-empty value.
- Series **b** explicitly emits `region=""` in exposition.
- Series **c** **lacks the `region` label**.

When PromQL evaluates label matchers, a **non-existent label is treated as having an empty-string value for matching purposes**. Consequently, `{region=""}` alone cannot distinguish `b` from `c`. In some storage/display steps, empty labels may also be normalized or not preserved as a separate independent dimension; do not build business logic relying on separating those two cases.

### Essential Truth Table

| Matcher | a: `region="ap-southeast-1"` | b: `region=""` | c: missing `region` |
| --- | :---: | :---: | :---: |
| `region=""` | No | **Yes** | **Yes** |
| `region!=""` | **Yes** | No | No |
| `region="ap-southeast-1"` | **Yes** | No | No |
| `region!="ap-southeast-1"` | No | **Yes** | **Yes** |
| `region=~".*"` | **Yes** | **Yes** | **Yes** |
| `region=~".+"` | **Yes** | No | No |
| `region!~".+"` | No | **Yes** | **Yes** |
| `region=~"^$"` | No | **Yes** | **Yes** |

**Most common mistake:** `region!="ap-southeast-1"` does **not** mean "`region` exists and is not `ap-southeast-1`"; it also includes series missing `region`. When you want "has `region` and is not `ap-southeast-1`", combine with a **non-empty** matcher:

```promql
demo_orders_total{
  region!="",
  region!="ap-southeast-1"
}
```

You can place two matchers on the same label; they apply with **AND** semantics to each series.

### Missing Label Is Not Missing Sample

Three distinct concepts:

1. **Missing label:** the metric has a series, but lacks a particular label key.
2. **Empty-valued label:** an exporter emits the key with `""`; in PromQL matchers, it matches identically to a missing label.
3. **No selected series/sample:** an expression may return an **empty instant vector**; this is not automatically equal to value 0.

A frequent mistake is seeing `metric{region=""}` return 3 series and concluding "3 exporters explicitly set `region` to empty". In fact, they might simply **not declare `region`**.

## 6. Selectors Without a Metric Name Must Have a Non-Empty-Matching Matcher

PromQL enforces a critical syntax/validation rule: **if the metric name is omitted directly, the selector must include at least one label matcher that does not match the empty string**. This prevents a selector relying solely on empty-matching conditions from scanning every series lacking that label.

### Invalid Cases

```promql
{job=~".*"}
```

Matcher `job=~".*"` can match the empty string. If it is the only matcher, the selector is **invalid**.

```promql
{region=""}
```

`region=""` also matches missing labels; with no metric name and no matcher excluding empty strings, it is **invalid**.

```promql
{region="",env=~".*"}
```

Both matchers match the empty string, so it is **still invalid**. Adding more matchers does not make it valid if **none** reject empty strings.

```promql
{region!="prod"}
```

Because missing labels evaluate as empty strings when matching, `region!="prod"` also matches empty. Alone without a metric name, it is **invalid**.

### Valid Cases

```promql
{job=~".+"}
```

`job=~".+"` requires at least one character, so it **does not match empty**.

```promql
{job="checkout"}
```

`job="checkout"` does not match empty.

```promql
{job!="",region=""}
```

`job!=""` **does not** match empty values; it restricts the selector enough to be valid. Matcher `region=""` then selects missing/empty-region series within that bounded set.

```promql
{job=~"checkout|payments",region=~".*"}
```

The `job` matcher regex cannot match empty; the overall selector is valid.

```promql
{__name__=~"demo_.*"}
```

The metric-name regex matches only metric names starting with `demo_`, not the empty string.

### Explicit Metric Name Changes Things

```promql
demo_orders_total{region=""}
```

**Valid**: the metric name sets the scope. It selects `demo_orders_total` series where `region` is missing/empty.

```promql
demo_orders_total{region=~".*"}
```

**Valid**, yet the regex matcher matches empty so it includes series lacking `region`. This expression generally adds no filtering beyond the metric name and can mislead readers into thinking `region` is always present.

```promql
{__name__="demo_orders_total",region=""}
```

**Valid** because `__name__="demo_orders_total"` is a matcher that does not match empty, even though the metric name is not written as a bare prefix.

### Validity Comparison Table

| Selector | Verdict | Reason |
| --- | --- | --- |
| `demo_orders_total` | Valid | Has metric name |
| `demo_orders_total{region=""}` | Valid | Has metric name |
| `{region=""}` | **Invalid** | No metric name, matcher matches empty |
| `{job=~".*"}` | **Invalid** | `.*` matches empty |
| `{job=~".+"}` | Valid | `.+` does not match empty |
| `{job!=""}` | Valid | Empty value excluded |
| `{job!="checkout"}` | **Invalid** | Empty string differs from `checkout` |
| `{job="checkout",region=""}` | Valid | Exact `job` does not match empty |
| `{env=~"prod\|staging"}` | Valid | Regex does not match empty |
| `{env=~".*",region=""}` | **Invalid** | Both match empty |
| `{__name__="demo_orders_total"}` | Valid | Metric name matcher does not match empty |
| `{__name__=~"demo_.*"}` | Valid | Metric name regex does not match empty |
| `{__name__=~".*"}` | **Invalid** | No matcher excludes empty |

**Rule of thumb:** whenever you see a `{...}` selector, ask: *does at least one matcher reject the empty string?* If not, add a metric name or a genuinely constraining matcher. Do not add `job=~".*"` as a "fix", because it does not constrain empty strings.

## 7. Negative Operators Often Match More Broadly Than Expected

Consider `http_requests_total` with these series:

```text
http_requests_total{method="GET",code="200"} 10
http_requests_total{method="POST",code="201"} 6
http_requests_total{method="PUT",code="409"} 2
http_requests_total{code="500"} 1
```

Query:

```promql
http_requests_total{method!="GET"}
```

returns **POST**, **PUT**, and **the series lacking `method`**. Do not describe this as "all requests with an instrumented method other than GET".

To select only present methods other than GET:

```promql
http_requests_total{
  method!="",
  method!="GET"
}
```

Similarly with negative regex:

```promql
http_requests_total{method!~"GET|POST"}
```

selects PUT **and** the series lacking `method`, because the empty string does not match `GET|POST`.

For "not GET/POST, with `method` present":

```promql
http_requests_total{
  method!~"GET|POST",
  method!=""
}
```

### When Is Negation Appropriate?

Negation is useful when you **want to include unlabeled series**. For instance, during a rollout where `region` may be missing, `region!="ap-southeast-1"` can intentionally capture everything not in that region **plus cases with unknown region**. However, if a dashboard reports "other regions", mixing unknown into named groups breaks semantics.

**Consistent design:** if a label is required for breakdown, validate it at the exporter/instrumentation or scrape pipeline rather than silently treating missing labels as valid categories.

## 8. Full-String Anchored Regex and Regex Empty Selection

### Regex Matches the Entire String

```promql
http_requests_total{route=~"/api"}
```

matches only if `route` is literally `/api`, not `/api/orders`. For all routes starting with `/api/`:

```promql
http_requests_total{route=~"/api/.*"}
```

For strings **containing** `orders`:

```promql
http_requests_total{route=~".*orders.*"}
```

If routes are paths containing dynamic IDs, putting raw routes like `/orders/12345` in labels causes high cardinality. PromQL query regexes cannot repair poor label design: exporters should emit route templates such as `/orders/{id}` per instrumentation best practices.

### Regexes Worth Remembering

| Regex | Matches Empty? | Scenario |
| --- | --- | --- |
| `.*` | Yes | Any string, including empty/missing in label matchers |
| `.+` | No | Any string with at least one character |
| `^$` | Yes | Only empty/missing strings |
| `prod\|staging` | No | Exact value `prod` or `staging` |
| `prod.*` | No | Strings starting with `prod` and at least 4 characters long |
| `.*prod.*` | No | Strings containing `prod` |
| `a*` | Yes | Empty string or repeated `a` characters |
| `(prod\|)` | Yes | `prod` **or** empty string |

**Note:** a single space `" "` is **not** the empty string `""`. A label containing only spaces still matches `.+`. If the system requires normalized regions, trim/validate at the source rather than expecting `region!=""` to filter out whitespace-only values.

### Regexes and Backslashes

PromQL has escaping rules for string literals. Inside **double-quoted strings**, backslashes must be escaped at the string level before reaching the regex engine. For basic examples, prefer character classes that avoid complex escaping:

```promql
http_requests_total{code=~"2[0-9][0-9]"}
```

This matches three-digit HTTP status codes 200–299. Do not write `code=~"2.*"` when you only want three-digit status codes and want to exclude malformed strings.

## 9. End-to-End Lab: Creating Series with Present, Empty, and Missing Labels

The lab below uses a **standard Python HTTP exporter**, Prometheus running via Docker Compose, and a scrape config file. It deliberately emits four series to highlight matcher behavior. Everything runs inside the lab directory; no production application files need changes.

### 9.1. Prepare the Directory Structure

For POSIX-compatible Linux/macOS shells:

```bash
mkdir -p promql-empty-label-lab/config
mkdir -p promql-empty-label-lab/exporter
cd promql-empty-label-lab
```

After creating the files:

```text
promql-empty-label-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

On PowerShell/Docker Desktop, create the equivalent structure and adjust directory-creation syntax. Compose relies on paths relative to the project; ensure host directories are shared with Docker.

### 9.2. Exporter with Four Data Sources

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        # Simulated Counter increasing over time.
        elapsed = int(monotonic() - START)
        lines = [
            "# HELP demo_orders_total Demo orders per synthetic source.",
            "# TYPE demo_orders_total counter",
            # Region present and non-empty.
            'demo_orders_total{source="tagged",env="prod",region="ap-southeast-1"} '
            + str(10 + elapsed * 3),
            # Region emitted as empty string.
            'demo_orders_total{source="explicit_empty",env="prod",region=""} '
            + str(20 + elapsed * 2),
            # Missing region key.
            'demo_orders_total{source="missing",env="prod"} '
            + str(30 + elapsed),
            # Staging also lacks region key.
            'demo_orders_total{source="staging",env="staging"} '
            + str(40 + elapsed),
            "",
        ]
        data = "\n".join(lines).encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Here, `source` always differs so the four series keep distinct identities even when two or three lack useful `region` values. This is a **synthetic Counter**: each value increases by elapsed seconds since process start. Apply `rate` once enough samples exist for extra practice, though the lab's focus is **label selection**, not business modeling.

**Important note:** exposition lets you see the difference between emitting `region=""` and omitting the key. Once inside Prometheus's label system, do not rely on `region=""` to separate those two cases.

### 9.3. Prometheus Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-selector
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          service: orders
          team: platform
```

Labels `service` and `team` in `static_configs.labels` are **target labels** applied to scraped metrics, including `up`. Conversely, `env` and `region` here are emitted by the exporter on **`demo_orders_total`**, not automatically attached to `up`.

### 9.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Pinned tags in the lab are **examples for reproducibility**, not claims that they are the latest or production-ready. Before real deployments, check trusted image registries, release notes, and security patches, and consider digest pinning.

The exporter only needs **internal** port 8000 without publishing to the host. Prometheus binds only loopback `127.0.0.1:9090` on the host to minimize API exposure during the exercise. Containers communicate by Compose service name; `localhost` inside the Prometheus container does not point to the exporter.

### 9.5. Start and Verify

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
```

Wait a few scrape intervals, then open `http://127.0.0.1:9090` and check **Status → Targets**: job `demo-selector` should be `UP`.

```promql
up{job="demo-selector"}
```

```promql
demo_orders_total{job="demo-selector"}
```

Expect the raw metric to have **four series** with `source="tagged"`, `"explicit_empty"`, `"missing"`, and `"staging"`. If the job filter returns nothing, start from `up`/Targets and verify file paths/mounts rather than blaming label matchers prematurely.

## 10. Practicing Selectors in the Lab and Verifying Results

Once all four series are scraped, run **each expression** in Prometheus:

### 10.1. Selecting Only Regions with Meaningful Values

```promql
demo_orders_total{job="demo-selector",region!=""}
```

Expected: **one series**, `source="tagged"`, region `ap-southeast-1`.

Equivalent regex variant requiring at least one character:

```promql
demo_orders_total{job="demo-selector",region=~".+"}
```

Expected: **one series**, since only `tagged` has a non-empty region.

### 10.2. Empty or Missing Region

```promql
demo_orders_total{job="demo-selector",region=""}
```

Expected: **three series**: `explicit_empty`, `missing`, `staging`. Do not claim all three exporters explicitly set `region=""`; two of them **lack the `region` key** completely.

Similarly:

```promql
demo_orders_total{job="demo-selector",region=~".*"}
```

Expected: **four series**. Regex `.*` matches both populated and empty/missing regions.

### 10.3. Negative Selector Includes Missing

```promql
demo_orders_total{
  job="demo-selector",
  region!="ap-southeast-1"
}
```

Expected: **three series** (empty/missing), excluding `tagged`. This query yields no "non-`ap-southeast-1` region with a real value" because the lab defines no second region.

If you add:

```promql
demo_orders_total{
  job="demo-selector",
  region!="",
  region!="ap-southeast-1"
}
```

Expected: **empty vector**. No series has both a non-empty region and a value other than `ap-southeast-1`.

### 10.4. Counting Series Without Confusing with Counter Values

```promql
count(demo_orders_total{job="demo-selector"})
```

Expected: **4**, because the lab has four series.

```promql
count(demo_orders_total{job="demo-selector",region=""})
```

Expected: **3**.

```promql
count(demo_orders_total{job="demo-selector",region!=""})
```

Expected: **1**.

**Do not confuse:** `count(...)` counts series; it does not sum orders. Since `demo_orders_total` is a Counter, to get order rate compute `rate` per series first and then sum:

```promql
sum by (env) (
  rate(demo_orders_total{job="demo-selector"}[5m])
)
```

After a few minutes of samples, the result reflects synthetic rates by environment; series lacking `region` still contribute because the query does not filter on `region`. If breaking down rates by `region`, define how missing regions are handled to prevent misinterpretation.

### 10.5. Isolating `region` Conditions from `environment`

```promql
demo_orders_total{
  job="demo-selector",
  env="prod",
  region=""
}
```

Expected: **two series**: `explicit_empty` and `missing`. Series `staging` also lacks `region` yet is excluded by `env="prod"`.

```promql
demo_orders_total{
  job="demo-selector",
  env!="prod",
  region=""
}
```

Expected: **one series**: `staging`. However, in other datasets `env!="prod"` **also includes series missing `env`**. To require `env` to have a value different from `prod`, add `env!=""`.

## 11. Testing Invalid Selectors Without Breaking Config

In the Prometheus Expression Browser or query API, enter:

```promql
{region=""}
```

Expected: **parse error** because the selector omits a metric name and only has an empty-matching matcher.

Enter:

```promql
{region=~".*"}
```

Also **invalid**: regex matches the empty string.

Enter:

```promql
{region=~".+"}
```

**Valid**: selects every metric series having a non-empty `region` label; in a real system this can return many metric types, so you normally add a metric name/job to narrow scope.

Enter:

```promql
{job="demo-selector",region=""}
```

**Valid** thanks to `job="demo-selector"`, though it can select **multiple metric names** under that job, not only `demo_orders_total`. Thus, a syntactically valid selector can still be **semantically too broad**.

To narrow precisely:

```promql
demo_orders_total{job="demo-selector",region=""}
```

This is the form to use in dashboards/alerts for a specific metric.

### Testing via HTTP API

Example query with automatic URL encoding:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_orders_total{job="demo-selector",region=""}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Invalid selectors typically return an API error response with `bad_data`/parser error and a non-2xx HTTP status. Do not equate "returned JSON" with "query succeeded"; inspect `status`, `data.resultType`, `data.result`, and any error fields.

## 12. Distinguishing Empty Vector, Zero, Empty Label, and Target DOWN

These are four **distinct** states, even though dashboards may render flat lines or "No data" for several of them.

| State | Example | Sample Selected? | How to Read |
| --- | --- | --- | --- |
| Value equals 0 | `up{job="demo-selector"} == 0` on failed scrape | Yes, sample `up=0` | Target exists but scrape failed |
| Empty instant vector | `demo_orders_total{region="eu-west-1"}` when no series exist | No | No matching data at evaluation timestamp |
| Empty/missing label | `demo_orders_total{region=""}` | Series **can** exist | Region has no useful value |
| Target removed from discovery | `up{job="demo-selector"}` has no series | No active `up` series | No active target to scrape |

Example:

```promql
up{job="demo-selector"} == 0
```

When the target is `UP`, this expression returns an **empty vector** because comparison **filters out** samples failing the condition. It does not mean the target does not exist, nor does it mean `up` equals 0. To see the actual status, query:

```promql
up{job="demo-selector"}
```

Conversely, if the job is removed from discovery, no active `up` series remains to compare against 0. An `up == 0` alert **will not detect** complete target loss; compare against expected inventory or add intentional absence checks.

### Do Not Use `or vector(0)` as a Universal Patch

An expression:

```promql
demo_orders_total{job="demo-selector",region="eu-west-1"} or vector(0)
```

produces a 0 series **without the labels** of the missing business series. This does not prove orders in `eu-west-1` equal 0. If the goal is checking **how many series are present**, you can count with a 0 fallback:

```promql
count(demo_orders_total{
  job="demo-selector",region="eu-west-1"
}) or vector(0)
```

Yet 0 here means **zero matching series observed**, not zero revenue/orders. Panels must state their purpose clearly.

## 13. `absent` and `absent_over_time`: Expressing Absence Intentionally

### `absent(v)`

`absent` returns an instant vector with value `1` if the input has **no elements**; if the input has at least one series, it returns an **empty vector**. It does not return how many series are missing and does not check each pre-known region individually.

```promql
absent(demo_orders_total{
  job="demo-selector",
  env="prod",
  region="eu-west-1"
})
```

With the lab lacking `eu-west-1`, this returns one series with value 1. Output labels can be inferred by Prometheus from **exact equality** matchers; do not write alerts assuming regex matchers synthesize complete output labels.

To simply check whether a metric is present for a job:

```promql
absent(demo_orders_total{job="demo-selector"})
```

If the exporter emits any `demo_orders_total` in that job, `absent(...)` returns an empty vector. If the entire metric family disappears, it returns 1 once current data is truly absent.

### `absent_over_time(v[window])`

To avoid alerting over a couple missed scrape samples, check whether a metric was **absent across an entire window**:

```promql
absent_over_time(
  demo_orders_total{job="demo-selector",env="prod"}[10m]
)
```

Returns 1 if zero series samples exist in the input range vector across 10 minutes; if at least one sample exists in the window, returns an empty vector. `absent_over_time` is not equivalent to checking **expected target count** when a job has multiple targets: as long as **one** target emits the metric, the expression is not absent.

To monitor individual instances, combine inventory/`instance` labels or design appropriately scoped recording rules.

### Distinguishing `absent` from Empty-Label Matchers

```promql
absent(demo_orders_total{region=""})
```

does not report how many series lack `region`. It returns 1 **only when zero series match** the empty/missing region condition. While the lab has three such series, the result is empty.

A different question:

```promql
count(demo_orders_total{region=""})
```

gives the count of series with empty/missing `region` (3 in the lab). Pick the function matching the operational question rather than swapping these two logics.

## 14. Combining `and`, `or`, and `unless` When Labels May Be Missing

PromQL provides binary set operators on instant vectors:

- `and`: keeps left elements that have a matching element on the right.
- `or`: unions elements per matching rules.
- `unless`: keeps left elements that have **no** matching element on the right.

They operate on **sets of series** and matching label sets; they do not repair missing data.

### Example of a Simple Filter

```promql
demo_orders_total{job="demo-selector",env="prod"}
and on (job, instance, source)
demo_orders_total{job="demo-selector",region!=""}
```

In the lab, this retains `source="tagged"` because it is both `prod` and has non-empty `region`. However, `and on(...)` makes sense only when the listed key labels **uniquely identify series** in the selected set. Never carelessly write `on(job)` if a job spans multiple sources/instances, as one match can keep unrelated series.

### `unless` to Compare Expected vs. Actual

Suppose a separate inventory exposes:

```text
expected_orders_source{job="demo-selector",source="tagged"} 1
expected_orders_source{job="demo-selector",source="missing"} 1
```

This is a **hypothetical metric emitted by another inventory/exporter**, not a built-in Prometheus or lab metric. Once canonical label sets are guaranteed, you can query:

```promql
(expected_orders_source == 1)
unless on (job, source)
demo_orders_total{job="demo-selector"}
```

This keeps expected sources **having no matching `demo_orders_total` series** by `job`/`source`. Note that the right side may hold multiple `region`/`env` series per source, and a source with Counter value 0 is still **counted as present**. This checks **presence**, not order volume.

### Avoid Arbitrarily Writing "missing" into `region` at Query Time

If you want to sum by `region` and group label-less series under `unknown`, you can normalize at instrumentation or relabeling. In PromQL, `label_replace` transforms labels on **query results**:

```promql
label_replace(
  demo_orders_total{job="demo-selector"},
  "region",
  "unknown",
  "region",
  "^$"
)
```

Regex `^$` matches an empty `region`; a **non-existent** `region` is also treated as an empty string when matching. After transformation, those series can be grouped under `region="unknown"`.

**Limitation:** this **cannot distinguish** an exporter explicitly emitting `region=""` from one omitting `region`; both become `unknown`. If a series already exists with `region="unknown"`, query results can suffer label collisions when remaining labels match. Do not treat `label_replace` as a long-term fix for broken data contracts when labels were ingested improperly; establish a stable schema at the source and verify cardinality.

## 15. Aggregating on Empty Labels: Understanding What Gets Grouped Together

A query:

```promql
count by (region) (
  demo_orders_total{job="demo-selector"}
)
```

is not simply "one bucket per region". On the lab data:

- `region="ap-southeast-1"` is separated.
- Series with `region=""` or **no `region`** both lack a useful region for reporting. In aggregation, do not treat them as a reliable independent business category.

This matters especially for:

```promql
sum by (region) (
  rate(demo_orders_total{job="demo-selector"}[5m])
)
```

A group without a meaningful region can mix multiple kinds of traffic: unassigned region, missing instrumentation, or misconfigured relabeling. Never label that group "other regions" unless semantics are explicitly defined.

### Emitting a Contract-Compliant `unknown` Label

A cleaner approach for production systems is emitting:

```text
demo_orders_total{region="ap-southeast-1",source="tagged"} ...
demo_orders_total{region="unknown",source="explicit_empty"} ...
demo_orders_total{region="unknown",source="missing"} ...
```

while agreeing that `"unknown"` is a valid catalog value, not a real region. Pair this with a telemetry-quality metric to detect spikes in the unknown ratio, instead of silently treating unknown as zero.

### Do Not Use Arbitrary Labels to Distinguish Missing Cases

Labels such as `missing_reason="<long dynamic message>"` or `source_file="<path with random ID>"` cause high cardinality. Stick to a small enum, e.g., `missing_reason="not_in_inventory"` or `"not_instrumented"`, when you can genuinely distinguish them at the source.

## 16. Practice with `up`, Service Discovery, and Relabeling

Empty labels can originate **from target discovery** or **from metric exposition**. Both have different operational impact.

### 16.1. Missing Target Labels from File SD

Example:

```yaml
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
```

SD file:

```json
[
  {
    "targets": ["checkout-a:8080"],
    "labels": {"env": "prod", "service": "checkout"}
  },
  {
    "targets": ["checkout-b:8080"],
    "labels": {"service": "checkout"}
  }
]
```

The second target **lacks `env`**. Once Prometheus discovers and scrapes the targets, you can run:

```promql
up{job="checkout-file-sd",env=""}
```

to find `up` series with missing/empty `env` in that job; the selector is valid because it names the metric. Whether the target is UP or DOWN, `up` is a target-level metric that separates **missing labels** from **scrape failures**.

### 16.2. Relabeling `keep` with Empty Labels

A rule:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

drops targets missing `env` or with empty `env` **before scraping**. Consequently, `up{job="checkout-file-sd",env=""}` will not return the dropped target because it is no longer active; inspect **dropped targets/discovered labels** via the API or UI.

Conversely:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: ".*"
    action: keep
```

matches the empty string too, so it **does not drop** targets missing `env`. Avoid `.*` if the goal is requiring a populated label.

To keep only targets with non-empty `env`:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: ".+"
    action: keep
```

**Context warning:** regexes in `relabel_configs` and PromQL serve different purposes, even though both are usually full-string anchored. Relabeling alters the **target set before scraping**; PromQL matchers select **already-ingested series**. A target dropped during relabeling cannot be recovered with PromQL alone.

### 16.3. Metric Relabeling Can Create False Missing Metrics

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "demo_.*"
    action: drop
```

If the exporter emits `demo_orders_total` yet this rule drops all `demo_*` before ingestion, queries return empty vectors even when `up=1`. Do not blame `region=""` before inspecting `metric_relabel_configs`.

## 17. PromQL Label Matchers and "No Data" in Grafana

When a panel shows **No data**, troubleshoot in order:

1. **Datasource/time range**: Is Grafana pointing at the right Prometheus? Are samples within the selected window?
2. **Metric name**: Does `demo_orders_total` exist in Prometheus?
3. **Job/instance**: Are you filtering stale labels after a rollout changed `job_name` or target IP?
4. **Optional labels**: Did `region!="prod"` pull in missing regions? Did `region!=""` drop all data because exporters lack `region`?
5. **Metric type**: Does `rate` have at least two samples on a Counter? Is the window long enough?
6. **Scrape state**: Is `up=1` yet the metric is missing, is `up=0`, or did the target leave discovery?
7. **Relabeling**: Was the target dropped by `keep/drop`, or was the metric dropped by metric relabeling?

### Charts Should Not Silently Replace Missing Data with Zero

Suppose a latency panel has no metrics yet for a new service. Adding:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_request_duration_seconds_bucket{job="checkout"}[5m]))
) or vector(0)
```

can lead viewers to believe p95 latency is 0 seconds when the system actually **lacks histogram data**. That is a false conclusion. Report missing telemetry separately.

### Dashboard Variables and Empty Labels

If a dashboard defines a `region` variable from label values, values may be empty, missing, or renamed. Never assume a variable always returns meaningful values. Provide an explicit **unknown/unspecified** option if business logic requires it, documented clearly.

Before enabling multi-select/All, inspect the regex Grafana generates and avoid confusing `.*` with "all named regions". When a variable renders `region=~".*"`, it can **include series missing `region`**.

## 18. Recording Rules and Alerting Rules for Missing-Label Issues

### 18.1. Recording Rule Requiring Valid Labels

Suppose a real integration requires order metrics to carry non-empty `env` and `region`; you can create a recording rule selecting only compliant data:

```yaml
groups:
  - name: orders-label-contract
    interval: 30s
    rules:
      - record: orders:rate5m:by_env_region
        expr: |
          sum by (env, region) (
            rate(
              demo_orders_total{
                job="demo-selector",
                env!="",
                region!=""
              }[5m]
            )
          )
```

This rule **excludes missing regions**; it does not repair data. A dashboard reading only this recording rule will miss traffic from exporters lacking `region`. Hence, monitor **telemetry completeness** separately:

```promql
count(demo_orders_total{job="demo-selector",region=""})
or vector(0)
```

Interpretation: count of order series with empty/missing `region` in the job, not number of orders lacking `region`. If one exporter has 100 series split by route/method lacking `region`, the count is 100; use canonical labels/aggregation if you need real **target** counts.

### 18.2. Alert When Series Still Lack `region`

```yaml
groups:
  - name: orders-telemetry-quality
    rules:
      - alert: OrdersRegionLabelMissingOrEmpty
        expr: |
          count(
            demo_orders_total{
              job="demo-selector",
              region=""
            }
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Orders series missing region value"
          description: "Check exporter instrumentation and labels after ingestion."
```

This is an **example alert** for a label contract requiring `region` on all series. If staging is allowed to omit `region`, add `env="prod"` or confirm the contract before enabling in production.

### 18.3. Alert When the Entire Metric Family Disappears

```yaml
groups:
  - name: orders-metric-presence
    rules:
      - alert: OrdersMetricFamilyMissing
        expr: |
          absent(demo_orders_total{job="demo-selector"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "No demo_orders_total series remaining in job"
```

This alert fires when the **entire metric family is absent** for the selector. If even one instance emits the metric, the alert will not notice other instances losing it. In production, compare each expected instance against inventory/`up` rather than relying solely on broad `absent`.

### 18.4. Separate Alerts for Target DOWN vs. Target Disappearance

```yaml
groups:
  - name: scrape-availability
    rules:
      - alert: DemoSelectorScrapeDown
        expr: up{job="demo-selector"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape target demo-selector"
```

If the job leaves discovery and `up` vanishes, this rule does not fire automatically. To detect vanished targets, use inventory/expected target counts; `absent(up{job="demo-selector"})` checks job-level absence when the job **must exist** and sufficient startup time has passed.

## 19. Common Errors with Missing Labels and Empty Values

| Symptom | Possible Cause | How to Diagnose |
| --- | --- | --- |
| `{region=""}` gives parse error | No metric name, matcher matches empty | Add metric name or non-empty matcher |
| `{job=~".*"}` gives parse error | `.*` matches empty string | Add metric name, or `job=~".+"` where appropriate |
| `metric{region=""}` returns more series than expected | Includes both missing and explicitly empty `region` | Inspect raw labels, check exporter |
| `metric{region!="prod"}` pulls in unknown traffic | Negation includes missing labels | Add `region!=""` to restrict to populated values |
| `metric{region=~".*"}` barely filters | Regex matches empty too | Use `region=~".+"` when non-empty value is required |
| `metric{region=~"us"}` misses `us-east` | Regex is full-string anchored | Use `us.*` if prefix match is intended |
| Valid matcher returns empty vector | No matching series or series stale | Remove filters one by one, check raw metric/time |
| `up=1` yet metric missing | Instrumentation or metric relabeling | Compare exporter `/metrics` against Prometheus |
| `up==0` empty though real target was deleted | No active `up` series left | Compare expected targets against discovery |
| Rule with `region!=""` loses traffic | Data source omitted `region` | Count missing series, fix data contract |
| Aggregation by region shows confusing group | Missing/empty carries no useful region | Normalize `unknown` at source and monitor ratio |
| Grafana All variable reveals `unknown` | Regex `.*` matched missing | Inspect variable-generated PromQL |
| `count(...)` returns empty vector instead of 0 | Zero series entered aggregation | Use `or vector(0)` only for **presence counting** |
| `absent(...)` stays silent when one instance dies | Other instances still emit the metric family | Compare against expected instance inventory |
| Series jump after deploy | New labels/value variants, more jobs/instances | Check cardinality and label contract |

### 7-Step Diagnostic Workflow

1. **Clarify the question:** do you need numeric values, series counts, target health, or label presence?
2. **Run raw selector:** `demo_orders_total`, then add `job` and labels incrementally.
3. **Audit matchers:** does `=""`/`=~".*"` pull in missing labels? Does `!="prod"` leak `unknown`?
4. **Verify validity:** if omitting the metric name, does at least one matcher **reject the empty string**?
5. **Inspect the source:** does the exporter emit the label? Did scrape/target relabeling add or drop it?
6. **Check timing:** are there current samples, enough points for `rate`, or stale series?
7. **Check downstream impact:** do dashboards, rules, aggregations, cardinality, and expected inventory still honor the contract?

## 20. Exercises and Suggested Answers

### Exercise 1 — Counting Series by Matcher

Given three series:

```text
orders_total{region="vn"} 8
orders_total{source="b",region=""} 4
orders_total{source="c"} 3
```

How many series can `orders_total{region=""}` select?

**Answer:** **2**: the series with empty `region` and the series missing `region`. Metric name `orders_total` makes the selector valid. If remaining labels happened to collide, you would check actual ingestion/series identities before counting, though here `source` keeps them distinct.

### Exercise 2 — Validity Conditions

Mark each as valid or invalid:

```text
A. {env=~".*"}
B. {env=~".+"}
C. orders_total{env=""}
D. {env!="prod"}
E. {job="orders",env=""}
F. {__name__="orders_total",env=""}
```

**Answer:** A **invalid**, B **valid**, C **valid**, D **invalid**, E **valid**, F **valid**. The rule requires either an explicit metric name or, when omitted, at least one matcher not matching the empty string.

### Exercise 3 — Negation and Missing Labels

A metric has `region="vn"`, `"sg"`, and one series without `region`. Which series does `region!="vn"` select?

**Answer:** `"sg"` **and** the series missing `region`. To select only populated regions other than `vn`, combine `region!="vn"` and `region!=""`.

### Exercise 4 — `.*` or `.+`?

A dashboard wants only `region` values with at least one character. Which expression should be used?

```promql
orders_total{region=~".*"}
```

or:

```promql
orders_total{region=~".+"}
```

**Answer:** `region=~".+"`. `.*` matches empty/missing too. Note that if `region` is whitespace-only, `.+` still matches, so source validation remains necessary.

### Exercise 5 — No Data vs. 0

`up{job="checkout"} == 0` returns empty. Can you conclude all checkout instances are UP?

**Answer:** No. Present targets might all be UP, or the job might have zero targets, or the selector might not match current labels. Query `up{job="checkout"}` directly and compare against expected inventory.

### Exercise 6 — What Is `absent` For?

`absent(orders_total{job="checkout"})` returns an empty vector while one instance emits the orders metric even though 9 others do not. Is this a bug?

**Answer:** No. `absent` evaluates the **entire input vector**, not each expected instance individually. Use expected-instance metrics/inventory and vector matching or per-target presence rules.

### Exercise 7 — Regex Full-String Anchoring

Given `route="/api/orders"`. Does `route=~"/api"` select the series?

**Answer:** No. PromQL regex matchers match the entire label. Use `route=~"/api/.*"` for routes under `/api/`. Never put URLs containing dynamic IDs into label values.

### Exercise 8 — Separating Missing Target Labels from Metric Labels

An exporter emits:

```text
orders_total{region="vn"} 10
```

but File SD lacks target label `region`. Will `up{job="orders",region="vn"}` necessarily return data?

**Answer:** **No**. `up` is generated by Prometheus for the target; `region` appearing only on an app metric does not automatically attach to `up`. For target-level `region`, configure it in service discovery/relabeling.

### Exercise 9 — Grouping "unknown"

Two sources produce empty `region` and missing `region`. A PM wants the dashboard to distinguish "region not entered" from "exporter uninstrumented for region". Can `region=""` separate them?

**Answer:** No. You need additional data from the source: a validation status, a controlled `missing_reason` label, or external tracing. PromQL selectors cannot deduce why a label is absent if the schema carries no such distinction.

### Exercise 10 — Predicting Lab Results

The lab has four series `source=tagged,explicit_empty,missing,staging`. Count:

```promql
count(demo_orders_total{job="demo-selector",env="prod",region=""})
```

**Answer:** 2 (`explicit_empty` and `missing`); `tagged` has a non-empty region, and `staging` has `env!="prod"`.

### Exercise 11 — Fixing Missing-Metric Alerting

You have:

```promql
up{job="checkout"} == 0
```

and want to alert even if the target disappears completely. Is changing it to `up != 1` enough?

**Answer:** No. `up != 1` still operates only on **existing** `up` series; a target absent from discovery has no `up` sample to compare. Use expected inventory/target count or `absent(up{job="checkout"})` for jobs required to exist.

### Exercise 12 — Writing a Safe Selector Quickly

Requirement: select `orders_total` for job `checkout`, only series with non-empty `region`, and `env` equal to `prod` or `staging`.

```promql
orders_total{
  job="checkout",
  region!="",
  env=~"prod|staging"
}
```

**Answer:** Valid selector expressing the exact requirement. If the source emits whitespace-only regions, matchers cannot validate against an allowlist on their own; validate at the source.

## 21. Checklist Before Saving a PromQL Selector into Rules or Grafana

- [ ] Clearly identified the **metric name** and data type (Counter, Gauge, Histogram).
- [ ] If metric name is omitted, included at least one matcher **not matching empty**.
- [ ] Remembered `label=""` selects both empty **and missing** labels.
- [ ] Remembered `label!="value"` can select missing labels whenever `value` is non-empty.
- [ ] Distinguished `.*` (matches empty) from `.+` (rejects empty).
- [ ] Remembered PromQL regex matchers are **anchored to the full string**.
- [ ] Inspected raw label keys/values and did not assume `up` carries exporter metric labels.
- [ ] Scoped the query by appropriate `job`/`service`/`env`/`cluster`; avoided accidental full scans.
- [ ] Distinguished **empty vector**, **zero sample**, **missing label**, and **vanished target**.
- [ ] Used `absent` or `absent_over_time` intentionally for presence checks, not as an expected-inventory replacement.
- [ ] Verified `count`/`sum` semantics; Counters run through `rate` before aggregating across instances.
- [ ] Did not add `or vector(0)` to mask missing telemetry signals.
- [ ] If normalizing `unknown`, defined clear semantics and ownership without creating series collisions.
- [ ] Checked label cardinality and rollout-churning labels before creating recording rules.
- [ ] Tested the expression directly on real data and verified API/chart behavior when labels are missing.

### Official Documentation for Version-Specific Verification

- **Prometheus — Basics of PromQL:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Operators:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Prometheus — Functions (absent, absent_over_time, label_replace):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric and Label Naming:** https://prometheus.io/docs/practices/naming/
- **Prometheus — Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/

These links help confirm behavior for your exact Prometheus version. When building labs or production rules, remember to check `promtool`/Prometheus version, post-scrape labels, query conditions, and active relabeling rules.

**Conclusion:** in PromQL, **missing labels** and **empty-valued labels** behave identically when matchers test against the empty string. Consequently, `label=""`, `label!="something"`, and `label=~".*"` match more broadly than beginners expect. When omitting the metric name, at least one **non-empty-matching** matcher is mandatory for validity. Mastering these three rules alongside the distinction between **No data** and **0** is essential for writing accurate PromQL, Grafana panels, and recording/alerting rules—especially when service discovery, relabeling, or instrumentation omits certain labels.
