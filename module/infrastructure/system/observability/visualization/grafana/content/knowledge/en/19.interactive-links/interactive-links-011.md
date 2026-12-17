# Testing Links When Selecting Multiple Values or When There Is No Data

> **Chapter:** Interactive Links  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A Grafana dashboard may link flawlessly when an operator selects `service=checkout`, yet behave differently when they select **checkout and payment**, select **All**, or when a panel has no data in the viewed window. For example, a data link might accidentally collapse two services into **one string `"checkout,payment"`**, drop back to the destination dashboard's default time range, or fail to appear because no data point exists to click.

This lesson focuses on **testing links under difficult states**, rather than merely configuring a happy-path URL. Learners will test **Dashboard links, Panel links, and Data links**; passing **Multi-value/All** via `var-...` parameters; mapping variables between two dashboards; Table/Time series interactions; behavior on **null, No data, query errors, missing traces**; and designing stable navigation solutions even when data is empty.

**Objective:** Know how to identify link context to preserve, inspect and compare real URLs, build repeatable test suites, catch interpolation and encoding bugs, design fallbacks when no value exists to click, verify permissions across Prometheus/Loki/Tempo, and deliver evidenced PASS/FAIL results.

## 1. What Are Links Used For in Incident Investigation?

A **Service overview** dashboard may display requests/sec, error rate, and p95 latency. Upon noticing `checkout` is slow, viewers want to jump to **Service details**, open **Loki logs**, or inspect a **Tempo trace** without re-entering environment, cluster, and timestamps.

~~~mermaid
flowchart TD
    O["Overview: Prometheus RPS / 5xx / p95"] -->|"Dashboard link, carries time range + variables"| D["Service details"]
    O -->|"Data link by clicked service"| S["A specific service"]
    S --> L["Loki logs by service + time"]
    L -->|"Real trace_id, if present"| T["Tempo trace detail"]
    O -->|"When No data leaves nothing to click"| F["Fixed navigation link to investigation / runbook"]
~~~

When testing, do not merely ask “does the link open a page?”. A good link must meet four criteria:

1. **Right destination:** the configured dashboard/panel/Explore/doc page exists.
2. **Preserved context:** time range, timezone when needed, environment, cluster, service, and multi-value selections remain meaningful at the destination.
3. **Reads right data:** destination queries actually use the passed variables; missing variables/different labels are not silently ignored.
4. **Usable path when empty:** users can still open general investigation pages, data sources, or runbooks without needing a non-existent data point to click.

**Distinction:** “The link opens” is URL testing; “The link leads to the right evidence” is **observability functional testing**.

## 2. Distinguishing Dashboard Link, Panel Link, and Data Link

| Link type | Placement | Depends on a cell/data point? | Suitable when |
|---|---|---|---|
| **Dashboard link** | Dashboard link toolbar/controls area | **No** | Moving from overview to related dashboards/Runbooks, even when all panels show No data |
| **Panel link** | Panel menu/title depending on version | **Does not require picking a data point** | Opening the panel's general detail dashboard or metric definition docs |
| **Data link** | Bound to a visualization field/series/value | **Usually yes**; click target depends on panel type | Opening the service/route/trace matching a selected row or point |
| **Ad hoc/cross-filtering** | Selecting a value to add a dashboard-level filter condition | Depends on visualization/data source | Filtering panels on the same source, not necessarily navigating |

In **Time series**, viewers typically must **click a line or point with data** to trigger a Data link. In **Tables**, links attach to cells/fields; other visualizations have their own triggers. If only one link exists, some panels open it directly; if multiple exist, a link selection menu appears.

**Risk scenario:** A Time series panel receives **0 series**. There are no lines or points to click. Even a properly configured Data link `Investigate this sample` has **nowhere to trigger**. Add Dashboard links or Panel links **independent of datapoints** rather than treating No data as a link bug.

## 3. Preparing Two Illustrative Dashboards

Suppose the lab environment has two dashboards:

| Dashboard | Illustrative UID | Variables |
|---|---|---|
| **Service overview** | `LAB-OVERVIEW` | `environment`, `cluster`, `service` |
| **Service details** | `LAB-DETAILS` | `environment`, `cluster`, `service` |

These UIDs are **only placeholders**, not prebuilt dashboards. In a real system, grab UIDs from Grafana URLs and verify destination view permissions.

### Valid Combination List

| environment | cluster | service |
|---|---|---|
| staging | stg-a | checkout |
| staging | stg-a | payment |
| staging | stg-b | inventory |
| production | prod-east | checkout |
| production | prod-east | payment |
| production | prod-west | search |

The `service` variable is configured as **Multi-value**, optionally with **Include All** enabled. This is a **mock dataset** for illustration; real lists must come from a reliable metric catalog or service inventory.

