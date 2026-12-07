# Selecting Metrics by Name and Filtering Series by Labels

Prometheus stores data as **time series**. Before computing error rates, latency, resource utilization, or building Grafana dashboards, operators need to know how to **select the right metric name and the exact series carrying the desired label sets**. This is a foundational skill of PromQL (Prometheus Query Language).

This lesson belongs to the **PromQL Basics** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Metric selection connects directly to scrape and discovery/relabeling models, label design, recording/alerting rules, TSDB data, and query performance. A PromQL query with wrong filters can mix staging with production, unintentionally combine multiple instances, or return empty results even when scrapes succeed.

After this lesson, you will be able to:

1. Write **instant-vector selectors** by metric name or labels.
2. Precisely distinguish the four label-matching operators **=**, **!=**, **=~**, and **!~**.
3. Understand that multiple label conditions combine as **AND**, regex matches the whole value, how absent/empty labels match, and why selectors cannot match all empty strings.
4. Select via the special **__name__** label, combine selectors with time ranges, and know why "no series" differs from "value equals 0".
5. Validate filters via the Prometheus UI, API, and a diagnostic workflow when queries behave unexpectedly.

## 1. From Metric Name and Labels to a Time Series

A series identity consists of **metric name + full set of label name/value pairs**. Example:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  environment="production",
  method="GET",
  route="/cart",
  code="200"
} 120
~~~

- **http_requests_total:** metric name, here a Counter counting HTTP requests.
- **job="checkout":** scrape job collecting the metric; usually configured by Prometheus.
- **instance="checkout-1:8080":** scrape target identity.
- **environment="production":** operating environment.
- **method**, **route**, **code:** dimensions classifying the request.
- **120:** illustrative sample value at a timestamp.

Changing **method** from GET to POST, changing **instance**, or altering any label creates a **different series**. Conversely, an existing series receives new samples across scrapes while retaining the same identity.

~~~mermaid
flowchart LR
  Metric["Metric name: http_requests_total"] --> ID["Time series identity"]
  Labels["Label set: job, instance, route, code..."] --> ID
  ID --> Samples["Multiple samples at t1, t2, t3..."]
  Selector["PromQL selector"] -->|"Select matching identities"| ID
~~~

**PromQL selectors do not create new metrics on exporters**. They select from data visible to Prometheus where the query executes. If a label was dropped by **metric_relabel_configs**, a target was dropped by **relabel_configs**, or data was never ingested, filters cannot recover that information.

### 1.1. Simulated Dataset Used Throughout This Lesson

Suppose at an evaluation timestamp, TSDB contains **nine series** named **http_requests_total**. For brevity, every row shares that metric name; values below are hypothetical samples for practicing filtering.

| ID | job | instance | environment | method | route | code | Value |
|---|---|---|---|---|---|---|---:|
| **A** | checkout | checkout-1:8080 | production | GET | /cart | 200 | 120 |
| **B** | checkout | checkout-1:8080 | production | GET | /cart | 500 | 3 |
| **C** | checkout | checkout-1:8080 | production | POST | /orders/{id} | 201 | 70 |
| **D** | checkout | checkout-2:8080 | production | GET | /cart | 200 | 98 |
| **E** | checkout | checkout-2:8080 | production | POST | /orders/{id} | 500 | 2 |
| **F** | checkout | checkout-staging-1:8080 | staging | GET | /cart | 200 | 8 |
| **G** | payments | payments-1:8080 | production | POST | /pay | 200 | 400 |
| **H** | payments | payments-1:8080 | staging | POST | /pay | 503 | 6 |
| **I** | checkout | checkout-2:8080 | production | GET | /health | *(no code label)* | 15 |

**The numbers and labels are for exercises only.** Series I lacking **code** illustrates missing-label matching behavior; do not assume this instrumentation pattern is recommended for production. The same system might also contain **up**, **process_resident_memory_bytes**, histograms, and recording rules, which are omitted from the nine-series table above.

### 1.2. What Result Type Does a Selector Return?

The PromQL query:

~~~promql
http_requests_total
~~~

is an **instant-vector selector**. At an evaluation timestamp, it returns at most one representative sample for each matching and valid series under Prometheus's sample-selection rules. In the simulated dataset, it returns **A–I**.

The result is a **multi-series vector**, not a summed number. Writing:

~~~promql
http_requests_total{job="checkout"}
~~~

still returns multiple series, dropping G and H and leaving **A, B, C, D, E, F, I**. To sum or compute Counter rates, use appropriate expressions/functions in subsequent PromQL lessons.

## 2. Selecting Metrics by Name

### 2.1. Shortest Syntax: Metric Name Only

~~~promql
up
~~~

~~~promql
http_requests_total
~~~

~~~promql
process_resident_memory_bytes
~~~

Each query selects series with **that exact metric name** at the queried source. Metric names are case-sensitive: **http_requests_total** is not the same as **HTTP_Requests_Total**.

In the Prometheus UI, you can search metrics via the explorer or autocomplete, but never assume every app exports **http_requests_total**. Libraries, exporters, and instrumentation standards may use different names. Confirm names via the **/metrics** endpoint, metric explorer, or real API data.

### 2.2. Adding a Label Condition List

General structure:

~~~promql
metric_name{label_name="label_value",another_label="value"}
~~~

Examples:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production",method="POST"}
~~~

