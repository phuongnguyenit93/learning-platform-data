# Variable Formatting, Escaping, and Interpolation Across Query Languages in Grafana

## 1. Why Dashboard Variables Cannot Be Substituted Like Plain Strings

**Dashboard variables** let viewers switch `service`, `environment`, `cluster`, or `namespace` without editing every panel query. However, a selection like `checkout` can appear in vastly different syntactic contexts: a PromQL label matcher, a LogQL stream selector, a TraceQL resource attribute, a SQL string list, a Lucene expression, or a URL parameter. **The exact same value cannot be inserted safely and accurately using the same format everywhere.**

This lesson belongs to the **Dashboard Variables** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. In a Grafana setup querying and visualizing **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, learners apply variables across Explore, panels, transformations, data links, permissions, and provisioning to investigate incidents. The skill here is mastering **variable formatting, escaping, and interpolation per query language**, not merely getting dropdowns to render.

After this lesson, learners can:

1. Distinguish **variable value**, **display text**, and the **final interpolated string in the query**.
2. Use `$var`, `${var}`, and `${var:format}` in the right contexts.
3. Choose appropriate formatters for **PromQL, LogQL, TraceQL, SQL, Lucene**, and URLs, recognizing data source and plugin limits.
4. Explain why **Multi-value**, **Include All**, quotes, regexes, and special characters can break queries.
5. Inspect interpolated queries via Grafana Explore / Panel editor / Query inspector, distinguishing `No data` from syntax errors and scope bugs.
6. Avoid treating variable interpolation as SQL injection protection, tenant authorization, or data security.

> **Core rule:** Identify **what syntactic construct the variable sits inside** (string literal, regex, SQL list, URL parameter, identifier...). Pick the **matching formatter**, inspect the actual sent query, and validate results. A query that executes without syntax errors is not necessarily filtering the right data.

## 2. Where Does Variable Interpolation Happen?

Grafana tracks user selections in dashboard variables; when a panel runs a query or renders a link, Grafana/the plugin **interpolates** variable placeholders into strings suited to the generated request. Exact capabilities and escaping rules depend on the **data source plugin**, variable type, version, and chosen formatter.

```mermaid
flowchart LR
    S[Dropdown<br/>service: checkout, catalog]
    V[Dashboard variable<br/>value / text / multi-value]
    F[Context-aware formatter<br/>regex / sqlstring / lucene ...]
    Q[Interpolated query<br/>PromQL / LogQL / SQL / TraceQL]
    D[Backend returns data<br/>per labels, time, permissions]
    P[Panel / Explore<br/>renders results]
    S --> V --> F --> Q --> D --> P
```

Suppose a dashboard variable `service` holds `checkout` and `catalog`:

| Target context | Conceptual interpolation | Meaning |
|---|---|---|
| Prometheus label **regex** | `service=~"checkout\|catalog"` (or equivalent group pattern) | Match either service |
| SQL `IN (...)` | `service IN ('checkout','catalog')` | Match multiple SQL strings |
| Dashboard URL | `var-service=checkout&var-service=catalog` | Pass both selections via query parameters |
| Display prose | `checkout + catalog` or UI text formatting | Human reading only—**never** insert as a selector |

These rows show **conceptual representations**, not a guarantee that every plugin produces identical character-for-character strings. Query builders and Grafana versions may add parentheses, extra escaping, or alternative transport forms. The right habit is **inspecting the actual post-interpolation string**.

## 3. Reference Syntax and Formatter Concepts

### 3.1. Three Common Forms

```text
$service
${service}
${service:regex}
```

- `$service`: shorthand, convenient when adjacent characters are unambiguous.
- `${service}`: braced form, recommended when adjacent to text or to clarify where the variable name ends.
- `${service:format}`: asks Grafana to apply a **specific formatter** before substitution.

For instance, appending `_requests_total` is clearer as `${metric}_requests_total` than `$metric_requests_total` (which could be parsed as **a different variable name**).

Legacy syntax like `[[service]]` may still appear in old dashboards, but avoid it in new work unless required for legacy compatibility. Prefer braced references, especially with formatters.

### 3.2. Display Text Differs from Query Value