On the destination dashboard, an example Prometheus panel:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Metric/labels are **lab assumptions**, not default Prometheus data. What must be tested is that the query **actually references all variables**, not merely that dropdowns appear on screen. Keep `environment` and `cluster` to avoid mixing staging `checkout` with production `checkout`.

## 4. URL Variables: The Most Important Rule for Multi-Value

Grafana accepts `var-`-prefixed URL parameters as dashboard variable values. For variable **`service`**, one value:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout
~~~

**Two values** must be passed via **two parameters sharing the same name**:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&var-service=payment
~~~

Per Grafana docs, that is how the destination dashboard recognizes `service` has **two values** selected. Never substitute:

~~~text
var-service=checkout,payment
~~~

A comma-separated string can be interpreted as **one single value** named `checkout,payment`, unless a custom system layer explicitly splits it; it is not a standard Multi-value URL format to rely on.

### Alongside Other Variables and Time Range

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&var-service=payment&from=now-30m&to=now
~~~

Upon opening, verify:

| Field | Expected value |
|---|---|
| `environment` | staging |
| `cluster` | stg-a |
| `service` | checkout **and** payment |
| Time range | Last 30 minutes, relative to open time |
| Destination panel query | Filters staging + stg-a + both services |

These example URLs are **relative paths**, assuming Grafana runs on the same host. In environments with subpaths, `orgId`, reverse proxies, or different domains, obtain exact links through the UI. Never guess dashboard URLs from titles if actual UID/slug differs.

### Difference Between Variable Name and Display Label

A variable with Name = `service`, Label = **Service** (or localized text) still uses `var-service` in URLs. `var-Display_Label` is not automatically an alias for it. Likewise, if the destination uses Name = `service_name`, pass `var-service_name` or standardize the destination variable name; a succeeding HTTP URL alone does not prove the destination received the variable.

## 5. Using Built-In Link Variables Instead of Hand-Stitching Everything

In the **Data link** configuration, type `$` or use the URL editor's suggestions to view Grafana-supported variables. Key variables:

| Variable | Provided value | Where used |
|---|---|---|
| `${__all_variables}` | Currently selected dashboard variables as URL parameters | Keeping context when both dashboards share compatible variable names |
| `${__url_time_range}` | Current time range parameters | Keeping viewing window in compatible URL contexts |
| `${__from}` and `${__to}` | Start/end timestamps | Explicit `from=...&to=...` concatenation |
| `${__field.labels.service}` | `service` label value of clicked field/series | Navigating from Time series carrying `service` label |
| `${__data.fields["service"]}` | Same-row `service` field value in clicked Table row | Navigating from a Table with a `service` column |
| `${__value.raw}` | Raw value of clicked point | Only when the value itself is a meaningful key for the link |
| `${__value.time}` | Timestamp of clicked point (Unix milliseconds) | Building links focused on event time when time/window logic exists |

`__field`, `__data`, and `__value` **depend on clicked data**. When data is empty, there are no rows/series to supply these values meaningfully. Conversely, `__all_variables` and time range serve navigation built on **dashboard state**.

### Preferred Dashboard Link Pattern for Multi-Value

In Dashboard settings → **Links**, configure a link to Service details and enable **Include current template variable values** / **Include current time range** (exact labels vary by version). This avoids manual URL assembly whenever both dashboards share variable names.

### Context-Preserving Data Link Pattern

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&from=${__from}&to=${__to}
~~~

When `service` selects `checkout` and `payment`, verify the **generated URL** actually contains two `service` parameters. Do not insert commas manually or apply PromQL formatters like `:regex` inside dashboard URL query parameters.

### URL-Specific Formatter

Grafana documentation describes the `:queryparam` formatter, e.g., using the variable's actual reference syntax such as `var-service` in environments supporting that form:

~~~text
${var-service:queryparam}
~~~

Illustrative output when two values are selected:

~~~text
var-service=checkout&var-service=payment
~~~

**Use the exact syntax suggested by your Grafana version's URL editor** and inspect the interpolated result, because variable declaration names and URL references must stay consistent. When joining **two variables with `:queryparam`**, manually add `&` in between; the formatter only inserts separators **between multiple values of the same variable**, not across separate variables.

## 6. When Selecting `All`, Destination Meaning Must Be Verified

**Include All** is not inherently identical to Multi-value listing every value. It is a **special variable state** that can expand to `All` in URLs or a **Custom all value** when inserted into source queries.

Per Data links documentation, when using `:queryparam`, the All state may be passed as:

~~~text
var-service=All
~~~

This works only if the **destination dashboard has a `service` variable configured to understand All**. If the destination disables Include All or its query uses literal `service="All"`, the link can return No data.

### Three Cases to Test

| Source selection | Destination expectation | Trap |
|---|---|---|
| checkout | checkout | Simple case |
| checkout + payment | Both services | URL passes a single comma-joined literal |
| All | Destination in All state with right scope | Destination lacks All support or uses overly broad custom all value |

