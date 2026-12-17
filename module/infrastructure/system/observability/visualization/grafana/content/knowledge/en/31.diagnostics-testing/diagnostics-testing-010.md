# Testing Filters, Links, and Layouts Under Multiple Selections

A Grafana dashboard may display accurately when a single service is selected yet fail when multiple services are chosen, return empty results when `All` is selected, open the wrong target dashboard when a link is clicked, or break its layout when a variable spawns dozens of panels. These defects rarely show up during default single-choice checks. They surface only when **combining multiple variables, multi-value selections, time ranges, links, and viewport sizes**.

This lesson belongs to the **Diagnostics and Testing** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze incidents. The focus is building a repeatable test workflow for **filters, URL/dashboard/data links, repeated panels, and layouts under multi-selection scenarios**.

> **Principle:** Test not only each variable in isolation, but also how variables interact with one another and affect queries, links, access permissions, and layouts. A dashboard that merely "works with default selections" is not ready for release.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Build test matrices covering single-value, multi-value, All, empty, and no-match states.
2. Test chained variables and dependency order across environment, region, cluster, namespace, pod, and service.
3. Verify accurate interpolation across Prometheus/PromQL, Loki/LogQL, Tempo/TraceQL, and SQL-like datasources.
4. Catch defects caused by regexes, quoting, custom All values, variable names, and URL encoding.
5. Verify that dashboard links, panel links, and data links forward accurate variables and time ranges.
6. Verify that target dashboards receive expected variable names, values, and organizations.
7. Verify hidden variables, `skipUrlSync` variables, and default selections.
8. Test repeated panels, rows, and tabs with one, several, and large numbers of values.
9. Test Auto/Custom layouts, Rows/Tabs, viewport widths, and long labels.
10. Test panel behavior under empty data, query errors, stale variables, or insufficient permissions.
11. Use Explore, Query Inspector, Inspect Data, and browser DevTools to isolate defects.
12. Design pairwise test suites and prioritize high-risk combinations.
13. Create representative test fixtures, verifiable expected results, and regression evidence.
14. Evaluate dashboards under Viewer roles and varying datasources/tenants.

## 2. Testing Scope: Four Layers Must All Be Valid

| Layer | What to Verify | Example Bug |
|---|---|---|
| **Filters / variables** | Selected values interpolate accurately into queries | Multi-value variable paired with exact `=` instead of regex `=~` |
| **Data / queries** | Results match service, environment, and time scope | Selecting All accidentally pulls unauthorized environments |
| **Links / URLs** | Preserves variables, time range, and destination | Target dashboard uses `cluster` while link sends `var-k8s_cluster` |
| **Layout / interaction** | Repeated panels, titles, tables, and groupings remain readable | Selecting 20 services creates 20 crushed horizontal panels |

Cross-cutting checks must also run across all four layers:
- **Permissions:** can Viewers view matching data and open link targets?
- **Datasources:** do Prometheus, Loki, and Tempo align on label/attribute meanings?
- **Performance:** does a combination trigger explosive variable or panel queries?
- **Security:** do URLs and data links expose unauthorized details?
- **Reproducibility:** does reopening the same URL restore identical selections and time ranges?

### 2.1. Application Observability Dashboard Example

Suppose a dashboard defines these variables:

| Variable | Example Values | Depends On |
|---|---|---|
| `environment` | dev, staging, production | None |
| `region` | ap-southeast-1, ap-northeast-1 | environment |
| `cluster` | prod-a, prod-b | environment + region |
| `namespace` | checkout, payments | cluster |
| `service` | checkout-api, checkout-worker | environment/namespace |
| `pod` | checkout-api-7c8d..., checkout-api-9f3... | service |
| `route` | /checkout, /orders/{id} | service |

Panels included:
- Prometheus: request rate, 5xx ratio, p95 latency.
- Loki: log errors by service/namespace.
- Tempo: traces by service and status.
- Repeated panels: one latency panel per selected service.
- Dashboard link: to service detail dashboard.
- Data link: from series/log rows to Explore or trace details.

The objective is not to exhaustively test every production value. The objective is to create predictable fixtures covering representative cases and high-risk boundaries.

## 3. Understanding Variables and Interpolation

Grafana variables act as placeholders inside queries, panel titles/descriptions, links, and other dashboard components. When users change selections, referencing components update through templating.

### 3.1. Single-Value vs. Multi-Value

In Prometheus, a single selection can use an equality matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment"
    }[$__rate_interval]
  )
)
```

When Multi-value is enabled, a variable can yield multiple values. For Prometheus, Grafana generally interpolates lists into a regex alternation, requiring a regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

For example, choosing `checkout-api` and `payments-api` generates an equivalent regex such as:

```text
(checkout-api|payments-api)
```

Grafana datasource plugins format multi-value variables differently depending on query language. **Never assume every datasource uses regexes**:
- Prometheus/InfluxDB use regexes in many matchers.
- Graphite may use glob patterns.
- Elasticsearch uses Lucene query syntax.
- SQL typically requires quoted literal lists matching the SQL dialect.

Pick the formatter suited to your datasource and verify the interpolated query in Query Inspector.

### 3.2. Choosing the Right Formatter

Prometheus example:

```promql
http_requests_total{service=~"${service:regex}"}
```

SQL-like datasource example:

```sql
SELECT service, request_count
FROM service_requests
WHERE service IN (${service:sqlstring})
```

`sqlstring` illustrates generating a quoted string list via a Grafana-supported formatter. Verify exact syntax against your live datasource plugin and SQL dialect.

Never apply `:raw` or naive string concatenation to user-editable variables without understanding escaping and injection risks. For Text box or custom variables especially, constrain allowed values or validate input.

### 3.3. Include All and Custom All Value

Enabling **Include All option** adds `All` to the dropdown.

- If Custom all value is blank, Grafana typically combines all current options into an expression list.
- If Custom all value is defined, that literal string serves as the expression/glob/query fragment for the datasource and **is not automatically escaped** like standard options.
- For Prometheus/LogQL regex matchers, `.*` is commonly used to match all label values.
- `.+` matches only non-empty label values; `.*` can also match empty/missing labels per regex matcher semantics.

Example:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
```