A variable can separate **text** shown to users from **value** used in queries, e.g.:

| Dropdown text | Actual filter value |
|---|---|
| Checkout API | `checkout` |
| Product Catalog | `catalog` |
| Payments (prod) | `payment` |

Panel titles can use `${service:text}` for readability, whereas queries normally require backend **values** like `checkout` rather than "Checkout API". When Multi-value is enabled, `:text` formats multiple display labels together—**never** treat that output as a regex or SQL list.

### 3.3. Essential Formatters to Know

| Formatter | Purpose | Context example |
|---|---|---|
| `:regex` | Escapes regex metacharacters and combines multi-values as regex | `label=~"${service:regex}"` |
| `:sqlstring` | Formats strings as **SQL string literals**, escaping single quotes per SQL rules | `IN (${service:sqlstring})` |
| `:singlequote` | Wraps strings in single quotes with specific escaping rules | Use only when source grammar matches; not a universal swap for `:sqlstring` |
| `:doublequote` | Wraps strings in double quotes per Grafana rules | Sources expecting double quotes; verify exact syntax |
| `:csv` | Joins values with commas **without turning them into SQL string literals** | Constrained numeric lists or CSV contexts |
| `:raw` | Skips data-source-specific escaping/formatting | Only for strictly controlled values and understood syntax |
| `:lucene` | Formats value lists for Lucene query syntax | Elasticsearch/OpenSearch in Lucene query mode |
| `:glob` | Formats lists as glob patterns where supported | Data sources supporting glob matching |
| `:pipe` | Joins values with `\|` | Only where expressions explicitly expect pipe joining |
| `:text` | Returns option display text | Titles, descriptions; not a substitute for filter values |
| `:percentencode` | Percent-encodes values for safe placement in URL components | Data links / URLs in matching contexts |
| `:queryparam` | Generates `var-...` query parameters for dashboard variables | Cross-dashboard links |

**Not every plugin supports every syntax or formatter in every field.** Use a modifier only when you understand its effect, and check the interpolated output in your deployed version. Formatters do not change backend data types, enforce permissions, or rescue syntactically misplaced placeholders.

## 4. Three Types of Escaping Often Confused

### 4.1. Escaping for **Regex**

In regular expressions, `.`, `*`, `+`, `?`, `(`, `[`, and `|` carry special meaning. If a service is named `api.v2`, an unescaped regex `api.v2` matches `apixv2` because `.` means "any character".

With `:regex`, dots in **values** are normally escaped as `api\.v2` to match literally. When Multi-value picks `api.v2` and `checkout`, the formatter builds an alternation pattern rather than joining `api.v2,checkout` into a regex matcher.

### 4.2. Escaping for **Query Language String Literals**

A value `O'Reilly` must become a properly escaped **SQL string literal**:

```sql
WHERE customer_name IN ('O''Reilly', 'Acme')
```

PromQL, LogQL, and TraceQL each follow different **string literal rules** from SQL. Regex escaping **does not automatically equal** escaping quotes or backslashes inside a quoted string containing a regex. Placing a regex inside `"..."` involves **two grammatical layers**:

1. Build a valid regular expression.
2. Embed that regex validly inside the query language's string literal.

If values can contain `"`, `\`, or newlines, **verify whether the plugin escapes both layers**. A regex formatter does not guarantee arbitrary strings are safe in every syntactic slot.

### 4.3. Encoding for **URLs**

Spaces, `&`, `?`, `#`, `=`, or Unicode break URL structure if concatenated verbatim. URL percent-encoding is **completely different** from regex or SQL escaping; use `${service:percentencode}` or `${service:queryparam}` in the right URL contexts.

**Never use `:raw` to "fix" escaping errors.** Raw might make a simple example pass while letting special characters alter query semantics or introduce injection risks.

## 5. Configuring Variables Before Writing Queries

In Dashboard settings → Variables (menu varies by version), authors create **Query**, **Custom**, **Text box**, **Constant**, **Data source**, or other variable types. This lesson focuses on interpolating those **values** into queries.

Example Prometheus `service` variable when the plugin supports classic/label-values queries:

```text
Name:        service
Type:        Query
Data source: Prometheus-prod
Query:       label_values(http_requests_total, service)
Multi-value: enabled
Include All: enabled (verify how All expands)
```

`label_values(...)` above is **Grafana/Prometheus plugin variable query syntax in supported modes**, not a PromQL expression for panels. Editor options, query types, and API calls depend on the plugin version.

### 5.1. Multi-Value Changes Syntactic Requirements

With a **single-select** variable, `service="checkout"` is straightforward. Once **multi-select** is enabled, a placeholder can expand into:

- **Regex alternations** for `=~` in PromQL/LogQL.
- **SQL literal lists** for `IN (...)`.
- **Lucene OR expressions** in Lucene query mode.
- **Repeated URL parameters** for cross-dashboard links.

Enabling **Multi-value changes query semantics**—re-test every query and panel using that variable, not just the dropdown.

### 5.2. Include All Is Not a Real Data Value

With `Include All`, Grafana expands All into **all currently loaded options** or a configured **Custom all value**. A custom all value like `.*` suits a **regex label matcher** (within bounds), yet **breaks** inside SQL `IN (' .* ')` or exact equality `service=".*"`.

Never assume a single global custom all value works simultaneously across Prometheus, Loki, SQL, and TraceQL. When a dashboard spans heterogeneous sources, design source-appropriate variables/queries or verified All handling per plugin.

**Note:** Custom all values in Grafana may **not be auto-escaped**, depending on interpolation rules—especially critical with `:regex` or inside quoted expressions. Keep custom values team-controlled and inspect post-interpolation queries.

### 5.3. Chained Variables and Dependent Values

For `environment` → `cluster` → `namespace` → `service`:

1. Picking `environment=prod` narrows `cluster`.
2. Picking `cluster` narrows `namespace`.
3. `namespace` narrows `service`.
4. Changing an upper-level variable must refresh or revalidate lower-level selections.

If `service` becomes empty while a panel holds a stale query, viewers see `No data` even though telemetry exists. Choose an appropriate **refresh policy** and inspect each variable's query. Chained variables never replace access control: users unauthorized for another tenant must still be blocked by the backend even if they edit query parameters.

## 6. Prometheus / PromQL: Equality for Single Value, Regex for Multi-Value

Suppose Prometheus has counter `http_requests_total` with labels `environment`, `service`, and `status`. Treat these as **examples to verify in Explore** before production deployment.

### 6.1. Single Service Selected

```promql
sum(
  rate(
    http_requests_total{
      environment="${environment}",
      service="${service}"
    }[$__rate_interval]
  )
)
```

`=` is the **label equality matcher**; it makes sense when the variable holds **one value** and interpolates into a **valid PromQL string literal**. If service names contain quotes/backslashes or come from free-form text variables, verify PromQL string escaping rather than assuming surrounding quotes cover all inputs.

### 6.2. Multiple Services Selected

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Key points:

- `=~` is the **regex label matcher**, suited for regex alternations.
- `:regex` handles metacharacters in **values** and multi-selections.
- `sum by (service)` **preserves the `service` label** for separate lines; `sum(...)` collapses into one total.
- `$__rate_interval` is Grafana's built-in Prometheus helper for `rate()` windows, **distinct** from user-defined `service`.

When `checkout` and `catalog` are selected, interpolation must preserve "either service". Never leave `=` in place with Multi-value enabled, as the regex alternation becomes **one nonexistent literal value**.

### 6.3. Testing Names with Dots and Special Characters

Suppose two services exist: `api.v2` and `apixv2`. With:

```promql
up{service=~"${service:regex}"}
```

Selecting `api.v2` must interpolate so the matcher **matches the literal dot** rather than matching `apixv2`. Use `:regex` and inspect the sent query. Whenever values contain characters affecting both string literals and regex, test directly instead of guessing escape sequences.

### 6.4. Include All in PromQL

With custom All value `.*`, the query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

matches broad label values when All expands to a valid regex. **Never switch the matcher to `=`**: `service=".*"` searches for the literal label `.*`. Furthermore, broad matchers can spike cardinality/cost or pull unintended series (including series missing the label, depending on expression); always pair with `environment`, `cluster`, or source scoping.

## 7. Loki / LogQL: Label Regex vs. Log Content Filtering

