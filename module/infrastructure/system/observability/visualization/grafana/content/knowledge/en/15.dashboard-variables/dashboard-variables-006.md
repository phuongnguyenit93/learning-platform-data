# Handling Multi-Select and the All Option

## Learning Objectives

After this lesson, learners can:

- Explain the difference between a **single-select dashboard variable**, **Multi-value**, and **Include All** in Grafana.
- Configure variables filtering service, environment, cluster, namespace, or instance and confirm option lists come from the right data source.
- Properly interpolate multi-value variables in **PromQL** and **LogQL**, especially distinguishing `=` from `=~` and using `${variable:regex}`.
- Understand how Grafana handles **default All** vs. a **Custom all value**, risks of overly broad regexes, and the gap between currently loaded options and all backend data.
- Verify **chained variables**, legends, and aggregations when moving from one service to multiple services.
- Design forwarding of time ranges and filters to other dashboards, Loki Explore, or Tempo without mistaking UI filters for authorization.
- Spot performance issues, missing data, wrong environments, and overly broad queries using Query inspector, Explore, and concrete test cases.

## 1. Does One Dashboard Serve One Target or Many?

An observability dashboard in Grafana may start with a single service `checkout`. As scope grows, on-call engineers need to compare:

- Are `checkout` and `inventory` both seeing an HTTP 5xx spike?
- Are errors isolated to the East production cluster or spread across multiple clusters?
- Are namespaces within a cluster affected equally?
- Are all instances of a service being scraped cleanly by Prometheus?

If each target needed its own dashboard, maintaining queries, panels, thresholds, and links would quickly become costly. **Dashboard variables** swap filter values across queries and panel settings without maintaining duplicate dashboards.

Suppose a variable named `service` has selectable values:

~~~text
checkout
inventory
payment
~~~

Three observation scenarios:

| Selection mode | User selects | Intended meaning |
| --- | --- | --- |
| Single-value | `checkout` | Only series belonging to `checkout` |
| Multi-value | `checkout` and `payment` | Series belonging to **either service**, grouped clearly |
| Include All | `All` | All **values defined as All** within permitted data scope |

**Never assume All means "every service in every environment."** Scope may already be constrained by another variable, the options query, Custom all value, backend permissions, data source UID, or hardcoded PromQL/LogQL filters.

> **Principle:** Variables pick **the scope to ask about**; queries and grouping determine **what the result means**; backends and permissions determine **what data is actually accessible**.

## 2. Separating Variable Values, Options, and Query Results

To avoid mistakes, keep three layers distinct:

1. **Options:** the values Grafana shows in the dropdown.
2. **Current selection:** one value, multiple values, or All.
3. **Interpolated query:** the actual query sent to the data source after variable substitution.

~~~mermaid
flowchart LR
    A["Data source or Custom list"] --> B["Variable options"]
    B --> C["Single / Multi / All selection"]
    C --> D["Grafana interpolates variable format"]
    D --> E["PromQL, LogQL, or plugin query"]
    E --> F["Backend checks permissions and returns data"]
    F --> G["Panels, labels, legends, and links"]
~~~

For example, the same selection `checkout + payment` can be interpolated as:

~~~text
A regex string: checkout|payment
A CSV list: checkout,payment
A display string: checkout + payment
~~~

Each form serves a different syntax. Using a CSV list where the backend expects **a regex** produces wrong data or syntax errors. Know the **query language and interpolation format** before placing a variable into a query.

### 2.1. Variable Name Differs from Label Name

A Grafana variable named `service` can filter a Prometheus label named `service`, yet the two names **do not have to match**. Loki may use `service_name`, while Tempo uses resource attribute `service.name`.

| Layer | Example | Role |
| --- | --- | --- |
| Grafana variable | `service` | Selected value in the dashboard |
| Prometheus label | `service` | Metric attribute used in PromQL |
| Loki stream label | `service_name` | Log stream attribute used in LogQL |
| Tempo resource attribute | `service.name` | Span resource attribute used in TraceQL |

Names in this table are **illustrative**. Verify real telemetry before rollout; never assume every pipeline follows the same naming convention.

### 2.2. Variable Name Differs from Ref ID and Data Source UID

`service` is a variable; `A` and `B` can be panel query **Ref IDs**; `metrics-prod` can be a Prometheus **data source UID**. They belong to three separate mechanisms. A variable does not alter UIDs or other queries unless explicitly referenced where supported.

## 3. Configuring Multi-Value and Include All

In Grafana, open a dashboard with edit permissions and navigate to **Settings / Variables** (or the equivalent section in your version). Add or edit a Query variable such as `service`.

Illustrative configuration:

| Property | Suggested value | What to verify |
| --- | --- | --- |
| **Name** | `service` | Query-referenced name is unique and unambiguous |
| **Type** | Query | Options come from a real data source |
| **Data source** | Prometheus production | Correct UID and credentials for scope |
| **Query** | Fetch label values of `service` under proper filters | Does not mix staging and production services |
| **Multi-value** | Enabled | Allows selecting multiple services |
| **Include All option** | Enabled when needed | Verify All expansion and interpolation format |
| **Custom all value** | Leave blank initially | Let Grafana build from current options |
| **Refresh** | On dashboard load or time range change as needed | Options neither go stale nor overload backend |
| **Sort** | By name, if helpful | Makes options easier to scan |

UI paths and Query variable forms vary across Grafana/plugin versions. The Prometheus variable editor may provide **Label values**, **Metrics**, **Query result**, etc.; `label_values(...)` in classic editors is **Grafana variable syntax**, not PromQL to paste verbatim into Prometheus HTTP query APIs.

### 3.1. Selecting Multiple Values

With **Multi-value**, users can select `checkout` and `payment` together. When the query is written properly, the filter matches series whose `service` matches **either value**.

**Multi-select does not automatically spawn two panels.** One query can return multiple series, or merge them into a single line if aggregation drops the `service` label. Design `sum by (...)` to match your comparison goal.

### 3.2. What Does Enabling All Mean?

**Include All** adds an All choice to the dropdown. When All is picked, Grafana's interpolation depends on:

- The variable's current option list.
- Whether the variable depends on another variable like environment or cluster.
- Whether **Custom all value** is empty.
- Whether interpolation uses `regex`, plugin default, or another formatter.

You cannot conclude all targets are accessible merely because the dropdown displays **All**. A variable listing 20 services cannot magically discover a 21st service omitted by the options query unless a broader Custom all value was configured.

### 3.3. Default All vs. Custom All Value Are Not the Same

When **Custom all value is blank**, Grafana normally expands All into **the variable's option values**, formatted per the data source and expression. For Multi-value Prometheus, that typically becomes an escaped regex alternation of the option values.

When **Custom all value is set** (e.g., `.*`), Grafana substitutes that literal string when All is picked; it **no longer restricts results to the dropdown's options** and usually bypasses standard value escaping. This can make queries very broad.

**Starting recommendation:** leave Custom all value blank, use `:regex` interpolation properly, and inspect the actual query. Only set a custom regex with documented justification, full scope validation, and clear understanding of its impact.

## 4. PromQL: Why Multi-Value Needs a Regex Matcher

Suppose we have this metric:

~~~text
http_requests_total{service="checkout",environment="production",status="200"}
http_requests_total{service="payment",environment="production",status="500"}
http_requests_total{service="inventory",environment="production",status="200"}
~~~

For a single selection, a query can use:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

However, if `checkout` is replaced with a variable holding **checkout and payment**, exact matching fails:

~~~promql
sum(rate(http_requests_total{service="$service"}[5m]))
~~~

After Multi-value interpolation, the query receives a multi-value expression rather than a single service name. The `=` matcher checks for **one exact string** and will not interpret `checkout|payment` as "checkout or payment".

### 4.1. Recommended Syntax

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Key details:

- `=~` is PromQL's **regex label matcher**.
- `${service:regex}` tells Grafana to interpolate the variable as a regex suited for multiple choices.
- `sum by (service)` retains `service` so lines do not collapse into one.
- `$__rate_interval` is Grafana's macro for the `rate` window—**not** a value of `service`.
- `environment="production"` keeps the query restricted to production, **even when `service` is All**.

If the user picks `checkout` and `payment`, the interpolated expression may look like:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

`[5m]` is only an illustrative window that the macro might resolve to; **never assume it always equals 5 minutes**. Check the actual query interpolated by Grafana in Query inspector.

### 4.2. Why Use `:regex` Instead of Manual String Joining?

Suppose a service is named `checkout.api`. In regex, `.` matches "any single character" unless escaped. To match the literal name, you need:

~~~text
checkout\.api
~~~

The `:regex` formatter lets Grafana escape special characters in **regular selected values** when constructing the regex. Avoid manually building unescaped regex strings.

**Notable exception:** an entered **Custom all value** may be substituted verbatim without the same escaping rules. Setting `.*` is an intentional regex expression, not a literal service name.

### 4.3. Does `=~` Work When Only One Value Is Selected?

Yes. If it interpolates to `checkout`, `service=~"checkout"` matches that service. In Prometheus, regex label matching anchors across the full label value per PromQL rules; it is not an unanchored substring search.

A dashboard supporting single, multi, and All can use **one consistent query pattern** with `=~"${service:regex}"`. Still, regex queries can differ from exact matchers in performance or wildcard behavior; measure load at high scale.

### 4.4. What Happens If You Drop `by (service)`?

~~~promql
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

The query stays valid, returning **one combined total** for all selected services. That is right if the panel title reads **"Total requests/s for selected services"**. It is **wrong** if users expect three separate lines for checkout, payment, and inventory.