### Custom All Value

If `.*` is set as Custom all value for `service`, it acts as a **regex filter** in Prometheus, not an explicit list of real values. A link passing `All` to the destination is only accurate if the **destination interprets that state equivalently**. If source and target define All differently (e.g., source All is scoped to current cluster while target All spans the whole org), both dashboards can display **different datasets** with zero URL errors.

**Verify with real queries:** Open Query inspector at the destination and check whether `service=~...` keeps `environment`/`cluster`. Never treat the word **All** in a dropdown as proof both dashboards share the same observation scope.

## 7. Clicking One Service Differs from Keeping All Selections

When source selects **checkout + payment**, a user clicks the **checkout** cell in a Table. There are two distinct operational intents:

1. **Go to *checkout*'s detail page:** the link must override `service=checkout` while preserving parent variables/time range.
2. **Go to a page comparing *checkout and payment*:** the link must preserve the Multi-value selection rather than overwriting it with the clicked cell.

Never build one URL hoping it satisfies both.

### Case A: Keep All Selections

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&from=${__from}&to=${__to}
~~~

**Expectation:** Both `checkout` and `payment` remain selected at the destination.

### Case B: Drill Into Only the Clicked Service

Example from a Table with a `service` column:

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

Per Grafana's panel-to-panel filtering guidance, when both **Include all variables** and **setting a specific variable** are used, place the global variables **before** the override variable. Still, the URL can end up holding **multiple `var-service` parameters**, especially when source is Multi-value. Therefore, **check the actual dropdown value at the destination**, not just whether `checkout` sits at the end of the URL.

If the destination environment **does not apply the override as expected**, the safer option is **omitting the old `service`** and constructing a link listing parent variables explicitly:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

In explicit links, replace `staging` and `stg-a` with **properly interpolated source values**, never hard-coding for production dashboards. When the goal is clicking one service while preserving Environment/Cluster, an explicit, properly mapped link is usually **easier to test** than relying on duplicate parameter precedence.

### Link Titles Help Users Understand the Choice

Provide two separate links:

- **Compare selected services** — keeps current Multi-value selection.
- **Investigate clicked service** — opens only the service from the clicked row/series.

Never label both “Details” and leave viewers confused why the destination shows one vs many services.

## 8. Testing from Table: Same-Row Fields, Values, and Nulls

Suppose an errors Table contains:

| service | environment | cluster | error_ratio | trace_id |
|---|---|---|---:|---|
| checkout | staging | stg-a | 0.024 | `trace-demo-001` |
| payment | staging | stg-a | 0.004 | *null* |
| inventory | staging | stg-b | *null* | *null* |

These trace IDs are **mock strings only**, not for opening real Tempo traces.

### Capturing Keys by Field Name

In the Data link URL of field `service`, you can use:

~~~text
var-service=${__data.fields["service"]}
~~~

For Tables, `__data.fields["service"]` pulls the **`service` column value on the exact clicked row**, distinct from `__value.raw` on the `error_ratio` column (which is a number like `0.024`). Before relying on it, open **Inspect → Data** to verify actual technical field names; after `Organize fields`/rename transformations, names used in links may need adjustment.

### Four Table Test Cases

| Click | Value to capture | Outcome |
|---|---|---|
| `checkout` row, `service` cell | `checkout` | Opens `checkout` page |
| `payment` row, `error_ratio` cell | Same-row `service` = `payment` | Link on numeric column still passes right service if referenced properly |
| `inventory` row, `error_ratio` null | `service` is still `inventory` even though error ratio is missing | Never convert null ratio to `0%`; link works if cell/field stays interactive |
| Table has 0 rows | No same-row values exist | Cannot build datapoint link via `__data.fields`; use fallback |

### Avoid Index When Field Order Can Change

`__data.fields[2]` reads fields by position and breaks if transformations add, remove, or reorder columns. Field names like `__data.fields["service"]` are easier to maintain, though you must still verify **exact post-pipeline names**.

## 9. Testing from Time Series: Series Labels and Data Points

Example PromQL:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

The Time series can carry labels `{environment="staging",cluster="stg-a",service="checkout"}`, allowing Data links to use:

~~~text
var-service=${__field.labels.service}
~~~

**Do not assume** `__data.fields["service"]` works if `service` exists only as a **label**, not a same-row column. If a label contains a dot, bracket syntax is supported in docs:

~~~text
${__field.labels["service.name"]}
~~~

### Click Event Types to Check

- A Time series Data link may open when **clicking a point/line**, not empty whitespace in the panel.
- `__field.labels.service` has a value only when the field/series actually carries that label; after `sum(...)` aggregation dropping labels, the link loses service context.
- When all series have No data, no points remain to click; Data links are not fallbacks.
- If multiple series share a display name across different clusters, viewers can click the wrong one; include cluster/labels in legends or links.
- If a Data link uses `__value.time`, that is the **point timestamp**, not automatically the entire dashboard time range.