Filters inside curly braces **{ ... }** are called **label matchers**, separated by commas. Conditions within the same selector must **all hold simultaneously** for a series to be selected.

Comparing against the table:

| Selector | Selected Series | Series Count |
|---|---|---:|
| **http_requests_total** | A, B, C, D, E, F, G, H, I | 9 |
| **http_requests_total{job="checkout"}** | A, B, C, D, E, F, I | 7 |
| **http_requests_total{job="checkout",environment="production"}** | A, B, C, D, E, I | 6 |
| **http_requests_total{job="checkout",environment="production",method="POST"}** | C, E | 2 |
| **http_requests_total{route="/pay"}** | G, H | 2 |
| **http_requests_total{code="500"}** | B, E | 2 |

**Important:** the number of selected series is not the summed Counter value. For instance, series B and E have values 3 and 2 respectively; the selector does not add them into 5.

### 2.3. `job`, `instance`, and Application Labels

In the typical Prometheus scrape model:

- **job** is assigned per scrape job or intentionally modified in target relabeling.
- **instance** usually receives the final scraped target address if not explicitly set.
- **environment**, **team**, **service**, **route**, **method** can come from target labels, service discovery, exporters, or instrumentation.
- With **Blackbox Exporter**, the **instance** label is often relabeled to the actual probed target URL rather than the exporter address.

Do not assume two data sources share label semantics merely because both have an **instance** label. Before using queries in Grafana/alerts, verify the actual labels present in the datasource.

### 2.4. Selecting All Series of One Metric Does Not Mean Searching All Metrics

~~~promql
http_requests_total
~~~

selects only the metric name **http_requests_total**, not **http_request_duration_seconds**, **up**, or **http_requests_created**. To select multiple metric names, use a selector on **__name__** or combine expressions; see Section 6.

## 3. Four Label-Matching Operators

PromQL supports four operators for matching label values:

| Operator | Meaning | Example | Intuitive Result |
|---|---|---|---|
| **=** | Label value **exactly equals** string | **code="500"** | Only code 500 |
| **!=** | Label value **does not equal** string | **method!="GET"** | POST and anything other than GET; watch missing labels |
| **=~** | Label value **matches RE2 regular expression** | **code=~"5.."** | Three characters starting with 5 |
| **!~** | Label value **does not match RE2 regex** | **code!~"5.."** | Not matching 5xx pattern; watch missing labels |

### 3.1. Using `=` for Exact Selection

~~~promql
http_requests_total{environment="production"}
~~~

Selects **A–E, G, I** in the example (7 series); excludes **F** and **H** in staging.

~~~promql
http_requests_total{job="checkout",method="GET",route="/cart"}
~~~

Selects **A, B, D, F**: the query filters route, method, and job but **does not filter environment**, so staging remains included.

To keep staging out of a production dashboard, write:

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  method="GET",
  route="/cart"
}
~~~

Only **A, B, D** remain. Multi-line formatting here is valid PromQL in editors supporting whitespace and newlines.

### 3.2. Using `!=` to Exclude Specific Values

~~~promql
http_requests_total{job="checkout",method!="GET"}
~~~

In the simulated data, series **C, E** have POST and are selected. If a series **lacks the `method` label**, it can also be selected because missing label values are treated identically to the empty string in matching.

A subtler example:

~~~promql
http_requests_total{code!="200"}
~~~

Returns **B, C, E, H, I**, including **I which lacks the `code` label**. This is not strictly "all requests with an HTTP code other than 200": if you require **code to exist**, add a matcher excluding empty values, e.g.:

~~~promql
http_requests_total{code!="200",code!=""}
~~~

In the hypothetical table, only **B, C, E, H** remain. Applying **two conditions to the same label** is completely valid since both must hold.

### 3.3. Using `=~` to Select Multiple Values by Regex

~~~promql
http_requests_total{environment=~"production|staging"}
~~~

Selects series whose environment **exactly** equals one of the two values. In the illustrative table, A–I all have one of those environments and are all selected.

~~~promql
http_requests_total{code=~"5.."}
~~~

Selects **B, E, H** because code is 500 or 503. The dot **.** in regex matches any single character, not strictly a digit. To match only three digits in 500–599, use:

~~~promql
http_requests_total{code=~"5[0-9][0-9]"}
~~~

This excludes **I**, because the `code` label does not exist and that regex does not match the empty string.

### 3.4. Using `!~` to Exclude a Regex Pattern

~~~promql
http_requests_total{code!~"5.."}
~~~

Selects series **without a 5xx code pattern**: **A, C, D, F, G, I** in the hypothetical table. **I** is selected because `code` is missing, and the empty string **does not match** regex **5..**.

To select only series with a real code:

~~~promql
http_requests_total{code!~"5..",code!=""}
~~~

Now only **A, C, D, F, G** remain, excluding I.

### 3.5. Matchers in the Same Selector Are AND, Not OR

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

means **job must be checkout AND environment must be production AND method must be GET**. Result: **A, B, D, I**.

To select **GET or POST** in one matcher, use a regex:

~~~promql
http_requests_total{job="checkout",method=~"GET|POST"}
~~~

Writing **method="GET",method="POST"** with a comma would require `method` to **equal both GET and POST simultaneously**, yielding no results; comma is not OR.

When using regex in selectors, note that expressions are **anchored to match the whole value**; see Section 4.