If `service` uses custom All value `.*`, the query can reach broader than the options currently listed in the dropdown—pulling newly scraped services or series outside the variable query's filter.

**Mandatory test:** compare default All against custom All; verify exact returned datasets, cardinality, tenants, and query performance.

### 3.4. Empty Variables, No Options, and Stale Values

Distinguish five scenarios:
- **Empty selection:** user cleared selection or variable is uninitialized.
- **No options:** variable query returned zero values in the active time range/scope.
- **Stale value:** URL or saved state retains a value removed from the datasource.
- **All:** a valid selection with its own explicit semantics.
- **Query error:** variable query failed due to timeout, permissions, or syntax error.

Never collapse all five into an identical empty string. Define intentional behavior: panel shows No data, shows a clear empty-state message, keeps prior selection, or prompts re-selection. Never silently widen filters to all services when a variable is empty.

### 3.5. Regex Escaping and Special Characters

Service and namespace names can contain dots, hyphens, plus signs, or slashes. When interpolated into regexes, values must be escaped via the right formatter. For instance, `api.v2` unescaped treats `.` as any wildcard character.

Test values containing:
- `checkout-api`
- `api.v2`
- `worker+async`
- `team-a/service-b`
- Values with spaces or Unicode if supported by your system.

Use `:regex` when regex interpolation is needed; inspect the interpolated query and run it in Explore. Never construct regexes from display text if a variable separates display labels from raw values.

## 4. Testing Chained Variables and Dependencies

Chained variables (linked/nested variables) drive child dropdown options from parent variable selections. Example:

`environment → region → cluster → namespace → service → pod`

### 4.1. Dependency Ordering

- Parent variables must hold valid values before child queries execute.
- Changing `environment` must update `region`, `cluster`, `namespace`, `service`, and `pod` options cleanly.
- Changing `cluster` must not leave `namespace` or `pod` holding an old value absent from the new cluster.
- Changing `service` must refresh `route` and `pod` to match the new service.
- Dashboards need clear loading/no-options indicators while variable queries run or return empty.

### 4.2. Testing Cascading Behavior

Walkthrough:
1. Select `environment=production`.
2. Select `region=ap-southeast-1`.
3. Select `cluster=prod-a`.
4. Select `namespace=checkout`.
5. Select `service=checkout-api`.
6. Select a `pod`.
7. Switch `cluster` to `prod-b`.
8. Confirm `namespace`, `service`, and `pod` options refresh and retain no stale values.
9. Open Query Inspector to confirm panel queries use the updated selections.

Deep chains of variables multiply query counts and slow initial load times. Avoid unnecessary nesting when a consolidated variable or dedicated drill-down dashboard suffices.

### 4.3. Dependency Graph

```mermaid
flowchart TD
    A["environment"] --> B["region"]
    A --> C["cluster"]
    B --> C
    C --> D["namespace"]
    D --> E["service"]
    E --> F["pod"]
    E --> G["route"]
    E --> H["Dashboard / Data links"]
```

This is an illustrative dependency graph. On real dashboards, document variable dependencies clearly and avoid circular dependencies. Whenever a variable appears in another variable's query, parent changes trigger cascading child queries.

### 4.4. Multi-Property Variables Across Sources

One logical dimension can have different field names per backend:
- Prometheus: `service`
- Loki: `service_name`
- Tempo: `resource.service.name`

Multi-property variables can map one logical service to each source's exact property—for example display name `checkout` mapping to metrics label `checkout-api`, logs label `checkout`, and trace resource service `checkout-api`. Verify every source in Explore before sharing one multi-property variable.

### 4.5. Checking Variable Query Load

For each variable, record:
- Datasource and query options.
- Refresh behavior (on dashboard load, on time range change, etc.).
- Returned option count.
- Query duration.
- Dependent variables.
- Behavior when parent changes.

Do not query every pod or container ID across a large cluster if the dashboard only needs a service list. Query bounded-cardinality labels and avoid needless child refreshes.

## 5. Selection Test Matrix

Testing variables individually is insufficient; test **combinations**. Exhaustive testing of every value is rarely practical, yet representative cases and high-risk pairs must be covered.

### 5.1. Mandatory States

| State | Example | Must Verify |
|---|---|---|
| Single value | One service | Exact query scope; panels and links update |
| Multi-value | 2–3 services | Matcher, formatter, and aggregation accurate |
| All | All services | Scope accurate; query cost and cardinality bounded |
| Empty | No selection | Does not query wrong scope or silently widen |
| No options | Service absent in time range | Clear empty state; no crash |
| Stale value | URL holds retired service | Graceful handling and clear notice |
| Special characters | `api.v2`, `worker+async` | Accurate escaping and interpolation |
| Parent changed | `prod-a` → `prod-b` | Child variables refresh cleanly |
| Time range changed | Last 1h → Last 7d | Options and links align with refresh policy |
| Viewer role | Read-only consumer | No leaks or unauthorized queries |

### 5.2. Selection Matrix for Sample Dashboard

| Test ID | Environment | Region | Cluster | Service | Expectation |
|---|---|---|---|---|---|
| F-01 | production | ap-southeast-1 | prod-a | checkout-api | Panels show only `checkout-api` in `prod-a` |
| F-02 | staging | ap-southeast-1 | stg-a | checkout-api | Zero production series |
| F-03 | production | ap-northeast-1 | prod-b | payments-api | Accurate region and cluster data |
| F-04 | production | All | All | checkout-api + payments-api | Multi-value/All semantics accurate |
| F-05 | All | All | All | All | Respects tenant and permission boundaries |
| F-06 | production | ap-southeast-1 | prod-a | No matching service | Clear empty state |
| F-07 | production | ap-southeast-1 | prod-b | old `prod-a` service | Child selection handled; no stale reuse |
| F-08 | production | ap-southeast-1 | prod-a | api.v2 | Regex escaping accurate |
| F-09 | production | ap-southeast-1 | prod-a | many services | Repeated panels and layout controlled |
| F-10 | staging | ap-southeast-1 | stg-a | checkout-api | Links preserve staging environment |