Loki separates **stream selectors** from **pipeline filters**. The same variable behaves differently across those two positions.

### 7.1. Filtering Service/Namespace via Stream Labels

```logql
{environment="${environment}", service=~"${service:regex}"}
```

When Multi-value is active, `=~` with `:regex` suits **stream label matchers**. Verify `environment` and `service` are real Loki stream labels; they may differ from Prometheus label names.

To compute **timeout log line rate** by service:

```logql
sum by (service) (
  rate(
    {environment="${environment}", service=~"${service:regex}"}
      |= "timeout"
    [5m]
  )
)
```

The result is **log lines/second**, not HTTP requests/second or 5xx ratio. Keep titles and thresholds aligned with units; sharing one `service` variable across panels does not make their metrics share the same quantity.

### 7.2. Searching Log Content Is Not Label Matching

`|= "timeout"` searches a literal substring inside log lines; `|~ "pattern"` evaluates a regex pattern. Adding a `term` variable:

```logql
{environment="prod", service="checkout"} |= "${term}"
```

places `term` inside a **LogQL quoted string**. If the value includes `"` or `\`, default interpolation **can break the query** depending on plugin and formatter. Conversely, putting a literal like `a.b` inside `|~` lets `.` act as a regex wildcard.

**Safer practice:** constrain inputs to team-curated choices and avoid splicing arbitrary text into queries; if free text is necessary, verify exact escaping **for both LogQL strings and regexes** on your plugin/version. Never assume `:regex` escapes every LogQL string-literal character.

### 7.3. JSON Parsing and Label Filtering

```logql
{environment="${environment}", service=~"${service:regex}"}
  | json
  | level="error"
```

Here `service` and `environment` are **stream labels**, while `level` is a field **extracted from JSON**. If `level` is actually a stream label—or the JSON lacks that key—adjust the query accordingly. Putting variables in stream selectors vs. pipeline filters carries different syntax and semantics; inspect raw logs before templating.

## 8. Tempo / TraceQL: Watch Templating Support and Attribute Types

A TraceQL expression can filter by resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

If your **Tempo data source/plugin and query mode** support variable interpolation in TraceQL, a **single-value** example is:

```traceql
{ resource.service.name = "${service}" }
```

For **Multi-value**, when TraceQL and the plugin support regex matching on string attributes, test:

```traceql
{ resource.service.name =~ "${service:regex}" }
```

**Never apply mechanically**: confirm Grafana/Tempo template support, TraceQL syntax, attribute types, and the post-interpolation query. `resource.service.name` assumes standard resource attribute naming; use whatever attribute your telemetry actually emits. Interpolating regexes into quoted strings also demands checking string-escaping per Section 4.

When looking up a specific trace ID, that ID **identifies a single trace**, not a regex list of services. Use Tempo's trace-ID lookup rather than stuffing IDs into `resource.service.name`.

**Data limitations:** traces may be missing due to sampling, retention, or broken context propagation. Right variable formatting does not prove every request was recorded; system-wide p95 questions generally require instrumented histogram metrics or verified span-metrics pipelines.

## 9. SQL: Use Dialect-Appropriate Literal Lists, Never Raw CSV

SQL has strict **string-quoting rules**. Example PostgreSQL data source query in Grafana:

```sql
SELECT
  service,
  COUNT(*) AS error_events
FROM http_error_events
WHERE $__timeFilter(created_at)
  AND environment = ${environment:sqlstring}
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY error_events DESC;
```

In this example:

- `$__timeFilter(created_at)` is a **Grafana SQL macro** injecting From/To, not a dropdown variable.
- `${environment:sqlstring}` produces a **SQL string literal** for a single choice; do not wrap extra outer `'` quotes when the formatter already adds them.
- `${service:sqlstring}` emits properly quoted literals suited for `IN (...)` with multi-select.
- Table, columns, and schema are hypothetical; syntax here targets **PostgreSQL** and varies across SQL dialects.

### 9.1. Single Quotes Inside Data

With `O'Reilly` and `Acme` selected, the syntactically safe **SQL literal** clause is:

```sql
WHERE customer_name IN ('O''Reilly', 'Acme')
```

