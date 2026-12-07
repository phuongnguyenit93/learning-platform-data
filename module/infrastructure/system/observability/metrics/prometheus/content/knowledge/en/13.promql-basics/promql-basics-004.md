# Equal, Not-Equal, Regex Match, and Negative Regex Matcher Operators

## Lesson Objectives

In Prometheus, a single metric name can encompass thousands or millions of distinct *time series*. For instance, `http_requests_total` may be split across `job`, `instance`, `method`, `route`, `status`, and `environment`. To inspect only HTTP 5xx errors from the checkout service in production, you need to **select the right series based on label values** before computing rates, aggregating, or building alerts.

PromQL provides **four label matcher operators** used inside vector selectors:

| Operator | Name | Selects Series When |
|---|---|---|
| `=` | Equal | Label value equals the specified string exactly. |
| `!=` | Not equal | Label value differs from the specified string. |
| `=~` | Regex match | Label value matches the regex pattern. |
| `!~` | Negative regex match | Label value does not match the regex pattern. |

This lesson belongs to the **PromQL Basics** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The material ties directly to scraping, service discovery, relabeling, label design, PromQL queries, recording/alerting rules, TSDB, Grafana, and cardinality management. The main goal is **filtering time series accurately and explaining the results**, not merely memorizing syntax.

After this lesson, you will be able to:

1. Write series selectors with `=`, `!=`, `=~`, `!~` inside curly braces `{...}`.
2. Understand that PromQL regexes use RE2 syntax and **match the entire label value** by default.
3. Distinguish empty labels, non-existent labels, and metrics/series genuinely absent from TSDB.
4. Combine multiple matchers, distinguishing condition intersection from union of multiple selectors via `or`.
5. Apply matchers prior to `rate()`, `sum by (...)`, and alert expressions.
6. Avoid performance pitfalls and recognize that filtering in PromQL **does not delete ingested cardinality**.

## 1. Series Selectors: Metric Name and Labels

### 1.1. Each Label Set Identifies a Distinct Series

Consider an **illustrative** dataset. The numbers below are hypothetical Counter values at a point in time, not measurements from a real system:

```text
http_requests_total{job="checkout",instance="api-1:8080",environment="production",method="GET",route="/checkout",status="200"} 120
http_requests_total{job="checkout",instance="api-1:8080",environment="production",method="POST",route="/checkout",status="500"} 3
http_requests_total{job="checkout",instance="api-2:8080",environment="staging",method="GET",route="/health",status="200"} 40
http_requests_total{job="checkout",instance="api-2:8080",method="POST",route="/checkout",status="503"} 2
http_requests_total{job="checkout",instance="api-3:8080",environment="production",method="GET",route="/checkout",status="404"} 8
```

Notice the fourth series **has no `environment` label**. A metric name can have slightly varying label sets across series, though in well-standardized systems operators aim for a uniform label schema.

Conceptually, each line differing in at least one `label_name=value` pair is a distinct time series. A different `instance`, `status`, or `method` creates its own series.

### 1.2. General Syntax

```promql
metric_name{label_name="value"}
```

Example:

```promql
http_requests_total{job="checkout",environment="production"}
```

This selector does not sum request counts automatically. It returns an **instant vector** of `http_requests_total` series carrying both `job="checkout"` **and** `environment="production"` at query time; each series retains its own value and labels.

You can write:

```promql
http_requests_total

http_requests_total{status="500"}

{__name__="http_requests_total",status="500"}
```

These three expressions differ in scope: the first applies no label filter; the latter two have equivalent conditions for metric name and `status`. `__name__` is the special label representing the **metric name** in Prometheus; placing the metric name before the braces is usually more readable.

### 1.3. Matchers Filter **Labels**, Not Metric Sample Values

```promql
# Filter series by label value status
http_requests_total{status!="200"}

# Compare NUMERIC value of metric up against 0
up{job="checkout"} == 0
```

`status!="200"` is a **label matcher** inside `{...}`, matching strings. `== 0` is a **numeric comparison operator** outside the selector, evaluating sample values. Do not confuse them simply because both use `=` or `!`.

