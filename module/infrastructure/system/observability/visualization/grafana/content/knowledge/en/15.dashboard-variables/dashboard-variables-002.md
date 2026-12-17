# Choosing Between Query, Custom, Constant, Text Box, or Data Source Variables

## 1. Objectives and Context

In the **Dashboard Variables** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize metrics from Prometheus, logs from Loki, traces from Tempo, or compatible sources. Dashboards frequently need to be reused across multiple services, environments, and data sources; manually editing every panel to switch scope makes it easy to miss a query and compare mismatched data.

**Dashboard variables** replace concrete values in queries, titles, links, or source selections, letting viewers choose the scope of investigation. Grafana offers multiple variable types; this lesson focuses on **Query, Custom, Constant, Text box, and Data source**. Each serves a distinct purpose rather than simply offering five UI dropdown styles.

For example, a **Checkout Observability** dashboard needs to:

- Pick `staging` or `production` to compare environments.
- List only services or pods that actually emit telemetry.
- Keep `team="commerce"` fixed when a dashboard template is provisioned for a team.
- Enter a request ID quickly to search transaction logs.
- Switch from Prometheus staging to Prometheus production when they are two separate backends.

After this lesson, you can:

1. Choose the variable type based on **where values originate, how often they change, and interaction requirements**.
2. Distinguish **Name, Label, Text, Value**, Single/Multi-value, Include All, and refresh behavior.
3. Use Query variables with Prometheus, Loki, and SQL, and design sensible dependent variables.
4. Use Custom and Constant variables when lists or values are managed by the dashboard.
5. Use Text box variables safely and Data source variables to switch backends accurately.
6. Verify interpolated queries via Query Inspector and handle No data, permissions, and performance.
7. Build a reproducible set of variables for a metrics–logs–traces observability dashboard.

> **Core rule:** If the list must come **from live data** → Query. If it is a **manually curated finite set of options** → Custom. If it is **one fixed value** → Constant. If users need to **type an arbitrary string within allowed bounds** → Text box. If you need to switch **the backend/data source itself** → Data source.

## 2. Decision Diagram and Comparison Table

~~~mermaid
flowchart TD
  A[What needs to change?] --> B{Need to switch data source?}
  B -- Yes --> DS[Data source]
  B -- No --> C{User types the value?}
  C -- Yes --> TB[Text box]
  C -- No --> D{Always keep one config value?}
  D -- Yes --> CO[Constant]
  D -- No --> E{List must query telemetry/DB?}
  E -- Yes --> QU[Query]
  E -- No --> CU[Custom: finite choices]
~~~

| Type | Who supplies values? | Best suited when | Risk if mischosen |
| --- | --- | --- | --- |
| **Query** | Backend via a variable query | Services, namespaces, instances, pods, routes change with data | Empty/stale dropdown if telemetry is missing or refresh is misconfigured |
| **Custom** | Dashboard author | Fixed environments, severities, HTTP methods | New options do not appear automatically when the system changes |
| **Constant** | Author or provisioning process | Team, fixed label group, shared literal | Viewers cannot change it if they ever need another choice |
| **Text box** | Dashboard viewer | Request ID, trace ID, route for ad hoc lookup | Free-form text contains special chars, causes broad queries, or lacks validation |
| **Data source** | Configured data sources in Grafana | Selecting Prometheus staging/production or tenant-specific Loki when configured | Assuming changing source also adjusts incompatible labels/schemas/dependent queries |

**First sanity check:** are you trying to change **a filter value inside one backend** or change **the backend itself**? A Query/Custom variable filters `environment="production"` inside one Prometheus; a Data source variable picks a different Prometheus. The two are not interchangeable.

## 3. Common Concepts Before Creating Variables

### 3.1. Name, Label, Text, and Value

- **Name** is the identifier referenced in queries: `service`, `environment`, `metrics_source`. Keep it short, stable, and distinct from metric names.
- **Label** is the friendly title shown on the dashboard, such as "Service" or "Environment".
- **Text** is the display text of an option, such as "Payments".
- **Value** is the value interpolated into queries, such as `payments`.
- **Current selection** is the active choice, coming from defaults, the URL, or user interaction.

~~~text
Name  = service
Label = Service
Option Text  = Payments
Option Value = payments

Viewer selects "Payments"
Query uses value "payments" with the appropriate formatting.
~~~

Do not assume the backend receives the exact display string shown in the dropdown. Especially for queries returning `__text`/`__value`, Text and Value are explicitly designed to differ.

### 3.2. Variable References and Interpolation

~~~text
$service
${service}
${service:regex}
${service:sqlstring}
~~~

`${service}` clarifies variable name boundaries when adjacent to other characters. `${service:regex}` and `${service:sqlstring}` produce **different output formats**. Interpolation substitutes strings per data source context; it does not automatically guarantee syntactically valid queries everywhere. Always inspect the **interpolated query/request** in the panel's Query Inspector or equivalent inspection view.

### 3.3. Single, Multi-Value, and Include All

These options may be available across several variable types, depending on the Grafana version and variable type:

| Mode | Meaning | What to verify |
| --- | --- | --- |
| **Single** | One selection | Matcher/query expects a single value |
| **Multi-value** | Multiple selections | Query supports regex OR, SQL list, or appropriate formatting |
| **Include All** | Special option representing the set of values | Default All vs. Custom all value; does scope match intent? |
| **Custom all value** | Author-defined string | Does the plugin/backend interpret it with the intended semantics? |

Default All typically interpolates the **currently loaded options**, not automatically "everything in the backend". Custom All such as `.*` works for some regex matchers but does not mean "all values" in SQL `IN ('...')`. Do not enable Multi/All just for UI convenience if the query cannot handle it.

### 3.4. Refresh and Variable Dependencies

Query variables can refresh **On dashboard load** or **On time range change**, plus any version-specific options. Choose refresh by asking: "Do these options depend on the selected time range?" Too-frequent refresh adds query load and slows dashboards; too-infrequent refresh can leave stale pods/services after a rollout.

~~~mermaid
flowchart LR
  A[Dashboard loads or parent variable changes] --> B[Child variable options refresh]
  B --> C[Current value selected/validated]
  C --> D[Variable interpolation]
  D --> E[Panel query]
  E --> F[Metrics/Logs/Traces returned]
~~~

This diagram shows the layers to verify, not a strict execution order across every plugin. After changing a parent variable, check that the child still holds a **valid value**, not just that the dropdown list visually updated.

## 4. Query Variable — Dynamic Lists from Prometheus, Loki, or SQL

### 4.1. When Should You Use It?

Choose Query when options belong to **observed telemetry**: service, namespace, instance, pod, endpoint/route. As telemetry evolves, the Query variable fetches updated options—ideal when dozens of pods rotate on every rollout.

However, **a missing option** does not prove a service does not exist: it may be unscraped, outside the time window, labeled differently, past retention, blocked by data source permissions, or unrefreshed.

### 4.2. Prometheus Query Variable

Suppose metric `http_requests_total` has a `service` label:

~~~text
Type: Query
Name: service
Label: Service
Data source: Prometheus
Query type: Label values
Metric: http_requests_total
Label: service
Refresh: On dashboard load
Multi-value: as needed
Include All: as needed
~~~

Some editor modes / classic templating support the expression:

~~~text
label_values(http_requests_total, service)
~~~

**Note:** `label_values(...)` is **Grafana templating syntax**, not a standard PromQL function to run in the Prometheus query editor or API.

A Prometheus panel using this variable:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

`:regex` pairs with the `=~` matcher when Multi/All is enabled. `$__rate_interval` is a macro provided by Grafana's Prometheus plugin, not a user-defined Query variable.

### 4.3. Loki Query Variable

If Loki streams have a `service_name` label, select the Loki data source, query type **Label values**, and label `service_name`. Log query:

~~~logql
{service_name=~"${service:regex}"}
| json
| level="error"
~~~

Sharing a single `service` variable only works well when **values match across Prometheus and Loki** (e.g., both use `checkout`). Loki can use `service_name` while Prometheus uses `service`; the label names in the queries do not have to match.

If `service_name` only exists inside **JSON log payloads** rather than as a stream label, a Loki label-values variable cannot retrieve it. Check actual labels in Explore before assuming the Query variable is broken.

### 4.4. PostgreSQL Query Variable with Text and Value

Suppose an application table contains `services(display_name, service_key, enabled)`. Query to supply options:

~~~sql
SELECT
  display_name AS __text,
  service_key AS __value
FROM services
WHERE enabled = TRUE
ORDER BY display_name;
~~~

In Grafana plugins/versions supporting `__text` and `__value` conventions, viewers can see:

~~~text
Text: Checkout API    Value: checkout
Text: Payment API     Value: payments
~~~

A SQL panel needs to filter the value list using SQL semantics (see the interpolation section). **A Query variable is not an authorization mechanism.** If the backend returns services the user is not allowed to see, enforce access control at the data source/database rather than merely dropping an option from the list.

### 4.5. When Query Variables Are the Wrong Fit

- Only two environments that stay fixed for months: **Custom** is simpler.
- A dashboard needs a constant `team` value across all panels: **Constant** states the intent more clearly.
- Users have a rare UUID and you should not load millions of UUIDs into a dropdown: **Text box**.
- The goal is changing the Prometheus/Loki backend endpoint: **Data source**, not Query label values.
- The option list is huge or slow to query: consider filtering by parent namespace/service, sorting, narrowing scope, and adjusting refresh.

## 5. Custom Variable — Manually Managed Values

### 5.1. Choosing Custom for a Small, Intentional Set

Suppose a dashboard is deployed for two environments:

~~~text
Type: Custom
Name: environment
Label: Environment
Values: staging, production
Default/current: staging
~~~

Prometheus panel (Single only):

~~~promql
up{environment="${environment}"}
~~~

If Multi/All is enabled, switch to the appropriate regex matcher:

~~~promql
up{environment=~"${environment:regex}"}
~~~

A Custom variable **will not automatically add `canary`** when a new environment appears; you must update the list in the dashboard editor or provisioning. This is beneficial when options must be governed, though it must never replace backend access control.