**Lesson:** Multi-value sets **what data is filtered**, while `by (service)` sets **which dimension is preserved for comparison**.

## 5. All: Loaded Option Values vs. Wildcard Regex

All frequently causes confusion because authors assume the word "All" has a single meaning. Consider both implementations.

### 5.1. Default All (Blank Custom All Value)

Suppose a Query variable currently lists only:

~~~text
checkout
inventory
payment
~~~

With default All, Grafana generates a regex spanning **those option values**, e.g.:

~~~text
checkout|inventory|payment
~~~

If a new service `billing` already emits metrics in the backend yet does not appear in the variable's options (because of query filters or unrefreshed cache), default All **will not automatically include `billing`**.

This is helpful when "All" should mean **every value selectable in this dropdown**, though you must pay attention to variable refresh and parent filters.

### 5.2. Custom All Value Set to `.*`

When a variable feeds a PromQL regex filter and sets:

~~~text
Custom all value: .*
~~~

the query `service=~"${service:regex}"` under All can expand to:

~~~promql
http_requests_total{environment="production",service=~".*"}
~~~

This matches every `service` value within the remaining scope, **no longer limited to the three dropdown options**. Moreover, `.*` matches an empty string; in PromQL, matchers matching the empty string can also select series **missing that label altogether**, depending on the expression and series selection rules.

To match only series with a **non-empty** `service` label, some designs use:

~~~text
Custom all value: .+
~~~

Even `.+` remains broad and only works as expected when `service` is non-empty. Never treat either option as an access control or an instrumentation guarantee.

### 5.3. Child Variable's All Normally Stays Scoped to Parent

Example:

~~~text
environment = production
cluster     = cluster-east
namespace   = All
~~~

If `namespace` options are fetched by a query filtered on `environment` and `cluster`, default All includes **namespaces listed in `cluster-east` of `production`**.

If an author instead sets Custom all value to `.*` while forgetting the `cluster` filter in the panel query, picking All can pull namespaces **from other clusters**. That is a **query design bug**, not Grafana changing permissions.

To preserve scope, keep parent labels in every relevant query:

~~~promql
sum by (namespace) (
  rate(
    http_requests_total{
      environment="production",
      cluster=~"${cluster:regex}",
      namespace=~"${namespace:regex}"
    }[$__rate_interval]
  )
)
~~~

### 5.4. "All" Does Not Guarantee Totals Are Accurate

When All selects many services and the query runs `sum(...)`, total correctness depends on:

- Does the metric emit once per request or have duplicate series/replicas?
- Does the query double-count across instances or sidecars?
- Are environment, route, method, and tenant filtered cleanly?
- Is data missing or downsampled?
- Do all summed series share identical units and semantics?

A valid regex only sets **filter scope**—it never prevents double counting in sums.

## 6. Interpolation Formats for Multi-Value Variables

Grafana provides **advanced variable format options**. Which format fits depends on the query language, plugin, and where the variable appears.

| Illustrative syntax | Common meaning | Suitable context |
| --- | --- | --- |
| `${service:regex}` | Combined regex of values with escaping rules | PromQL/LogQL `=~` matcher |
| `${service:pipe}` | Joined with `|`; does not automatically share `:regex` escaping | Only where target explicitly needs pipe-delimited values |
| `${service:csv}` | Comma-separated list | Queries/URLs expecting CSV, not PromQL label matchers |
| `${service:text}` | Display text of selections, often concatenated | Titles/descriptions, rarely valid inside queries |
| `${service:raw}` | Minimal/no data-source-specific formatting | Only when syntax and risks are fully understood |
| `${service:queryparam}` | Renders one or more `var-` query parameters when supported | Links carrying multi-selections |

These formatters **are not permission filters** and do not share identical escaping rules. Verify the **post-interpolation query** or generated URL, especially when values contain dots, slashes, parentheses, spaces, or special characters.

### 6.1. Format Comparison Example

Given two selections:

~~~text
checkout
payment-api
~~~

Illustrative outputs:

~~~text
regex: checkout|payment-api
pipe:  checkout|payment-api
csv:   checkout,payment-api
text:  checkout + payment-api
~~~

In this simple case `regex` and `pipe` look identical, yet **never assume they behave identically on escaping**. With regex characters like `.`, `(`, `)`, or `+`, the difference can cause queries to match wrong series.

### 6.2. Do Not Put Incompatible Formats into PromQL

Wrong intent when multi-value is active:

~~~promql
http_requests_total{service="${service:csv}"}
~~~

Interpolated to `checkout,payment`, Prometheus searches for **a single service whose name contains a comma**, rather than two services.

Better:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

Even with valid syntax, check real labels and surrounding filters. If a variable enters an unquoted expression, verify plugin-specific syntax instead of copying string-matcher examples blindly.

### 6.3. Custom All Values Are Not Automatically Escaped