## 2. Equal Operator `=`: Exact Single Value

```promql
http_requests_total{job="checkout"}
```

Selects only series whose `job` label **exactly equals** `checkout`. It does not match `checkout-api`, `checkout2`, or `Checkout` because matching is case-sensitive.

Filtering multiple labels:

```promql
http_requests_total{
  job="checkout",
  environment="production",
  status="500"
}
```

On the illustrative data, the result is **one series**: `api-1:8080`, `method="POST"`, `route="/checkout"`, `status="500"`. All conditions must hold simultaneously.

When an exact value is known, **prefer `=`** for clarity and to avoid unnecessary regexes:

```promql
up{job="node-exporter",instance="host-a:9100"}
```

This pattern is commonly used to verify whether an exporter scraped cleanly. If the target remains active in the scrape list but its latest scrape failed, `up` is typically `0`; the matcher here only **selects the target**, without asserting health.

### 2.1. Whitespace and Special Characters

Matchers must use PromQL string syntax; never write `job=checkout` without quotes:

```promql
# Correct
up{job="checkout"}

# Correct: label VALUE can contain dots and slashes
up{environment="prod/eu-west.1"}
```

Characters `.` and `/` here are ordinary literal characters because `=` **does not use regex**. They need no escaping. Quotes inside a label value follow PromQL string literal escaping rules.

## 3. Not-Equal Operator `!=`: Excluding a Specific Value

```promql
http_requests_total{job="checkout",status!="200"}
```

In the illustrative dataset, this selector picks `status="500"`, `status="503"`, and `status="404"`, excluding series with `status="200"`.

A real-world example measuring non-idle CPU:

```promql
node_cpu_seconds_total{job="node-exporter",mode!="idle"}
```

Note that `node_cpu_seconds_total`, `mode`, and `job` must actually be ingested into TSDB by the exporter/Prometheus. After selecting series, you still need `rate()` and proper aggregation to obtain CPU utilization percentage; `!=` by itself does not compute a percentage.

### 3.1. **Important Trap: Missing Labels Can Still Match**

Recall in the illustrative data:

- First series has `environment="production"`.
- Third series has `environment="staging"`.
- Fourth series **has no** `environment` label.

Query:

```promql
http_requests_total{job="checkout",environment!="production"}
```

selects both:

- Series with `environment="staging"`.
- Series **without an `environment` label**.

The reason is that Prometheus treats a **non-existent label as equivalent to an empty string** for label matching. Because the empty string `""` differs from `"production"`, the `!=` condition evaluates true.

If you want "only targets **that declare `environment`** and are not production", add a non-empty condition:

```promql
http_requests_total{
  job="checkout",
  environment!="production",
  environment=~".+"
}
```

This combines two conditions on the same label with **AND**: not `production` **and** non-empty. If your label schema guarantees every series has `environment`, this extra condition may not be necessary.

## 4. Regex Match Operator `=~`: Multiple Values by Pattern

`=~` is used to match a **set of label values** satisfying a pattern instead of one exact literal.

### 4.1. Selecting Multiple Service Names

```promql
up{job=~"checkout|payments"}
```

Selects targets whose `job` equals **checkout or payments**. The `|` symbol is the **OR operator inside regex**, not PromQL's vector `or` operator.

An equivalent query when matching two explicit values:

```promql
up{job="checkout"} or up{job="payments"}
```

Both approaches select the same series in this case, yet their **evaluation mechanisms differ**: `=~` is a label matcher inside a single selector, whereas `or` merges **two vector sets**. When matching multiple values of the same label, `=~"checkout|payments"` is usually cleaner.

### 4.2. Selecting HTTP Status Groups

```promql
http_requests_total{job="checkout",status=~"5.."}
```

`.` matches **any single character** in regex, so `5..` matches any three-character string starting with `5`. On the illustrative data, it picks `500` and `503`.

To match strictly **three digits**:

```promql
http_requests_total{job="checkout",status=~"5[0-9]{2}"}
```

`[0-9]{2}` means exactly two digits. This pattern usually expresses "HTTP 5xx" more clearly.