### When an Incident Must Open at a Specific Timestamp

An investigative link can carry `__value.time` to focus on an event, yet needs a **window around the point** (e.g., ±5 minutes) configured using Grafana-supported mechanisms. Never pass a single timestamp into both `from=to` expecting logs/traces to match. When point-zooming is unneeded, keeping the **full dashboard time range** via `__from`/`__to` is more reliable and testable.

## 10. Time Range and Timezone: Right Target at the Wrong Time Still Fails

Grafana allows dashboard URLs to use parameters:

~~~text
from=now-30m&to=now
~~~

or epoch millisecond timestamps:

~~~text
from=1796706000000&to=1796707800000
~~~

The two numbers in the example **only illustrate epoch millisecond syntax**; they do not represent a verified incident. Do not treat them as current time or assume a timezone.

### Relative and Absolute Behave Differently

| Range type | Example | Opening link 10 minutes later |
|---|---|---|
| Relative | `from=now-30m&to=now` | Time window shifts to match open time |
| Absolute | Two epoch millisecond timestamps | Still views the **exact same historical window** |
| Only `from`, missing `to` | Incomplete configuration | Destination may use defaults; must check |
| Neither passed | Destination uses saved/default range | Easily misses the incident |

For investigating a **past incident**, prefer absolute ranges when consistent historical evidence is needed; for live NOC monitoring, relative ranges can be appropriate.

### Using Built-Ins

In a Data link URL you can write:

~~~text
?${__all_variables}&from=${__from}&to=${__to}
~~~

`__from`/`__to` are interpolated by Grafana into appropriate timestamps, preserving the exact range viewed at click time. With `__url_time_range`, verify **`?` / `&` punctuation** in context; avoid double question marks or missing separators when query params already exist.

### Timezone

Dashboards may use browser timezone, UTC, or a fixed timezone. URLs can include `timezone=...` in supported Grafana contexts, e.g., `timezone=Asia%2FHo_Chi_Minh`. Compare time-axis ticks and log timestamps at the destination; **do not infer timezone from a laptop's local clock**. Epoch timestamps denote absolute instants independent of timezone display formatting.

## 11. When Data Is Missing, Which Links Still Work?

Distinguish **number 0**, **null in one cell**, **zero rows/series**, and **query errors**:

| State | Example | Can click a data point? | Investigation path |
|---|---|---|---|
| Valid zero | `errors_per_second=0` | Possibly, if point/cell still renders | Use Data link; verify 0 is not confused with lost telemetry |
| Null in one field while row exists | Table has `service`, `error_ratio` is null | Possibly on another field; uncertain on null cell | Link by `service`/Time if values remain |
| Zero Table rows | Query returns 0 rows | **No** row to click | Fixed Dashboard link or Panel link |
| Time series has zero series | Panel shows No data | **No** line/point to click | Navigation link from header/panel/dashboard |
| Query error/permission denied | Request failed | Cannot rely on clicked data | Runbook link, Explore/health check under proper permissions |
| Tempo missing `trace_id` | Log lacks `trace_id` | Cannot open specific trace by ID | Open trace search or logs, note limitation clearly |

**Principle:** No data does not automatically equal **0 requests/s** or **0% errors**. Links covering lost-telemetry scenarios must help users **find the root cause**, not open an “empty trace” URL pretending everything is fine.

### Fallbacks Should Exist Independently of Data Points

- **Dashboard link:** “Open Service details” preserves current Environment, Cluster, Service, and time range.
- **Panel link:** “Open Explore / Check source” leads where verification queries can run.
- **Runbook link:** “Metric unavailable / No data” documents steps to check data sources and permissions.
- **Panel description:** Clarifies what No data means and lists alternative investigation paths.

**Do not design logic assuming “when No data, click the null cell to open the link”** if the visualization does not render that cell. Fallback links must sit in **always-accessible** navigation controls in your lab version.

## 12. Designing Fallback Links by Operational Goal

### Fallback A — Open Detail Dashboard with Same Selections

Preserve Multi-value/All via a **Dashboard link** configured to include variables/time range. Destination panels should display No data appropriately and link to Explore/logs to find the missing source.

### Fallback B — Open Prometheus/Loki Health Check Page

When a Time series has zero series, a static Panel/Dashboard link can lead to a **Telemetry health** dashboard to check:

- Whether Up/scrape status or metric ingestion still receives data.
- Whether `environment, cluster, service` labels were renamed.
- Whether the time range fell outside retention or used the wrong timezone.
- Whether query errors, rate limits, or permission errors occurred.

**Never hard-code a query using a non-existent metric name** and assume the link works. If linking to Explore, verify the URL format is supported by your Grafana version and the data source permits querying.

