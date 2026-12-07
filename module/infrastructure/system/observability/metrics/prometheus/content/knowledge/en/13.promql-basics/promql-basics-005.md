# Combining Label Conditions and Expressing Multi-Value Selections

When Prometheus collects metrics from multiple services, namespaces, pods, instances, and environments, operators rarely ask only "which metric?"—they ask "**which series** among the many sharing that metric name?". For example, to inspect **HTTP 5xx errors from jobs `api` and `worker`, in production only, excluding method `OPTIONS`**, we must specify every label condition accurately. Getting it wrong can pull in staging data, miss series, or quietly include series lacking an environment label.

In the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson focuses on **label matchers**, combining conditions, and expressing **multi-value** selections. This skill applies throughout scraping, discovery, relabeling, PromQL queries, recording/alerting rules, Grafana integration, and TSDB performance/cardinality troubleshooting.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish metric names, label keys/values, and a time series identity.
2. Read the four operators `=`, `!=`, `=~`, `!~` inside vector selectors accurately.
3. Combine multiple matchers with **AND** and use regex alternation (`|`) to pick **one of multiple values** on the same label.
4. Express filters like **(A or B) and C** or **(A and B) or (C and D)** without accidentally matching cross-combinations.
5. Understand full-value RE2 regex anchoring, empty/missing label values, and validity rules without a metric name.
6. Distinguish `job=~"api|worker"` from PromQL's vector `or` operator.
7. Build Grafana multi-value variables, handle the All option, and inspect interpolated expressions.
8. Use these selectors in `up`, `rate()`, HTTP 5xx error ratio, and `histogram_quantile()` queries.

## 2. Sample Data and What Gets Filtered

Suppose TSDB contains these series for Counter `http_requests_total`:

```text
http_requests_total{job="api",environment="production",method="GET",status="200",instance="api-1"} 900
http_requests_total{job="api",environment="production",method="POST",status="500",instance="api-1"} 12
http_requests_total{job="worker",environment="production",method="GET",status="503",instance="worker-1"} 8
http_requests_total{job="worker",environment="staging",method="POST",status="200",instance="worker-stg"} 300
http_requests_total{job="api",environment="staging",method="GET",status="500",instance="api-stg"} 6
http_requests_total{job="frontend",environment="production",method="GET",status="200",instance="frontend-1"} 400
http_requests_total{job="worker",environment="production",method="OPTIONS",status="404",instance="worker-2"} 20
http_requests_total{job="worker",method="GET",status="200",instance="worker-legacy"} 50
```

This is **synthetic data for reasoning about conditions**, not a live endpoint. Each line shares the metric name yet has a distinct labelset, making it an independent **time series**. The last series **has no `environment` label**—an edge case to watch closely when using negative operators.

To select series by labels:

```promql
http_requests_total{job="api",environment="production"}
```

Prometheus picks series having **simultaneously** metric name `http_requests_total`, `job="api"`, and `environment="production"`. The result contains the first two series, regardless of their Counter values being 900 and 12. **Sample values do not participate in label matching**: the `{...}` filter selects series, not individual requests or log lines.

```mermaid
flowchart LR
  A["Time series in TSDB"] --> B["Metric name + label matchers"]
  B --> C["Selected series"]
  C --> D["rate / sum / histogram_quantile"]
  D --> E["Dashboard / alert"]
```

To inspect an individual request, use logs/traces rather than stuffing `request_id` into labels; per-request dynamic labels generate huge numbers of series and drive high cardinality/churn.

## 3. Four Label-Matching Operators

| Operator | Meaning | Example | Key Note |
|---|---|---|---|
| `=` | Matches one value **exactly** | `job="api"` | `|` is just a literal character in the string |
| `!=` | Selects values **not equal** to value | `method!="OPTIONS"` | Can also match series **missing the label** |
| `=~` | Matches **RE2** regular expression | `job=~"api\|worker"` | Used to select multiple values on one label |
| `!~` | **Does not match** RE2 regex | `status!~"5[0-9]{2}"` | Can also match series **missing the label** |

```promql
# Select exact job api.
http_requests_total{job="api"}
```

```promql
# Select jobs other than frontend.
http_requests_total{job!="frontend"}
```

```promql
# Select both jobs api OR worker.
http_requests_total{job=~"api|worker"}
```