### 4.3. Regex for Prefixes, Suffixes, or Name Groups

```promql
# job starting with "api-"
up{job=~"api-.+"}

# namespace production or staging
up{namespace=~"production|staging"}

# instance starting with host-, numeric suffix, and port 9100
up{instance=~"host-[0-9]+:9100"}

# route starting with /api/ followed by at least one character
http_requests_total{route=~"/api/.+"}
```

Here `.+` means **one or more** characters, while `.*` means **zero or more** characters. Choosing between them affects whether empty values or missing labels match.

## 5. Negative Regex Match Operator `!~`

`!~` selects time series whose label value **does not match** the regex pattern.

```promql
http_requests_total{job="checkout",route!~"/health|/metrics"}
```

Excludes series whose `route` is exactly `/health` or `/metrics`; other routes like `/checkout` are kept.

Example selecting namespaces outside test areas:

```promql
up{namespace!~"development|sandbox"}
```

**Warning:** the matcher above can still select series **lacking a `namespace` label**, since the empty string does not match `development|sandbox`. To target only series with a real namespace:

```promql
up{
  namespace!~"development|sandbox",
  namespace=~".+"
}
```

### 5.1. Equivalence and Difference Between `!=` and `!~`

```promql
up{job!="checkout"}

up{job!~"checkout"}
```

In simple cases, both selectors exclude `job="checkout"`. However:

```promql
up{job!~"checkout|payments"}
```

excludes **two values**, whereas:

```promql
up{job!="checkout|payments"}
```

excludes only the literal string **`checkout|payments`**. With `!=`, `|` has no OR meaning; it is an ordinary literal character.

### 5.2. `!~` Does Not Create Missing Data

If a target disappeared from service discovery and has no active series in TSDB, writing:

```promql
up{job!~"excluded"}
```

does **not** make Prometheus synthesize `up=0` for the missing target. Negative matchers only **filter existing time series**, rather than querying an inventory of hosts that ought to exist. Detecting missing targets requires expected-state tracking, inventory metrics, or functions such as `absent()` in appropriate contexts.

## 6. RE2 and the **Full Label-Value Anchoring** Rule

PromQL label matchers use **RE2** regular expressions. Critically: **regex matchers are anchored at both the beginning and end of the label value**. Pattern `"api"` does not mean "find substring `api` anywhere"; it matches only a label value equal to `api`.

### 6.1. Illustrating Full Anchoring

Suppose existing `job` values are:

```text
api
api-checkout
checkout-api
payments
```

| Matcher | `api` | `api-checkout` | `checkout-api` | `payments` |
|---|:---:|:---:|:---:|:---:|
| `job=~"api"` | Yes | No | No | No |
| `job=~"api.*"` | Yes | Yes | No | No |
| `job=~".*api"` | Yes | No | Yes | No |
| `job=~".*api.*"` | Yes | Yes | Yes | No |
| `job!~"api"` | No | Yes | Yes | Yes |

You may include `^` and `$` to make intent explicit in some expressions, though they are **not required** for full-string anchoring in standard label matchers. Avoid expecting search-style regex matching from other tools to behave identically in PromQL.

### 6.2. Common RE2 Syntax

| Syntax | Meaning | Matcher Example |
|---|---|---|
| `a\|b` | a or b | `job=~"api\|worker"` |
| `.` | Any single character | `status=~"5.."` |
| `.*` | Zero or more characters | `job=~"api.*"` |
| `.+` | One or more characters | `namespace=~".+"` |
| `[0-9]` | One digit | `instance=~"node-[0-9]:9100"` |
| `[0-9]{2}` | Exactly two digits | `status=~"5[0-9]{2}"` |
| `(api\|web)-.+` | Grouping and alternation | `job=~"(api\|web)-.+"` |
| `[.]` | Literal dot | `instance=~"host[.]example[.]com:9100"` |
| `(?i)api` | Case-insensitive pattern matching | `job=~"(?i)api"` |