`:sqlstring` is built to double/escape single quotes inside SQL string literals. Never substitute `:csv` to emit `IN (O'Reilly,Acme)`—that is both invalid syntax and unsafe. `:singlequote` uses different escaping rules and is **not universally equivalent** across SQL dialects.

### 9.2. SQL Identifiers vs. SQL Values

`service` inside `WHERE service IN (...)` is a **value**. A variable holding **table names, column names, `ORDER BY` expressions, or raw `WHERE` clauses** sits in an identifier/syntax position where string literal escaping will not produce valid identifiers.

**Never let viewers type free-form table/column names or SQL fragments via `:raw`.** When column switching is needed, restrict choices to a curated allowlist mapped safely on the backend and use a **read-only, least-privilege** database account. Macro/variable interpolation does not replace application-layer parameterized queries where supported.

### 9.3. Multi-Value and Include All with SQL

- For multiple string values like `checkout`, `catalog`, use `IN (${service:sqlstring})` where supported.
- If a variable is strictly **numeric** (`IN (1,2,3)`), `:csv` should only be considered for strongly type-validated values—it is **not** injection protection.
- A PromQL Custom All value `.*` **cannot** be dropped into SQL `IN (' .* ')` to mean "all services".
- If default All expands all values, SQL `IN (...)` lists can become huge, slow, or omit new services absent from the dropdown. Verify All mechanics and design SQL predicates accordingly.
- If a user deselects everything, `IN ()` is invalid SQL; anticipate and test empty selection behavior.

Never patch All with `OR 1=1` spliced from an uncontrolled variable. Design explicit SQL/variable logic aligned with your plugin version and query permissions.

## 10. Lucene, Flux, and Other Languages: Each Context Has Its Own Rules

### 10.1. Elasticsearch / OpenSearch Using Lucene Query Syntax

In **Lucene query** mode, multi-value selections can use `:lucene`, conceptually:

```text
service.keyword:${service:lucene}
```

Lucene uses its own AND/OR syntax, grouping parentheses, and character escaping rules served by `:lucene`. **Never paste PromQL `:regex` or SQL `:sqlstring` into a Lucene query** expecting identical behavior. If the plugin uses **KQL, JSON DSL, or another mode**, syntax and formatters differ; check the active mode.

### 10.2. InfluxDB Flux or Sources with Distinct String Literals

In Flux, a tag-string filter may look like:

```flux
from(bucket: "metrics")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "http")
  |> filter(fn: (r) => r.service == "${service}")
```

This is a **single-value example with team-controlled values**, not a promise that all Flux plugin versions interpolate identically. In Flux, regex literals and double-quoted strings use different escaping; multi-value lists cannot simply be dropped as `a,b` into `==`. If using regex match operators, verify syntax, `/` escaping, quotes, and All handling in Flux grammar.

### 10.3. JSON/API Data Sources or Community Plugins

Some plugins issue JSON bodies, HTTP paths/query parameters, GraphQL, or custom DSLs. **Never assume a Grafana formatter handles JSON escaping or URL encoding in every slot.** For example, `"query": "${service}"` requires valid JSON string escaping, whereas a URL path placeholder requires URL path-segment encoding.

Check documentation and Query inspector for **the exact plugin in use**. Without verified safe escaping, avoid free-form text inputs anywhere they can alter request structure.

## 11. URLs and Data Links: Query Interpolation vs. Forwarding Selections

When jumping from a metrics panel to a logs or traces dashboard, preserve **service, environment, and time range**. Values placed in **URLs** must follow URL encoding, not SQL or PromQL escaping.

### 11.1. Passing Single or Multiple Selections

In Grafana, dashboard link parameters normally take the form:

```text
/d/target-dashboard/overview?var-service=checkout&var-environment=prod
```

With Multi-value, repeated parameters share the same key:

```text
/d/target-dashboard/overview?var-service=checkout&var-service=catalog
```

`${service:queryparam}` generates `var-service=...` parameters, including multi-select repeats where supported. **Do not wrap it inside `var-service=${service:queryparam}`**, which duplicates the key. When building links in the UI, prefer Grafana's built-in **Include current variables / time range** options and test generated URLs rather than hand-crafting query strings.