```promql
# Exclude status labels in HTTP 500–599.
http_requests_total{status!~"5[0-9]{2}"}
```

`status` is a **label string**, so `status=~"5[0-9]{2}"` checks three characters starting with 5. It does **not** mean the current Counter value exceeds 500.

## 4. Multiple Matchers in `{...}` Combine with AND

Inside one selector, commas join conditions with **AND**. A series must satisfy every condition:

```promql
http_requests_total{
  environment="production",
  job=~"api|worker",
  status=~"5[0-9]{2}",
  method!="OPTIONS"
}
```

How to read it:

> Keep only production **and** job in `{api, worker}` **and** 5xx status **and** method not equal to `OPTIONS`.

Checking against the sample data:

| Series | Production? | Api/worker? | 5xx? | Not OPTIONS? | Outcome |
|---|---|---|---|---|---|
| api / production / GET / 200 | Yes | Yes | No | Yes | Dropped |
| api / production / POST / 500 | Yes | Yes | Yes | Yes | **Kept** |
| worker / production / GET / 503 | Yes | Yes | Yes | Yes | **Kept** |
| worker / staging / POST / 200 | No | Yes | No | Yes | Dropped |
| api / staging / GET / 500 | No | Yes | Yes | Yes | Dropped |
| frontend / production / GET / 200 | Yes | No | No | Yes | Dropped |
| worker / production / OPTIONS / 404 | Yes | Yes | No | No | Dropped |
| worker / missing environment / GET / 200 | No | Yes | No | Yes | Dropped |

**Only two series remain**, corresponding to the 5xx Counters of `api-1` and `worker-1`. Commas never mean OR; do not place `&&`, `AND`, or `in` inside `{...}` as in SQL.

### 4.1. Multiple Conditions Can Target the Same Label

```promql
# From api/worker, exclude worker => only api remains.
http_requests_total{job=~"api|worker",job!="worker"}
```

All matchers on `job` must hold. Conversely:

```promql
# Two conditions on the same label that cannot both hold simultaneously.
http_requests_total{job="api",job="worker"}
```

This expression is **syntactically valid yet returns empty**; a single series cannot have two `job` values at once. Do not use it to express "api or worker".

## 5. Selecting Multiple Values on One Label with `=~` and `|`

The `|` character in RE2 regex expresses **one of several alternatives**:

```promql
# Only api OR worker.
up{job=~"api|worker"}
```

```promql
# One of three environments.
up{environment=~"production|staging|qa"}
```

```promql
# Only two methods in production and two jobs.
http_requests_total{
  method=~"GET|POST",
  environment="production",
  job=~"api|worker"
}
```

| Syntax | Actual Meaning | Selects `api` + `worker`? |
|---|---|---|
| `job="api\|worker"` | Only labels with **literal value** `api\|worker` | No |
| `job=~"api\|worker"` | Label equals `api` or `worker` | **Yes** |
| `job="api",job="worker"` | Label simultaneously equals `api` and `worker` | No |
| `job=~"api.*\|worker.*"` | Any name starting with `api` or `worker` | Risk of selecting **too broadly** |

If a job is named `api-canary`, `job=~"api|worker"` **excludes** it, whereas `job=~"api.*|worker.*"` includes it. To restrict to an approved list of values, use exact regex alternation.

### 5.1. Value Groups and Prefixes/Suffixes

```promql
# Exactly api-prod or worker-prod.
up{job=~"(api|worker)-prod"}
```

```promql
# Jobs api-eu, api-us, worker-eu, worker-us.
up{job=~"(api|worker)-(eu|us)"}
```

```promql
# Multiple jobs and environments: every existing combination is selected.
up{job=~"api|worker",environment=~"production|qa"}
```

The last condition **does not pair** `api`→`production` and `worker`→`qa`. It selects any time series whose `job` is in the first set **and** whose `environment` is in the second set, including `api-qa` and `worker-production` if such series exist.

### 5.2. Selecting Exclusions via Negation

```promql
http_requests_total{method!~"OPTIONS|TRACE|HEAD"}
```

Selects every method except those three. However, it **also selects series lacking the `method` label**, because missing labels match as empty strings. To require the label to exist and be non-empty:

```promql
http_requests_total{
  method!~"OPTIONS|TRACE|HEAD",
  method=~".+"
}
```

Both matchers on `method` combine via AND: **not in the excluded list and non-empty**.