RE2 **does not support PCRE lookahead/lookbehind or backreferences**, such as patterns needing `(?=...)` or `\1`. Do not write regexes relying on those features in label matchers; combine simpler conditions or adjust labels at the source instead.

### 6.3. Regex Escaping and String Escaping Are Two Layers

To match literal dots in a hostname, use the character class `[.]` for readability:

```promql
up{instance=~"api-[0-9]+[.]example[.]com:9100"}
```

A bare `.` means "any character". If using backslashes to escape metacharacters, mind **PromQL string-literal escaping**: inside double-quoted strings, regex backslashes typically must be escaped again. Example:

```promql
up{instance=~"api-[0-9]+\\.example\\.com:9100"}
```

In Markdown this reads `\\.` so the string parser passes `\.` to the regex engine, which interprets a literal dot. Using `[.]` avoids confusion between PromQL, shell, and dashboard template escaping.

**Never** pass untrusted user-supplied strings straight into a regex in dashboards. A value like `foo|.*` interpreted as regex instead of an escaped literal can unexpectedly broaden the selected series set. With Grafana variables, choose appropriate escaping/interpolation formats.

## 7. Empty Labels, Absent Labels, and Regexes Matching the Empty String

This is the easiest place to make mistakes with `!=` and `!~`.

Suppose a metric `demo_tasks_total` has these `team` label values (table is for reasoning about matchers):

| Series | `team` Label |
|---|---|
| A | `team="platform"` |
| B | `team="application"` |
| C | `team=""` (empty) |
| D | **Missing `team` label** |

In Prometheus selector matching, **lacking a label** and **having an empty label value** are treated identically. At the storage level, empty labels may be normalized as absent; the table does not imply C and D always exist as two separate series if all other labels match.

### 7.1. Full Truth Table

| Matcher | A: platform | B: application | C: empty | D: missing |
|---|:---:|:---:|:---:|:---:|
| `team="platform"` | Yes | No | No | No |
| `team!="platform"` | No | Yes | Yes | Yes |
| `team=""` | No | No | Yes | Yes |
| `team!=""` | Yes | Yes | No | No |
| `team=~"platform\|application"` | Yes | Yes | No | No |
| `team!~"platform\|application"` | No | No | Yes | Yes |
| `team=~".*"` | Yes | Yes | Yes | Yes |
| `team=~".+"` | Yes | Yes | No | No |
| `team!~".*"` | No | No | No | No |
| `team!~".+"` | No | No | Yes | Yes |

Three operational takeaways:

1. `label=""` does **not solely** match explicitly empty strings; it also selects series **lacking that label**.
2. `label!="X"` and `label!~"X"` can **include series missing the label** if `X` does not match the empty string.
3. `label=~".+"` is the standard idiom to require a label **with a non-empty value**.

Example with `environment`:

```promql
# All series of metric with environment != production,
# INCLUDING series missing environment.
http_requests_total{environment!="production"}

# Only series with environment != production AND non-empty.
http_requests_total{
  environment!="production",
  environment=~".+"
}
```

### 7.2. Why Is `{job=~".*"}` Invalid Without a Metric Name?

PromQL requires a vector selector to **have a metric name or at least one label matcher that does not match the empty string**. This prevents overly broad selectors defined purely by conditions always satisfied by missing labels:

```promql
# INVALID: no metric name, regex matches empty string
{job=~".*"}

# INVALID: no metric name, matcher also matches absent label
{job!="checkout"}

# VALID: job must have at least one character
{job=~".+"}

# VALID: explicit metric name
up{job=~".*"}

# VALID: has a matcher not matching empty string
{job=~".*",environment="production"}
```

**Valid syntax does not equal a good query:** `{job=~".+"}` can still scan huge numbers of metrics. Specify a metric name or narrow metric group to reduce query cost.

### 7.3. Missing Label Does Not Mean Missing Series

An existing series lacking `team` **can** match `team=""`. Conversely, a target that stopped being scraped, or a metric never ingested, is **not** created by Prometheus merely because a matcher accepts missing values.