Values above are illustrative fixtures. Substitute real test-environment options and document expected series/row counts.

### 5.3. Pairwise vs. Exhaustive Testing

With 5 variables each holding 5–10 options, exhaustive combinations explode rapidly. Apply a mixed strategy:
- **Exhaustive:** for small option sets or critical boundaries (production/staging, tenants, datasources).
- **Pairwise:** ensures every pair of values between critical variables is tested at least once.
- **Boundary:** 0 options, 1 option, maximum expected options, long names, special characters.
- **Negative:** non-existent values, denied permissions, datasource timeouts.
- **Regression:** maintain a fixed fixture suite run after every dashboard edit.

Never substitute pairwise testing for exhaustive security checks. Critical `environment × tenant × role` combinations must always be tested explicitly.

### 5.4. Expected Results Must Be Verifiable

Never write vague expectations like "dashboard works." Specify:
- Exact interpolated query.
- Active datasource/tenant.
- Expected series/row count in the fixture.
- Present services, environments, and regions.
- Forwarded time range.
- Target URLs and variable names.
- Panel count and layout ordering.
- Expected empty/error state when fixtures lack data.

For example: `F-01` must return series with `service="checkout-api"` and `environment="production"`, with zero `payments-api` or `staging` series. If the fixture holds 2 pods, the pod table must have exactly 2 rows.

## 6. Checking Prometheus, Loki, and Tempo Under the Same Selection

### 6.1. Prometheus / PromQL

Multi-value variables commonly use regex matchers:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      region=~"${region:regex}"
    }[$__rate_interval]
  )
)
```

Verify:
- Both single-value and multi-value queries execute validly.
- `All` reflects intended wildcard vs. option-list semantics.
- Regex special characters are escaped.
- Queries do not accidentally group by high-cardinality labels.
- Selecting `All` does not mix staging and production.
- Query Inspector shows accurate interpolated queries.
- Series/row counts match the expected fixture.

### 6.2. Loki / LogQL

Example log filter:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
|= "ERROR"
```

Loki label names may differ from Prometheus. If `service` maps to `service_name`, queries must reference `service_name`. Verify:
- Stream selectors return matching streams.
- Multi-value regex matches selected services.
- Line filters do not unintentionally drop valid logs.
- Parsers run only against matching log schemas.
- `All` does not generate overly broad queries scanning an entire tenant.
- Time range and line limits keep payloads bounded.

### 6.3. Tempo / TraceQL

TraceQL can filter by resource attributes, for example:

```traceql
{ resource.service.name = "checkout-api" }
```

Never assume variable interpolation syntax matches PromQL. Verify whether your plugin/version supports variables and desired formatters inside TraceQL. For multi-service selections:
- Verify how your TraceQL version represents value sets.
- If no safe multi-value formatter exists, keep single-value selection or separate panels cleanly.
- Verify real resource attributes in stored traces.
- Check sampling/retention to separate "no trace" from wrong query filters.

### 6.4. Cross-Signal Consistency

Selecting one logical service/environment must target the same workload across all three sources despite differing label keys:

| Logical Dimension | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Environment | `environment` | `environment` or `env` | Resource attribute |
| Cluster | `cluster` | `cluster` | Resource attribute |
| Namespace | `namespace` | `namespace` | Resource attribute |
| Trace ID | Exemplar / metric link if present | Log field if present | Trace ID |

Use Explore to verify each mapping. If metrics filter accurately while logs/traces fail, suspect mapping/correlation rather than the dropdown variable.

## 7. Checking Layouts Under Multiple Selections and Viewports

### 9.1. Auto Layout and Custom Layout

Grafana provides layout modes such as **Auto** and **Custom**:
- Auto lets Grafana arrange panels responsively.
- Custom grants fine-grained control over panel positions and dimensions.
- Groupings can organize panels into Rows or Tabs depending on nesting and layout settings.

Never test only on the author's ultrawide monitor. Test across:
- Wide desktop.
- Standard laptop.
- Tablet or narrow window.
- Mobile viewport if mobile viewing is genuinely supported.
- Browser zoom 125% / 150%.
- Left sidebar/menu expanded and collapsed.

### 9.2. Sizing and Height

At every viewport, verify:
- Panels do not overlap or clip.
- Legends, axis labels, and table columns remain readable.
- Panel titles do not collide with dropdowns/controls.
- Text panels do not overflow horizontally.
- Data links and tooltips are unobstructed.
- No giant blank gaps appear between panels.
- Panels are tall enough for content without pushing critical panels far off-screen.

### 9.3. Long Labels and Edge-Case Data

Test:
- Long service/namespace names.
- Names with dots, underscores, hyphens, and Unicode.
- Legends containing multiple labels.
- Tables with nulls, long strings, large numbers, and timestamps.
- Zero series.
- Single series.
- More series than expected.

Inspect truncation, tooltips, and word wrapping per visualization. Never let service names truncate so severely that on-call responders confuse `checkout-worker` with `checkout-worker-canary`.

### 9.4. Structured Rows and Tabs

Use Rows when operators read sections sequentially top-to-bottom; use Tabs when groups represent alternative views. Test:
- Increasing row/tab counts under multi-value variables.
- Long or duplicate tab labels.
- Reachability of both first and last tabs.
- Refresh/reload preserving or resetting selected tabs as expected.
- Direct links to panels inside rows/tabs navigating to the right section.
- Avoiding deep group nesting that confuses operators.

### 9.5. Layouts When Value Counts Scale

A layout that looks great for 2 services can fall apart at 20 services. Test three tiers:
- **Small:** 1–2 values.
- **Typical:** common on-call selection count.
- **Stress:** upper supported value count.

Cap selectable options if the dashboard is not built for massive fan-outs. If selecting `All` spawns too many repeated panels, switch `All` to an overview aggregate and require selecting specific services for drill-down.