### 11.2. Percent-Encoding Is Not Regex Escaping

A value like `checkout & payment` contains spaces and `&`. In URLs, `&` splits parameters; appending unencoded values truncates or corrupts the URL. Use `:percentencode` when placing **a value** into a URL component, or `:queryparam` for complete key/value pairs. Never use `:regex` or `:sqlstring` to encode URLs.

### 11.3. Passing Variables Alone Does Not Preserve Incident Context

Even a link with the right `service` may open **Last 1 hour** instead of yesterday's incident window. When building data links, verify:

- From/To (use **absolute** ranges for incident reports), timezone, and Grafana's time-range forwarding.
- Target variable names: `var-service` must match a `service` variable on the target dashboard.
- Loki's `service` label may differ from trace resource `service_name`; map explicitly.
- Data source/backend/tenant permissions: links never grant additional access to recipients.
- Never embed tokens, secrets, or PII in URLs, legends, or query parameters.

## 12. Grafana Time Variables Differ from Dropdown Variables

Grafana supplies several **built-in global variables and macros**, commonly:

| Expression | Context | What to remember |
|---|---|---|
| `$__interval`, `$__interval_ms` | Grafana-derived step/grouping interval | Depends on time range, resolution, and panel settings |
| `$__range`, `$__range_s`, `$__range_ms` | Total length of displayed window | Not automatically the right window for every `rate()` |
| `$__rate_interval` | Prometheus `rate()` helper | Depends on scrape interval/resolution; not a general SQL macro |
| `$__from`, `$__to` | Dashboard window boundaries (formatted per support) | Not automatically timezone-converted date strings in all contexts |
| `$__timeFilter(column)` | Macro in supported SQL plugins | Syntax depends on the SQL data source |

These differ from `${service:regex}` because Grafana calculates them from **query time/state**, not viewer dropdown selections. Do not quote them when queries expect numeric durations, and inspect how plugins substitute them inside string literals.

Prometheus example:

```promql
sum(rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval]))
```

SQL example:

```sql
SELECT service, COUNT(*) AS n
FROM http_error_events
WHERE $__timeFilter(created_at)
  AND service IN (${service:sqlstring})
GROUP BY service;
```

**Never copy macros from one plugin into another language** assuming identical backend syntax.

## 13. Layer-by-Layer Interpolation Debugging

### 13.1. When a Query Returns No Data

Follow this order:

1. Run the query **hardcoded with one known-good value** in Explore (e.g., `service=checkout`).
2. Verify data source, tenant, time range, and permissions.
3. Confirm the variable holds the right **value** (do not confuse with display text when text/value differ).
4. Inspect the **post-interpolation** query using Query inspector, panel editor, or plugin debug views.
5. For multi-value, check operators: `=` instead of `=~`, or SQL `=` instead of `IN`?
6. For Include All, inspect the expanded string: option list, `.*`, or literal `"All"`?
7. If values contain dots, quotes, or backslashes, trace escaping at each grammatical layer.

`No data` can stem from a bad selector, yet it can equally mean **metrics were never emitted, logs were uningested, traces were sampled out, or retention expired**. Never blame formatters for every missing-data case.

### 13.2. When a Query Throws Syntax Errors

| Symptom | Likely cause | Fix direction |
|---|---|---|
| PromQL matcher reads `service="(a\|b)"` | Multi-value paired with **equality** | Switch to regex matcher `=~` and proper formatter |
| Regex matches `apixv2` when only `api.v2` selected | Dot was left unescaped | Use `:regex` and inspect interpolated query |
| SQL errors near `IN (checkout,catalog)` | Unquoted strings | Use `IN (${service:sqlstring})` |
| SQL errors near apostrophe in user name | Broken string literal escaping | Check SQL string formatter, use allowlists/parameterization where available |
| Loki parse error at `"` | Value quotes unescaped in LogQL string | Restrict values to controlled options; inspect actual query |
| TraceQL returns No data on Multi-value | Equality used with list or plugin lacks variable support there | Test single-value first; verify TraceQL and formatter |
| SQL All returns only a service named `.*` | Copied custom All regex into SQL literal | Design SQL-specific All logic |
| URL receives truncated `checkout & payment` | `&` not URL-encoded | Use proper URL formatter |
| Panel errors only after switching namespace | Dependent variable failed to refresh or label differs | Inspect dependency/refresh and real labels |
| Query stalls under All | Expands all values / high cardinality | Narrow scope, Top-N, optimize query and refresh |