For instance, `up{job="checkout",environment=""}` returns existing targets lacking `environment`; it does not list every expected target from Kubernetes inventory. Detecting missing time series requires different logic, such as `absent()` or comparing against an expected target list.

## 8. Multiple Matchers: **AND** Logic Inside Braces

Within a selector, matchers are separated by commas `,` and **must all be true simultaneously** for each time series:

```promql
http_requests_total{
  job="checkout",
  environment="production",
  method=~"GET|POST",
  status!~"2.."
}
```

Step-by-step reading:

1. Metric name must be `http_requests_total`.
2. Label `job` equals `checkout`.
3. Label `environment` equals `production`.
4. Label `method` equals `GET` or `POST`.
5. Label `status` does not match a three-character pattern starting with `2`.

On the illustrative data in Section 1, this selects the two series with `status="500"` and `status="404"`, excluding the `503` series lacking `environment`.

### 8.1. Distinguishing AND from OR

```promql
# AND: both values on two distinct labels must hold
up{job="checkout",environment="production"}

# OR between two values OF THE SAME LABEL using regex
up{job=~"checkout|payments"}

# OR between two vector selectors
up{job="checkout"} or up{job="payments"}
```

Do not write `up{job="checkout"|job="payments"}`: `|` is **not** syntax for joining two matchers. Use `=~` regex or the vector set operator `or` between two full expressions.

### 8.2. Combining Matchers on the Same Label

PromQL can apply multiple conditions to the same label; all must be satisfied:

```promql
# Not production, and require environment to be non-empty
up{environment!="production",environment=~".+"}

# HTTP 5xx while specifically excluding 503
http_requests_total{status=~"5[0-9]{2}",status!="503"}
```

The second example selects only 5xx series **other than** `503`. This style is often clearer than an intricate regex. Still, keep conditions purposeful and avoid stacking excessive matchers that make dashboards hard to maintain.

## 9. Applying Matchers in Real Observability Queries

### 9.1. Checking Exporters or Applications

```promql
# Select all production Node Exporters
up{job="node-exporter",environment="production"}

# Select instances matching a naming pattern
up{job="node-exporter",instance=~"node-[0-9]+:9100"}

# Select jobs outside test groups
up{job!~"test-.*|sandbox-.*"}
```

In the last example, the negative matcher could semantically include series missing `job`; for `up` emitted by standard Prometheus scrape jobs, `job` is normally present. If a system does not guarantee that or you query another metric, add `job=~".+"`.

### 9.2. Rate of HTTP 5xx Error Requests

Counter metrics are used with `rate()` over a range vector:

```promql
sum by (job, route) (
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

How to read it:

1. Select checkout production Counter series, keeping only 5xx statuses.
2. For **each series**, `rate(...[5m])` estimates average requests/second over 5 minutes and handles Counter resets.
3. `sum by (job, route)` sums rates grouped by job/route, dropping dimensions such as `instance` and `status` from the result.

Matchers filter **before** `rate`. Use `sum(rate(...))` instead of `rate(sum(...))` for Counters across multiple replicas, because resets must be handled per series prior to summing.

### 9.3. Error Ratio Relative to Total Requests

```promql
sum(
  rate(http_requests_total{job="checkout",status=~"5[0-9]{2}"}[5m])
)
/
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
```

The numerator includes only 5xx statuses, while the denominator includes **all statuses** for the same job (assuming all routes/statuses are instrumented). The result is typically a ratio between 0 and 1 when data is consistent. Do not put `status=~"5.."` in both numerator and denominator if the goal is error ratio over **total requests**.

When building alerts from error ratios, include a minimum traffic check to avoid noise or division by zero at low volume, and constrain environment/cluster consistently on both sides.

### 9.4. Histogram Bucket Filter

```promql
http_request_duration_seconds_bucket{
  job="checkout",
  route=~"/checkout|/payment"
}
```

This selector retrieves classic histogram buckets for the monitored routes. If the goal is computing quantiles with `histogram_quantile()`, you must **retain all needed buckets**, especially `le="+Inf"`. Do not accidentally add `le!="+Inf"` to the selector and expect valid histogram quantiles. Label matchers only filter; they do not replace understanding metric semantics.

### 9.5. Querying Kubernetes Metrics After Relabeling

```promql
up{
  job="kubernetes-pods",
  namespace=~"production|staging",
  app="checkout"
}
```

This expression is meaningful only if target relabeling converted discovery metadata such as `__meta_kubernetes_namespace` into regular label `namespace` and `__meta_kubernetes_pod_label_app` into `app`. `__meta_*` labels are normally **dropped after target relabeling** and cannot be queried directly on stored series.

If the query returns empty, inspect **actual labels stored in TSDB** rather than assuming all discovery metadata is persisted.

### 9.6. Using Matchers in an Alerting Rule

Example alert for failed scrapes of checkout production targets:

```yaml
groups:
  - name: checkout-target.rules
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout",environment="production"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Failed to scrape target {{ $labels.instance }}"
```

In the expression:

- `job="checkout"` and `environment="production"` are **label matchers**.
- `== 0` is a **value comparison on metric `up`**.
- `for: 5m` requires the condition to hold over an evaluation duration and is unrelated to regexes.

**Limitation:** if a target vanishes from service discovery, its `up` series may drop out of the instant vector, so the rule above **does not automatically detect every target disappearance**. Monitor expected target counts or orchestrator metrics when operational requirements demand it.

## 10. Matchers Apply to Ingested Data, Not Source Labels

A typical Prometheus data flow:

```mermaid
flowchart LR
    A["Exporter /metrics"] --> B["Prometheus scrape"]
    B --> C["Target labels + metric relabeling"]
    C --> D[("TSDB: metric name + labels + samples")]
    D --> E["PromQL: metric{label matcher}"]
    E --> F["Dashboard / Rules"]
```

The four matcher operators **only select matching series at query time**. They do not:

- Add `environment="production"` to a series missing that label.
- Change Pod names, scrape ports, or service discovery metadata.
- Delete high-cardinality series from TSDB.
- Remove a target from the scrape list.
- Synthesize series for dropped targets or uncollected metrics.

To edit/keep/drop **targets before scraping**, use `relabel_configs`. To filter/relabel **metrics after scraping and before ingestion**, use `metric_relabel_configs`. Although relabeling configs also have terms like `regex` or `keep`, they operate at a **different stage** than PromQL selectors and follow their own regex/label-value rules.

## 11. Performance and Label Design When Using Regex

Matchers filter queries, yet broad selectors still scan many series. In high-cardinality systems:

1. **Specify the metric name** instead of querying across all metrics with `{job=~".+"}` unless performing controlled exploration.
2. **Prefer `=` for fixed values** like `job="checkout"`, `environment="production"`; use `=~` only when matching multiple values or patterns.
3. **Narrow the set first with stable labels**: pick metric, job, cluster/namespace first; use regex on route/instance for targeted questions.
4. **Avoid purposeless `.*`**: `job=~".*"` is broader than `job=~".+"` and matches missing labels.
5. **Use bounded-cardinality labels**: `status`, `method`, route templates like `/orders/{id}`; never put user IDs, request IDs, or session IDs into labels.
6. **Verify real data** before finalizing default dashboards. Syntactically valid regexes still return empty vectors if label names differ in reality.
7. **Measure query cost** via Prometheus diagnostics, matched series counts, and time ranges; to cut data at the source, fix instrumentation, label schemas, or pre-ingest relabeling.

### 11.1. Designing Route Labels with Clear Conventions

Compare two instrumentation styles:

```text
# Poor: URL contains real ID; every request can create a new series.
http_requests_total{route="/orders/712837",status="200"} 1