### Fallback C — No Specific Trace Available

When logs lack `trace_id` or Tempo dropped traces due to sampling/retention, an “Open exact trace” link must not point to an empty ID. Replace with **Open trace search** scoped by service, environment, and time range if Tempo/TraceQL search is supported and authorized; or open Logs Drilldown to inspect related events.

Often, a **clearly labeled Dashboard link** is far more resilient than a Data link dependent on nullable values.

## 13. Passing Values with Special Characters: Never Skip URL Encoding

Service names are often plain, yet routes, namespaces, tenants, or clusters may contain **slashes, spaces, `&`, or Unicode characters**.

| Original value | URL-encoded example | If unencoded |
|---|---|---|
| `checkout` | `checkout` | Usually fine |
| `/api/v1/checkout` | `%2Fapi%2Fv1%2Fcheckout` | May be mistaken for path segments |
| `checkout & payment` | `checkout%20%26%20payment` | `&` interpreted as boundary between parameters |
| `prod+blue` | `prod%2Bblue` | `+` may decode as space in query string |
| `Môi trường thử` | Needs UTF-8 percent-encoding | Inconsistent across browsers/proxies |

Example encoded URL:

~~~text
/d/LAB-DETAILS/service-details?var-route=%2Fapi%2Fv1%2Fcheckout&var-service=checkout
~~~

**Verify carefully:** Grafana UI Data link setup may perform partial encoding when interpolating built-in variables. Do not manually encode a second time if the UI already encodes, as `%2F` turns into `%252F`, causing the destination to receive an altered string. Open the generated link, inspect the actual URL, and verify the **variable value at destination**.

### Do Not Build Giant URLs for `All`

Multi-value with hundreds of services generates hundreds of `var-service` parameters; URLs can grow huge and hit proxy, browser, or sharing limits. If the intent is “all services in cluster”, **Include All** may fit better than hundreds of explicit values, provided you verify destination `All` scope. For arbitrary huge lists, consider alternative workflows (group-level filtering or intermediate dashboards) rather than assuming infinite URL length.

### Never Put Secrets in URLs

Never pass tokens, session cookies, API keys, personal emails, or sensitive log contents in `var-...` or links. URLs appear in browser history, access logs, referrers, and screenshots. Backend authorization determines who can read data; URL encoding is not security encryption.

## 14. Multi-Value in Prometheus, Loki, Tempo: Interpolation Must Match Semantics

### Prometheus: Use Regex Matchers for Multiple Services

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

When `service` has two values, `:regex` helps Grafana format a matcher for multiple selections. If the destination uses `service="$service"`, Multi-value interpolation can make Prometheus search for **one non-existent literal** and return No data. Pick the right formatter for **backend queries**—never put `:regex` syntax into dashboard URL query parameters.

### Loki: Stream Labels May Have Different Names

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service_name=~"${service:regex}"}
  |= "timeout"
~~~

In this example, the dashboard variable remains `service` while Loki uses stream label `service_name`. Confirm real labels; if `service_name` only lives inside JSON log bodies rather than stream labels, adjust query parsing/filtering accordingly.

### Tempo: Do Not Turn Service Names into Trace IDs

Tempo has its own resource/span attributes and trace IDs. Linking from metrics/logs to **one specific trace** is valid only when a real `trace_id` exists and Tempo still retains the trace. Selecting multiple services in a dashboard **cannot** generate a representative trace ID.

To drill down under Multi-value, open a **Trace search** page with matching service/time filters; test against your actual Tempo data source and version. To open an exact trace, create Data links only when rows/points carry a **valid trace ID**.

## 15. Testing `All` or Values No Longer Valid

A dashboard may have saved `service=payment`, yet switching cluster to `stg-b` removes `payment` from the list. A link carrying `var-service=payment` remains syntactically valid in URL form, yet is **invalid against the service catalog**.

### Test These Cases

1. On Overview, select `staging`/`stg-a`/`payment` and open destination; verify list/series match.
2. Switch cluster to `stg-b`; check whether `Service` updates automatically or retains the stale selection.
3. Open the old `payment` URL on `stg-b`; record behavior: No data, reset to another value, or keep stale selection (varies by version).
4. Select **All** on source; open destination and verify whether destination **All** covers the exact same scope.
5. Temporarily remove a service from the lab catalog **if permitted in your environment**; test the old URL and observe how viewers are guided.

### Never Auto-Replace Invalid Variables with `All`

When a link hits an invalid value, silently switching `payment` to `All` can make the dashboard **show unrelated services**, misleading viewers into thinking `payment` is healthy again. Never use `All` as a fallback to hide invalid keys. Display No data clearly, pick a valid value intentionally, or link to the service catalog/inventory.

**Permission note:** Omitting `production` from a variable dropdown does not protect production if the data source still allows viewers to query it. Permissions must live in Grafana/backend.