## 6. RE2 Regex, Full-String Anchoring, and Special Characters

Prometheus uses **RE2**, and label regexes are **anchored to the entire label value**. That means `job=~"api"` matches only `"api"`, never finding `"api"` inside `"my-api"` or `"api-v2"`.

| Regex in `job=~"..."` | Matching Values | Non-Matching Values |
|---|---|---|
| `api` | api | api-v2, my-api |
| `api.*` | api, api-v2 | my-api |
| `.*api.*` | api, my-api, api-v2 | worker |
| `api\|worker` | api, worker | api-canary |
| `(api\|worker)-[0-9]+` | api-1, worker-27 | api, api-x |
| `prod.*` | production, prod-eu | preproduction |

**No need to add `^` and `$` inside every label matcher for full matching**. However, you must explicitly add `.*` when searching substrings, which also broadens the regex substantially.

### 6.1. Dots Are Not Literal Periods

In regex, `.` is a wildcard matching any single character; `+`, `*`, `?`, `(`/`)`, `[`/`]` also carry regex semantics.

```promql
# Regex is broader than intended because "." is a wildcard.
up{instance=~"api.example.org:8080"}
```

When regex is truly needed, literal dots must be escaped. Inside double-quoted PromQL strings, there are **two layers of escaping** (PromQL string and regex):

```promql
# Literal "."; matches port 8080 or 9090.
up{instance=~"api\\.example\\.org:(8080|9090)"}
```

To match one exact instance, `instance="api.example.org:8080"` is cleaner and less error-prone.

### 6.2. Patterns Worth Remembering

| Need | Regex | Note |
|---|---|---|
| One of three jobs | `api\|worker\|gateway` | Full-value match |
| Name starting with `api-` | `api-.*` | Includes bare `api-` |
| At least one character after `api-` | `api-.+` | Excludes bare `api-` |
| Status 5xx | `5[0-9]{2}` | Excludes 5000 |
| Status 2xx or 3xx | `[23][0-9]{2}` | Two classes inside character class |
| Non-empty | `.+` | Does not match missing labels |
| Any string, including empty | `.*` | Can select missing labels |
| Either name with suffix | `(checkout\|catalog)-prod` | Grouped to constrain alternation |

RE2 does not support many PCRE features such as lookbehind/lookahead or backreferences. When writing regexes inside YAML, JSON, shell, or Grafana, there may be **outer escaping layers outside PromQL**; inspect the interpolated query to verify what the engine actually receives.

## 7. Missing Labels, Empty Strings, and the Negation Trap

Prometheus rule: **matchers matching the empty string also select series lacking that label**. For label matching, a missing label is handled as `""`.

Suppose three series exist:

```text
up{job="api",environment="production"} 1
up{job="worker",environment="staging"} 1
up{job="worker",instance="legacy-worker"} 1
```

| Matcher on `environment` | Production | Staging | Missing `environment` |
|---|---|---|---|
| `environment="production"` | Kept | Dropped | Dropped |
| `environment!="production"` | Dropped | Kept | **Kept** |
| `environment=~"production\|staging"` | Kept | Kept | Dropped |
| `environment!~"production\|staging"` | Dropped | Dropped | **Kept** |
| `environment=""` | Dropped | Dropped | **Kept** |
| `environment=~".*"` | Kept | Kept | **Kept** |
| `environment=~".+"` | Kept | Kept | Dropped |

That is why:

```promql
# Not equivalent to "production only": also selects series missing environment.
up{environment!="staging"}
```

differs from:

```promql
# Only series actually having production environment.
up{environment="production"}
```

To select every named environment except staging:

```promql
up{environment!="staging",environment=~".+"}
```

When a label is critical for coverage/SLO evaluation, prefer **positive allowlists** like `environment="production"` or add a **non-empty** check. Never assume `!=` or `!~` automatically drops label-less series.

## 8. Selectors Without a Metric Name Must Have a Non-Empty Condition

PromQL permits selectors without a metric name:

```promql
{job="api",environment="production"}
```

This can select **multiple metric names** if all labels match. However, when **omitting the metric name**, the selector must contain **at least one matcher incapable of matching the empty string**.

```promql
# INVALID: .* matches empty and no metric name is given.
{job=~".*"}
```

```promql
# VALID: .+ does not match empty.
{job=~".+"}
```

```promql
# VALID: method="GET" does not match empty.
{job=~".*",method="GET"}
```