# Better: route template with bounded values.
http_requests_total{route="/orders/{id}",status="200"} 1
```

With normalized routes, the matcher:

```promql
http_requests_total{route="/orders/{id}",status=~"5[0-9]{2}"}
```

is far easier to manage than trying to use broad regexes like `route=~"/orders/.*"` to rescue an unbounded label design.

### 11.2. Negative Matchers Are Not Always the Right Answer

```promql
http_requests_total{status!="200"}
```

This expression can **include 1xx, 3xx, 4xx, 5xx, unexpected values, and series lacking `status`**. If the question is **HTTP server errors**, a positive matcher:

```promql
http_requests_total{status=~"5[0-9]{2}"}
```

is far more accurate. When expressing an allowlist, generally **prefer positive conditions** rather than excluding unwanted cases in unnormalized data.

## 12. Troubleshooting Workflow When Queries Return Wrong Results

### 12.1. Empty Results

| Possibility | Example | How to Check |
|---|---|---|
| Missing metric | Typo `http_request_total` vs `http_requests_total` | Query bare metric name first, check instrumentation. |
| Wrong label name | Using `env` when data stores `environment` | Inspect actual series labels in Prometheus. |
| Different casing | `environment="Production"` instead of `production` | Use exact value or `(?i)` regex if needed. |
| Full-string regex anchor | `job=~"api"` fails to match `api-checkout` | Use `api.*` if prefix matching is intended. |
| Negative matcher drops everything | `job!~".*"` | Check whether regex matches the empty string too. |
| Series absent or stale | Target no longer scraped or data expired | Check Targets, query time, and `up`. |
| Conflicting AND matchers | `namespace="production",environment="staging"` has no matches | Remove matchers one by one to isolate which causes emptiness. |

### 12.2. Query Selects "More Than Expected"

If you run:

```promql
up{namespace!="production"}
```

and see non-Kubernetes jobs, those series likely **lack `namespace`**. Try:

```promql
up{namespace!="production",namespace=~".+"}
```

If you run:

```promql
up{job=~".*api.*"}
```

and unexpectedly see `payments-api`, change it to `job=~"api.*"` for prefix matching, or `job="api"` for an exact match.

### 12.3. Step-by-Step Verification Procedure

1. Run the **bare metric name** to confirm the metric exists and see common labels.
2. Add `=` conditions for `job`/`environment` one at a time and check series counts.
3. Add `=~` or `!~` conditions, checking against several real label values.
4. If using `!=`/`!~`, verify assumptions about **missing labels and empty values**.
5. Once the selector is right, wrap it in `rate()`, `sum by(...)`, arithmetic, and rules.
6. Check timestamps, target scrapes, and post-relabeling labels when data is missing.

To assess result cardinality across labels:

```promql
# Count matching time series (not total requests).
count(http_requests_total{job="checkout",status=~"5[0-9]{2}"})