## 4. RE2 Regex, Full-String Matching, and Avoiding Broken Filters

The **=~** and **!~** operators use **RE2** regular expression syntax. A key feature of PromQL label matchers is that **regexes are anchored at both the start and end of the value**, equivalent to requiring the label value to match the **entire** pattern.

### 4.1. Regex `"prod"` Does Not Automatically Match `"production"`

~~~promql
http_requests_total{environment=~"prod"}
~~~

In the sample dataset, this query **returns empty** because the actual label is **production**, not prod.

To match `production`:

~~~promql
http_requests_total{environment=~"production"}
~~~

To match any value containing the substring **prod** anywhere:

~~~promql
http_requests_total{environment=~".*prod.*"}
~~~

In production, prefer **exact matching** with **=** whenever the value is known; regex adds no benefit when selecting a single fixed value.

### 4.2. Common Regex Patterns

| Regex | Which Values Match? | PromQL Example |
|---|---|---|
| **checkout-1:8080** | Exactly checkout-1:8080 | **instance=~"checkout-1:8080"** |
| **checkout-[12]:8080** | checkout-1:8080 or checkout-2:8080 | **instance=~"checkout-[12]:8080"** |
| **checkout-.*:8080** | Values matching checkout-...:8080 | **instance=~"checkout-.*:8080"** |
| **GET\|POST** | GET or POST | **method=~"GET\|POST"** |
| **5[0-9][0-9]** | Three-digit string starting with 5 | **code=~"5[0-9][0-9]"** |
| `/orders/.*` | String prefixed with `/orders/` | `route=~"/orders/.*"` |
| **.+** | At least one character | **team=~".+"** |
| `.*` | Any string, including empty | `team=~".*"` |

For regexes containing special characters like `.*`, match the exact string shown in the PromQL column; do not insert extra spaces into the target value.

Example checking the two production instances of checkout:

~~~promql
http_requests_total{
  job="checkout",
  instance=~"checkout-[12]:8080"
}
~~~

Result: **A, B, C, D, E, I**. It selects neither `checkout-staging-1` nor `payments-1`.

### 4.3. Do Not Treat `*` as a Shell Wildcard

Common mistake:

~~~promql
http_requests_total{instance=~"checkout-*"}
~~~

In regex, **\*** repeats **the preceding token**; here it does not mean "anything after checkout-". Use:

~~~promql
http_requests_total{instance=~"checkout-.*"}
~~~

To end specifically at port 8080:

~~~promql
http_requests_total{instance=~"checkout-.*:8080"}
~~~

You can use groups, alternation, character ranges, and standard RE2 operators; **RE2 does not support lookbehind or advanced PCRE features**. If you receive a parse or invalid-regex error, do not reason from an empty result: inspect Prometheus's error message.

### 4.4. Values Are Case-Sensitive

~~~promql
http_requests_total{method="GET"}
~~~

differs from:

~~~promql
http_requests_total{method="get"}
~~~

Label values are never automatically lowercased or uppercased. Standardizing enums like **method**, **environment**, **code_class** at instrumentation or discovery is best. With regex, you can use RE2 case-insensitive syntax when handling mixed casing is unavoidable, though it should not be treated as a cure for inconsistent label schemas.

### 4.5. Broad Regexes Can Be Expensive to Query

~~~promql
{__name__=~".+"}
~~~

is syntactically valid, but can select huge numbers of time series across the entire TSDB. On a large Prometheus instance, this consumes CPU/RAM and can hit query limits or timeouts; it also does not help newcomers understand which data is actually needed.

Best practices:

- **Specify a concrete metric name** first: **http_requests_total**.
- **Restrict job/service/environment** before broadening regexes.
- Use **targeted regexes** for specific routes/instances or status groups.
- Never put **user_id**, **session_id**, raw URLs, or unbounded labels into per-request dashboard queries.
- Estimate expected series counts from labels, scrape targets, and TSDB cardinality before creating recurring rules.

## 5. Missing Labels, Empty Values, and Valid Matcher Rules

This is one of the most error-prone parts of PromQL.

### 5.1. Missing Labels Match Empty-String Checks

Suppose series I lacks **code**, while A has **code="200"**.

~~~promql
http_requests_total{code=""}
~~~

On the simulated data, this query selects **I**: a matcher matching the empty string also selects series **without that label**. In practice, Prometheus treats an absent label and an empty-valued label equivalently for matching here; do not rely on selectors to separate those two cases.

~~~promql
http_requests_total{code=~".*"}
~~~

Regex `.*` matches the empty string and every other string, selecting **A–I** if all series are present at query time.

~~~promql
http_requests_total{code=~".+"}
~~~

Regex **.+** requires at least one character, selecting **A–H** and **excluding I**.

### 5.2. Negative Matchers Can Also Select Series Missing a Label

Take:

~~~promql
http_requests_total{code!="200"}
~~~

Series I is selected because a missing label satisfies "not equal to 200". The same applies to:

~~~promql
http_requests_total{code!~"5[0-9][0-9]"}
~~~

Series I does not match 5xx, so it is selected. To ensure `code` **has a non-empty value**:

~~~promql
http_requests_total{code!="",code!~"5[0-9][0-9]"}
~~~

The table result is now **A, C, D, F, G**. Multiple matchers on the same label are valid as long as conditions are evaluated with **AND**.