### 5.2. Text : Value Pairs

In supported versions, Custom variables can define display–value pairs:

~~~text
Production : production, Staging : staging
~~~

The viewer picks "Production" and the query receives `production`. Always check **Preview of values** in the editor to verify pairs are parsed properly, as UI syntax varies across versions.

### 5.3. Why Not Use Custom for Pods?

A Kubernetes cluster creates and destroys pods on every deploy or autoscaling event. A Custom list quickly goes stale, causing No data and maintenance overhead. A Query variable reading Prometheus/Loki options is far better when telemetry and query permissions are in place.

## 6. Constant Variable — A Fixed Literal in Configuration

Use **Constant** when a value appears repeatedly and viewers should not change it:

~~~text
Type: Constant
Name: team
Value: commerce
~~~

Example panel:

~~~promql
sum(rate(http_requests_total{
  team="${team}",
  service="checkout"
}[5m]))
~~~

When provisioning the dashboard for another team, the author changes `team` once instead of editing every panel. However, Constant **does not hide** the value from anyone allowed to read config, dashboard JSON, or APIs. **Never store API keys, passwords, tokens, or confidential tenant secrets** in a Constant.

| Need | Choice |
| --- | --- |
| Keep one team fixed across the dashboard | Constant |
| Pick one of three teams | Custom or Query depending on source |
| Enter an arbitrary team during an investigation | Text box if controlled |
| Hide a single-option Custom variable to mimic Constant | Works, but Constant expresses intent better |

Constant is a **dashboard configuration** feature, not an authorization layer. Even if a query contains `team="commerce"`, users may still modify URLs/variables where permitted; the backend must enforce proper tenant isolation.

## 7. Text Box Variable — Free-Form Input and Proper Escaping

### 7.1. When Should You Use It?

Text box fits values that are impractical to enumerate: request ID, trace ID, or an ad hoc route lookup. Example:

~~~text
Type: Text box
Name: request_id
Label: Request ID
Default value: empty or a non-sensitive sample ID
~~~

A JSON log might contain `request_id`:

~~~json
{
  "service_name": "checkout",
  "level": "error",
  "request_id": "req-7f3a91",
  "message": "payment timeout"
}
~~~

Simple structured LogQL query for an ID **already constrained to a safe format**:

~~~logql
{service_name="checkout"}
| json
| request_id="${request_id}"
~~~

If the Text box allows quotes, backslashes, regex, or arbitrary strings, the example above needs escaping/validation tailored to LogQL context. Never assume user-entered text is always a safe literal.

### 7.2. Text Box Must Be Treated as Untrusted Input

Values in `var-request_id=...` can arrive via URL and be edited by viewers. In regex, characters like `.`, `*`, `|`, `[`, `(` carry special meaning. When matching **literals**, use the escaping expected by the query language instead of slapping `:raw` everywhere.

With SQL, strictly avoid raw string interpolation into syntax:

~~~sql
-- UNSAFE example: do not use
SELECT *
FROM request_events
WHERE request_id = ${request_id:raw};
~~~

Use the SQL literal formatting appropriate for the PostgreSQL data source with template variables:

~~~sql
SELECT
  occurred_at,
  request_id,
  status_code
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND request_id IN (${request_id:sqlstring})
ORDER BY occurred_at DESC
LIMIT 100;
~~~

`:sqlstring` produces a quoted/escaped string list; it **does not turn arbitrary SQL string assembly into a parameterized query API**. You still need a read-only database role, query timeouts, tenant permissions, input formatting rules, and query cost monitoring.

### 7.3. When Not to Use Text Box

- Choosing from a few standard states: **Custom**.
- Listing live services/pods: **Query**.
- Letting users switch the backend itself: **Data source**.
- Holding a dashboard-wide constant: **Constant**.
- Prompting for secrets or sensitive PII in URLs, logs, or Query Inspector: **never put these in a dashboard variable**.

## 8. Data Source Variable — Choosing the Panel's Backend

### 8.1. When Should You Use It?

Choose **Data source** when viewers need to swap the **configured Grafana data source** itself rather than just filtering labels within one source. Suppose an organization has:

~~~text
Prometheus Staging
Prometheus Production
Prometheus Recovery
~~~

Configure a variable:

~~~text
Type: Data source
Name: metrics_source
Label: Metrics Source
Data source type: Prometheus
Regex filter: optional filter on displayed sources
Current: Prometheus Staging
~~~

In the panel/query **Data source selector**, choose **`$metrics_source`** (or the equivalent variable reference in your version). When a viewer switches to Prometheus Production, the panel query runs against the selected source **if supported by the panel/plugin and permitted for that viewer**.

**Do not put** `job="$metrics_source"` inside PromQL expecting it to change the backend. Grafana's source selector and the PromQL expression sent to the backend operate at **two different layers**.

### 8.2. Data Source vs. Environment Label

~~~mermaid
flowchart TD
  A[Want to view production] --> B{Is production in the same Prometheus?}
  B -- Yes --> L[Custom/Query variable environment]
  L --> M[PromQL filters environment = production]
  B -- No --> S[Data source variable metrics_source]
  S --> P[Panel executes against Prometheus Production UID]
