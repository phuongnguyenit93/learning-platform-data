# Verifying Queries After Dashboard Variable Interpolation

## 1. Objective and context

In the **Panel Queries** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to visualize metrics from Prometheus, logs from Loki, traces from Tempo, or compatible sources. Such dashboards commonly use dashboard variables so operators can switch environments, services, namespaces, instances, or severity levels without editing individual queries.

However, seeing `$service` in the query editor does not show **what Grafana actually sends** to the data source. When users pick a single value, multiple values, or **All**, Grafana **interpolates** variables into strings suited to the data source. A query that looks valid in the editor can return the wrong dataset after interpolation: regex metacharacters interpreted literally, doubled quotes, empty variable selections, stale URL values, or `$__rate_interval` shrinking when a panel is narrowed.

This lesson walks through **inspecting queries after dashboard variable interpolation** layer by layer: variable selection → formatting/escaping → query sent by Grafana → backend execution → pre/post-transformation data → panel rendering. The goal is to read direct evidence instead of guessing from chart shapes.

After this lesson, you will be able to:

1. Identify which variables, values, and interpolation formats affect each panel's queries.
2. Inspect Query Inspector and recognize what cannot yet be concluded about the final query executed at the backend.
3. Compare PromQL, LogQL, and SQL queries across **Single**, **Multi-value**, **All**, and special values.
4. Distinguish interpolation bugs, query-language errors, wrong time ranges, missing data, missing permissions, and transformation issues.
5. Record a reproducible investigation note with enough detail for another engineer to verify the same dashboard, data source, and time span.

## 2. Understanding the path from variable to panel output

A query passes through multiple stages:

~~~mermaid
flowchart TD
    A[Dashboard: variable selections and time range] --> B[Grafana template interpolation]
    B --> C[Query model and data source plugin]
    C --> D[Macros, query options, serialized request]
    D --> E[Backend: Prometheus / Loki / Tempo / SQL]
    E --> F[Data frames in Grafana]
    F --> G[Expressions and transformations if present]
    G --> H[Panel rendering and signal links]
    B --> I[Query Inspector: inspect query/request per plugin]
    F --> J[Query Inspector: data/JSON pre- or post-processing as applicable]
~~~

**Interpolation** replaces variable references with their current values. For example:

~~~text
Query in panel:
up{job=~"${job:regex}"}

Selected job values: ["api", "worker"]

Expected expression after interpolation:
up{job=~"(api|worker)"}
~~~

This is an **example of expected output**, not a capture of a live query. To verify in your own environment, open Query Inspector and check the sent expression, HTTP status, response, and returned data.

**Distinguish the layers clearly:**

| Layer | What can be verified | What cannot yet be concluded |
|---|---|---|
| Variable editor/preview | Available options, variable type, and current selection for `job` | Does not guarantee every panel query interpolated it properly. |
| Panel query editor | Template syntax, macros, query refId A/B | Does not show how each variable actually expanded. |
| Query Inspector: Query | Request/response surfaced by Grafana and plugin | Some macro or backend expansion may happen at another layer. |
| Query Inspector: Data/JSON | Received data frames and field schemas | Does not prove the panel preserved data after transformations. |
| Panel and transformations | Post-processed values/series and rendering | Cannot substitute for verifying the actual executed query. |
| Backend logs/EXPLAIN, when permitted | Query at the backend layer, performance, and execution errors | Does not reflect client/panel transformations applied downstream. |

**Rule of thumb:** "Query Inspector shows Grafana sent a request" and "the backend executed a specific SQL/PromQL text" are two distinct statements. For SQL, inspect **Generated SQL** in the editor/plugin or appropriate query logs if you want to see macros expanded post-interpolation. Do not assume the request JSON contains the final verbatim SQL executed by the database.

## 3. Inputs that govern interpolation results

### 3.1. Variable type and selected values

Grafana supports user-defined variables and built-in variables. When inspecting a panel, record:

- **Variable name**: e.g., `env`, `service`, `instance`, `datasource`.
- **Variable type**: Query, Custom, Text box, Constant, Data source, Interval, or plugin-supported types.
- **Selected value**: display text vs. underlying value, especially when a variable query returns both labels and IDs.
- **Selection options**: Single, Multi-value, Include All, Custom all value.
- **Refresh option**: On dashboard load, On time range change, or corresponding policy.
- **Dependencies**: e.g., `instance` querying values filtered by `service`.
- **Dashboard context**: URL, organization, user role, data source, time range, and inspected panel.