If you enter a Custom all value containing query metacharacters, treat it as **query syntax intentionally authored by you**. Never feed untrusted dynamic input into custom patterns, and never treat `:raw` as a shortcut to "fix" interpolation errors without understanding the target grammar.

## 7. Complete Example: Three Prometheus Panels Sharing Variables

Suppose a dashboard defines two variables:

~~~text
environment: production or staging (single-value)
service: checkout, inventory, payment (multi-value and Include All)
~~~

Metric and label names are illustrative; verify in your live system that they exist and share consistent definitions.

### 7.1. Panel A — Requests/s per Service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

- **Title:** Requests/s by service.
- **Unit:** requests/s.
- **Legend:** `{{service}} · requests/s`.
- With **checkout + payment**, expect one line per service (when data exists).
- With **All**, line count grows; manage series count, legends, and query cost.

If the goal is **combined throughput across selected services**, change `sum by (service)` to `sum` and title the panel **Total requests/s for selected services**.

### 7.2. Panel B — HTTP 5xx/s per Service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

- **Title:** HTTP 5xx/s by service.
- **Unit:** 5xx requests/s.
- **Legend:** `{{service}} · HTTP 5xx/s`.
- Do not label this "Error rate (%)" since it is not divided by total requests.

### 7.3. Panel C — HTTP 5xx Rate (%) per Service

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

- **Title:** HTTP 5xx rate (%) by service.
- **Unit:** percent (0–100 scale).
- Division pairs each service cleanly because both numerator and denominator aggregate `by (service)`.
- If the denominator is 0 or error series do not exist, values may be absent/null; **never silently assume missing data equals 0%**.
- Across multiple services, inspect traffic volume alongside error rate so tiny denominators do not exaggerate severity.

### 7.4. All Three Panels Must Share the Same Scope

A consistent dashboard requires:

| Component | Panel A | Panel B | Panel C |
| --- | --- | --- | --- |
| Environment | Same selection | Same selection | Same selection |
| Service Multi-value | Same set | Same set | Same set |
| Grouping | `service` | `service` | `service` |
| Unit | requests/s | 5xx requests/s | percent |
| Rate window | Identical or clearly documented | Identical | Identical |
| Purpose | Traffic | Error rate (count/s) | Error ratio (%) |

If one panel uses `service="$service"` while the other two use `service=~"${service:regex}"`, the dashboard looks fine for one service yet breaks inconsistently under multi-select.

## 8. Multi-Value with Loki and LogQL

Loki uses **log stream labels** in its selector, such as `service_name` and `environment`. When reusing a Prometheus-backed `service` variable, map it to Loki's actual label name.

### 8.1. Filtering Logs Across Multiple Services

~~~logql
{environment="$environment",service_name=~"${service:regex}"} |= "timeout"
~~~

This is a **log query** returning matching log lines from selected streams containing "timeout". With `checkout` and `payment` selected, `service_name=~"..."` targets both services' streams.

**Note:** `|= "timeout"` filters log line content; it is **not** a Grafana Multi-value operator. Label regex `=~` belongs inside the stream selector, whereas line filtering uses LogQL pipeline syntax.

### 8.2. Building a Metric Query from Logs

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="$environment",service_name=~"${service:regex}"} |= "timeout" [5m]
  )
)
~~~

The result is **log lines containing timeout per 5-minute window by `service_name`**—not unique timed-out requests or error rate (%). To compare log line rate per second, adjust the function and unit accordingly.

With All, LogQL metric queries can match many streams; filter with well-indexed labels, keep time windows purposeful, and watch query cost. Never scan system-wide logs on an overview dashboard background panel.

### 8.3. Why Services Can Differ Between Prometheus and Loki

A service may have metrics yet show no matching logs in the window, or use a different stream label. Reasons include:

- Loki streams use `app` instead of `service_name`.
- Logs are sampled, filtered out, or uningested.
- The `service` variable gets options from Prometheus, which does not mirror Loki's label list.
- Loki uses a different tenant or permission policy.
- One service simply emitted no logs containing `timeout`.

**Never conclude a service "has zero errors" merely because LogQL returns empty.** Check live log streams in Explore and compare with metric traffic/error panels.

## 9. Tempo and TraceQL: Never Copy Syntax Blindly

Tempo searches traces/spans; service identity typically lives in resource attributes such as `resource.service.name` in TraceQL.

Example query for **one service**:

~~~traceql
{ resource.service.name = "checkout" }
~~~

In TraceQL versions supporting regex on string attributes, a multi-service filter can resemble:

~~~traceql
{ resource.service.name =~ "${service:regex}" }
~~~

However, **never assume every plugin/version behaves identically to Prometheus**: verify TraceQL syntax, variable interpolation, and returned results in Explore on your live instance.

### 9.1. Multi-Value Does Not Turn Trace Search into a Metric Time Series