~~~

If all environments live in one Prometheus distinguished by an `environment` label, a **Custom/Query variable** is usually clearer. If they reside in separate Prometheus instances, a Data source variable directly solves the **switch backend** requirement.

Be careful if viewers can simultaneously pick `metrics_source = staging` and `environment = production`: combining both can yield empty results or mismatched scope. Design the UI so users understand which variable switches backends and which filters labels, avoiding contradictory states.

### 8.3. A Dashboard with Metrics, Logs, and Traces

A dashboard may need multiple source types:

| Signal | Data source type | Suggested variable | Where applied |
| --- | --- | --- | --- |
| Metrics | Prometheus | `metrics_source` | PromQL panel data source selector |
| Logs | Loki | `logs_source` | LogQL panel data source selector |
| Traces | Tempo | `traces_source` | Tempo data source picker or supported links |

A **Prometheus** Data source variable does not turn LogQL into PromQL, nor does it switch the data source for Loki/Tempo panels. Each plugin has its own schema, query language, retention, and permission policy.

For multi-source dashboards with formal metrics→logs→traces links, verify data source UIDs and how variables/time ranges are passed in data links. Switching one source does not automatically guarantee Loki and Tempo switched to the same environment.

### 8.4. Distinguishing Access Permissions from Listed Sources

- A Data source variable only lists sources **configured and eligible for display** by type/filter.
- A viewer might lack permission to query the selected source, causing backend/Grafana errors.
- Filtering source names with a variable regex **does not replace** data source permissions.
- A query valid in staging may fail or behave differently in production due to differing metric names, labels, or retention.
- During provisioning, verify data sources are matched accurately by UID/config per environment rather than relying solely on similar display names.

### 8.5. Query Variables Must Reference the New Source

If panels query `$metrics_source` while the `service` variable still queries **Prometheus Staging** statically, the dropdown can list services absent from Production. Check in the **variable editor** that the `service` Query variable is configured to use the **`$metrics_source` data source variable** where supported by the plugin/version.

~~~text
metrics_source = Prometheus Production
service options still fetched from Staging
Panel sends a Staging service value to query Production
=> No data or out-of-scope results
~~~

To fix this, wire the dependency properly, check refresh, and inspect **the active `service` value after switching sources**—not just whether the dropdown shows different options.

## 9. Chained Variables — When One Variable Constrains Another

### 9.1. Purpose of Dependent Variables

A Kubernetes dashboard might have:

~~~text
environment  ->  namespace  ->  service  ->  pod
      |                              |
      +------------------------------+
             scopes for queries
~~~

For example, selecting `environment=staging` narrows namespaces and services to staging. This removes invalid options and avoids overly broad queries.

### 9.2. Example Options Query Dependent on a Parent Variable

Suppose Prometheus metric `http_requests_total` has `environment` and `service`. In Grafana classic templating supporting label-values with a selector:

~~~text
Variable name: service
Type: Query
Source: Prometheus
Classic-style query:
label_values(
  http_requests_total{environment=~"${environment:regex}"},
  service
)
~~~

In newer editors, you may need to pick **Label values** and fill in Metric/Label and filter fields per the UI/plugin. The syntax above illustrates a **Grafana variable query**, not backend PromQL.

A panel referencing both variables:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

If `environment` allows Multi/All, use `=~` with `:regex`. If it is Single only, ensure the formatting still matches. Never give parent and child variables identical or confusing names.

### 9.3. Stale Values After Changing a Parent Variable

~~~text
environment: production
service: checkout

Viewer switches:
environment: staging
service: checkout (stale, does not exist in staging)
~~~

Some setups can produce No data, especially if child options have not refreshed or the current selection is now invalid.

**Verification workflow:**

1. Change the parent variable.
2. Inspect the child's options/preview after the update.
3. Confirm whether the **currently selected value** exists in the new options.
4. Open Query Inspector on a panel and verify both interpolated values.
5. Check that the child Query variable truly references the parent; otherwise changing the parent cannot filter options.
6. If queries fail due to a circular dependency A→B→A, redesign strictly one-way.

### 9.4. Stability and Performance of Dependencies

- Each Query variable step can issue another backend request; deep chains slow down dashboard loading.
- Prometheus label API options queries are not automatically scoped to the dashboard time range unless the query itself carries time semantics; even with refresh on time range change, verify the actual returned scope.
- When a Data source variable changes, dependent Query variables must reference that source variable and re-validate their selection.
- For high-churn pods or instances, scope by environment/namespace/service and apply appropriate sorting/regex filtering.
- Avoid near-duplicate variable names like `env` and `environment` that panels might mix up.

## 10. Variable Interpolation: Matching the Query Language Grammar

One dashboard can use **the same `service` variable** across PromQL, LogQL, and SQL, but **cannot use the same interpolation format** everywhere.

### 10.1. Prometheus — Regex Matcher for Multi/All

~~~promql
sum(rate(http_requests_total{
  service=~"${service:regex}"
}[$__rate_interval]))
~~~