```promql
# VALID because metric name up is specified.
up{environment=~".*"}
```

Still, a selector like `{job=~".+"}` can scan across many metric families, causing high query load and mixing incompatible sample types. Whenever the target is clear, specify an explicit **metric name**.

## 9. When You Need OR Between Two Compound Conditions

### 9.1. OR of Values Within One Label

```promql
# (job = api OR job = worker) AND environment = production.
up{job=~"api|worker",environment="production"}
```

### 9.2. OR of Two Coupled Condition Sets

Suppose you want only:

> **api in production** OR **worker in staging**, excluding `api-staging` and `worker-production`.

**Incorrect for the goal** because it selects cross-combinations:

```promql
up{job=~"api|worker",environment=~"production|staging"}
```

**Correct:**

```promql
up{job="api",environment="production"}
or
up{job="worker",environment="staging"}
```

`or` is a **set union operator between two instant vectors**. It keeps all elements of the left vector and appends elements from the right vector whose labelset has no match on the left. For the same `up` metric with two paired condition sets like above, this accurately expresses the two allowed pairs.

| Requirement | Expression |
|---|---|
| Job `api` or `worker`, any environment | `up{job=~"api\|worker"}` |
| Both jobs, production only | `up{job=~"api\|worker",environment="production"}` |
| Api production or worker staging | `up{job="api",environment="production"} or up{job="worker",environment="staging"}` |
| Api production, excluding OPTIONS | `http_requests_total{job="api",environment="production",method!="OPTIONS"}` |
| HTTP 500, 502, 503 for api and worker | `http_requests_total{job=~"api\|worker",status=~"500\|502\|503"}` |

### 9.3. Vector `or` Is Not Regex `|`

| Syntax | Processing Level | Meaning |
|---|---|---|
| `job=~"api\|worker"` | Label matcher | Job belongs to the two-value set |
| `up{job="api"} or up{job="worker"}` | Instant vector operator | Union of two series sets |
| `vectorA and vectorB` | Instant vector operator | Keeps left elements that have a matching right element |
| `vectorA unless vectorB` | Instant vector operator | Keeps left elements without a matching right element |

`up{job=~"api|worker"}` and `up{job="api"} or up{job="worker"}` often yield the same series in simple cases, yet **cannot blindly substitute for each other** once a side involves aggregations, changed metric names, altered labelsets, or `on(...)`/`ignoring(...)`.

## 10. Label Filtering Differs from Sample Value Comparison

```promql
# Select label status=500 or 503.
http_requests_total{status=~"500|503"}
```

```promql
# Compare stored Counter value greater than 500.
http_requests_total > 500
```

`status` is a label string, whereas `> 500` compares the **sample value**. For a Counter, `http_requests_total > 500` does not mean the system serves more than 500 requests/second.

Example computing total request rate by job:

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production"
    }[5m]
  )
)
```

Evaluation order:

1. `{...}` selects matching **series**.
2. `[5m]` creates a **five-minute sample window** for each series.
3. `rate()` computes per-second Counter growth rate, handling normal resets.
4. `sum by (job)` sums rates across instances/methods/statuses for each job.

If a target lacks `environment`, its series are dropped right at the selector. No `sum` or `rate` can bring them back afterward.

## 11. Real-World PromQL Examples

### 11.1. Production HTTP Error Ratio for Two Jobs

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
/
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production"
    }[5m]
  )
)
```

The numerator is HTTP 5xx rate; the denominator is the rate of **all statuses** for the same job/environment set. Both sides aggregate by `job`, so PromQL pairs matching elements. The result is a **0–1 ratio**; multiply by 100 to display %.

If the denominator accidentally includes staging while the numerator stays production-only, the error ratio will be artificially understated. When there is no traffic or series are absent, the result may be empty or undefined; evaluate separately for dashboards/alerts.