Choosing All services expands TraceQL search scope, yet trace results remain subject to:

- Search limits, time range, and scan volume caps.
- Sampling, retention, and instrumentation coverage.
- Tenant, data source UID, and investigator permissions.

A trace search does not automatically yield requests/s or error rates. For trace-derived metrics, configure and verify span metrics / metrics-generator or a dedicated pipeline and query the resulting metrics backend.

### 9.2. Is Using All in Traces Always Wise?

Usually All should be avoided when isolating a specific `checkout` failure. Use All for exploratory sweeps only with clear intent, then narrow to a service, time range, and concrete trace ID.

When linking from Prometheus panels to Tempo, carry over service, environment, time range, tenant, and trace ID (when available). A link lacking a trace ID may only open a search screen rather than a relevant trace.

## 10. Chained Variables with Multi-Value and All

Suppose a dashboard filters hierarchically:

~~~text
environment
    └── cluster
          └── namespace
                └── service
~~~

Changing `environment` updates `cluster` and `namespace` options. Enabling Multi-value and All across multiple tiers can multiply combinations and query cost rapidly.

### 10.1. Why Dependencies Matter

With two production clusters:

| Environment | Cluster | Namespace |
| --- | --- | --- |
| production | east | checkout |
| production | west | checkout |
| staging | test | checkout |

When `environment=production` and `cluster=east`, `namespace` options should reflect only valid values for that subset instead of listing staging-only namespaces.

### 10.2. Example Child Variable Query

For Prometheus-backed options, a common Grafana variable query looks like:

~~~text
label_values(
  up{environment="$environment",cluster=~"${cluster:regex}"},
  namespace
)
~~~

In some UIs, this is configured via **Query type = Label values** plus label filters rather than typing `label_values(...)` verbatim. This is **not a raw PromQL query**; verify your Grafana version's parser.

### 10.3. Note on Multi-Value Parent Variables

If `cluster` allows multiple values, `namespace`'s options query must also use `cluster=~"${cluster:regex}"`; using `cluster="$cluster"` leaves `namespace` empty or broken.

**Child dependency on a parent does not automatically keep panel queries scoped.** Panel queries must still include parent filters—especially if the child uses a broad Custom all value.

### 10.4. Refresh Order and Stale Options

Backend-backed Query variables can refresh **On dashboard load** or **On time range change**, and update dependents when parent selections change. Exact behavior varies by version.

If a user picks `production` while the `service` dropdown still lists staging entries:

1. Verify `service`'s options query actually filters `environment`.
2. Verify the child references the exact parent variable name.
3. Check refresh settings, caching, or stale selections absent from new options.
4. Check metric/label metadata and data source UID.
5. Verify panel queries actually enforce the environment filter.

### 10.5. Avoiding Empty Cross-Product Combinations

Allowing clusters A + B alongside namespaces X + Y can produce non-existent pairs. That is not a syntax error, yet panels may omit series or show fewer groups than expected.

When comparing namespaces across clusters, keep **both `cluster` and `namespace`** in `group by` (e.g., `sum by (cluster, namespace)`) if namespace names repeat across clusters—otherwise `sum by (namespace)` merges distinct deployments together.

## 11. Designing All to Keep Dashboards Readable

A convenient dropdown does not guarantee readable panels. Picking All can jump series counts from 3 to 100 or more.

### 11.1. Legends and Series Names Must Preserve Distinguishing Labels

If a query groups by `service` and `route`:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Recommended legend:

~~~text
{{service}} · {{route}} · requests/s
~~~

Using `{{route}}` alone causes identical route paths across services to collide in legends. If multiple environments are selectable, retain `environment` as well to keep environments separate.

### 11.2. Avoid Listing Every Instance on an Overview Dashboard

If one service runs hundreds of pods and All picks 20 services, grouping by `instance` can return thousands of series. Layer dashboards instead:

1. Overview: aggregate by service or cluster with manageable series counts.
2. Service details: lock to one service and group by route/instance.
3. Explore: inspect granular telemetry once an incident is isolated.

When using Top-N, define ranking criteria and windows clearly. `topk` on a **range query** can shift which series appear in Top N at each step; window-wide ranking requires semantically appropriate queries/aggregations.

### 11.3. Panel Titles Should Reflect All

Avoid static titles like **"Checkout – Error rate (%)"** when `service` allows All and panels may render `payment` or `inventory`. Better:

~~~text
HTTP 5xx rate (%) by service
~~~

Or embed the variable in the title when Grafana interpolates it cleanly:

~~~text
HTTP 5xx rate (%) – $service
~~~

Under Multi-value, expanded titles can become huge. Test titles with All and with 10+ selections so headings stay readable.

## 12. Performance and Cardinality with All

Selecting All can increase query load substantially:

| Change | Potential impact |
| --- | --- |
| From 1 service to 30 services | Grouped series count rises accordingly |
| Adding `route`/`instance` to `by (...)` | Group/line count can explode |
| Custom all value `.*` | Filter may match beyond loaded dropdown options |
| Time range 1 hour → 7 days | Scanned samples and evaluation time grow |
| Aggressive dashboard auto-refresh | Repeated heavy backend queries |
| Query variable returning thousands of values | Slow dropdown, hard to use, costly metadata scan |

**Using regex matchers is not inherently slow.** Real cost depends on label indexing, matched series count, query expression, time range, backend, and plugin. Measure requests, returned series counts, query latency, and load under All.

### 12.1. Load Reduction Practices

- Keep hardcoded environment/tenant filters on dedicated dashboards.
- Scope variable options to valid, owned services.
- Provide service-level overviews before drilling down to pod/route.
- Avoid All on huge dimensions like `instance` unless genuinely required.
- Pick reasonable time ranges, Max data points, and refresh intervals.
- In Loki, use selective stream labels rather than broad regex full-log scans.
- Measure in Query inspector instead of guessing speed from UI feel.

### 12.2. Cardinality vs. Dropdown Length

A dropdown of 20 services can still match millions of time series if each service multiplies across routes, status codes, and dynamic labels. Cost depends on **actual matched series** and aggregation—not dropdown item count.

If telemetry puts `request_id` or `user_id` into metric labels, picking All exposes severe cardinality problems. Fix instrumentation/pipelines or queries rather than tweaking Multi-value options.

## 13. All and Multi-Value Are Not Authorization Controls

This is a strict rule for dashboards serving production, staging, or multi-tenant data:

**Dashboard variables only supply query filter criteria.** Users can modify selections or pass variable query parameters via URLs within their permissions. Variables are not security boundaries.

Enforce data access properly across layers:

- Grafana dashboard and folder permissions.
- Grafana data source permissions as configured.
- Backend authentication/authorization, tenant isolation, and dataset scoping.
- Credential, token, proxy, RBAC, and auditing policies where applicable.

A classic mistake: showing only `production` in the `environment` dropdown and assuming viewers cannot query `staging`. If the underlying credentials/backend allow `staging` queries, **the dropdown does not replace backend authorization**.

### 13.1. URLs Can Carry Variable Selections

When sharing dashboards, query parameters typically carry selections with the `var-` prefix. Illustrative multi-value URL:

~~~text
/d/sample-uid/observability?var-service=checkout&var-service=payment&var-environment=production
~~~

This URL is **illustrative**, not an assertion that `sample-uid` exists. Parameter names must match the target dashboard's variable names. Some link builders support `${service:queryparam}` to emit repeated parameters cleanly; inspect the **actual generated URL** on your Grafana version.

### 13.2. Cross-Dashboard Links Must Preserve Scope

A link from an overview with `checkout + payment` selected might target a detail dashboard designed for **one service**. In that case:

1. Decide whether the link should pass one clicked service or carry multi-selection.
2. Confirm the target dashboard enables compatible Multi-value settings.
3. Pass time range, environment, and key filters via Grafana-supported mechanisms.
4. Open the target dashboard and inspect Query inspector and titles to verify scope.

**Never assume a link automatically preserves every variable and time range.** In particular, `All` on the source dashboard may expand differently from `All` on the target dashboard.

### 13.3. Never Embed Credentials in URLs

Never place API keys, bearer tokens, or sensitive values in custom variables, links, or dashboard titles. URLs persist in browser history, proxy logs, and screenshots. When linking to Loki/Tempo Explore, use Grafana-supported linking and verify permissions independently.

## 14. Hands-On Configuration Workflow in Grafana

Button names and menus vary by version. A reliable workflow:

1. Open the dashboard in edit mode and go to **Variables**.
2. Create single-value `environment` with valid environment options.
3. Create Query variable `service`, choose the real data source, and query label values (or equivalent) for options.
4. Enable **Multi-value** and **Include All option** on `service`.
5. Leave **Custom all value** empty initially.
6. Run the variable query to check options; exclude irrelevant services if scope requires.
7. In Prometheus panels, use `service=~"${service:regex}"` and `by (service)` for side-by-side comparison.
8. Test one selection, two selections, and All; open Query inspector to check interpolated queries and series counts.
9. In Loki, use real label `service_name=~"${service:regex}"` and verify logs/metric queries make sense.
10. Test dependent variables such as `cluster` and `namespace`, ensuring both option queries and panel queries include parent filters.
11. If using Tempo, test trace search with plugin-supported syntax; never treat an empty search as proof no requests occurred.
12. Verify legends, time range, dashboard links, permissions, and All cost.
13. **Apply/Save dashboard** and reload to verify persisted selections and behavior.

### 14.1. Query Inspector Is Primary Evidence

When someone reports "picking All shows no data," do not guess from the dropdown. Check:

| What to inspect | Clue |
| --- | --- |
| Selection | Single, multiple, or All active? |
| Interpolation | What did `${service:regex}` expand into? |
| Matcher | `service=~` or `service=`? |
| Data source | Right UID/backend? |
| Time range | Does data exist in that metric/log/trace window? |
| Parent variables | Are they filtering environment/cluster unexpectedly? |
| Response | No series, query error, or hidden by transformations? |
| Cardinality | How much do series count and execution time jump on All? |

When possible, test the interpolated query directly in Explore with the same data source and time range. Never assume **No data = 0**.

## 15. Common Errors and Fixes

| Error | Symptom | Fix |
| --- | --- | --- |
| Enabled Multi-value while keeping `service="$service"` | One selection works, two return empty | Switch to `=~"${service:regex}"` |
| Used `${service:csv}` in exact label matcher | Backend searches for a name containing commas | Switch to `:regex` and `=~` |
| Used `:pipe` with values containing regex metacharacters | Regex matches unintended values | Prefer `:regex` and verify escaping |
| Custom all value `.*` lacks parent filters | Pulls data outside intended scope | Keep environment/tenant/cluster filters in queries |
| Assumed All means options only despite custom regex | Regex matches additional series | Inspect interpolated query and clear custom value if unneeded |
| Child variable query uses `cluster="$cluster"` on Multi-value | `namespace` options return empty | Use regex matcher |
| Panel omits `cluster` filter present in options query | Panel returns more data than dropdown implies | Add parent filter to all related queries |
| Used plain `sum(...)` when comparing services | `service` label dropped; one combined line | Keep `sum by (service)` |
| Legend shows only `{{route}}` on Multi-service | Identical route names collide in legend | Include `service` in grouping and legend |
| Selected All on `instance` with thousands of values | Dashboard lags, unreadable tooltips | Aggregate at service/cluster; drill down only when needed |
| Selected All and claimed "checked all services" | Telemetry missing for services absent from options | Verify inventory, options, and source coverage |
| Updated Query variable without refreshing | Dropdown shows stale options | Review refresh/cached options and query |
| Switched environment while Loki keeps hardcoded production | Metrics and logs out of sync | Align data sources and variables across signals |
| Copied PromQL matcher straight into TraceQL untested | Trace query errors or mismatches | Verify TraceQL syntax and actual interpolation |
| Confused No data with 0% errors | Masks collection failures or zero denominator | Handle No data explicitly |
| Passed variable in URL thinking it grants access | Queries remain bound by authorization | Enforce permissions at Grafana/backend/tenant |
| Target dashboard disables Multi-value | Link passes two services, only one selected | Align variable definitions and target URLs |
| Enabled All across every variable simultaneously | Combinatorial explosion, heavy backend load | Layer scope and constrain option lists |

## 16. Investigation Walkthrough: Elevated Errors Across Two Services

Suppose an on-call receives an alert on cluster-wide HTTP 5xx. The dashboard has `checkout`, `inventory`, and `payment`.

### Step 1 — Pick One Service and Verify

Select `service=checkout`, `environment=production`. Check requests/s, HTTP 5xx/s, and error ratio. If empty, verify UID, metric name, labels, and time range before changing selections.

### Step 2 — Select Multiple Services to Compare

Select `checkout` and `payment`. `sum by (service)` with the regex matcher plots two lines if both have data. Legends must show service names, not generic `HTTP 5xx`.

### Step 3 — Select All for Context

Select All and note any newly appearing services. If exactly the three dropdown services appear, that aligns with default All when options are complete. If custom regex `.*` is set, results may include other labels or series missing `service`—check scope.

### Step 4 — Narrow by Cluster

If `checkout` and `payment` fail only in `cluster-east`, set `cluster=cluster-east` and keep the `cluster` matcher in PromQL/LogQL. If the dashboard lacks a `cluster` variable, open a detail dashboard or Explore to filter by that label.

### Step 5 — Inspect Logs

Open Loki Explore with matching `service`, `environment`, and time range:

~~~logql
{environment="production",service_name=~"checkout|payment"} |= "error"
~~~

This query is illustrative; verify real stream labels and log patterns. If both emit error logs, compare request volumes and business errors; log line counts do not equal failed request counts.

### Step 6 — Open Traces

Grab a `trace_id` from logs or exemplars if present and open Tempo to inspect spans and dependencies. If traces are absent due to sampling/retention, note the missing trace evidence rather than claiming the request never happened.

### Step 7 — Bounded Conclusion

A rigorous conclusion states: *"In the queried production data, both checkout and payment showed elevated HTTP 5xx during window X; inspect traces and shared dependencies before declaring root cause."* Never claim All covered every org service without verifying options and backend scope.

## 17. Lab Exercises

### Part A — Single, Multi, and All