## 16. Mandatory Link Testing Matrix

Each row is a test scenario. Expected results evaluate **meaning** at the destination, not merely HTTP status or page rendering.

| ID | Source state | Link type | What to verify at destination |
|---|---|---|---|
| T01 | `service=checkout` | Dashboard link | Single service, exact env/cluster/time range |
| T02 | `checkout + payment` | Dashboard link | **Two parameters** or valid multi-state, both series accurate |
| T03 | `service=All` | Dashboard link | `All` understood by destination within expected scope |
| T04 | `checkout + payment`, click `checkout` | Data link **Investigate clicked** | Only `checkout`, does not accidentally retain `payment` |
| T05 | `checkout + payment`, click `checkout` | Data link **Compare selected** | Still `checkout` **and** `payment` |
| T06 | Service name with space, `&`, or `+` | Data link | Exact value preserved after URL decoding |
| T07 | Absolute time range | Dashboard/Data link | Exact same two epoch timestamps/timezone display |
| T08 | Relative time range | Dashboard/Data link | Relative range remains meaningful when opened later |
| T09 | Table with null `error_ratio` yet valid `service` | Data link on valid field | Link still uses `service`, does not turn null into zero |
| T10 | Table 0 rows | Dashboard/Panel link fallback | Investigation path exists despite zero cells to click |
| T11 | Time series 0 series | Dashboard/Panel link fallback | Independent of non-existent points/lines |
| T12 | Query timeout/403 | Fallback/runbook | Accurate error displayed, not turned into Healthy |
| T13 | Tempo missing `trace_id` | Trace search/fallback | Never opens exact trace with empty ID |
| T14 | Destination uses `service_name` | Mapping link | Parameter matches exact destination variable Name |
| T15 | Cluster changed, old service invalid | Dashboard link | Does not silently mix clusters or revert to All |
| T16 | Viewer with dashboard-only rights | Data link to another source | Source permissions enforced; 403 handled clearly |
| T17 | Browser back/new tab | Dashboard/Data link | State causes no wrong results on return |
| T18 | Provisioned dashboard | All three link types | Links remain accurate after Save/Reload/Deploy |

**Evidence to record:** Grafana version, source/destination UIDs, data source, variable selections before click, link type, generated URL (sensitive info redacted), destination selections, time range, query/No data outcome, PASS/FAIL, and root cause.

### PASS Criteria

- **PASS** when behavior matches business intent and is proven via state/queries.
- **FAIL** when opening wrong service, wrong time, dropped values, point links lacking fallback, or viewers cannot tell why No data appeared.
- **NOT APPLICABLE** when the environment lacks Tempo or the visualization does not support that link style; document explicitly rather than faking a PASS.

## 17. Practical Testing Workflow via Grafana UI

### Phase A — Verify Sources and Variables

1. Open **Service overview** and **Service details** in Grafana lab.
2. Record technical variable names (`environment, cluster, service`), defaults, Multi-value, Include All, and Refresh settings.
3. Verify at least one destination panel query uses all selectors.
4. For Prometheus, confirm `service`/`cluster` labels exist in Explore.
5. For Loki, confirm stream labels and time range. For Tempo, note explicitly whether valid trace IDs exist.

### Phase B — Test Dashboard Links with Data

6. Create a Dashboard link from overview to details, enabling options to pass current variables/time range.
7. Select `staging`/`stg-a`/`checkout`, click link; check destination query.
8. Add `payment`; click again, verify **both values arrive at destination**.
9. Select `All`; record behavior and `All` definitions across both dashboards.
10. Switch time range between 15m and 24h, test link, and inspect destination time axis.

### Phase C — Test Data Links by Row or Series

11. In a Table with field `service`, create Data link **Investigate clicked service** using `__data.fields["service"]`.
12. Select Multi-value `checkout + payment` on source, click `checkout` row; destination must focus strictly on `checkout`.
13. Create Data link **Compare selected services** using current variables; click the same row and compare with step 12.
14. In a Time series with `service` label, create a link using `__field.labels.service`, testing clicks on both `checkout` and `payment`.
15. Test a Table with a null numeric field; pick a valid `service` field and confirm null is not turned into `0`.

### Phase D — Test No Data and Source Errors

16. In the lab dashboard, select a time range/variable with no data **without altering production**; observe 0-row Table and 0-series Time series.
17. Test point-based Data links: note there is no point to click; **this is an expected limitation**.
18. Use the **preconfigured** Dashboard link or Panel link to open the investigation page, verifying `env`/`cluster`/`service`/time range.
19. Test source/query errors if an authorized mock error setup exists; distinguish timeout/permission denied from No data.
20. Test a log row lacking `trace_id`: “Open exact trace” must not generate an empty-ID URL; use the search fallback link.

### Phase E — Edge Cases and Handover