### 11.2. Selecting Multiple Routes and Methods with a Histogram

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production",
        method=~"GET|POST",
        route=~"/checkout|/payments"
      }[5m]
    )
  )
)
```

This example assumes the exporter exposes a **classic Histogram** named `http_request_duration_seconds` with labels `route`, `method`, and `environment`. Keep `le` when summing classic histogram buckets for `histogram_quantile()`. The resulting p95 reflects **only series matching all three conditions**, excluding other routes or methods.

### 11.3. Scrape Status by Target Group

```promql
# Select both jobs, production targets only.
up{job=~"api|worker",environment="production"}
```

```promql
# Only active targets whose latest scrape failed.
up{job=~"api|worker",environment="production"} == 0
```

`up == 0` detects targets **being scraped whose latest scrape failed**. If a target was dropped by service discovery or target relabeling, it may **no longer have an active `up` series**. An empty vector is not zero; inspect Targets, Service Discovery, and expected replica lists.

## 12. Selecting Multiple Metric Names with `__name__`

Prometheus represents metric names via internal label `__name__`:

```promql
{__name__="http_requests_total",job="api"}
```

Equivalent to:

```promql
http_requests_total{job="api"}
```

Selecting multiple metric names via regex:

```promql
{__name__=~"http_requests_total|rpc_requests_total",job="api"}
```

This selector retrieves series of both metric names having `job="api"` without **automatically summing them**. Never arbitrarily `sum()` metrics with different semantics, units, or risk of double-counting events.

Avoid overly broad selectors like `{__name__=~".*",job=~".+"}` in auto-refreshing dashboards: they can read dozens of metric types and huge series counts. When the goal is clear, specify metric names and concrete label conditions.

## 13. Grafana Multi-Value Variables: Use `=~`, Not `=`

On dashboards, users often pick multiple `job`, `instance`, or `environment` values in dropdowns. When **Multi-value** or **Include All** is enabled on a Grafana variable, interpolation typically builds a regex alternation of the selected values.

### 13.1. Creating a `job` Variable

1. In a Grafana dashboard, open **Variables**, create a **Query** variable, and select the Prometheus data source.
2. Pick query type **Label values**, label `job`; optionally constrain by metric `up` to list active target jobs.
3. Enable **Multi-value** to allow multiple jobs; enable **Include All** if appropriate.
4. In panels, use the **regex match** operator.

```promql
up{job=~"$job"}
```

When selecting `api` and `worker`, Grafana interpolates a regex equivalent to `api|worker`, possibly wrapped in grouping parentheses and escaped per variable format. Compare with:

```promql
# INCORRECT for a Multi-value variable.
up{job="$job"}
```

In the second form, `=` expects **one literal label value**; when `$job` holds multiple values joined as a regex, it fails to match both jobs as intended.

**`$job` is Grafana variable syntax, not a built-in variable in Prometheus Expression Browser.** When testing directly in Prometheus, replace it with `job=~"api|worker"`.

### 13.2. Combining Multiple Independent Variables

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"$job",
      environment=~"$environment",
      method=~"$method"
    }[$__rate_interval]
  )
)
```

If all three variables are multi-value, each matcher expresses **an independent selection set** and the matchers still combine via **AND**. Picking `api`/`worker` + `production`/`qa` + `GET`/`POST` does not bind job `api` to a single environment; every matching combination present can be returned.

`$__rate_interval` is computed by Grafana for `rate()` panels based on scrape interval/step; when writing **recording/alerting rules running in Prometheus**, use an explicit duration like `[5m]` instead of Grafana variables.

### 13.3. The All Option and Regex Escaping

- With **Include All**, Grafana usually joins all options as a multi-value regex, or uses a custom All value configured by the dashboard author.
- A custom All value of `.*` is very broad and also **matches the empty string**, potentially pulling in series missing the label. If non-empty labels are required, consider `.+` after checking data source specifics.
- Grafana normally escapes special regex characters automatically when formatting Multi-value options. In raw/no-escape formats, `.`, `+`, `(`, or `|` inside label values can turn into unintended regex operators.
- An All dropdown can produce heavy queries against CPU/TSDB when panels auto-refresh frequently. Constrain variable queries by metric, choose sensible defaults, and avoid querying every series unnecessarily.
- When a panel is empty or selects wrong series, open **Query Inspector** to check the **interpolated PromQL**, then run that exact expression in Prometheus.

If an `instance` variable depends on `job`, its query fetching instance label values across selected jobs must also use a regex matcher when `job` is multi-value. Do not confuse Grafana interpolation issues with exporters failing to emit metrics.

## 14. Performance and Cardinality with Broad Filters

A PromQL selector **never creates or deletes series in TSDB**; it only reads ingested series. However, overly broad selectors force Prometheus and Grafana to process vast series counts, increasing query latency, CPU, and RAM.