1. Create Query variable `service` with `checkout`/`inventory`/`payment` from a populated data source.
2. Enable Multi-value and Include All; leave Custom all value blank.
3. Build a PromQL requests/s panel using `sum by (service)` and `${service:regex}`.
4. Test one selection, two selections, and All; record interpolated queries, series counts, and legends.
5. Switch to `sum(...)` (without `by`) and explain why multiple services merge into one total line.
6. Restore per-service comparison.

### Part B — Custom All Value and Special Characters

7. In a lab dataset, include an option containing a dot or special character if available; confirm `:regex` escapes it properly.
8. Set Custom all value to `.*` in a permitted scope; compare interpolation and series count with default All.
9. Check whether series missing the `service` label or unlisted services appear.
10. Restore safe configuration afterward; explain why broad custom regexes are risky on shared dashboards lacking parent filters.

### Part C — Chained Variables

11. Create `cluster` and `namespace` variables if telemetry carries those labels.
12. Enable Multi-value on `cluster` and pick two clusters.
13. Update `namespace`'s options query to use `cluster=~"${cluster:regex}"`.
14. Test All on `namespace` and confirm panel queries still filter real clusters.
15. Test two identically named namespaces across two clusters and explain why `sum by (cluster, namespace)` matters.

### Part D — Logs, Traces, and Links

16. Run a Loki log query with `service_name=~"${service:regex}"`; verify single and multi-service results.
17. Contrast raw log lines with a LogQL line-counting metric query; never call log counts request counts.
18. If Tempo has data and plugin support, test multi-service TraceQL and document syntax verification.
19. Create a link to a detail dashboard; confirm target Multi-value handling and time range transfer.
20. Open the dashboard as a Viewer; verify data access depends on backend/Grafana permissions rather than the label All.

### Acceptance Table

| Test case | Expected | Status |
| --- | --- | --- |
| One service | Results strictly for selected service | PASS / FAIL / NOT TESTED |
| Two services | Exactly two groups when data exists | PASS / FAIL / NOT TESTED |
| Default All | Matches current options and parent filters | PASS / FAIL / NOT TESTED |
| Custom All `.*` | Clear awareness of scope and series-count differences | PASS / FAIL / NOT TESTED |
| Service with regex characters | Does not match unintended names | PASS / FAIL / NOT TESTED |
| Chained variables | No scope leakage into other clusters/environments | PASS / FAIL / NOT TESTED |
| Loki | Regex targets intended streams/service labels | PASS / FAIL / NOT TESTED |
| Tempo | TraceQL and interpolation verified or marked untested | PASS / FAIL / NOT TESTED |
| Links & permissions | Accurate variables, time range, target dashboard, and permissions | PASS / FAIL / NOT TESTED |
| Performance | Query time and series count checked under All | PASS / FAIL / NOT TESTED |

**Passing criteria:** Learners build a panel supporting single/multi/All, explain interpolated queries and All limits, retain labels to compare groups, identify true No data cases, and verify scope across data sources.

## 18. Pre-Share Dashboard Checklist

- [ ] Variable names are clear; labels are filtered against the right data sources and scope.
- [ ] Multi-value is enabled only when users genuinely need side-by-side comparisons.
- [ ] Include All is enabled only when panels remain meaningful and within backend capacity.
- [ ] Custom all value is blank or documented—never an accidental wide-open regex.
- [ ] PromQL/LogQL use `=~` and `:regex` properly for multi-value selections.
- [ ] Queries never mix `=` with multi-value lists on the same filter.
- [ ] Parent and child variables filter cleanly under both Multi and All.
- [ ] `sum by (...)` retains enough labels to avoid merging compared groups.
- [ ] Panel titles, legends, and units stay accurate when All is selected.
- [ ] Dashboard avoids excessive series counts or broad log scans.
- [ ] Query inspector verifies interpolated expressions, UIDs, time range, and live data.
- [ ] Null/No data/query errors are never misread as 0 errors or 0% error rate.
- [ ] Dashboard/Explore links carry variables, time range, and tenant where required.
- [ ] Viewer accounts have proper Grafana/backend permissions; variables never substitute for authorization.
- [ ] Dashboard saved and re-tested after reload with single, multi, and All.

## 19. Takeaway

**Multi-value lets viewers pick a subset; All selects the configured All set.** Both must be understood alongside **query interpolation**, parent filters, underlying data, and backend permissions. In PromQL/LogQL, the standard pattern for multiple label values is `=~"${service:regex}"`; exact `=` does not treat a list as multiple targets.

To **compare multiple services**, retain the grouping label; to **total across services**, title the panel accurately for the aggregate. Default All based on dropdown options can differ significantly from Custom all value `.*`—always inspect real requests, cardinality, time range, and scope in Query inspector. Keep overviews readable, use Explore for deep dives, protect data through Grafana/backend permissions, and never mistake an All dropdown for proof that every service is observed or authorized.