A variable showing **Payments** in the UI dropdown while its underlying value is `payments` passes `payments` to the query. Do not compare SQL/PromQL text against display labels while ignoring underlying values.

### 3.2. Three basic variable syntaxes

~~~text
$service
${service}
${service:regex}
~~~

- `$service` is easy to read, though unsuitable when adjacent to other identifier characters.
- `${service}` unambiguously delimits the variable name.
- `${service:regex}` requests specialized formatting before substitution, helpful for regex matchers.
- `[[service]]` is legacy syntax marked deprecated in official docs; do not use it in new queries.

The `${variable:format}` syntax **does not guarantee a valid query on its own**. Match the format to the target grammar: PromQL matcher, SQL string literal, SQL identifier, JSON expression, and URL query parameter are all distinct contexts.

### 3.3. Built-in variables and data source macros

| Variable / macro | Contextual meaning | What to verify |
|---|---|---|
| `$__interval` | Estimated interval derived from time range and panel width | Is it too large or too small when changing time range or resizing the panel? |
| `$__interval_ms` | Same interval in milliseconds | Is it placed where a pure number or duration is expected? |
| `$__range`, `$__range_s` | Duration of current viewing span; unit variants | Is the calculation window behaving as intended? |
| `$__rate_interval` | Window used inside Prometheus `rate()`/`increase()` | Does it match the actual scrape interval and query Min step? |
| `$__from`, `$__to` | Start and end of dashboard time range in supported formats | Does the default unit/format match the target API? |
| `$__timeFilter(column)` | Time-range macro of the respective SQL plugin | Did the backend receive the expected time filter predicate? |

Not every name starting with `$__` is user-defined. Exact expansion, macro names, and post-expansion values depend on the data source plugin and Grafana version. A useful Prometheus formula is:

~~~text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Here `scrape_interval` comes from the query's Min step if configured or the data source's configured scrape interval. This formula holds only when configuration matches reality; it does not auto-discover every target's actual scrape cadence.

### 3.4. Variable values from URLs and dashboard links

Grafana can sync variable selections with URL parameters such as `var-service=checkout`. Dashboard links often carry `from`, `to`, and variable values. If someone shares a URL containing `var-service=payments` while the recipient assumes the dashboard is showing `checkout`, query output will differ.

When inspecting, **verify actual selections in the dropdowns after the page finishes loading**, rather than trusting URL parameters or variable defaults alone. A URL may carry selections the current user lacks permission to view completely; queries remain bound by data source and backend authorization.

## 4. Choosing the right interpolation format for the query context

Suppose a `servers` variable has two values: `test1.` and `test2`. Each format produces a different output:

| Syntax | Illustrative output | When to use |
|---|---|---|
| `${servers:regex}` | Joins two regex branches, escaping the dot in `test1.` | Prometheus/Loki regex matchers. |
| `${servers:csv}` | `test1.,test2` | Contexts accepting unquoted CSV; **not** suitable for SQL strings by default. |
| `${servers:raw}` | `test1.,test2` | Disables data-source escaping; use only when you fully control the query language and input data. |
| `${servers:text}` | `test1. + test2` | Display text, not necessarily valid for data-filtering syntax. |
| `${servers:sqlstring}` | `'test1.','test2'` | String literal list inside SQL `IN (...)` clauses. |
| `${servers:queryparam}` | `var-servers=test1.&var-servers=test2` | Dashboard URL parameters; apply URL-encoding in actual links. |

The regex example below uses `|` as alternation between values. Verify the actual post-interpolation expression in Query Inspector:

~~~regex
(test1\.|test2)
~~~

Common pitfalls:

- `:regex` escapes regex metacharacters inside **values**, then joins them. `api.prod` must match a literal dot, not `apiXprod`.
- `:csv` does not quote or escape for SQL, so `IN (checkout,payments)` can be parsed as column names.
- `:sqlstring` wraps each value in single quotes and escapes inner single quotes per SQL rules (e.g., `o'hare` → `'o''hare'`).
- `:raw` bypasses default escaping/formatting; especially dangerous in SQL or query expressions fed by untrusted inputs.
- `:text` uses display labels, whereas `:sqlstring` and `:regex` generally use selected underlying values.
- Do not mix formats across plugins. One variable might require `:regex` in Prometheus and `:sqlstring` in PostgreSQL.