21. Test a value containing spaces or `&` in safe lab data; verify URL encoding.
2. Test an old URL with a service absent from the selected cluster; verify destination behavior.
23. Test Browser back/open in new tab, verifying source and destination state.
24. Test links with an appropriately scoped account; never use URLs to bypass RBAC.
25. If dashboards are managed by provisioning, save changes in the authorized config source and retest after reload/deploy.

## 18. Worked Exercises and URL Verification Examples

### Exercise 1 — Right or Wrong Multi-Value?

Two URLs:

~~~text
A: ?var-service=checkout&var-service=payment
B: ?var-service=checkout,payment
~~~

**Answer:** A uses standard repeated-parameter syntax for two values. B risks being interpreted as one literal value. Test live on the destination and record dropdowns and interpolated queries.

### Exercise 2 — Preserving Cluster and Two Services

Source dashboard state:

~~~text
environment = staging
cluster = stg-a
service = [checkout, payment]
time range = 2026-12-08 09:00–10:00 (Asia/Ho_Chi_Minh, example)
~~~

List URL requirements:

1. Contains `var-environment=staging`.
2. Contains `var-cluster=stg-a`.
3. Contains **two** `var-service` parameters (`checkout` and `payment`), or equivalent verified Grafana formatter output.
4. Contains `from`/`to` reflecting the **exact fixed window** selected.
5. Destination executes queries scoped to `staging`/`stg-a`, not pulling same-named services from production.

### Exercise 3 — Clicking a Single Service

Source selects `checkout + payment` yet the user clicks the `payment` row. Goal is **payment details**, not comparison.

**Expected answer:** Destination selects only `payment`. If the link combines `__all_variables` and a new `var-service`, verify duplicate-parameter behavior; if unsatisfactory, build a link passing parent variables and the new service explicitly without the old service list.

### Exercise 4 — No Data

Service `search` emitted zero metrics for 15 minutes. The Time series panel shows No data. The on-call engineer wants to open the ingestion check page:

**Answer:** You cannot rely on a Data link from a non-existent point. Use a **Dashboard link/Panel link** to Telemetry health or Explore, preserving environment/time range, noting clearly that the root cause still needs investigation. Never display `0 requests/s` without evidence.

### Exercise 5 — Trace Link

A log Table has an error row whose `trace_id` field is `null`. A Data link `Open trace` builds from trace ID:

**Answer:** Never open a trace URL with a `null` ID. Use conditional data/link selection or a general link to Tempo search/logs, stating clearly that an exact trace is **unavailable**. If a trace ID exists yet Tempo returns Not found, check sampling, retention, data source UID, and permissions.

## 19. Troubleshooting: Why Does a Seemingly Valid Link Still Fail?

| Symptom | Possible cause | Resolution |
|---|---|---|
| Destination receives only `checkout` when source chose `checkout + payment` | Single `var-service` or unsuitable formatter | Pass repeated params / Multi-value built-in |
| Destination receives literal `checkout,payment` | Joined as CSV | Use properly formatted URL query params |
| Destination shows `All` yet query shows No data | `All` misconfigured or treated literally | Check Include All and destination matchers |
| Destination `All` returns all of production | Lost `environment`/`cluster` scope or overly broad Custom all | Add/check selectors, source permissions |
| Click `checkout` row yet destination keeps `payment` | `__all_variables` carried old service, override failed | Test duplicate params; use explicit link |
| Clicking `error_ratio` cell passes `0.024` as service | Used `__value.raw` instead of same-row `service` field | Use `__data.fields["service"]` |
| Time series link produces empty variable | Service is a label, link used field name | Use `__field.labels.service` and Inspect |
| Service right, Cluster wrong | Cluster omitted or destination query ignores variable | Check mapping/URL/query |
| Opens right dashboard at wrong time | Missing `from`/`to` or relative link instead of absolute | Enable include range or use built-ins |
| URL contains two `?` characters | Concatenated `__url_time_range` in wrong position | Check query string and separators |
| Value with `&` splits into extra parameter | Improper encoding | Use URL editor/encoding and test real data |
| Value turns into `%252F` instead of `%2F` | Double encoding | Check encoding steps in UI and proxy |
| Table has `service` column yet link won't open | Data link not configured on that field, UI/permission differs | Check Field options, link title, and panel |
| Table has 0 rows, nothing to click | Row-dependent link | Use Dashboard/Panel link fallback |
| Time series No data, unclickable | No series present | Use data-independent navigation |
| Null field produces text `null` in URL | Link pulls empty field | Attach links only to valid key fields or use fallback |
| Tempo link returns Not found | Wrong trace ID, sampling/retention, wrong data source | Cross-check trace ID, time, permissions |
| Viewer hits 403 on destination dashboard | Missing permissions | Check RBAC/backend; never edit URL to bypass |
| Old link breaks after variable rename | `var-...` no longer matches new technical name | Update mappings and test all sources |
| Link works on desktop only | Click/hover differs on touch/kiosk | Test real devices, provide clear Dashboard links |
| Link lost after deployment | Dashboard managed by Git/provisioning | Edit source config, deploy, and read back |
| Cross-source link shows No data | Prometheus/Loki labels differ, missing mapping | Check queries in each data source |