### 5.3. Selectors Without a Metric Name Must Constrain Data

PromQL requires an instant-vector selector to **either have a metric name or at least one label matcher that does not match the empty string**. Therefore:

~~~promql
{job=~".*"}
~~~

is **invalid**: this matcher can match the empty string and the selector has no metric name.

Meanwhile:

~~~promql
{job=~".+"}
~~~

is valid because **.+** does not match the empty string.

And:

~~~promql
{job=~".*",method="GET"}
~~~

is also valid: even though the `job` filter matches empty, **method="GET"** does not match empty.

If a metric name is specified:

~~~promql
http_requests_total{job=~".*"}
~~~

it is syntactically valid. It can select series **missing the `job` label**, which query authors sometimes do not anticipate. Having a metric name satisfies syntax requirements; **it does not automatically make the filter tight enough**.

### 5.4. Quick-Reference Table for Missing Labels

Suppose a series **lacks label `zone`**, tested against these expressions:

| Matcher | Is Series Missing `zone` Selected? | Why |
|---|---|---|
| **zone=""** | Yes | Absent value acts like empty when matching |
| **zone="vn"** | No | Empty does not equal vn |
| **zone!=""** | No | Empty is not different from empty |
| **zone!="vn"** | Yes | Empty differs from vn |
| **zone=~".*"** | Yes | Regex matches empty |
| **zone=~".+"** | No | Regex does not match empty |
| **zone!~"prod.*"** | Yes | Empty does not match prod.* |
| **zone!~".*"** | No | Regex .* also matches empty |

These are **matching** rules, not an implication that empty labels are stored separately from missing labels in TSDB. When designing metrics, you can use enums like **unknown**, **other**, or **unset** if operators must distinguish a special state, provided the schema is consistent and cardinality remains bounded.

### 5.5. When Is an Empty Query a Normal Result?

~~~promql
http_requests_total{code="404",environment="production"}
~~~

With the sample data, no series has code 404, so the query returns an empty vector. That **does not prove** the application has never produced an HTTP 404 in its history. At the evaluation timestamp, no 404 series may be present, label names/values may differ, scrapes may fail, or older data may have passed lookback/staleness.

Also do not automatically interpret an empty vector as **0**. "Not observed" and "observed value equals 0" carry different operational meanings. For alerting, design both **up** checks and **absent** cases where needed.

## 6. Selecting Multiple Metrics via the Special `__name__` Label

Inside Prometheus, metric names can be filtered via the special label **__name__**. The following two expressions are equivalent for metric-name selection:

~~~promql
http_requests_total
~~~

~~~promql
{__name__="http_requests_total"}
~~~

One benefit of the second form is using regex to pick **multiple metric names**:

~~~promql
{__name__=~"http_requests_.*"}
~~~

If TSDB holds **http_requests_total**, **http_requests_created**, and **http_requests_failed_total**, the selector can return all names matching that prefix. **Do not assume they share the same unit**: they may mix Counters, Gauges, or distinct semantics. This is primarily for **exploration/auditing**, not a valid basis for arbitrarily summing values.

### 6.1. Intentionally Selecting Multiple Metric Names

~~~promql
{__name__=~"up|http_requests_total"}
~~~

Can return series from both **up** and **http_requests_total** at query time. However, **up=1** is scrape health, whereas **http_requests_total=120** is an HTTP counter—they cannot be directly summed as a single uniform metric.

To restrict `job` at the same time:

~~~promql
{__name__=~"up|http_requests_total",job="checkout"}
~~~

Conditions within the selector still combine via **AND**.

### 6.2. Metric Names with Special Characters

Standard metric names should use letters, digits, underscores, and Prometheus-compatible rules. Data from certain modern standards may contain dots in metric names, such as **http.server.request.duration**, or label names like **service.name**. With compatible versions/syntax, **quoted selectors** can be used:

~~~promql
{"http.server.request.duration","service.name"="checkout"}
~~~

Unquoted UTF-8 naming support can depend on version or feature flags; for compatibility, beginners should familiarize themselves with traditional metric names like **http_requests_total**, and check version docs when ingesting OpenTelemetry metrics that diverge from legacy conventions.

### 6.3. Do Not Treat `__name__` as an Ordinary Service Label

**__name__** is an internal label representing the metric name. It differs from **job**, **service**, **instance**, **team** and is not a place to store arbitrary application metadata.

For a concrete metric and environment label, this query is clearer:

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

than using an overly broad regex on **__name__** and guessing which series belong together. When changing metric names or label schemas in instrumentation, update selectors, dashboards, and recording/alerting rules in a controlled manner.

## 7. Instant Selector, Range Selector, and Evaluation Timestamp

A selector **without `[ ]`** picks samples near the evaluation timestamp:

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

The result is an **instant vector**. Prometheus picks valid samples using lookback/staleness rules; it does not sum all samples over 5 minutes, nor does it scan entire retention by default.

### 7.1. Range Selectors Add a Time Window

Adding **[5m]** directly after a selector:

~~~promql
http_requests_total{job="checkout",environment="production"}[5m]
~~~

turns the expression into a **range vector** containing samples in the 5-minute interval ending at the evaluation timestamp for each matching series. This is still **filtering series by name and labels**, except the returned data holds multiple timestamped samples per series.

Used with a Counter:

~~~promql
rate(
  http_requests_total{job="checkout",environment="production"}[5m]
)
~~~

**rate** turns the Counter window into an estimated average per-second rate, handling Counter resets per PromQL semantics. This differs from reading the latest Counter value. This lesson focuses on **selecting series**; sums, ratios, vector matching, and histograms are covered in later lessons.

### 7.2. Do Not Confuse the `query_range` API with a Range Vector

Two separate concepts:

- **Range vector selector:** PromQL syntax **metric{...}[5m]**, returning a window of samples per series in one evaluation.
- **Range query via API/UI Graph:** evaluates **an expression** repeatedly at multiple timestamps between **start** and **end**, at a defined **step**.

Therefore, the expression:

~~~promql
up{job="checkout"}
~~~

can be plotted as a graph over time via a **range query**, even though **up{...}** itself is an instant-vector selector.

### 7.3. Lookback, Staleness, and Missing Data

In common configurations, Prometheus picks the latest sample **within the lookback window** prior to the evaluation timestamp; the default is usually **5 minutes**, unless configured otherwise. Series marked stale can also drop out of instant query results without waiting a full 5 minutes.

Example:

~~~text
12:00:00  scrape succeeded: up{instance="checkout-1:8080"} = 1
12:00:15  scrape failed:    up{instance="checkout-1:8080"} = 0
12:00:30  target removed from discovery
12:00:45  instant query up{instance="checkout-1:8080"}
~~~

At 12:00:45, the series may be absent due to discovery/staleness changes rather than showing **up=0**. Do not use a single instant selector alone to prove a target still exists or previously existed.

In Grafana, if a line disappears, check **time range, step, query evaluation time, label filters, target discovery, and staleness**, rather than just tweaking regexes.

### 7.4. Same Selector, Two Output Types

~~~promql
http_requests_total{job="checkout",method="GET"}
~~~

is an **instant vector** selector: at most one sample per matching series at the evaluation timestamp.

~~~promql
http_requests_total{job="checkout",method="GET"}[10m]
~~~

is a **range vector** selector: multiple samples over time per matching series across 10 minutes.

When writing an alert like **rate(...[5m])**, labels are selected in **http_requests_total{...}** first; only then does the function process samples across the window. A wrong label in the selector drops input series even if the outer rate formula is completely right.

## 8. Running Selectors in the Prometheus UI and HTTP API

Writing valid syntax is only step one. In operations, verify that the PromQL query runs against the **right Prometheus/datasource**, at the **right timestamp**, and selects the expected label sets.

### 8.1. Checking in the Prometheus UI

1. Open the Prometheus query interface.
2. Run **up** and inspect which **job** and **instance** labels are present.
3. Run the metric name you want to inspect, e.g., **http_requests_total**, without filters first.
4. Add **job**, **environment**, and **method** step by step.
5. Test regex **method=~"GET|POST"** and inspect the remaining series list.
6. Switch to instant table view to inspect labelsets and values; check graph view to see changes over time.
7. If no results appear, check query timestamp, lookback, and target health instead of immediately assuming the metric does not exist.

Tab names and layouts vary across Prometheus releases, but the principle **select metric name first, narrow down with labels gradually** stays true.

### 8.2. Instant Query API

Prometheus provides the **/api/v1/query** endpoint:

~~~bash
curl -G \
  --data-urlencode 'query=http_requests_total{job="checkout",environment="production"}' \
  http://localhost:9090/api/v1/query
~~~

The shell snippet illustrates Bash; on PowerShell adjust quoting accordingly. **--data-urlencode** preserves braces, commas, quotes, and equals signs safely.

A float instant-vector response looks like:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "http_requests_total",
          "job": "checkout",
          "instance": "checkout-1:8080",
          "environment": "production",
          "method": "GET",
          "route": "/cart",
          "code": "200"
        },
        "value": [1700000000, "120"]
      }
    ]
  }
}
~~~

This is an **illustrative partial JSON response** showing structure; timestamps/values are not from a live environment. If the selector matches multiple series, **result** contains multiple entries. If the selector is valid but matches nothing, **result** is an empty array; if the query has syntax errors, the API returns an error. With native histograms, result entries can hold histogram objects instead of a single float value.

### 8.3. Range Query API

**/api/v1/query_range** accepts an expression, start, end, and step:

~~~bash
curl -G \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  http://localhost:9090/api/v1/query_range
~~~

The time range is illustrative and must be replaced with an interval containing actual data. The API evaluates **up{...}** repeatedly per step and returns sample sequences; **up{...}** itself remains an instant-vector selector, not **up{...}[5m]**.

### 8.4. Inspecting Available Label Names and Label Sets

To explore data:

~~~bash
# Values of label job exposed by the API:
curl -s http://localhost:9090/api/v1/label/job/values

# Series matching a matcher, optionally bounded by start/end:
curl -G \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  http://localhost:9090/api/v1/series
~~~

**/api/v1/series** lists series that held data during the API's search span; it is not identical to a current instant query. Series that became stale or were removed from target discovery can still appear in historical API responses.

On large TSDBs, avoid overly broad listing calls. Use tight matchers and needed time ranges; labels/series endpoints can consume significant CPU/RAM.

### 8.5. Counting Series Selected by a Selector

~~~promql
count(
  http_requests_total{job="checkout",environment="production"}
)
~~~