### 13.3. Tracing from Value to Final Query String

```mermaid
flowchart TD
    A[Panel error or No data]
    B{Hardcoded query<br/>returns right data?}
    C[Check source, time,<br/>permissions, and telemetry]
    D[Check value/text,<br/>single/multi/All]
    E{Interpolation fits language<br/>and operator?}
    F[Pick regex/sqlstring/lucene,<br/>fix matcher or syntax]
    G{Special characters<br/>or URL insertion?}
    H[Check string escaping,<br/>regex escaping, and URL encoding]
    I[Verify Query inspector,<br/>labels, series count, and output]
    A --> B
    B -->|No| C
    B -->|Yes| D --> E
    E -->|No| F --> I
    E -->|Yes| G
    G -->|Yes| H --> I
    G -->|No| I
```

## 14. Performance, Authorization, and Safety

### 14.1. Filter Variables Are Not Access Controls

Hiding `prod` from a dropdown or defaulting `environment=dev` **never stops** a user from editing URLs/queries or querying other scopes if the backend allows it. Enforce **Grafana data source permissions, service credentials, tenant isolation, and backend authorization**.

Never store secrets, API tokens, passwords, or sensitive user data in dashboard variables. Links carrying URL variables leak into history, logs, and chat threads.

### 14.2. Interpolation Does Not Automatically Prevent Injection

`:sqlstring` produces far safer SQL string literals than `:raw`, yet **it is not a blanket guarantee that running arbitrary dashboard SQL is safe**. Risk depends on source type, plugin, which SQL clauses are interpolated, database permissions, query limits, and how variables are populated.

Safe practices:

- Prefer **curated value lists**; avoid free-form Text box inputs lacking reliable escaping.
- Use proper literal formatters; avoid `:raw` on untrusted input.
- Prevent injecting query structure or identifiers; use parameterized queries at the appropriate layer where supported.
- Connect data sources with **read-only, least-privilege** accounts—never accounts with write/delete rights.
- Enforce RBAC/tenant isolation on the backend; monitor logs and enforce query limits.

### 14.3. Cardinality, Refresh, and All Expansion

Queries like `service=~".*"`, variable queries returning thousands of options, or SQL `IN` clauses with huge lists inflate cost and slow dashboards. Enable Multi-value and All only when operators truly need them. Scope by environment/namespace/cluster, configure Refresh deliberately, optimize aggregations, and verify series counts before putting dashboards on-call.

Variables passed in **data links** should preserve minimum investigation context without leaking sensitive values into URLs. In Loki/Tempo, ingestion lag or sampling can yield incomplete results despite clean selectors—that is a data limit, not a string-formatter bug.

## 15. Lab Exercise: One `service` Variable Across Four Languages

**Hypothetical scenario:** `checkout` and `catalog` in `prod` emit Prometheus metrics, Loki logs, and Tempo traces, plus a PostgreSQL table holding HTTP error events. An additional service `api.v2` tests regex metacharacters. The team wants one dashboard supporting single/multi service selection and cross-signal drilldown.

### Part A — Variable Design

1. Create Query/Custom variable `environment` with value `prod`.
2. Create variable `service` with `checkout`, `catalog`, `api.v2`; enable Multi-value and test Include All.
3. If separating text/value, map text "Checkout API" ↔ value `checkout`; test `${service:text}` in titles and real values in queries.
4. Note any custom All value and evaluate whether it works simultaneously for PromQL, LogQL, and SQL.

### Part B — Prometheus and Loki

5. In PromQL, run selector `service=~"${service:regex}"` alongside `environment="${environment}"`. Pick two services and verify returned series counts and labels against a hardcoded query.
6. Select `api.v2` alone. Confirm it does not match `apixv2` if present, verifying `.` escaping.
7. In Loki, use stream selectors with the same variable plus a literal filter `|= "timeout"`. Contrast regex label matching with quoted log-content filtering.
8. If adding a Text box `term`, test a value containing quotes/spaces in a test environment; document why LogQL string escaping must be verified and `:raw` avoided.