# Count series per status to inspect distribution.
count by (status) (
  http_requests_total{job="checkout"}
)
```

`count` here counts **series in an instant vector**, not requests. For requests/second, use `rate()` on a Counter over an appropriate range.

## 13. Practice Exercises: Selecting Series with the Four Matchers

Suppose we have six series for `app_requests_total` (numbers and labels below are for practice only):

| ID | `job` | `environment` | `status` | `route` | Value |
|---|---|---|---|---|---:|
| A | `checkout` | `production` | `200` | `/checkout` | 100 |
| B | `checkout` | `production` | `500` | `/checkout` | 4 |
| C | `checkout` | `staging` | `503` | `/checkout` | 1 |
| D | `payments` | `production` | `404` | `/pay` | 6 |
| E | `payments` | *no label* | `200` | `/health` | 50 |
| F | `worker` | `development` | `502` | `/jobs` | 2 |

Each row is assumed to have a distinct `instance` label ensuring unique series identities. Counter values are illustrative; this exercise focuses on **series selection**, not `rate`.

### 13.1. Questions

1. Write a selector picking **only A and B**: job `checkout`, `production` environment, any status.
2. Write a selector picking **all 5xx status series**. Which IDs are returned?
3. Write a selector picking jobs `checkout` or `payments` using **a single regex matcher**.
4. Write a selector picking all series **not** in `production`. Does it include E?
5. Fix question 4 so it only selects series with a **non-empty** `environment` that is not `production`.
6. Write a selector excluding route `/health` within job `payments` only.
7. For `{job=~".*"}` without a metric name, is the syntax valid? Why or why not?
8. What is the difference between `app_requests_total{status!="200"}` and `app_requests_total != 200`?
9. Write a selector picking only series with `status=500` or `status=503`, excluding `502`.
10. Write PromQL computing total **5xx requests/second** for `checkout` in `production` over a 5-minute window, assuming the Counter has multiple samples.

### 13.2. Solutions

**Question 1:** selects A and B:

```promql
app_requests_total{job="checkout",environment="production"}
```

**Question 2:** selects B, C, F:

```promql
app_requests_total{status=~"5[0-9]{2}"}
```

**Question 3:** selects A, B, C, D, E; excludes F:

```promql
app_requests_total{job=~"checkout|payments"}
```

**Question 4:** selects C, E, F. **Includes E** because missing `environment` is treated as an empty string, which differs from `production`; **excludes D** because D has `environment="production"`:

```promql
app_requests_total{environment!="production"}
```

**Question 5:** selects C and F, excluding E:

```promql
app_requests_total{environment!="production",environment=~".+"}
```

**Question 6:** selects D and excludes E:

```promql
app_requests_total{job="payments",route!="/health"}
```

**Question 7:** `{job=~".*"}` is **invalid** without a metric name because the regex matches the empty string. Use `app_requests_total{job=~".*"}` or a non-empty matcher such as `{job=~".+"}`, depending on intent.

**Question 8:** `{status!="200"}` filters time series by **label string** not equal to `"200"`; `app_requests_total != 200` compares the **numeric Counter sample value** against 200 regardless of the `status` label. Both results and meanings are completely different.

**Question 9:** only B and C:

```promql
app_requests_total{status=~"500|503"}
```

**Question 10:** compute requests/second instead of cumulative requests:

```promql
sum(
  rate(
    app_requests_total{
      job="checkout",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

Note: if data only had **a single value** as in the hypothetical table without historical samples, **`rate()` cannot be meaningfully computed**. The formula requires the Counter to have been scraped multiple times over the 5-minute span.

### 13.3. Create New Queries Yourself

In the Prometheus expression browser, using real metrics in your environment:

- Start from an existing metric and select a single `job` using `=`.
- Expand to two jobs using `=~`, comparing series counts before and after.
- Test `!=` and `!~` on a label that might be missing; verify whether label-less series are included.
- Build a prefix regex on `instance` names, testing `"api"` vs `"api.*"`.
- Use `count(...)` to check filtered series count, then apply `rate(...)` to Counters when rates are needed.

## 14. Summary Checklist

- **`=` and `!=`:** exact label string comparisons; `|` or `.` are literal characters.
- **`=~` and `!~`:** RE2 regex matching; patterns apply to the **entire label value**, not automatic substring search.
- In `metric{label1=...,label2=...}`, matchers are **AND** conditions. For OR across values of the same label use `=~"a|b"`, or use the vector `or` operator between two selectors.
- **Empty labels and absent labels** behave identically for matchers; `label=""` usually selects series missing the label too, while `label=~".+"` requires a non-empty value.
- A selector **without a metric name** must contain at least one matcher **not matching the empty string**; `{job=~".*"}` is invalid, whereas `up{job=~".*"}` is valid.
- `status!="200"` is **not** synonymous with "HTTP 5xx"; use positive matcher `status=~"5[0-9]{2}"` when that is the intent.
- Matchers **select series already in TSDB**; they neither synthesize series for missing targets nor reduce ingested cardinality. Source label design and pre-ingest relabeling govern stored series.
- In `rate(counter{matchers}[5m])`, matchers filter series first, `rate()` computes per-second rate over time, and `sum by(...)` aggregates last.

## References

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, four label matchers, regex anchoring, empty labels, and selector validity rules.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): numeric comparisons, set operators `and`/`or`/`unless`, and vector matching.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `absent()`, `time()`, and usage with Counters.
- [Google RE2 — Syntax](https://github.com/google/re2/wiki/Syntax): regular expression syntax used by PromQL label matchers.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric and label naming design, bounding cardinality.
- [Prometheus — Configuration / relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): distinguishing pre-ingest relabeling from PromQL label matching.