If `service` has `checkout` and `payments` selected, the intended matcher semantics are **checkout OR payments**. An illustrative expanded expression is:

~~~promql
service=~"(checkout|payments)"
~~~

If a selected value contains a dot like `api.prod`, the regex must escape the dot, for example:

~~~promql
service=~"api\\.prod"
~~~

In practice, verify the number of backslashes in the query text and the actual request payload; `.` must match a literal dot, not "any character".

**Never** use `service="${service}"` for Multi-value when output is formatted as regex; `=` checks for an exact literal string and typically returns empty results.

### 10.2. Loki — Label Selector Regex vs. JSON Field Filtering

~~~logql
{service_name=~"${service:regex}"}
| json
| level="error"
~~~

`service_name` inside `{...}` must be a Loki **stream label**; `level` after `| json` is a field extracted from the log line by the parser. If the syntax is valid yet no logs appear, verify stream label names and JSON structure rather than only tweaking the variable.

### 10.3. PostgreSQL — SQL String Literal Lists

Suppose the user selects `checkout` and `payments`. SQL query:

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

Expected filter expansion:

~~~sql
service IN ('checkout','payments')
~~~

`:sqlstring` quotes and escapes each value. If a service is named `o'hare`, its SQL literal becomes `'o''hare'`.

**Do not double-quote** like `IN ('${service:sqlstring}')`, which causes a syntax error. `:csv` does not quote SQL strings; `:raw` skips escaping and easily breaks or becomes unsafe with free-form input.

### 10.4. Comparing Common Formats

| Format | Purpose | Notes |
| --- | --- | --- |
| `:regex` | Literal values escaped and combined as regex for matchers | Use with `=~` or equivalent regex syntax |
| `:sqlstring` | List of string literals for SQL | Usually placed directly inside `IN (...)` without extra outer quotes |
| `:csv` | Comma-separated values, unquoted | Not safe or valid by default for SQL string columns |
| `:text` | Display text of selected options | Does not replace backend query values |
| `:raw` | Skips default formatting/escaping | Use only when input and syntax are fully controlled; avoid with Text box |
| `:queryparam` | Builds URL parameters for dashboard variables | Verify URL encoding and target dashboard |

If a variable has display label **Payments** and value `payments`, `:text` renders "Payments", whereas matchers/filters typically require `payments`.

### 10.5. "All" Needs Backend-Specific Semantics

- **Prometheus/Loki:** Custom all value `.*` can work with `=~` for broad matching, though it widens query scope and can increase cardinality.
- **SQL:** `IN (' .* ')` or `IN ('.*')` is a literal string, **not** all services. If "all" is needed, design the SQL query/variable logic appropriately and verify permissions/cost.
- **Default All:** when Custom all value is empty, Grafana normally expands the currently loaded options. If the options query is filtered, All may **omit** some actual services.
- **Data source variable:** do not assume Multi/All works cleanly across panels/plugins; when switching backends, design a clear Single-select variable and test it.

Always test every All option in Query Inspector. **Never use `.*` to cure No data before understanding which labels are filtering the query.**

## 11. A Shared Variable Set for Metrics and Logs

Suppose Prometheus has label `service`, Loki has label `service_name`, and both share the values `checkout` and `payments`.

| Variable | Type | Options/source | Usage in panels |
| --- | --- | --- | --- |
| `environment` | Custom | `staging`, `production` | Shared `environment` label across metrics/logs if present |
| `service` | Query | Prometheus Label values filtered by environment | Matchers in PromQL and LogQL |
| `team` | Constant | `commerce` | Use only where the source actually has that label/column |
| `request_id` | Text box | Viewer input | Loki `| json` followed by ID match |
| `metrics_source` | Data source | Configured Prometheus sources | Data source selector for PromQL |
| `logs_source` | Data source | Configured Loki sources | Data source selector for LogQL |

**Key risk:** pulling `service` options from Prometheus does not guarantee Loki has logs for every value. The same service may use another label or lack log ingestion. If logs need their own service list, create a `log_service` Query variable backed by Loki instead of mixing sources blindly.

### 11.1. Metrics Panel

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      team="${team}"
    }[$__rate_interval]
  )
)
~~~

### 11.2. Logs Panel

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"}
| json
| level="error"
~~~

### 11.3. Transaction Lookup Panel

~~~logql
{service_name="checkout"} | json | request_id="${request_id}"
~~~

Only use the last query for request IDs **constrained to a safe format**, avoiding arbitrary inputs that could break syntax. If the user leaves the Text box empty, the query may filter `request_id=""` and return No data; clearly document "panel stays empty until an ID is entered" or design appropriate handling.

### 11.4. Linking to Tempo

When logs include `trace_id` and Grafana has derived fields/data links/correlations to Tempo, viewers can jump directly to the corresponding trace. **Trace IDs belong in links or trace lookups**, not as high-cardinality Prometheus labels. Check time range, data source UID, encoding, and permissions on data links; dashboard variables only carry **context**, they do not configure Tempo links on their own.

## 12. URL Variables and Sharing Dashboards

Grafana typically represents variable selections in URLs using `var-<name>=<value>`:

~~~text
var-environment=staging
var-service=checkout
~~~

With Multi-value, multiple `var-service` parameters with the same name may appear depending on how Grafana builds the URL. When sharing links with teammates, verify the **active selections after the page loads**, not just the URL text.

For example, Person A sends a link with `environment=staging`, while Person B assumes they are looking at production and draws wrong conclusions. Every incident report should include:

~~~text
Dashboard UID:
Absolute time range / timezone:
Data source UID(s):
environment (value):
service (value; Single/Multi/All):
request_id (if non-sensitive):
query/refId and screenshot with context:
~~~

Never place tokens, passwords, customer details, or sensitive IDs in URL variables. URLs and query parameters leak into browser history, proxy logs, and shared links. If transaction IDs are sensitive, use a safer lookup workflow rather than passing them in public URLs.

## 13. Workflow for Creating a Variable Set in Grafana

The steps below are a conceptual workflow. Menu names vary across Grafana versions; typically open **Dashboard settings/Edit → Variables** or the corresponding variable manager.

### 13.1. Survey Data Sources First

1. In **Explore**, confirm Prometheus, Loki, or SQL data sources return telemetry.
2. Inspect real metric names, stream labels, and values—never assume Prometheus `service` matches Loki `service_name`.
3. Note data source UIDs, environments, time ranges, and test user permissions.
4. Identify which variables belong in **panel queries**, which pick a **data source**, and which only appear in titles/links.

| Concept | Prometheus example | Loki example | Tempo example |
| --- | --- | --- | --- |
| Service | Label `service` | Stream label `service_name` | Resource attribute `service.name` |
| Environment | Label `environment` | Stream label `environment` | Resource attribute per instrumentation |
| Request ID | Usually omitted from metric labels due to cardinality | JSON field `request_id` | Span attribute if instrumented |
| Trace ID | Exemplars where supported | JSON field `trace_id` | Trace identifier |

Names in this table are **illustrative**; verify them in your actual environment.

### 13.2. Create Custom `environment`

~~~text
Type: Custom
Name: environment
Label: Environment
Values: staging, production
Current: staging
~~~

Check Preview of values. If all environments share one Prometheus, use this variable in label matchers. If each environment has a separate Prometheus, consider a dedicated Data source variable.

### 13.3. Create Query `service`

~~~text
Type: Query
Name: service
Data source: Prometheus or $metrics_source
Query type: Label values for the real metric/service label
Filter: environment via ${environment} if supported by plugin
Refresh: On dashboard load or on time range change when needed
Multi-value: enable only when panel queries handle it properly
Include All: enable only after verifying scope
~~~

Switch `environment` and check **both options and the current value** of `service`. A Query variable might fetch the right options while retaining a stale invalid selection due to refresh/dependency behavior.

### 13.4. Create Constant, Text Box, and Data Source

~~~text
Constant:
  Name: team
  Value: commerce
Text box:
  Name: request_id
  Value: empty or a non-sensitive sample ID
Data source:
  Name: metrics_source
  Data source type: Prometheus
  Current: a source allowed for querying
~~~

For Text box, test normal input, empty input, and special characters in a test environment. For Data source, choose two real Grafana sources, verify UIDs, and switch the source on **both the dependent Query variable and panel queries**.

### 13.5. Wire into Panels

**Metrics panel:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

**Logs panel:**

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"}
| json
| level="error"
~~~

Each panel must use a data source of the **matching type**; switching a Data source variable does not turn PromQL into LogQL. If `team` is not an actual label in telemetry, do not add it to queries just to "use all variables".

### 13.6. Save and Re-Verify

- Verify UI labels and default selections.
- Test Single, Multi, All, and Query Inspector after each change.
- Switch data sources and time ranges to confirm dependent options do not go stale.
- Check tooltips, titles, and data links if they reference `:text` or values.
- Save the dashboard, reload it, and verify current selections and behavior.
- Test with the target user role, not just Admin.

## 14. Verification with Query Inspector and Explore

~~~mermaid
flowchart TD
  A[Variable definition & Preview] --> B[Current text/value]
  B --> C[Interpolation]
  C --> D[Data source/plugin request]
  D --> E[Backend Prometheus/Loki/SQL]
  E --> F[Data frames]
  F --> G[Expressions/Transformations]
  G --> H[Panel rendering]
~~~

Query Inspector shows requests, responses, and data depending on version/plugin; some macros are expanded at a different layer. For SQL, use **Generated SQL** in the editor when available to verify macro expansion. Do not assume every Query Inspector exposes a single "final query" view.

| Type | Typical test | Evidence |
| --- | --- | --- |
| Query | Fresh options, refresh, sort/filter, permissions | Variable Preview and query results |
| Custom | Text/Value, defaults, Multi/All | Parsed list and interpolated query |
| Constant | Is the literal applied accurately in every panel? | Actual query/request |
| Text box | Empty, normal, special chars, query cost | Request/errors and returned data |
| Data source | Did backend UID change? Did child Query variable refresh? | Data source selector and Query Inspector |