| Pattern | Risk | Improvement |
|---|---|---|
| `{job=~".+"}` without metric name | Scans unrelated metric families | Use `up{job=~".+"}` or specific metric name |
| `job=~".*"` | Can include series missing `job` | Allowlist jobs or use `job=~".+"` |
| `instance=~".*api.*"` | Matches unwanted hostnames, scans large instance sets | Use `job="api"` or service label |
| `status!="200"` | Includes 201/204, 3xx, 4xx, 5xx, and missing status | Use explicit status codes/classes |
| `route=~".*"` on raw URIs | Pulls massive series counts if app uses dynamic labels | Fix instrumentation to route templates |
| Independent regexes on `job` and `env` | Can match unwanted cross-combinations | Use two selectors joined with `or` for fixed pairs |
| Grafana All + frequent refresh | Repeats broad queries across panels | Restrict values, consider recording rules |

**Operational note:** changing `job=~".*"` to `job=~"api|worker"` shrinks the **queried** series set, without reducing TSDB cardinality or deleting historical data. Reducing cardinality/churn requires changing source instrumentation, scrape/discovery labels, or pre-ingest metric relabeling carefully.

## 15. Common Errors and Triage

| Symptom | Cause | Resolution |
|---|---|---|
| `job="api\|worker"` empty | Used `=`, not regex | Change to `job=~"api\|worker"` |
| `job="api",job="worker"` empty | Two AND conditions cannot hold simultaneously | Use alternation or `or` between selectors |
| `job=~"api"` misses `api-v2` | Regex is full-value anchored | Use `api.*` if suffix is intended |
| `instance=~"api.example.org:8080"` matches extra items | `.` is wildcard | Use `=` or escape dots |
| `environment!="staging"` includes targets missing label | Missing label matches empty string | Use positive production filter or add `environment=~".+"` |
| `{job=~".*"}` syntax error | No metric name or non-empty matcher | Add metric name or use `{job=~".+"}` |
| PCRE regex fails | RE2 lacks lookaround/backreferences | Write RE2-compatible regex |
| Query for `api-prod`/`worker-stg` returns `api-stg` | Two independent regexes create cross-products | Use `selectorA or selectorB` |
| Grafana Multi-value with multiple jobs returns empty | Used `job="$job"` | Use `job=~"$job"` |
| Grafana All makes query slow | Selector too broad | Restrict labels, metric name, and inspect Query Inspector |
| `up==0` misses vanished instance | Target left discovery or dropped by relabeling | Cross-check Targets/SD with expected inventory |
| Valid selector returns no series | Scrape failing, metric dropped, stale, or wrong name | Check `up`, Targets API, exporter output, and query time |

**An empty vector is not zero.** A query returning zero series may result from non-matching labels, unscraped targets, stale series, wrong metric names, or query time predating samples. Do not blindly append `or vector(0)` to every alert without understanding its impact on missing data and labelsets.

## 16. Practice Lab: From Single Condition to Multiple Groups

### Setup

You can practice **by reasoning on the eight synthetic series** in Section 2, or run against a Prometheus Server with `up` and real HTTP metrics. If your cluster lacks `api`/`worker` jobs, substitute existing label values; there is no need to add dummy configs or fake metrics in production for this exercise.

### Part A — Predict on the Eight Sample Series

| Selector | Expected Series | Explanation |
|---|---:|---|
| `http_requests_total{job="api"}` | 3 | Two production, one staging |
| `http_requests_total{job=~"api\|worker"}` | 7 | All except frontend |
| `http_requests_total{job=~"api\|worker",environment="production"}` | 4 | Two api and two worker production |
| `http_requests_total{status=~"5..",environment="production"}` | 2 | Production api 500 and worker 503 |
| `http_requests_total{environment!="staging"}` | 6 | Five production plus one missing environment |
| `http_requests_total{environment=~".+"}` | 7 | All except worker-legacy |
| `http_requests_total{job="api",job="worker"}` | 0 | Same label cannot equal both |
| `http_requests_total{method=~"GET\|POST",status=~"5.."}` | 3 | api 500 prod/staging, worker 503 |

Check each row against the Section 2 series list rather than memorizing numbers. On live data, counts depend on inventory and evaluation timestamp.

### Part B — On Prometheus `up` Data

First run:

```promql
up
```

Inspect available `job` and `instance` values. Pick two existing jobs to substitute for `JOB_A` and `JOB_B`:

```promql
up{job=~"JOB_A|JOB_B"}
```

```promql
up{job="JOB_A"}
```

```promql
up{job!="JOB_A",job=~".+"}
```

Compare series counts and returned labelsets. Explain why `up == 0` (failed scrape value) is **not** a job-selection condition.

### Part C — Test with the HTTP API

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=up{job=~"api|worker"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

If no matching jobs exist, the response may have `status=success` with `data.result=[]`. This is a **valid query with no matching series**, distinct from a parse error on invalid PromQL syntax. Substitute real job names.

### Part D — OR Between Two Condition Sets

Requirement:

```text
(job=api AND environment=production)
OR
(job=worker AND environment=staging)
```

Try:

```promql
up{job="api",environment="production"}
or
up{job="worker",environment="staging"}
```

Compare with:

```promql
up{job=~"api|worker",environment=~"production|staging"}
```

If the system has all combinations, the second query will also include `api-staging` and `worker-production`. Use simulated data if your live cluster lacks those combinations.

### Part E — Grafana Multi-Value

1. Create variable `job` via **Label values**, enabling **Multi-value**.
2. Select two jobs and configure panel query `up{job=~"$job"}`.
3. Inspect the interpolated query in **Query Inspector**.
4. Test `up{job="$job"}` and explain why it may return empty.
5. Enable **Include All**, inspect series count and query load.
6. If an `environment` variable exists, combine `job=~"$job",environment=~"$environment"` and verify this acts as AND across the two selection sets.

### Self-Check Questions

1. **Does `job="api|worker"` select both jobs?** No, `=` matches literal values.
2. **Does `job=~"api|worker"` match `api-canary`?** No, regexes anchor to the full string.
3. **How do two matchers inside `{...}` combine?** AND.
4. **Can `status!~"5.."` select series missing `status`?** Yes, missing labels match as empty strings.
5. **Is `{job=~".*"}` valid?** No, when metric name is omitted and the matcher matches empty.
6. **Can two separate regexes on `job` and `env` precisely select `api-prod` or `worker-stg`?** Not if cross-combinations must be excluded; use two selectors joined with `or`.
7. **Should Grafana Multi-value use `=` or `=~`?** `=~` when the variable interpolates as a regex.
8. **Do PromQL filters automatically reduce series stored in TSDB?** No, they only select series at query time.

## 17. Pre-Flight Checklist for Dashboards and Rules

| Check Item | Passing Criteria |
|---|---|
| Correct metric name? | Uses name exposed by exporter, not Java/Micrometer internal name |
| Correct label keys? | Verified real `job`, `instance`, `environment`, `route`, `status` |
| AND logic? | All matchers inside `{...}` must hold |
| Multiple values on one label? | `=~"a\|b"`, not `="a\|b"` |
| Coupled condition pairs? | Two selectors with `or` when needing `(A and B) or (C and D)` |
| Accurate regex? | RE2, full match, escaped dots, wildcards, groups |
| Possible missing labels? | `!=`/`!~` can match missing labels; add allowlist or `.+` |
| No metric name? | Includes a matcher not matching the empty string |
| Proper `rate`/histogram usage? | `rate()` for Counters; classic histogram preserves `le` |
| Grafana variables? | Multi-value/All use `=~`, checked via Query Inspector |
| Query too broad? | Does not scan whole TSDB just for one panel |
| Empty data? | Distinguished empty vector, 0 sample, and unscraped target |
| Before production alert? | Tested against real data, coverage/denominator, and missing data |

## 18. References

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, four label matchers, regex anchoring, missing labels, and selector validity.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `and`, `or`, `unless`, and vector matching.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`, and range/instant vector functions.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity based on metric name and labelset.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): querying `/api/v1/query` and understanding success/empty results.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Label values, Multi-value, Include All, and using `=~`.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): syntax, escaping, custom All values, and testing variables.

**Closing takeaway:** Inside `{...}`, **multiple matchers combine as AND**. To pick **one of multiple values of the same label**, use `=~"api|worker"`. To exclude multiple values, use `!~"..."` while accounting for empty/missing labels. When you need **OR between two coupled condition combinations**, use **`selectorA or selectorB`**; two independent regexes can unintentionally include cross-combinations. Finally, always inspect real labels and the **post-Grafana-interpolation** query before shipping to production dashboards or alerts.