> **SQL note:** variable interpolation is string substitution with escaping. `:sqlstring` handles standard string quoting but **does not make arbitrary SQL safe**. Enforce least-privilege DB accounts, allowlists for table/column names, restricted variable types, and parameterized queries where supported by the plugin/backend. Never use `:raw` with free-form user input.

## 5. Step-by-step workflow to inspect interpolated queries in Grafana

### Step 1 — Pin the context for reproducibility

Before reading a query, record:

~~~text
Dashboard UID / panel title / refId: [...]
Grafana version / data source plugin version: [...]
Organization and test account (role): [...]
Data source name / UID: [...]
Time span: from [...] -> to [...] ; timezone [...]
Variable selections (values, not just display text): [...]
Single/Multi/All settings and custom all value: [...]
Panel width / Max data points / Min interval / Min step: [...]
Queries A/B/C enabled or hidden: [...]
Timestamp when test was run: [...]
~~~

If another engineer re-tests under a relative `Last 1 hour`, numbers will shift with wall-clock time. To compare two runs accurately, switch to an **absolute time range** and capture it. For panels using `$__interval`, panel width also changes values.

### Step 2 — Check each variable's definition and preview

Open the dashboard editor and **Variables** (navigation varies by version). For each variable referenced by the query:

1. Verify **Name** matches the query reference and inspect how `value` differs from `text`.
2. Inspect the option query, regex filter, sort order, and refresh policy.
3. Test Single, Multi-value, and All if enabled. Record both display text and underlying values.
4. For chained variables, change the parent variable and confirm the child refreshes and holds a valid selection.
5. For data source variables, confirm the exact data source/UID after switching; do not infer from similar names.

**Variable preview proves options can load**, not that the panel query formats them correctly. If selecting "All" gives no data, inspect the actual post-interpolation expression.

### Step 3 — Run the panel and open Query Inspector

Open **Edit** on the target panel and check the query refId (usually A, B, ...). Open **Query inspector / Inspect queries** from the query editor or the panel's **Inspect** menu depending on version; click **Refresh** or re-run the query to capture a fresh request/response.

Common tabs:

| Tab | Useful evidence |
|---|---|
| **Query** | Request and response; some fields contain interpolated `expr`/query string or payload sent to the data source plugin. |
| **Data** | Raw returned data, series, row counts, and timestamps. |
| **JSON** | Data frames and field schemas; reveals field types, labels, and results before chart rendering hides them. |
| **Stats** | Query duration, payload/result counts; flags overly expensive queries. |
| **Error** (when present) | Execution error details; appears depending on outcome and version. |

**Note:** tab names and Query Inspector contents vary across Grafana versions and data source plugins. Do not assume every Query Inspector exposes a single "final query" field. For SQL, check **Generated SQL** in the query editor/plugin (if available), or inspect executed queries at the database with authorized access.

### Step 4 — Compare "before" and "after" interpolation

Compare across four columns:

| Component | Template query | Expected after interpolation | Actual observed |
|---|---|---|---|
| `job` | `job=~"${job:regex}"` | `job=~"(checkout\|payments)"` | Read expression/query field in inspector |
| `$__rate_interval` | `[$__rate_interval]` | E.g., `[1m]` under matching config | Read window sent by plugin; verify scrape/Min step |
| Time range | `Last 15m` | Concrete From/To | Read request timestamps, step, timezone |
| Data source | Variable picking Prometheus A | Right environment UID/endpoint | Read UID from query model and data source config |
| Output | Expected counter/rate | Series carrying matching labels | Data tab and raw response |

If a template containing `${service}` still **appears verbatim** in the query field received by the backend after sending, verify variable name, escaping, field placement, plugin template-variable support, and serialization format. Conversely, if that literal text sits in a **description field** rather than the executed query, it does not prove a bug: identify which field the backend actually executes.

### Step 5 — Re-run the equivalent query in Explore and at the backend