**No options**, **No data**, and **permission/query errors** are three distinct states. If Prometheus has no `http_requests_total`, the `service` Query variable may be empty even while Loki has checkout logs. Never conclude "the service doesn't exist" from one variable alone.

Reproducible evidence template:

~~~text
Dashboard UID / panel / query refId:
Grafana/plugin version / organization / user role:
Data source name and UID:
Absolute time range / timezone:
Variable type, name, text, value, Multi/All:
Pre-interpolation query:
Observed post-interpolation query:
Error/status and data frames:
Relevant transformations:
Conclusion or unverified items:
~~~

Do not copy credentials or sensitive customer information out of Inspector.

## 15. Performance, Permissions, and Data Safety

### 15.1. Reducing Load from Dynamic Variables

A chain `environment → namespace → service → pod` can issue multiple backend queries before any panel query runs. When each dropdown has thousands of options, dashboards slow down noticeably.

- Scope options by environment/service before listing pods.
- Avoid enabling All if it unnecessarily queries thousands of series.
- Pick an appropriate Refresh policy instead of refreshing static lists on every time range change.
- Use Custom/Constant for truly static sets; use Query where dynamic updates add real value.
- Check query duration, request volume, and rate limits before moving to production.

### 15.2. Variables Do Not Create a Security Boundary

Even if Custom only lists `staging`, users can modify URLs or run other queries within their account's permissions. Access must be enforced by **Grafana data source permissions, organizations, database roles, tenant isolation, backend ACLs, and authentication/authorization**. Hiding a dropdown is not a security rule.

- Constant must not hold secrets.
- Text box must not accept passwords or sensitive PII.
- Data source variables do not grant permissions on new backends.
- Query variables only pick values; returned options still depend on source permissions.

### 15.3. Bounding SQL Interpolation

`:sqlstring` produces valid string literals but is not a general replacement for parameterized query APIs. `:raw` does not escape; never use it for free-form input, arbitrary table/column names, or viewer-supplied SQL fragments. Keep database roles read-only with tenant permissions, query limits, and statement timeouts.

### 15.4. Variables and GitOps/Provisioning

When dashboards are managed via JSON/provisioning:

1. Keep Name stable since panels and links reference it directly.
2. Review query options, defaults, current values, refresh, Multi/All, and Custom all value.
3. Verify target data source UIDs after import.
4. Check field overrides, panel expressions, and data links still use the right text/value.
5. Test the imported dashboard on the target Grafana version.

**Partial illustrative JSON snippet**, not a directly importable dashboard:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "environment",
        "label": "Environment",
        "type": "custom",
        "query": "staging,production",
        "current": {
          "text": "staging",
          "value": "staging"
        }
      },
      {
        "name": "team",
        "type": "constant",
        "query": "commerce",
        "current": {
          "text": "commerce",
          "value": "commerce"
        }
      }
    ]
  }
}
~~~

JSON schema, default fields, and migration rules can change across Grafana versions. Export reference structures from **a dashboard saved on the target Grafana version**, rather than deploying trimmed snippets to production.

## 16. Common Troubleshooting

| Symptom | Likely cause | Test / fix |
| --- | --- | --- |
| `service` Query variable has no options | Wrong data source, metric/label, permissions, or refresh | Check variable query/preview and backend |
| Changing `environment` leaves `service` unchanged | Child variable lacks dependency or has stale state | Inspect filter, current value, and refresh |
| Single returns data, Multi returns empty | Used `=` instead of `=~` or wrong formatter | Inspect post-interpolation matcher, use `:regex` |
| All selects unintended services | Custom All regex is too broad | Inspect scope and actual series count; tighten filters |
| Custom lacks `canary` option | Custom does not auto-generate values | Update config or switch to Query if dynamic |
| Text box `api.prod` matches multiple targets | Unescaped regex metacharacters | Check literal vs. regex formatting |
| SQL quoting error with multiple selections | Used `:csv` or double-quoted `:sqlstring` | Use `IN (${service:sqlstring})` |
| `metrics_source` changed, Query `service` still lists staging | Query variable uses a hardcoded data source | Wire dependency to `$metrics_source` |
| Switching source leaves a panel empty | Different schema, metric names, or permissions | Verify source UID and panel query |
| Panel uses "Payments", backend has `payments` | Confused Text with Value | Inspect option value and query |
| Dropdown has options but panel returns 403 | Missing backend query permissions | Check auth, roles, and data source permissions |
| Data frames exist but panel is blank | Transformations/field types/visualization | Compare raw vs. post-transform frames |
| Dashboard slow when All is enabled | High cardinality/backend load | Narrow scope, limit selections/interval |
| URL opens wrong selection | `var-...`, defaults, or saved current value mismatch | Inspect state after dashboard load |

**Isolation workflow:** definition → options → current value → interpolation → data source UID → response → frames → panel. Change one variable/condition at a time instead of rewriting the whole dashboard when seeing No data.

## 17. Exercise A — Choosing Variable Types

An SRE team needs eight variables:

| Requirement | Context |
| --- | --- |
| A1 | Pick `staging` or `production` inside the same Prometheus |
| A2 | Pick a Kubernetes pod, changing after rollouts |
| A3 | Dashboard for `commerce` team shares a fixed team literal |
| A4 | Enter a request ID to search logs |
| A5 | Switch between two independent Prometheus backends |
| A6 | Pick log level `info/warn/error` |
| A7 | Pick active routes receiving traffic, changing across deploys |
| A8 | Enter a trace ID or open a specific Tempo trace |

**Question:** pick Query, Custom, Constant, Text box, or Data source, and state one risk of choosing the wrong type.

### Suggested Answers

| Requirement | Recommended type | Reason |
| --- | --- | --- |
| A1 | Custom | Two manually governed environments |
| A2 | Query | Pod options change with telemetry |
| A3 | Constant | One fixed literal |
| A4 | Text box | Huge request ID space; unsuitable for a dropdown |
| A5 | Data source | Switches the backend itself |
| A6 | Custom | Finite set of levels |
| A7 | Query | Routes are dynamic telemetry |
| A8 | Text box or direct data link | Look up one specific transaction |

For A8, prefer derived fields/data links where available; never build a Query variable listing every trace ID. IDs may be sensitive, and sampling/retention can leave the list incomplete. Never use variables to grant Tempo access.

## 18. Exercise B — Building a Test Dashboard

Prerequisites: Grafana with a working Prometheus; logs are optional if Loki is present. Do not assume `http_requests_total` exists—substitute real metrics and labels if needed.

**Steps:**

1. Survey in Explore: run `up`, identify sources and populated labels.
2. Create Custom `environment`; test `staging` and `production`.
3. Create Query `service` pulling label values from a real metric, filtered by `environment` if the metric carries that label.
4. Enable Multi if needed, test one and two services, and confirm the regex matcher in Query Inspector.
5. Create Constant `team`, but only include it in queries if real metrics carry that label.
6. Create Text box `request_id`; if Loki has a JSON field, test a non-sensitive sample ID and check empty behavior.
7. If two Prometheus instances exist, create Data source `metrics_source`, bind panels to it, and confirm Query `service` updates with the source.
8. Test All, a source missing telemetry, and a restricted user role (if a test account exists).
9. Save and reload the dashboard; verify defaults, current selections, and links.

**Test matrix:**

| State | What to verify |
| --- | --- |
| One service | Query uses a single value |
| Two services | Regex OR or literal list valid for the data source |
| All | Scope does not exceed intended boundaries |
| Switch source | UID changes; child Query variable retains no stale options |
| Empty Request ID | Behavior clearly explained; does not accidentally pull unbounded logs |
| Special-char Request ID | Does not inject broken syntax or runaway queries |
| Variable Query has no options | Do not assume the service does not exist |
| URL with `var-service=payments` | Actual query uses the right value after load |
| Unauthorized user | Backend/Grafana rejects; variable does not bypass permissions |

**Passing criteria:** explain why each type was chosen, distinguish Value from Text, and state the post-interpolation query and actual data source for at least two panels. If Loki or required permissions are unavailable, mark **not verified** instead of marking PASS.

## 19. Pre-Publish Dashboard Checklist

- [ ] Each variable has a clear Name, Label, purpose, and value source.
- [ ] Query is used for dynamic options; Custom for finite sets; Constant for fixed literals.
- [ ] Text box has input/escaping rules and is never used for secrets or raw SQL fragments.
- [ ] Data source variables switch backends rather than being confused with environment filters.
- [ ] Text/Value pairs are verified when display labels differ from backend IDs.
- [ ] Multi-value/All aligns with the query language of **every panel** using the variable.
- [ ] Custom All never unintentionally widens permissions or scope.
- [ ] Query variable Refresh is sensible and does not slow down the dashboard.
- [ ] Chained variables do not retain stale values or form circular dependencies.
- [ ] Both queries and variables use the right data source UID after switching.
- [ ] URL links/queries contain no tokens or sensitive data.
- [ ] No data, No options, and Permission Error are clearly distinguished.
- [ ] Query Inspector/Generated SQL confirms proper interpolation and backend response.
- [ ] Data source permissions and backend ACLs protect data rather than relying on dropdowns.
- [ ] Dashboard saved, reloaded, and tested across selections and user roles.
- [ ] Provisioning/GitOps configuration reviewed on the target Grafana version.

**Conclusion:** Query fetches options from live data, Custom holds author-managed choices, Constant keeps one fixed literal, Text box accepts free-form input, and Data source switches backends. Choosing properly makes dashboards maintainable and prevents confusion when correlating metrics, logs, and traces during incident triage.

## 20. Official References

- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/
- Grafana — Add and manage variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/
- Grafana — Variable syntax and format options: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/
- Grafana — Prometheus template variables: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — PostgreSQL template variables: https://grafana.com/docs/grafana/latest/datasources/postgres/template-variables/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Explore inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana — Panel inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/
- Grafana — Data sources: https://grafana.com/docs/grafana/latest/datasources/

These examples use **illustrative schemas and data**, not proof that such telemetry exists in your environment. During implementation, verify the Grafana/plugin version, metrics/labels, data source UIDs, query results, and actual access permissions.