In this lesson's sample table, the result is **6** because series A, B, C, D, E, and I are selected. **count()** counts instant-vector elements; it does not sum Counter values inside each series.

## 9. Diagnosing Empty Queries or Queries Returning More Than Expected

| Symptom | Common Cause | How to Check |
|---|---|---|
| **http_requests_total** is empty | Different metric name or no sample near query time | `/metrics` endpoint, autocomplete, query timestamp |
| **up{job="checkout"}** is empty | No `checkout` job scraped on this instance | Status → Targets, discovered labels |
| Adding **environment="production"** yields empty | Missing `environment` or different value | Run selector without `environment`, inspect labels |
| **method="get"** empty, **method="GET"** has data | Case-sensitive values | Standardize or fix condition |
| Regex `checkout-*` returns unexpected items | Confused regex with glob syntax | Use `checkout-.*` |
| **code=~"5.."** empty despite HTTP 500s | Exporter uses **status**, **status_code**, or **status_class** | Inspect actual label names |
| Local query missing `cluster` label | **external_labels** only attach on outbound paths | Check datasource and label config |
| Metric disappears after config deploy | **metric_relabel_configs** dropped it before TSDB | Compare exporter `/metrics` with local query |
| Same selector returns different results over time | Lookback, staleness, old data, target churn | Inspect time range and scrape state |
| API returns error instead of empty result | Syntax, regex, or URL-quoting error | Read error message |

A good investigation starts with:

~~~promql
http_requests_total
~~~

Then narrows down step by step:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

The first step where the output changes unexpectedly is where you should examine **label names and label values**, rather than writing broad regexes to "rescue" the query.

### 9.1. An Overly Broad Filter Can Mix Staging and Production

~~~promql
http_requests_total{method="GET"}
~~~

In the simulated table, this returns **A, B, D, F, I**—including staging **F**.

If a dashboard serves checkout production only:

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

leaves **A, B, D, I**. To require series with an HTTP code, add **code!=""** to exclude I. Selectors simply obey the declared conditions; mixing staging is not a query-engine bug.

### 9.2. Missing Labels Can Originate Earlier in the Pipeline

Where labels come from:

- The app/exporter does not emit the label.
- Scrape **relabel_configs** failed to map discovery labels **__meta_*** into normal labels.
- **metric_relabel_configs** dropped or altered the label before TSDB ingestion.
- An aggregating recording rule kept only labels listed in **by(...)**.
- **global.external_labels** are added for external communication and do not automatically appear on all local series.
- Grafana datasource points to a different system (local Prometheus, federation, remote backend) with different labels/retention.

Example:

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
~~~

There is no guarantee the query below returns results on local Prometheus:

~~~promql
up{monitoring_cluster="production-vn"}
~~~

If local series lack **monitoring_cluster**, an empty selector is expected. Do not blindly copy all metadata into labels if doing so creates unnecessary cardinality.

## 10. Selecting the Right Series for Operational Questions

A good selector starts from an **observability question** and maps to the right metric name and label set. The same syntax works on Counters, Gauges, Histograms, and exporter metrics, but **value semantics** differ.

### 10.1. Checking Failed Target Scrapes

~~~promql
up{job="checkout"} == 0
~~~

Split into two parts:

- **up{job="checkout"}** selects scrape health series for job `checkout`.
- **== 0** filters series whose *sample value* equals 0.

Do not confuse **{...}** matching *label values* with **== 0** filtering *sample values*. For example:

~~~promql
up{status="0"}
~~~

is not equivalent to **up == 0**, because **up** does not have a default **status** label encoding 0/1.

### 10.2. Selecting a Request Counter for One Route

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  route="/cart"
}
~~~

This selector pulls each matching Counter series, possibly spanning multiple **instances**, **methods**, and **codes**. To compute total request rate by route:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      route="/cart"
    }[5m]
  )
)
~~~

This involves three distinct steps: **select series → compute Counter rate → aggregate**. Do not mistake cumulative Counter values for requests/second.

### 10.3. Selecting Only 5xx Errors

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  code=~"5[0-9][0-9]"
}
~~~

In the simulated table, selects **B, E**. It excludes code 201 and series I lacking `code`.

~~~promql
http_requests_total{code!="200"}
~~~

is not a clean definition of "HTTP errors": it can include 201, 3xx, 4xx, 5xx, and series **missing `code`**. Use your real `status`/`status_class` label or an explicit 5xx regex.

### 10.4. Selecting Histogram Series Properly

Classic histograms have series such as:

~~~text
http_request_duration_seconds_bucket{route="/cart",le="0.1"} ...
http_request_duration_seconds_bucket{route="/cart",le="0.3"} ...
http_request_duration_seconds_bucket{route="/cart",le="+Inf"} ...
http_request_duration_seconds_sum{route="/cart"} ...
http_request_duration_seconds_count{route="/cart"} ...
~~~

A selector:

~~~promql
http_request_duration_seconds_bucket{route="/cart",le="0.3"}
~~~

selects **only a single bucket boundary**, without computing p95. With classic histograms, computing quantiles across instances requires keeping the buckets and using appropriate rate/aggregation expressions. **Do not drop the other `le` buckets** when calculating service-wide quantiles.

### 10.5. Selecting Metrics from Blackbox Exporter

~~~promql
probe_success{job="blackbox-http",probe_location="vn"}
~~~