Using the same data source, time range, and query options, run the verified expression in **Explore**. Compare label sets, series counts, timestamps, and point counts. If Explore returns data while the panel remains empty:

- Check whether queries A/B are hidden or conditional.
- Inspect **transformations**, expressions, overrides, filters, and field types.
- Check visualization choice; log records will not necessarily plot properly on a Time series panel.
- Verify whether the dashboard's permissions and data source UID match Explore.

If the backend returns no data for the already-expanded expression, check filter predicates, time range, selectors, retention, ingestion, or metric/label names. At that point, the issue may **have nothing to do with interpolation**.

### Step 6 — Record minimal evidence

Save the template query, **observed post-interpolation expression** (or mark as unverified), variable selections, time span, data source, response/error, and conclusion. Before sharing, **redact tokens, cookies, passwords, tenant details, or sensitive data** that may appear in URLs, headers, SQL, or response JSON. Query Inspector outputs can contain such secrets.

## 6. Example A — Prometheus: Multi-value, regex, and time macros

Suppose Prometheus scrapes `http_requests_total` with `job` values `checkout`, `payments`, `api.prod`, and `status` holding HTTP codes. Create a Query dashboard variable `job` from Prometheus, type **Label values**, label `job`, metric `http_requests_total`. Enable **Multi-value** and **Include All option**.

The panel tracks error rate by service:

~~~promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"${job:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

`status` here is an illustrative label name; another exporter may use `code` or `status_code`. Check actual labels in Explore.

| `job` variable selection | Post-interpolation matcher to verify | Meaning |
|---|---|---|
| `checkout` | `job=~"checkout"` | Filters a single job. |
| `checkout` + `payments` | Two regex branches `checkout` and `payments` | Uses regex alternation to match both jobs. |
| `api.prod` + `payments` | Two regex branches `api.prod` (escaped dot) and `payments` | Dot in job name must be treated as a literal character. |
| All, custom All empty | Combines all available values as regex | Value list depends on variable query and refresh. |
| All, custom All = `.*` | `job=~".*"` | Can produce very broad queries; monitor cost. |

Example actual regex to look for in Query Inspector:

~~~promql
http_requests_total{job=~"(checkout|payments)"}
~~~

**Mistake 1 — using `=` instead of `=~`** when selecting two services:

~~~promql
http_requests_total{job="${job}"}
~~~

If Grafana interpolates `(checkout|payments)`, the `=` operator searches for a label literally equal to that string, usually matching nothing. Fix to `job=~"${job:regex}"`, then confirm the resulting expression.

**Mistake 2 — using `:raw` inside a regex matcher:**

~~~promql
http_requests_total{job=~"${job:raw}"}
~~~

Multi-value can expand to `checkout,payments` (comma-separated) instead of regex alternation. Values with `.`, `+`, or `(` can break matching. `:regex` is the right format.

**Mistake 3 — `rate()` output shifts when changing time ranges:** inspect expanded `$__rate_interval`, Min step, real scrape interval, Max data points, and panel width. Interpolation may be fine while the rate window becomes too short to span enough samples. Inspect the raw counter and `rate()` query in Explore over the same span.

Practice routine: pick one job, Query Inspector → Query → verify `expr` for refId A; pick two jobs and refresh; test `api.prod`; then inspect Data/Stats for series counts and labels instead of looking only at plotted curves.

## 7. Example B — Loki: stream label variables vs. JSON filters

Suppose logs carry stream label `service_name="checkout"`, while `level` lives inside the JSON log **payload**:

~~~json
{
  "service_name": "checkout",
  "level": "error",
  "message": "payment request timed out",
  "trace_id": "54c937245b294a43b054b808b90a2f21"
}
~~~

Create `service` (Multi-value) and `level` (Custom: `info,error`). Query to display logs:

~~~logql
{service_name=~"${service:regex}"} | json | level=~"${level:regex}"
~~~

With `service = checkout, payments` and `level = error`, expected expression:

~~~logql
{service_name=~"(checkout|payments)"} | json | level=~"error"
~~~

`{service_name=~...}` selects streams; `| json` extracts fields from log lines; `level=~...` filters extracted fields. If `service_name` only appears inside JSON and is **not a stream label**, the initial selector matches nothing regardless of valid interpolation. Verify real stream labels before adjusting queries.