## 8. Checking Permissions, Empty States, and Security

### 10.1. Viewer vs. Editor

Run the exact same suite under:
- Owner/Editor to validate configuration.
- Viewer representing actual dashboard consumers.
- Users lacking datasource or folder permissions for negative checks.
- Users in another tenant/organization in test environments if applicable.

Verify:
- Do variable dropdowns list only authorized options?
- Do queries hit 403 when changing selections?
- Do dashboard links open dashboards the recipient is permitted to view?
- Can Viewers follow data links into Explore or trace details?
- Can hidden panels still be queried via API/URL?

Never grant Admin just to make tests pass. Document required grants and escalation paths.

### 10.2. Empty State Differs from Query Error

Test independently:
- Valid query returning zero series/rows.
- Query returning numeric `0`.
- Variable query returning zero options.
- Datasource timeout.
- Permission denied.
- Invalid query/interpolation.

No data does not mean a broken filter; query error is not an empty state. Use Query Inspector / Explore to classify before changing variable logic.

### 10.3. Securing URLs and Links

URLs are stored in browser history, proxy logs, chat threads, and tickets. Avoid:
- Tokens or credentials in query strings.
- Customer PII or session IDs inside variables.
- Sensitive Trace IDs in public links.
- Unauthorized internal hostnames/endpoints.
- Unreviewed external data links.

`skipUrlSync` keeps a variable out of the URL bar without replacing access control, redaction, or data governance.

### 10.4. Show/Hide Never Replaces RBAC

Panel/row/tab visibility controls reduce UI clutter; they are not security enforcement. If users must not view production logs, restrict datasource/backend/tenant permissions. Never merely hide a Logs panel and assume the data is protected.

## 9. Checking URL State and Links

### 7.1. Variables in URLs

Grafana typically syncs dashboard variables into URL query parameters as:

```text
?var-environment=production&var-service=checkout-api
```

URL parameter keys use the **variable name**, not its display label. If a variable named `service` has display label `"Application"`, the URL uses `var-service`, not `var-Application`.

For multi-value selections, repeat the parameter:

```text
?var-service=checkout-api&var-service=payments-api
```

Inspect actual URLs generated by Grafana, especially when values include spaces, `+`, `/`, Unicode, or special characters. Browsers and URL parsers enforce encoding rules; never assemble links with unencoded string concatenation.

### 7.2. `skipUrlSync` and Hidden Variables

Variables can set `skipUrlSync` to stay out of the URL. This helps prevent clutter or URL overrides for internal variables. However:
- It is not a security boundary replacing RBAC.
- Values still appear in queries, browser memory, and network requests.
- For hidden variables, test default selections after save and reload.
- If Include All is enabled on a hidden variable, verify the dashboard saves the `All` state as intended.

Never store credentials, access tokens, customer PII, or secrets in variable values.

### 7.3. Time Range in URLs

Dashboard URLs pass `from` and `to` (epoch milliseconds or relative expressions), such as:

```text
?from=now-1h&to=now
```

Dashboard links can enable **Include current time range** to preserve context. During historical incident reviews, share absolute time ranges so recipients are not shifted to "Last 1 hour" when opening the link later.

Test:
- Opening the link immediately and one hour later.
- Checking timezone.
- Checking whether target panels override relative time.
- Confirming the target dashboard honors `from`/`to`.
- Checking whether changing time range triggers variable refreshes as configured.

### 7.4. Dashboard Links vs. Data Links

| Link Type | Scope / Source | Purpose |
|---|---|---|
| Dashboard link | Dashboard-level | Navigate to another dashboard/URL with shared context |
| Panel link | Panel-level (if configured) | Open a panel-related URL/dashboard |
| Data link | Field/series/row | Drill down from a specific value, series, or row |
| Explore link | Dashboard/panel/data link per config | Open raw underlying data for investigation |

Dashboard links can forward current time ranges and template variables. Data links can interpolate field/series values alongside variables. Test each link type individually; clicking one toolbar link does not prove every data link works.

### 7.5. Using the `queryparam` Formatter in Data Links

Example link to another dashboard sharing identical variable names:

```text
/d/service-detail/service-detail?${var-environment:queryparam}&${var-service:queryparam}&${var-region:queryparam}
```

`queryparam` expands multi-value selections into repeated parameters like `var-service=a&var-service=b`. Separate multiple formatters with `&`. The target dashboard must declare matching variable names; if names differ, map them explicitly.

To forward all template variables, Grafana offers built-in `${__all_variables}`. Weigh URL length and data exposure carefully before forwarding every variable blindly when only service and time range are needed.

### 7.6. Testing Links with Special Values

Test values:
- `checkout-api`
- `api.v2`
- `worker+async`
- `team-a/checkout`
- `service with space`

For each value:
1. Select it in the dropdown.
2. Copy the Grafana-generated URL.
3. Open the link in a new tab / Viewer session.
4. Compare the raw variable value against expectations.
5. Open Query Inspector to verify interpolated queries.
6. Click dashboard/data links and inspect target URLs.
7. Confirm no sensitive data appears in query strings.

Never look only at display labels, which can differ from raw values.

### 7.7. Checking Target Dashboards and Variable Mappings

Suppose Dashboard A defines `service` while Dashboard B defines `app`. Forwarding `var-service` leaves Dashboard B ignoring it. Two solutions exist:
- Standardize variable names across dashboards.
- Map explicitly in the target URL, e.g., `var-app=${service}`.

Similarly, a link may pass `var-environment` to a dashboard lacking that variable. Test cases where:
- Target variable exists with matching name.
- Target variable exists with different name.
- Target variable does not exist.
- Target variable is hidden, constant, or `skipUrlSync`.
- Variable carries single, multi, or `All` values.

## 10. Checking Repeated Panels, Rows, and Tabs

Grafana can repeat panels, rows, or tabs across values of a multi-value variable, scaling multi-service dashboards without duplicating panels manually.

### 8.1. Repeated Panels