**Standard debugging sequence:** identify link type → check if source has data points → inspect variables/current selections → capture interpolated URL → compare `var-...` and `from`/`to` → inspect destination queries/labels → check permissions/retention → retest Multi/All/No data cases.

## 20. Learner Acceptance Rubric

| Category | PASS when |
|---|---|
| Understands link types | Distinguishes Dashboard/Panel/Data links and cross-filtering |
| Exact variable names | Uses technical Name, never confuses with display Label |
| Multi-value | `checkout + payment` keeps **both** values at destination |
| All | Destination interprets All within right env/cluster scope |
| Click single value | Destination selects only clicked service without leaking old selections |
| URL encoding | Spaces, `&`, `+`, slashes preserved intact after decoding |
| Time range | Absolute/relative matches goal and real timestamps |
| Table | Captures same-row field, does not confuse metrics with service |
| Time series | Captures exact series label, does not rely on non-existent fields |
| Null/No data | Never turns into 0; provides data-independent fallbacks |
| Loki/Tempo | Preserves scope, uses real trace ID or search fallback |
| Permissions | Links never bypass rights; 403 errors clearly identified |
| Performance | Avoids unbounded URLs or unchecked All queries |
| Maintainability | Links remain intact after Save/Reload/provisioning |
| Evidence | Records source state, URL, target state, query, and PASS/FAIL |

### Report Template

~~~text
Grafana version: [lab version]
Source dashboard UID: [real UID]
Target dashboard UID: [real UID]
Source time range + timezone: [record accurately]
Source environment / cluster: [values]
Source service selection: [checkout, payment / All / none]
Link type: [Dashboard / Panel / Data]
Link title: [value visible to users]
Click target: [row, series, panel menu, dashboard toolbar]
Generated URL (redacted): [URL with sensitive info removed]
Destination variable state: [record]
Destination time range: [record]
Destination query and labels: [right / wrong / error]
Data state: [normal / zero / null / no series / query error]
Fallback available when no data: [yes / no]
Result: PASS / FAIL / NOT APPLICABLE
Finding / remediation: [evidenced description]
~~~

## 21. Deployment Checklist for Operational Dashboards

1. **State clear goals:** preserve full Multi-value or drill down to one clicked value?
2. **Use the right link type:** Dashboard/Panel links always reachable; Data links per row/series when data exists.
3. **Format Multi-value properly:** repeat `var-service` for each value, never assume CSV.
4. **Confirm All on both sides:** align Include All, Custom all value, and env/cluster scope.
5. **Keep technical variable names:** `var-service` must match destination Name, not Label.
6. **Never rely on ambiguous duplicate params:** when overriding existing choices, test live or pass parent variables explicitly.
7. **Preserve accurate time:** absolute for historical incidents, relative for live monitoring; verify timezone.
8. **Encode values:** spaces, Unicode, slashes, `+`, and `&` must not break URLs.
9. **Pull clicked data from the right place:** Table `__data.fields`, Time series `__field.labels`; never confuse `__value.raw`.
10. **Never equate No data with zero:** nulls and missing series require meaningful communication.
11. **Always include data-independent fallbacks:** Dashboard links, Panel links, runbooks, or source health pages.
12. **Preserve cross-signal context:** Prometheus metrics, Loki logs, Tempo trace/search carry matching labels, IDs, and permissions.
13. **Test 403, expired traces, and stale URLs:** HTTP-level success is insufficient to prove data accuracy.
14. **Measure performance under large All/Multi:** cardinality, URL length, and source latency.
15. **Protect sensitive information:** dashboard variables/URLs are not storage for tokens or PII.
16. **Test on real interfaces:** desktop, touch, kiosk, and post-reload/deploy.
17. **Archive PASS/FAIL logs:** matrix covering Single, Multi, All, null, No data, query error, and missing permissions.

**Remember:** Reliable interactive links must survive **both multi-selection and no-data cases**. To pass Multi-value, use **repeated URL parameters or verified Grafana include-variable features**; to drill into a row, capture **that exact row's field/label**. When no datapoint exists, provide a **data-independent investigation path**. Finally, mark PASS only after verifying **destination values, time range, queries, permissions, and evidence sources**, never just because a page opened.

### Official References

- [Grafana — Configure data links and actions; variables, panel-to-panel filtering](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Dashboard URL variables; repeated parameters for Multi-value and time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Manage dashboard links; include current variables and time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Table visualization, data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