To count error logs over a time window:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}"}
    | json
    | level="error"
    [$__interval]
  )
)
~~~

When `$__interval` changes with time range or panel width, counts aggregated per step also change. Verify the actual window in the sent request.

| Symptom | Check |
|---|---|
| LogQL throws syntax error under Multi-select | Does the interpolated query have valid regex/quotes? |
| Raw query has logs, adding `\| json \| level="error"` yields empty | Does JSON parse cleanly and does `level` match exact value/case? |
| Selecting All returns huge results | What is the expanded All regex? How many streams are scanned? |
| Selecting `checkout` still shows no logs | Does stream label `service_name` exist, and is the time range right? |
| Logs contain `trace_id` but Tempo link fails | Check derived fields, trace ID, Tempo UID, time range, and ingested traces. |

**Valid interpolation does not guarantee valid filtering semantics.** The substring `error` inside `message` does not automatically correspond to `level="error"` in a JSON field.

## 8. Example C — PostgreSQL: SQL strings and multi-value interpolation

Suppose the database has table `request_events(occurred_at TIMESTAMPTZ, service TEXT, status_code INTEGER)`. Create a multi-select `service` variable. Query counting events per minute:

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1 ASC;
~~~

Selecting `checkout` and `payments` produces:

~~~sql
AND service IN ('checkout','payments')
~~~

For a value containing a single quote like `o'hare`, `:sqlstring` escapes it to:

~~~sql
AND service IN ('o''hare')
~~~

**Do not** write `service IN ('${service:sqlstring}')`; `:sqlstring` already wraps each value in single quotes. **Do not** use `:csv` for string columns, because `IN (checkout,payments)` can be interpreted as column identifiers. And `:raw` is unsafe for SQL containing user-controlled variables.

To inspect SQL reliably:

1. Read variable selections and interpolated query in Query Inspector.
2. Open **Generated SQL** in the editor/plugin when supported, or inspect database query execution logs with authorized permissions, to verify how `$__timeGroupAlias` and `$__timeFilter` expanded.
3. Check `WHERE`, timestamps/timezone, time span, and row count; re-run on a test environment with a read-only role if permitted.
4. Compare the raw data table with the panel. If SQL returns 100 rows while the panel says No data, inspect the time field, query format, and transformations.

**All in SQL must be designed intentionally.** Default All may expand to `IN ('a','b',...)`. Yet Custom all value = `.*` from Prometheus becomes literal `'.*'`, which does not mean "every service" in SQL. To skip filtering on All, use a pattern/variable mechanism appropriate to the data source, paired with permission and performance checks. Avoid uncontrolled dynamic SQL strings to simulate All.

## 9. Example D — Tempo and logs/traces linking

For a **single-select `service` variable**, where the Grafana/Tempo version supports template variables in the query, an example TraceQL query is:

~~~traceql
{ resource.service.name = "${service}" }
~~~

Selecting `checkout` yields:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Verify the sent query directly, since TraceQL variable support and escaping can vary by plugin/version. If values contain double quotes or Multi-value is enabled, craft the expression accordingly; never casually drop in `:raw`.

Even a properly interpolated query may return no traces due to **sampling, ingest delay, retention, service name mismatch, or time range**. For log → trace links, verify the `trace_id` extracted from logs, target Tempo UID, target time range, and query permissions. This is a separate chain of conditions from interpolating `service` into TraceQL.

Practice: locate a Loki log containing `trace_id`, open that ID directly in Tempo Explore, and compare against a query filtering by `service`. If lookup by ID succeeds while the service query returns empty, investigate syntax, resource attributes, time range, and search capabilities before concluding traces do not exist.

## 10. Dashboard variable test matrix

Every panel query should be tested across all variable states real users might pick:

| State | Sample value | What to observe |
|---|---|---|
| Single | `checkout` | Query carries one value and filters properly. |
| Multi | `checkout`, `payments` | Regex alternation in PromQL/LogQL; quoted literal list in SQL. |
| Default All | Select All, custom All blank | Lists current options; does not automatically strip WHERE. |
| Custom All | Custom All = `.*` | Does backend syntax understand this sentinel? Is the query too broad? |
| Regex characters | `api.prod`, `api+prod` | `:regex` escapes `.` and `+` properly. |
| SQL quotes | `o'hare` | `:sqlstring` produces `'o''hare'`. |
| Empty or stale | Child variable loses valid selection after parent change | Does it produce an empty, broken, or overly broad query? |
| URL value | `var-service=payments` | Does the dropdown actually show payments after page load? |
| Time range change | 15 minutes → 24 hours | `from`, `to`, `$__interval`, `$__rate_interval`, and step update properly. |
| Data source switch | staging → prod | Request and UID genuinely hit the authorized target source. |

With **chained variables**, changing parent `namespace` can leave child `pod` holding a stale nonexistent value. Verify dependency refresh and selection pairs after updates; do not inspect only the parent query.

With **repeated panels**, panel copies can interpolate under distinct variable contexts. Open Query Inspector on the specific repeated instance under inspection; do not inspect only the template panel in the editor.

## 11. Valid query, wrong panel: inspect transformations and expressions

Suppose a SQL query interpolates `service='checkout'` accurately and returns:

~~~text
Time                     service     errors
2026-12-08T03:00:00Z     checkout    2
2026-12-08T03:01:00Z     checkout    4
~~~

If the panel applies a **Filter data by values** transformation requiring `errors > 10`, the resulting table will have **zero rows**. That is a transformation/display-condition issue, not an interpolation failure.

When this happens:

1. Compare Query Inspector → **Data/JSON** against panel output.
2. Check refIds **A, B, C**, which queries are hidden/disabled, and which expressions depend on which refIds.
3. Inspect transformations such as **Filter**, **Reduce**, **Join**, **Organize fields** and their effect on Time fields, labels, and NULL values.
4. Check panel type, units, overrides, legend, thresholds, and data links.
5. Compare against Explore using the same data source and **absolute time range**; Explore does not carry the panel's transformations.

A "No data" chart may stem from empty backend output, join row drops, mismatched types, or a visualization incompatible with the frame shape. Identify the right layer before editing the query.

## 12. Post-interpolation performance and data scope

A valid query with All selected can fetch huge series sets:

~~~promql
sum by (instance) (
  rate(http_requests_total{job=~"${job:regex}"}[$__rate_interval])
)
~~~

If `job = All` covers hundreds of services, the result can be massive. Loki `{service_name=~".*"}` may scan many streams; SQL `IN (...)` with hundreds of values generates long, heavy queries. In Query Inspector, compare **Stats**, series/row counts, response time, step, data limits, and timeout/rate-limit errors.

Do not widen time ranges or fall back to `.*` as a default "fix" for No data. First confirm the query scope truly matches the observation goal. Dashboard variables are not an authorization layer; access control must live at the data source/backend.

## 13. Symptom-based diagnosis

~~~mermaid
flowchart TD
  A[Panel has wrong data or No data] --> B{Variable preview and selection valid?}
  B -- No --> B1[Fix options, dependency, and refresh]
  B -- Yes --> C{Query interpolated properly?}
  C -- No --> C1[Fix variable name, format, and escaping]
  C -- Yes --> D{Query valid for backend?}
  D -- No --> D1[Fix operators, quoting, and macros]
  D -- Yes --> E{Backend returns data in time range?}
  E -- No --> E1[Check labels, ingestion, retention, and permissions]
  E -- Yes --> F{Frames still have data after transformations?}
  F -- No --> F1[Check filters, joins, and field types]
  F -- Yes --> G[Check visualization and record evidence]
~~~

| Symptom | Likely cause | First check |
|---|---|---|
| Single works, Multi is empty | Used `=` instead of `=~` or wrong quoting | Compare Query tab across both states. |
| `api.prod` filters wrong | Unescaped dot in regex | Try `:regex`, inspect expression. |
| SQL syntax error on Multi-select | Used `:csv` or manually quoted `:sqlstring` | Inspect Generated SQL and `IN` clause. |
| Selecting All returns massive data | Overly broad custom All or regex | Inspect actual matcher and series count in Stats. |
| Chained variable returns No data | Stale child value | Refresh child options and record value pairs. |
| Explore has data, panel is blank | Transform/filter/refId/UID mismatch | Compare raw frames vs. panel data. |
| `rate()` loses data after range change | Mismatched Min step / scrape interval | Check `$__rate_interval` and raw counter. |
| Logs → traces link yields empty | Wrong ID, UID, range, or sampling | Open trace ID directly in Tempo Explore. |
| Query Inspector hides final SQL | Backend/plugin expands macros later | Inspect Generated SQL or authorized backend query logs. |
| Valid query returns 403 | Data source/backend permissions | Check error message, role, and organization/tenant. |