For example, repeat a latency panel by variable `service`:
- One service selected: one panel.
- Three services selected: three panels.
- Ten services selected: ten panels, subject to layout and performance limits.

Grafana requires the panel's query to reference the multi-value repeat variable. In custom layouts:
- Repeat direction can be Horizontal or Vertical.
- Horizontal mode supports Max per row.
- Horizontally repeated panels cannot share the same row with unrelated normal panels.
- Generated copies cannot be edited independently; edit the source panel to affect all copies.
- Layout tweaks made to generated copies are lost upon reload/refresh because Grafana regenerates them from the source panel.

If each service needs custom thresholds, options, or independent positioning, create separate panels instead of repeating.

### 8.2. Checking Panel Counts Across Selections

Run tests for:
- Empty selection (if allowed by the variable).
- One service.
- Two services.
- Typical maximum service count.
- Above-typical count to check graceful degradation.

Verify:
- Does panel count match selected value count?
- Do titles clearly name each panel's service?
- Is panel ordering predictable and easy to scan?
- Does horizontal repeat respect Max per row?
- Does vertical repeat create excessively long scrolling pages?
- Does query fan-out overload backends or the browser?
- Does reloading regenerate the exact same layout?

### 8.3. Repeated Rows and Tabs

Rows and Tabs can also repeat by variable, useful when each service/cluster needs a multi-panel section. Verify:
- Multi-value selections spawn the right number of groups.
- Tab names are distinct, never duplicated or blank.
- Rows collapse and expand cleanly.
- Changing variable selections leaves no stale groups behind.
- Links targeting panels inside repeated groups land on the right service.
- When zero options exist, dashboards show a clear message.

### 8.4. Show/Hide Rules

Dashboard groupings may support conditional visibility of panels, rows, or tabs based on variables, time ranges, or query results (exact support varies by element/version). Test:
- True and false conditions.
- Empty / no-data states.
- Multi-value and All selections.
- Time range changes.
- Query errors.
- Viewer permissions.

Never use show/hide rules as security enforcement. Hiding a panel is purely visual; users can still access underlying data whenever datasource/query permissions permit.

## 11. End-to-End Testing Workflow

### Step 1 — Prepare Fixtures and Expected Results

Build a predictable test dataset:
- Two environments: `staging` and `production`.
- Two regions: `ap-southeast-1` and `ap-northeast-1`.
- At least two clusters.
- Two namespaces and several services.
- Distinct pod names per cluster.
- One service with error logs and sample traces.
- One service with zero data in the time range.

Document expected series/row counts for every combination. Never use production data with PII as fixtures.

### Step 2 — Test Each Variable Individually

For every variable:
1. Select a single value.
2. Select multiple values.
3. Select `All` if enabled.
4. Test empty / no options.
5. Test special characters.
6. Test URL state and save/reload.
7. Record interpolated queries.

### Step 3 — Test Chained Dependencies

1. Select parent `environment`.
2. Select `region`/`cluster`.
3. Change parent selection.
4. Inspect child options.
5. Check for stale child selections.
6. Confirm panel queries update cleanly.
7. Record variable query counts/durations if measurable.

### Step 4 — Test Cross-Signal Correlation

- Pick one service and check Prometheus metrics.
- Open Loki Explore with matching logical service/environment.
- Open Tempo TraceQL with matching resource attributes.
- Compare labels and tenants.
- Click correlations/data links and verify time range and trace context.

### Step 5 — Test Links

- Dashboard links: target UID, organization, time range, variables.
- Panel links: accurate target and context.
- Data links: accurate row/series/field values.
- Explore links: accurate datasource and query.
- Multi-value links: repeated query parameters.
- Differing variable names: explicit mappings.
- Special characters: accurate URL encoding.

### Step 6 — Test Layouts and Repeats

- 1, typical, and stress value counts.
- Horizontal and vertical repeats.
- Max per row.
- Auto vs. Custom layout.
- Rows/Tabs and show/hide rules.
- Wide/narrow viewports and browser zoom.
- Long labels, long legends, multi-column tables.
- Reload to confirm generated layouts rebuild cleanly.

### Step 7 — Test Permissions and Negative Cases

- Authorized Viewer.
- Viewer lacking folder access.
- Viewer lacking datasource access.
- Other tenants/organizations if present.
- Datasource timeout.
- Invalid queries.
- No options / stale variables.
- Hidden panels still protected by datasource RBAC.

### Step 8 — Record Evidence and Conclusions

Every test requires:
- Test ID and dashboard version/UID.
- Variable values, URL, and time range.
- User role and datasource.
- Expected result and actual result.
- Interpolated queries, URLs, and links.
- Permitted screenshots or log evidence.
- PASS / FAIL / BLOCKED / NOT TESTED status.
- Issue owner and remediation step.