### Part C — TraceQL and PostgreSQL

9. In Tempo, test single-value `resource.service.name = "${service}"`, then test multi-value regex if supported by your version/plugin; inspect interpolated TraceQL.
10. In PostgreSQL, run `service IN (${service:sqlstring})`; pick two values and confirm they expand into two SQL string literals.
11. Build a **non-production** test with `O'Reilly`. Observe properly escaped `'O''Reilly'` rather than using `:csv` for string lists.
12. Pick All and inspect the live SQL query: if custom All is `.*`, explain why `IN ('.*')` does not mean "all services".

### Part D — Links, Permissions, and Debugging

13. Add a data link from a Prometheus panel to the logs dashboard using Grafana's variable/time-range forwarding. Verify two selected services become repeated `var-service` parameters rather than one broken string.
14. Record **post-interpolation** queries across all three panel types plus SQL; verify they match user intent.
15. Test with a user restricted to specific data sources. Confirm changing dropdowns/URLs cannot bypass backend RBAC/tenant rules.
16. When encountering `No data`, check hardcoded query, variable value, matcher, time range, source, and freshness before tweaking formatters.

### Assessment Rubric

| Criterion | Required evidence |
|---|---|
| Variable syntax | Proper `${var}` and `${var:format}` usage |
| Multi-value | PromQL/LogQL use regex matchers; SQL uses literal lists |
| Special characters | `api.v2` regex-escaped; `O'Reilly` SQL-escaped |
| Include All | Understands custom All is **context-specific**, not a universal wildcard |
| TraceQL | Checks template support and attribute types |
| Data links | Passes proper URL variables and time range without mixing URL encoding and regex |
| Reliability | Separates bad filter scopes from missing telemetry |
| Security | Variables do not replace RBAC; raw interpolation is not safe by default |

## 16. Self-Check

1. What is the difference between `${service}`, `${service:text}`, and `${service:regex}`?
2. Why cannot `service="checkout|catalog"` replace `service=~"(checkout|catalog)"` in PromQL?
3. If a service is named `api.v2`, why must the dot be escaped in regex?
4. Why is `:sqlstring` better than `:csv` for `IN (...)` containing `O'Reilly`?
5. Is a Prometheus custom All value `.*` valid inside SQL `IN`?
6. In LogQL `|= "${term}"`, what risk does a `"` character inside `term` introduce?
7. Why can a TraceQL query with valid Grafana placeholder syntax still error or return No data?
8. How does `:queryparam` differ from `:percentencode` and `:regex`?
9. Does changing `environment` to `prod` grant a user permission to query `prod`?
10. When Multi-value selects a hundred services, what cardinality and performance risks must be checked?

**Hints:** (1) default value / display text / regex-escaped; (2) equality matches literals, regex matcher matches patterns; (3) `.` is a wildcard in regex; (4) SQL literals need quote escaping and quoting; (5) no; (6) breaks the quoted string or alters query structure; (7) plugin support, attribute type, escaping, sampling/retention; (8) builds URL key/value params, encodes a value, or formats regex; (9) no; (10) series count, query latency, refresh load, backend limits.

## 17. Takeaway

**A dashboard variable is a value interpolated by Grafana per syntactic context**, not a universal snippet valid across every backend. `${var:regex}` fits **regex matchers** with multi-select; `${var:sqlstring}` formats **SQL string literals**; `${var:lucene}` serves Lucene where supported; `${var:queryparam}` and `${var:percentencode}` handle URLs. `:raw` disables escaping, so use it only on tightly controlled inputs you fully understand. Always keep **regex escaping, string-literal escaping, and URL encoding** distinct—especially around `.`, `"`, `'`, `\`, and `&`. Whenever enabling Multi-value, Include All, or new sources, **inspect the post-interpolation query and live output**, enforce permissions/tenants at the backend, and only then promote the dashboard to operations. That discipline lets Prometheus, Loki, Tempo, and SQL share variables without corrupting semantics or hiding incidents.