## 14. Practice: fixing three panels sharing one variable

You maintain the **Checkout Observability** dashboard with a `service` variable having options `checkout`, `payments`, and `api.prod`. Selecting `checkout` shows data; selecting two values leaves Prometheus and Loki empty while PostgreSQL throws an error.

Three initial queries:

~~~promql
sum(rate(http_requests_total{job="${service}"}[$__rate_interval]))
~~~

~~~logql
{service_name="${service}"}
~~~

~~~sql
SELECT $__timeGroupAlias(occurred_at, '1m'), COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN ('${service:csv}')
GROUP BY 1 ORDER BY 1;
~~~

**Task:** pin an absolute time range, test Single/Multi/All, open Query Inspector for each panel, record the actual queries, explain the bugs, and fix them.

Suggested Prometheus fix:

~~~promql
sum by (job) (
  rate(http_requests_total{job=~"${service:regex}"}[$__rate_interval])
)
~~~

Suggested Loki fix:

~~~logql
{service_name=~"${service:regex}"}
~~~

Suggested PostgreSQL fix:

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1 ASC;
~~~

**Mandatory verification:** after fixing, test `checkout` and `payments` together; test `api.prod` and verify regex dot escaping; test All using each source's proper mechanism. In Data/JSON or Explore, verify the **actual result set**, not merely that the query parsed cleanly. If one source genuinely has no `api.prod` service, No data is the right result rather than proof of an interpolation failure.

Report template:

~~~text
Dashboard / panel / query refId:
Grafana and data source/plugin version:
Account / role / organization:
Data source UID:
Time range (absolute) / timezone:
Variable name, type, and text/value:
Single/Multi/All; custom All value:
Query before interpolation:
Observed post-interpolation query (or unverified):
Expanded macros, if verifiable:
Query result: series/row counts, labels, timestamps:
Error, status, response:
Affecting transformations or expressions:
Conclusion: INTERPOLATION / QUERY / DATA / PERMISSION / TRANSFORM / UNKNOWN
Fix and confirmation test:
~~~

Do not include tokens, cookies, auth headers, sensitive tenant identifiers, or customer log payloads in shared reports.

## 15. Pre-save dashboard checklist

- [ ] Identified exact dashboard UID, panel, query refId, and data source UID.
- [ ] Checked text/value, refresh, and variable dependencies.
- [ ] Tested Single, Multi, All, special characters, empty states, and URL selections.
- [ ] Used `:regex` for regex matchers and `:sqlstring` for SQL literals; avoided uncontrolled `:raw`.
- [ ] Opened Query Inspector after refresh, identified the **executed query field**, and noted anything unverified.
- [ ] Verified time range, `$__interval`, `$__rate_interval`, and Generated SQL where applicable.
- [ ] Compared raw data frames against post-expression/transformation outputs.
- [ ] Distinguished query bugs from data source, ingestion, permission, retention, or visualization issues.
- [ ] Evaluated cardinality, performance, and permissions when selecting All or long spans.
- [ ] Recorded reproducible evidence with sensitive details redacted.

A panel is fully verified only when the learner can trace **from variable selection through interpolated query, execution output, and displayed data**. That discipline underpins reliable use of panels, variables, transformations, and metrics–logs–traces links in Grafana during incident analysis.

## 16. Official references

- Grafana — Variable syntax and format options: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/
- Grafana — Variables, Multi-value, and Include All: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/
- Grafana — Panel inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/
- Grafana — Explore Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana — Prometheus template variables and `$__rate_interval`: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — PostgreSQL template variables: https://grafana.com/docs/grafana/latest/datasources/postgres/template-variables/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — TraceQL: https://grafana.com/docs/tempo/latest/traceql/

The `latest` pages serve as reference points. On any real deployment, check the **running Grafana and data source plugin versions** before applying UI or interpolation assumptions.