## 12. Symptom-Based Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Single value works, multi-value shows No data | `=` matcher instead of `=~`; wrong formatter | Inspect interpolated query; apply datasource-appropriate formatter |
| Selecting All creates massive queries | Custom All widens scope or large option list | Inspect regex/label scope and cardinality |
| All returns both staging and production | Wildcard All omits environment boundary | Enforce independent environment/tenant filters |
| Values with dots fail to match | Unescaped regex dots | Use `:regex`; inspect actual query |
| Child variable keeps old service | Missing dependency refresh / stale value | Change parent and inspect child options/query |
| Dropdown empties after time range change | Variable query depends on time range with no samples | Check refresh policy and time scope |
| URL opens right dashboard, wrong service | Variable name or URL parameter mismatch | Compare `var-<name>` against actual variable name |
| Multi-value URL keeps only one value | Malformed parameter joining or encoding | Repeat `var-name` per value |
| Dashboard link loses time range | Include current time range unchecked or URL override | Check `from`/`to` and link settings |
| Cross-dashboard link drops filters | Target dashboard uses different variable name | Standardize names or map `var-target` |
| Data link missing | Field/series lacks value or wrong link scope | Inspect Data and field configuration |
| Data link opens wrong service | Uses display label instead of raw value | Check variable name and field value |
| Link breaks on `+` or `/` | Broken URL encoding or concatenation | Copy Grafana-generated URL; test in new tab |
| Repeated panels fail to spawn copies | Multi-value disabled or query ignores variable | Check repeat options and panel query |
| Too many repeated panels | Variable holds many values or All selected | Limit selections; use overview + drill-down |
| Horizontal repeat wraps messily | Wrong Max per row or layout settings | Check repeat direction and custom layout |
| Edits to generated panels vanish | Copies regenerate from source panel | Edit the source panel and reload |
| Duplicate Row/Tab titles | Non-unique display labels | Add context to titles/labels |
| Panels overflow narrow screens | Custom grid, long titles, wide tables | Test viewports; adjust layout, width, height |
| Looks good at 2 services, breaks at 20 | Never stress-tested repeated layouts | Test small, typical, and stress counts |
| Viewer sees No data, Editor sees data | Differing RBAC, datasource, or tenant access | Compare permissions and Query Inspector |
| Hidden panel still reachable by URL | Show/hide is presentation-only | Enforce datasource/backend RBAC |
| Metrics accurate, logs wrong service | Differing label names across sources | Check `service` vs. `service_name` |
| Metrics exist, traces empty | Sampling, retention, or attribute mapping | Check Tempo/TraceQL and sampling |
| Layout breaks in one browser only | Plugin/browser compatibility or viewport | Check browser, console, and plugin version |
| Link opens, yet numbers shift | Relative time range or live updates | Use absolute time for reproducibility |

### 12.1. Using Query Inspector to Isolate Filter Bugs

When a panel shows wrong data:
1. Record active dropdown selections.
2. Open Query Inspector.
3. Inspect the actual interpolated query.
4. Compare against the test case's expected query.
5. Run the query in Explore.
6. Inspect data frames and rows.
7. Pinpoint whether the fault is in variables, queries, datasources, or transformations.

Never adjust visualization settings before confirming the query returns the right scope.

### 12.2. Using URL Inspection to Isolate Link Bugs

When a link misbehaves:
1. Copy the Grafana-generated URL.
2. Parse `from`, `to`, `orgId`, `var-*`, and path/dashboard UID.
3. Compare variable names against the target dashboard.
4. Verify repeated query parameters for multi-value selections.
5. Check URL encoding.
6. Open the link as a Viewer.
7. Confirm the target dashboard applies the right values and datasource.

### 12.3. Using Browser Viewports to Isolate Layout Bugs

When layout breaks:
1. Record viewport width/height and zoom level.
2. Keep identical variable selections across comparisons.
3. Check Auto vs. Custom layout.
4. Check repeated panel count and Max per row.
5. Inspect long titles, legends, and table columns.
6. Reload to confirm generated layouts remain stable.
7. Capture before/after screenshots at identical viewport dimensions.

## 13. Case Study: Checkout Dashboard Breaks Under Multi-Service Selection

### 13.1. Context

A Checkout dashboard defines variables:
- `environment`: staging, production.
- `region`: ap-southeast-1, ap-northeast-1.
- `service`: checkout-api, checkout-worker, payments-api.
- `namespace`: checkout, payments.

Panels include RPS, 5xx ratio, p95 latency, error logs, and a data link to service details. Default tests picked only `environment=production` and `service=checkout-api`, so every panel looked healthy.

Values and results below are **simulated fixtures** for illustration.

### 13.2. Detecting the Multi-Value Bug

A tester selects:
- `environment=production`.
- `service=checkout-api` and `payments-api`.

The RPS panel shows No data. Query Inspector reveals:

```promql
http_requests_total{
  service="checkout-api,payments-api",
  environment="production"
}
```