selects probe outcomes from location `vn` if that label exists. **probe_success=0** means the probe check failed its criteria; **up=0** means scraping the exporter/probe endpoint itself failed. When filtering by **instance**, keep in mind multi-target exporters often set `instance` to the **probed URL** via relabeling.

### 10.6. Filtering Kubernetes/Container Metrics

~~~promql
container_cpu_usage_seconds_total{
  namespace="payments",
  container!="",
  pod=~"checkout-.*"
}
~~~

This example assumes an environment with cAdvisor/kubelet metrics and **namespace**, **pod**, and **container** labels. Metric and label names can vary across clusters; never assume every Kubernetes cluster exports identical schemas. Pod labels also rotate on rollouts, increasing series count/churn.

### 10.7. Reducing Query Cost by Narrowing Selectors

**Too broad when only checkout is needed:**

~~~promql
{__name__=~".+"}
~~~

**Targeted and manageable:**

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

When metrics have many labels and millions of series, broad regexes raise CPU/RAM usage and query latency. Specify metric name, job/environment/service first, then apply regex only on dimensions needing multi-value selection.

Do not add **request_id**, **session_id**, **user_id**, or raw URLs just to query individual transactions: unbounded labels cause high cardinality. Use logs/traces for request-level inspection. Regex selectors do not reduce already-ingested series counts.

## 11. Case Study: Predicting Selected Series

Continuing with table A–I from Section 1.1. All queries below are instant-vector selectors evaluated when all nine series are present.

| # | Selector | Result | Reason |
|---|---|---|---|
| 1 | **http_requests_total{job="checkout"}** | A, B, C, D, E, F, I | Includes staging |
| 2 | **http_requests_total{job="checkout",environment="production"}** | A, B, C, D, E, I | Excludes staging F |
| 3 | **http_requests_total{job="checkout",method="POST"}** | C, E | Two POST series |
| 4 | **http_requests_total{code=~"5[0-9][0-9]"}** | B, E, H | All jobs with 5xx |
| 5 | **http_requests_total{environment="production",code=~"5.."}** | B, E | Production and 5xx |
| 6 | **http_requests_total{route="/cart",method="GET"}** | A, B, D, F | Includes staging F |
| 7 | **http_requests_total{job="payments"}** | G, H | Two payments series |
| 8 | **http_requests_total{job="payments",environment="production"}** | G | Payments production |
| 9 | **http_requests_total{code!="200"}** | B, C, E, H, I | I lacks `code` label |
| 10 | **http_requests_total{code!="200",code!=""}** | B, C, E, H | Excludes I due to empty/missing code |
| 11 | **http_requests_total{code=""}** | I | Empty matcher picks missing label |
| 12 | **http_requests_total{instance=~"checkout-[12]:8080",code=~"5.."}** | B, E | Only those two instances and code 500 |
| 13 | **http_requests_total{job="checkout",route=~"/orders/.*"}** | C, E | Order route template |
| 14 | **http_requests_total{method="GET",code!="200"}** | B, I | GET not 200, including missing code |

### 11.1. Three Typical Mistakes

**Mistake: using commas like OR.**

~~~promql
http_requests_total{method="GET",method="POST"}
~~~

No series has both GET and POST. To pick either:

~~~promql
http_requests_total{method=~"GET|POST"}
~~~

**Mistake: assuming regex always searches substrings.**

~~~promql
http_requests_total{environment=~"prod"}
~~~

Does not match **production**. Use **environment="production"** or an intentional full regex.

**Mistake: selector without metric name using an empty-matching matcher.**

~~~promql
{job=~".*"}
~~~

Invalid; include a metric name or a non-empty matcher such as **{job=~".+"}**. Even when valid, a selector without a metric name can be very broad and resource-intensive.

### 11.2. No Series Differs from a Sample Equal to 0

~~~promql
http_requests_total{code="404"}
~~~

In the simulated table, this returns an **empty vector**, not a Counter with value 0. An alert may need **absent()** or separate scrape health checks, while determining whether omitting 404 series is expected behavior or a failure. Never blindly turn all "no data" results into 0 and conclude the system is healthy.

## 12. Hands-On Practice: Writing Selectors and Explaining Results

### 12.1. Preparation

In a Prometheus lab or authorized environment, find a metric with multiple series and bounded labels. Without HTTP metrics, practice first with **up** or any available metric. For the reasoning exercises below, only the nine-series table A–I from Section 1.1 is needed; **no production configuration or dummy metrics need to be written**.

Test sequentially in the expression/query UI:

1. Run the bare metric name to inspect available labels.
2. Add an **=** matcher for **job**.
3. Add an **=** matcher for **environment** and verify series count drops.
4. Switch to **!=** and observe missing-label behavior.
5. Try regex **=~** with **GET|POST** and code **5[0-9][0-9]**.
6. Try negative regex **!~** combined with **code!=""**.
7. Use **__name__** to pick a single metric or a clearly named group of metrics.
8. Run a valid selector matching nothing to distinguish **result=[]** from syntax errors.
9. Append **[5m]** to inspect a range vector; use **rate(...[5m])** only when the metric is a Counter.
10. Check **up**, time range, and target labels to distinguish empty data from collection errors.

### 12.2. Exercises

Using the nine series A–I, write a PromQL selector for each requirement:

1. All **http_requests_total** series from `checkout`.
2. Only `checkout` series in **production**.
3. Only POST series on route **/orders/{id}** in `checkout` production.
4. Only **5xx** series in production, regardless of job.
5. Series whose code is **not 200 and non-empty**.
6. Series **missing the `code` label** or having empty code.
7. Series on **checkout-1:8080 or checkout-2:8080** using one regex.
8. `checkout` series using **GET or POST**.
9. Select the metric name via the special label **__name__**.
10. Write an invalid selector with an empty-matching matcher and no metric name; then fix it to be valid.

### 12.3. Answers and Explanations

**Exercise 1**

~~~promql
http_requests_total{job="checkout"}
~~~

Selects **A, B, C, D, E, F, I**.

**Exercise 2**

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

Selects **A, B, C, D, E, I**.

**Exercise 3**

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  method="POST",
  route="/orders/{id}"
}
~~~

Selects **C, E**.

**Exercise 4**

~~~promql
http_requests_total{environment="production",code=~"5[0-9][0-9]"}
~~~

Selects **B, E**. Series H is in staging and excluded.

**Exercise 5**

~~~promql
http_requests_total{code!="200",code!=""}
~~~

Selects **B, C, E, H**. Series I lacks `code` and is excluded.

**Exercise 6**

~~~promql
http_requests_total{code=""}
~~~

Selects **I**, because an empty matcher selects series without the `code` label.

**Exercise 7**

~~~promql
http_requests_total{instance=~"checkout-[12]:8080"}
~~~

Selects **A, B, C, D, E, I**; excludes staging because `checkout-staging-1` does not match.

**Exercise 8**

~~~promql
http_requests_total{job="checkout",method=~"GET|POST"}
~~~

Selects **A, B, C, D, E, F, I**; all checkout series in the table use one of these two methods.

**Exercise 9**

~~~promql
{__name__="http_requests_total"}
~~~

Selects **A–I** since all nine simulated series carry that metric name.

**Exercise 10**

Invalid selector:

~~~promql
{environment=~".*"}
~~~

One way to make it valid:

~~~promql
{environment=~".+"}
~~~

Or specify a concrete metric name:

~~~promql
http_requests_total{environment=~".*"}
~~~

The second example at the bottom is syntactically valid yet can still select series without `environment`, since `.*` matches the empty string. Only use broad filters when truly needed. When targeting production, prefer **environment="production"**.

### 12.4. Advanced Exercise: Separating Label Logic from Calculations

Suppose a user requests "total HTTP 5xx rate on checkout production". Identify which part is the selector and which is the calculation:

~~~promql
sum(
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      code=~"5[0-9][0-9]"
    }[5m]
  )
)
~~~

- **Selector** filters the exact Counter series to measure.
- **[5m]** supplies the sample window to **rate**.
- **rate** computes per-second growth rate per series.
- **sum** totals rates across the selected series.

Running only the selector without `rate`/`sum` does not yield error requests/second. Omitting **environment="production"** can mix staging into the result. Using **code!="200"** can add 201 codes and series missing `code`, distorting the error definition.

## 13. Checklist for Writing PromQL Selectors

Before deploying into a production dashboard or alert:

- [ ] Is the metric name exact and present in this datasource?
- [ ] Are **job**, **instance**, **service**, **environment** understood from the real scrape source?
- [ ] Did you inspect label names and values instead of guessing?
- [ ] Used **=** when only one exact value is needed?
- [ ] For **!=** and **!~**, accounted for missing-label cases?
- [ ] For **=~**, remembered regex matches the entire value?
- [ ] Understood conditions inside **{...}** combine as **AND**, not OR?
- [ ] Does any selector without a metric name have at least one matcher not matching empty?
- [ ] If using **__name__**, avoided mixing metrics with incompatible semantics?
- [ ] Distinguished an **empty vector** from a sample value of 0?
- [ ] Know whether the result is an **instant vector** or **range vector**?
- [ ] Checked **up**, discovery, relabeling, and lookback when a query returns empty?
- [ ] Narrowed scope enough to avoid scanning excessive series?
- [ ] For request rates, used Counter **rate/increase** appropriately instead of raw instant values?

**Key Takeaways:**

- **Metric name + label set** identify a time series; selectors choose matching series.
- **=**, **!=** compare label values exactly; **=~**, **!~** use RE2 regexes.
- PromQL regex matchers are **anchored to match the whole label value**.
- Multiple matchers inside the same curly braces combine with **AND**.
- Missing labels can match **empty or negative** conditions; **code!="200"** does not automatically mean HTTP errors.
- A selector without a metric name must include at least one condition **not matching the empty string**.
- **__name__** is a special label for metric name, not a substitute for application labels.
- **[5m]** turns a selector into a range vector; the HTTP range query API evaluates an expression repeatedly across timestamps.
- **No results differs from zero**, and a selector alone never sums values or computes rates.

## References

1. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, label matchers, regex, `__name__`, empty-label rules, and lookback.
2. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `/api/v1/series`, `/api/v1/labels`, and label values.
3. [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): time series identity, metric names, and labels.
4. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): metric/label naming and cardinality control.
5. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sample value comparisons, aggregation, vector matching.
6. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent`, and series-processing functions.
7. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): roles of `job`, `instance`, and metric `up`.
8. [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape, relabeling, and `global.external_labels`.