The cause is a Multi-value variable paired with an equality matcher. Fixing the query using Prometheus formatting:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
```

After fixing, the query returns both service series matching the fixture.

### 13.3. Detecting the All-Selection Bug

The tester picks `All` for `service`. Custom All value `.*` pulls an experimental scraped service missing from dropdown options. The Top services panel displays unexpected series and lags in the browser.

Decisions:
- Clarify whether `All` means "all known dropdown options" or "every backend label value."
- If only approved services should appear, let Grafana join the option list or maintain an allowlist.
- If using a wildcard, enforce environment/tenant boundaries independently and watch cardinality.
- Document `All` semantics clearly in the variable description.

### 13.4. Detecting the Target Dashboard Link Bug

The source dashboard uses `service` while the target dashboard uses `app`. The link sends `var-service=checkout-api`, leaving the target stuck on default `app=all-apps`. Responders think they are viewing checkout while actually viewing all apps combined.

Update the link to map explicitly:

```text
/d/service-detail/service-detail?var-app=${service}&${var-environment:queryparam}
```

Then:
1. Open the link as Viewer.
2. Confirm the target selects `app=checkout-api`.
3. Confirm environment and time range.
4. Open Query Inspector to verify queries target checkout only.
5. Test an additional service containing special characters.

### 13.5. Detecting Layout Breakage When Repeating 12 Services

A latency panel repeats horizontally by `service`. With 12 services selected:
- Panels shrink too narrow to read legends.
- Titles collide because they omit service names.
- The browser renders excessive panels simultaneously.
- Links inside each panel fail to keep the panel's specific service.

Fixes:
- Include the service variable in panel titles.
- Set a sensible Max per row and test across viewports.
- For long lists, present an overview aggregate alongside a service-detail drill-down.
- Confirm links interpolate the repeated panel's exact service value.
- Edit the source panel rather than generated copies.

### 13.6. Regression Summary

| Test | Before Fix | After Fix |
|---|---|---|
| Single service | PASS | PASS |
| Multi-value Prometheus | No data | PASS, exact 2 services |
| All service | Pulled out-of-scope services | All semantics clearly documented |
| Link to target dashboard | Kept default `app` | PASS, maps exact service |
| Repeat 12 panels | Broken titles, links, and layout | Max per row, clear titles, and drill-down |
| Viewer test | Untested | PASS in sandbox |

This case study shows how one dropdown affects queries, URLs, and layouts together. Checking panels individually or testing only defaults misses cross-layer interactions.

## 14. Lab: Building a Test Suite for Multi-Selection Dashboards

### 14.1. Lab Prerequisites

Needs a Grafana sandbox, a dashboard with at least two variables, a metrics datasource (Prometheus or TestData), and Query Inspector/Explore access. Loki/Tempo and target dashboards are optional. Include a Viewer test account if supported.

Never use production logs/traces holding personal data. Mark any checks lacking datasources or permissions as **NOT TESTED**.

### 14.2. Part A — Create Variables

1. Create `environment` with at least staging/production.
2. Create `service` supporting single-value, multi-value, and Include All.
3. If possible, add a chained `namespace` or `pod` variable depending on service/cluster.
4. Document raw values and display labels.
5. Configure Custom all value or default behavior and document semantics.
6. Save and reload the dashboard.

### 14.3. Part B — Build Test Queries

1. Build a Prometheus RPS panel matching `service` and `environment`.
2. Run a single-value query.
3. Run a multi-value query with the regex formatter.
4. Select `All` and check scope.
5. Test a service containing dots or plus signs.
6. Open Query Inspector and copy the interpolated query.
7. Compare against expected fixture results.

If Prometheus is unavailable, use an equivalent datasource and document its formatter and syntax.

### 14.4. Part C — Test Chained Variables

1. Select `environment=staging`.
2. Select a staging cluster/namespace.
3. Switch `environment` to `production`.
4. Confirm child options refresh cleanly.
5. Select a new service and verify pod/route options.
6. Open Explore to verify queries target the right tenant.
7. Record duration and variable query count if visible.

### 14.5. Part D — Test Dashboard and Data Links

1. Add a dashboard link to a test dashboard sharing matching variable names.
2. Enable Include current time range and current template variables where appropriate.
3. Add a data link on a field/series carrying service values.
4. Test single, multi, and All selections.
5. Test differing variable names between source and target dashboards.
6. Test values with spaces, plus signs, and slashes.
7. Open generated URLs in a Viewer session.
8. Verify UID, org, time range, and variable selections.

### 14.6. Part E — Test Repeats and Layout

1. Create a panel repeating on multi-value `service`.
2. Test 1, 3, and stress counts.
3. Test horizontal and vertical repeats.
4. Set Max per row.
5. Verify per-service titles, legends, and links.
6. Test Auto and Custom layouts.
7. Test desktop, laptop, narrow viewports, and zoom.
8. Reload to confirm generated panels rebuild properly.

### 14.7. Part F — Negative and Security Tests

1. Test a non-existent service.
2. Open a URL carrying a stale variable value.
3. Test a variable query timeout or invalid query in the sandbox.
4. Open links under a Viewer lacking permissions.
5. Confirm show/hide rules do not replace datasource RBAC.
6. Confirm URLs contain no tokens or PII.
7. Record PASS / FAIL / BLOCKED / NOT TESTED outcomes.

### 14.8. Lab Deliverables

Minimum deliverables:
- Sandbox dashboard JSON, UID, and version.
- Variable dependency diagram.
- Test matrix of values and expected results.
- Query Inspector evidence for single, multi, and All selections.
- Tested URLs and target variable mappings.
- Layout screenshots across at least two viewports.
- Viewer permission test results.
- Defect log, remediation decisions, and regression tests.
- Untested items clearly marked NOT TESTED.

## 15. Self-Check Questions

1. Why is testing solely with default variable values insufficient?
2. How do single-value and multi-value selections differ when interpolated into PromQL?
3. When must a Prometheus matcher use `=~` instead of `=`?
4. What does Grafana's `:regex` formatter handle?
5. Why can't you assume every datasource interpolates multi-value selections as regexes?
6. How does Include All option differ from Custom all value?
7. Why can a custom All wildcard pull services missing from dropdown options?
8. How do `.*` and `.+` differ inside regex matchers?
9. How do empty selection, no options, stale value, and query error differ?
10. Why should queries never silently widen when a variable is empty?
11. What are chained variables?
12. When a parent `environment` changes, which child variables must be verified?
13. Why can deeply chained variables increase query load?
14. How do multi-property variables solve differing label names across Prometheus, Loki, and Tempo?
15. How does pairwise testing differ from exhaustive testing?
16. Which combinations require exhaustive testing due to security risks?
17. Why must expected results specify exact queries, row/series counts, and tenants?
18. How does a variable's URL name differ from its display label?
19. How do you pass multi-value variables in a URL?
20. Is `skipUrlSync` a security control?
21. When should dashboard links pass absolute time ranges?
22. How do dashboard links and data links differ in data source and context?
23. How does the `queryparam` formatter format multi-value variables?
24. Why must target dashboards have matching variable names or explicit mappings?
25. What type of variable does a repeated panel require?
26. What are the limitations of generated repeated panels?
27. How do horizontal repeat and Max per row affect layout?
28. Why are layout edits on generated copies lost after reload?
29. When should you choose Rows vs. Tabs?
30. Can show/hide rules replace RBAC? Why or why not?
31. Why test desktop, narrow viewports, and browser zoom?
32. What usability bugs can long labels cause?
33. How do you distinguish No data from 403 / query errors?
34. Why might a link work for an Editor yet fail for a Viewer?
35. Why do metrics, logs, and traces need separate service/environment mappings?
36. What details must test evidence capture?
37. When is pairwise testing insufficient and explicit testing needed?
38. What performance factors must be tested on a dashboard with 20 repeated panels?
39. How do you verify that links inside each repeated panel preserve the exact panel's service?
40. What criteria prove a dashboard is ready for release under multi-selection usage?

## 16. Key Takeaways

**Filters must hold across three places:** dropdown selections, interpolated queries, and returned data. Single, multi, All, empty, no options, and stale are distinct states. Prometheus/Loki usually require regex matchers for multi-value selections; other datasources use different formatters and query syntax. Custom All values are not auto-escaped and can widen scope, so test them explicitly.

**Links must preserve exact context:** variable names, selected values, time ranges, organizations, and target dashboards. Multi-value URLs repeat identical query parameters; target dashboards need matching variable names or explicit mappings. Data links carry field/series context while dashboard links carry overall context. URLs are never places to store secrets or PII.

**Layouts must withstand real selection counts:** test repeated panels, rows, and tabs with small, typical, and stress counts; check Auto/Custom layouts, Max per row, long labels, wide tables, narrow viewports, and zoom. Generated panels rebuild from the source panel, so never edit individual copies expecting persistence.

**Strong test suites document expected results and evidence:** actual queries, row/series counts, target URLs, layouts, Viewer permissions, and empty/error handling. Use pairwise combinations to trim test explosions, while testing critical environment/tenant/role boundaries exhaustively. Release only when data, links, permissions, and visual layouts all pass together.

## 17. References

1. [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variable concepts, usage in queries/links, and URL synchronization.
2. [Grafana Docs — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All, Custom all value, and datasource-specific interpolation.
3. [Grafana Docs — Advanced variable configurations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/advanced-variables/): Multi-property variables, chained variables, and regex filtering.
4. [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-<name>`, multiple values, time ranges, and URL filters.
5. [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): Dashboard links, current time ranges, and template variables.
6. [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Field/series links, `queryparam` formatter, and variable mapping.
7. [Grafana Docs — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Auto/Custom layouts and repeat options.
8. [Grafana Docs — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): Rows/Tabs, repeat options, and visibility rules.
9. [Grafana Docs — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Repeated panels, direction, Max per row, and limitations.
10. [Grafana Docs — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): Variables, filters, group by, and dashboard controls.
11. [Grafana Learning Path — Test variable interactions](https://grafana.com/docs/learning-paths/interactive-dashboards/test-variable-interactions/): Testing single/multi-value, chained variables, empty results, and query performance.
12. [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Query requests/responses, query inspector, and data diagnostics.
13. [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Stats, requests/responses, rows, and errors.
14. [Grafana Docs — Troubleshoot data sources](https://grafana.com/docs/grafana/latest/datasources/troubleshooting/): Time range, query, datasource, and permission issues.

## 18. Acceptance Criteria

| ID | Pass Condition |
|---|---|
| **AC-01** | Distinguishes single, multi, All, empty, no options, and stale |
| **AC-02** | Multi-value interpolation matches each datasource |
| **AC-03** | Prometheus multi-value queries use appropriate regex matchers |
| **AC-04** | Custom All value has clear semantics and does not widen scope unintentionally |
| **AC-05** | Regex special characters are escaped properly |
| **AC-06** | Chained variables refresh options when parent selections change |
| **AC-07** | Zero stale child selections remain after switching environment/cluster |
| **AC-08** | Multi-property mappings across Prometheus/Loki/Tempo verified |
| **AC-09** | Expected results specify query, row/series counts, and scope |
| **AC-10** | Test matrix covers single, multi, All, empty, and negative cases |
| **AC-11** | Pairwise testing applied sensibly while critical security pairs tested explicitly |
| **AC-12** | URLs use variable names, never display labels |
| **AC-13** | Multi-value URLs repeat identical query parameters |
| **AC-14** | Dashboard links preserve time ranges and variables when enabled |
| **AC-15** | Data links pass exact field/raw values |
| **AC-16** | Target dashboard variable mappings are explicit |
| **AC-17** | URL encoding handles special characters cleanly |
| **AC-18** | `skipUrlSync` and hidden variables verified after reload |
| **AC-19** | Repeated panels spawn exact counts matching selected values |
| **AC-20** | Horizontal/vertical repeats and Max per row tested |
| **AC-21** | Generated panels not edited individually in ways lost on reload |
| **AC-22** | Auto/Custom layouts and Rows/Tabs tested |
| **AC-23** | Layouts remain usable across wide/narrow viewports and zoom |
| **AC-24** | Long labels, empty data, and stress selections do not break usability |
| **AC-25** | Viewer/RBAC and datasource permissions verified |
| **AC-26** | Show/hide never substituted for security controls |
| **AC-27** | Query Inspector / Explore used to verify interpolation |
| **AC-28** | Case studies/labs include evidence and accurate NOT TESTED markers |

## 19. Pre-Release Dashboard Checklist

### Variables and Filters

- [ ] Every variable has clear name, label, description, and raw values.
- [ ] Single-value and multi-value selections tested.
- [ ] All / custom All semantics documented.
- [ ] Empty, no options, and stale states have defined behavior.
- [ ] Chained variables tested after parent selection changes.
- [ ] Regex/SQL formatters and special characters verified.
- [ ] No filter unintentionally drops environment or tenant boundaries.
- [ ] Variable queries remain inexpensive.

### Links and URL State

- [ ] URL variable names match target dashboards.
- [ ] Multi-value query parameters repeat cleanly.
- [ ] Time ranges and timezones forward accurately.
- [ ] Dashboard links and data links tested separately.
- [ ] Differing variable names explicitly mapped.
- [ ] Special characters URL-encoded cleanly.
- [ ] Hidden / `skipUrlSync` variables verified after reload.
- [ ] URLs contain zero tokens, secrets, or PII.

### Layout and Interaction

- [ ] Repeated panels, rows, and tabs match selection counts.
- [ ] Horizontal/vertical repeats and Max per row fit cleanly.
- [ ] Generated panel behavior after reload understood.
- [ ] Auto/Custom layouts tested.
- [ ] Desktop, laptop, narrow viewports, and zoom verified.
- [ ] Titles, legends, tables, and tooltips do not clip ambiguously.
- [ ] All/stress selections do not overload dashboards.
- [ ] Links inside each repeated panel carry the right service context.

### Permissions and Evidence

- [ ] Viewers hold permissions for dashboards and required datasources.
- [ ] 403, No data, empty results, and query errors clearly separated.
- [ ] Show/hide never replaces RBAC.
- [ ] Explore / Query Inspector evidence archived per policy.
- [ ] Test matrix records expected/actual results and PASS/FAIL.
- [ ] Untested items marked NOT TESTED.
