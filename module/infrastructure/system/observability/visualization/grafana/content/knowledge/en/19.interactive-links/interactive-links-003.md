# Passing Time and Variable Selections to Destinations

> **Chapter:** Interactive Links  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A Grafana dashboard shows checkout experiencing a sudden spike in HTTP 5xx error rate. The on-call engineer clicks the link to the detail dashboard, but the destination page opens the **last 30 minutes** instead of the incident window, the **service** variable resets to **All**, and the dashboard set to **staging** opens **production** data instead. The link still opens, yet the user has lost the most critical context for investigation.

A useful observability link needs to pass two groups of state accurately:

1. **Time range:** start/end timestamps, relative or absolute, timezone, and event time if applicable.
2. **Dashboard variable selections:** environment, cluster, service, namespace, route, or other active selections on the source dashboard.

Grafana supports passing this state via **Dashboard links, Panel links, and Data links**, using URL parameters such as `from`, `to`, `timezone`, and `var-name`. Built-in variables like `${__url_time_range}`, `${__from}`, `${__to}`, and `${__all_variables}` help build context-aware links. However, the destination dashboard must have **compatible variables and queries that actually reference them**; merely seeing values in the URL does not guarantee the panels filtered properly.

**After this lesson, learners can:** configure dashboard links that preserve time range and template variables; create data links from Tables/Time series; distinguish preserving all selections from passing only the clicked value; test Multi-value/All; handle relative/absolute time; preserve environment/cluster when opening logs or traces; read interpolated URLs and prove the destination query received the right state.

## 1. Model: From Source State to Destination Query

~~~mermaid
flowchart TD
    S["Source Dashboard"] --> T["Time picker: from / to"]
    S --> V["Template variables: environment / cluster / service"]
    T --> L["Dashboard link / Panel link / Data link"]
    V --> L
    L --> U["URL: from, to, timezone, var-*"]
    U --> D["Destination Dashboard"]
    D --> DV["Destination variable receives value"]
    D --> Q["Query references variables and time range"]
    DV --> Q
    Q --> R["Metrics / Logs / Traces with right scope"]
~~~

The proper flow has four steps:

1. The source dashboard has explicit state: time range and variable selections.
2. The link transfers state via URL parameters or Grafana's Include current values options.
3. The destination dashboard receives the parameters into the exact variables, along with the time range.
4. Queries in destination panels use those variables and query the right data source/labels.

If step 2 passes properly but step 3 uses a different variable name, state can be ignored. If step 3 receives properly but the query does not reference the variable, the panel still displays broader data. If the destination lacks read permissions for the datasource, the link cannot grant new permissions.

### Distinguishing What Is Passed

| Component | URL example | Meaning |
|---|---|---|
| Time range | from=now-1h&to=now | One relative hour calculated at open time |
| Absolute time | from=1796706000000&to=1796709600000 | Two epoch timestamps in milliseconds |
| Variable | var-service=checkout | Value of the dashboard variable whose Name is service |
| Multi-value | Two repeated var-service parameters | Two values selected for a Multi-value variable |
| Timezone | timezone=utc or supported timezone | How timestamps are displayed on the destination dashboard |
| Dashboard identity | /d/<uid>/<slug> | Identifies the destination dashboard by UID |

UIDs and epochs in examples are **illustrative**, not real dashboards or events existing in the workspace.

## 2. Three Link Types and Appropriate Choices

| Link type | Where placed | What state does it pass? | Suitable when |
|---|---|---|---|
| **Dashboard link** | Dashboard settings → Links | Can Include current time range and current template variable values | Going from overview to another dashboard; does not depend on a data point |
| **Panel link** | Panel options → Links | Can add URL parameters and built-in variables | Going from one panel to that panel's general detail page |
| **Data link** | Field/series/value in visualization | Can pass current variables, time range, and the clicked value | Drilling down into the specific related service, route, pod, or trace |

### Choosing by Operational Question

- Want to open **a detail dashboard with the exact selected environment, cluster, service, and time** → Dashboard link with Include current values.
- Want to open **a logs dashboard with the same service/time range** from a traffic panel → Panel link or Data link, depending on whether a clicked value is needed.
- Want to click the checkout row in a Table to open **checkout specifically** → Data link capturing the same-row field.
- Want the dashboard to remain openable even when the panel has no rows/points → Dashboard link or Panel link independent of data points.
- Want to jump to an external system → Explicit URL, mapping parameters understood by the target system; do not assume external systems understand Grafana variables.

**Data links are not automatically cross-filtering.** Data links typically open a URL/another destination; cross-filtering changes filter state on the current dashboard. Both interactions may appear in the same panel, but must be tested separately.

## 3. Preparing Source and Destination Dashboards

Suppose the lab has two dashboards:

| Dashboard | Hypothetical UID | Variables |
|---|---|---|
| **Service overview** | LAB-OVERVIEW | environment, cluster, service |
| **Service details** | LAB-DETAILS | environment, cluster, service |

UIDs are only for illustrating URLs. In a real system, obtain the UID from the URL or dashboard settings; do not guess from the display title.

### Variable Design

| Variable Name | Display Label | Example values | Notable settings |
|---|---|---|---|
| environment | Environment | staging, production | Query/Custom, Single-value |
| cluster | Cluster | stg-a, prod-east | Query dependent on environment |
| service | Service | checkout, payment, inventory | Query dependent on cluster; can be Multi-value/All |

**Name** is the technical identifier used in the URL; **Label** is only what viewers see. If Name is `service`, the URL must use `var-service`, even if Label is “Service”.

### Destination Query Must Reference Variables

Example PromQL on the details dashboard:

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

Metric/labels are examples. Replace with real metrics and verify labels in Explore. If the URL contains `var-service=checkout` but the destination query does not reference the `service` variable, the service will still not be filtered by that selection.

### Mapping Between Source and Destination Variable Names

To pass automatically using Include current template variable values, both dashboards should use the **same variable names**. If the source dashboard uses `service` while the destination uses `service_name`, `var-service` will not automatically turn into `var-service_name`. When names differ, create an explicit mapping in the link or standardize variable names.

## 4. Grafana URL Parameters

Grafana uses standard query parameters:

| Parameter | Meaning | Example |
|---|---|---|
| from | Start timestamp | from=now-1h or epoch milliseconds |
| to | End timestamp | to=now or epoch milliseconds |
| timezone | Display timezone | timezone=utc, timezone=browser, or supported timezone |
| var-name | Template variable value | var-environment=staging |
| refresh | Dashboard refresh interval when supported | refresh=30s |
| viewPanel | Opens a specific panel in panel view mode when appropriate | viewPanel=12 |

A dashboard URL typically takes the form:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

Grafana recognizes variables by the `var-` prefix and the variable's **technical Name**. Other query parameters must be placed after the first `?` and joined with `&`.

### Relative URLs vs Absolute URLs

**Relative time:**

~~~text
from=now-1h&to=now
~~~

When a user opens the link 10 minutes later, the time range shifts to the time of opening. This is usually suitable for live monitoring dashboards.

**Absolute time:**

~~~text
from=1796706000000&to=1796709600000
~~~

Both values are epoch milliseconds, preserving the same historical window even if opened later. This is the right choice when investigating an incident that already happened, writing reports, or reproducing evidence.

### Do Not Confuse `from`/`to` with Variables

`from` and `to` are the dashboard time picker's state, **not template variables**. `var-from` and `var-to` would be two separate variables if the dashboard actually declared them. When inspecting URLs, do not add the `var-` prefix to time ranges.

## 5. Preserving Time Range with a Dashboard Link

A Dashboard link is convenient when you want to open another dashboard from overview and **keep the overall state intact**.

### UI Configuration

1. Open **Service overview**.
2. Select **Dashboard settings → Links** (navigation names may vary by version).
3. Select **Add dashboard link**.
4. Choose destination dashboard **Service details** or enter the target URL by UID.
5. Set a clear title, e.g., **Open service details**.
6. Enable **Include current time range**.
7. Enable **Include current template variable values**.
8. Choose same tab/new tab behavior according to workflow.
9. Save dashboard and test with at least two different `environment`/`cluster`/`service` combinations.

Checkbox names may vary slightly across versions. Verify that the resulting URL actually contains `from`, `to`, and `var-*` parameters after clicking.

### When Both Dashboards Share Variable Names

Example source selections:

~~~text
environment = staging
cluster = stg-a
service = checkout
time range = now-1h to now
~~~

Expected destination link equivalent:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

This illustrates the parameters Grafana adds when Include options are enabled; the UI will not necessarily generate the string in this exact order.

### Acceptance Criteria

- Destination dashboard opens the correct UID.
- `environment`/`cluster`/`service` dropdowns receive the right values.
- Time picker displays the right range.
- Destination query interpolated the right labels.
- If a variable is chained/dependent, the option list and current value remain valid.
- If the destination has no data, the No data state is explained; it does not silently switch to another environment.

## 6. Preserving Current Variables with `__all_variables`

In Data links and Panel links, the built-in variable `${__all_variables}` can insert **all current dashboard template variables** into the URL. It is useful when source and destination share the same variable names.

### Example

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}
~~~

If the source dashboard has `environment=staging`, `cluster=stg-a`, and `service=checkout`, Grafana interpolates the corresponding `var-environment`, `var-cluster`, and `var-service` parameters. Actual values depend on variable state and Grafana configuration at link creation time.

### Preserving Both Variables and Time Range

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&${__url_time_range}
~~~

`${__url_time_range}` generates URL parameters for the current time range. This is a concise way to preserve both variable selections and time range when opening a compatible dashboard.

### `__all_variables` Does Not Replace Mapping Checks

- If the destination uses different variable names, parameters still carry the source names.
- If the destination lacks a matching variable, the value may be ignored.
- If the destination query does not reference the variable, the data scope may remain unchanged.
- If the source uses hidden or multi-value variables, inspect the URL and destination state.
- Do not treat `__all_variables` as access permissions; it only passes state.

When only a few variables need to be passed, writing them explicitly makes review easier and avoids sending unrelated variables to the destination dashboard.

## 7. `__url_time_range`, `__from`, and `__to`

Grafana provides built-in variables to carry time state.

| Built-in | Content | When to use |
|---|---|---|
| `${__url_time_range}` | Current URL `from` and `to` parameters | Keeping the source dashboard's exact time range |
| `${__from}` | Start timestamp in milliseconds | Building URLs with explicit time ranges |
| `${__to}` | End timestamp in milliseconds | Building URLs with explicit time ranges |
| `${__value.time}` | Timestamp of the clicked datapoint, when supported by context | Opening context at a single data point |

### Pattern to Keep Current Range

~~~text
/d/LAB-DETAILS/service-details?${__url_time_range}
~~~

### Manual Concatenation Pattern

~~~text
/d/LAB-DETAILS/service-details?from=${__from}&to=${__to}
~~~

There is no need to use both `__url_time_range` and add `from`/`to` again. Both achieve the same goal; pick one clear method to avoid duplicate query parameters.

### Linking from a Datapoint

In a Time series, if a Data link is triggered from a datapoint, `__value.time` can provide that point's timestamp. You can pass this timestamp to the destination page to open that exact moment, if the destination supports receiving it that way.

~~~text
/d/LAB-DETAILS/service-details?from=${__value.time}&to=${__value.time}
~~~

This example opens a single timestamp, **and does not automatically create a ±5 minute window**. To view context around the point, keep the current range or design a destination with an appropriate time span. Do not assume Data link templates automatically support timestamp arithmetic without a corresponding formatter/feature provided by Grafana.

## 8. Passing Variables Explicitly with `var-name`

When you want to pass specific variables precisely, you can write the URL:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout
~~~

This fits when:

- You only want to pass `environment` and `service`.
- The destination has different variable names requiring explicit mapping.
- You want to click a row and open only that service.
- You want to drop an old variable currently selected on the source dashboard.

### Mapping When Variable Names Differ

Suppose the source dashboard has Name `service` while the destination uses `service_name`. The URL must send:

~~~text
/d/LAB-DETAILS/service-details?var-service_name=checkout
~~~

To map `environment` and `cluster` as well:

~~~text
/d/LAB-DETAILS/service-details?var-env=staging&var-cluster_name=stg-a&var-service_name=checkout
~~~

The destination key is the real Name of each variable; the display Label does not determine the parameter.

### Avoid Passing a Default Value by Mistake

If a link hard-codes `var-service=checkout`, every click opens checkout even when the source selects payment. That is a **fixed value**, not the current selection. For links reflecting source state, use Include current values or built-ins; for per-row links, use the clicked field/label.

## 9. Passing Variables from a Table Data Link

A Table may have columns:

| environment | cluster | service | error_ratio |
|---|---|---|---:|
| staging | stg-a | checkout | 0.065 |
| staging | stg-a | payment | 0.012 |
| staging | stg-b | inventory | 0.000 |

To click the checkout row and open the details page, the Data link must pull values **from the exact selected row**.

### Example URL Template

~~~text
/d/LAB-DETAILS/service-details?var-environment=${__data.fields["environment"]}&var-cluster=${__data.fields["cluster"]}&var-service=${__data.fields["service"]}&${__url_time_range}
~~~

`${__data.fields["..."]}` built-ins reference field values in the clicked row, provided the field exists and the Data link is configured in the right context. Before using:

1. Open **Inspect → Data** and verify actual field names.
2. Check that transformations did not rename/hide the fields.
3. Create the Data link on an appropriate field (usually `service` or the field users click).
4. Click the checkout row and inspect the interpolated URL.
5. Confirm the destination receives `environment`, `cluster`, `service`, and the time range.

### Click One Service Value or Keep All Selections?

Two different goals:

- **Investigate clicked service:** URL takes `service` from the row, passes same-row `environment`/`cluster`, and current time range.
- **Compare selected services:** URL keeps current variables via `__all_variables` without overwriting `service` with a single row value.

Use distinct titles so users understand the choice. Do not mix both goals into one unpredictable link.

### Do Not Guess Field Names

If a Table has display name `Service name` while the technical field is `service_name`, the `__data.fields` syntax must reference the real field per the Data frame. Check after `Organize fields`, `Rename by regex`, or SQL query transformations; do not rely on visible column headers.

## 10. Passing Variables from a Time Series Data Link

In a Time series, a service is usually a **series label**, not a column field like in a Table. When clicking a line with labels:

~~~text
/d/LAB-DETAILS/service-details?var-service=${__field.labels.service}&${__url_time_range}
~~~

If `cluster` is also needed:

~~~text
/d/LAB-DETAILS/service-details?var-cluster=${__field.labels.cluster}&var-service=${__field.labels.service}&${__url_time_range}
~~~

`__field.labels` can only be used when the series/field actually carries those labels. If the query ran `sum(...)` and dropped the `service`/`cluster` labels, the Data link cannot pull values no longer present in the result.

### When a Field Label Contains a Dot

For label names unsuitable for dot notation, Grafana supports bracket syntax in appropriate contexts, for example:

~~~text
${__field.labels["service.name"]}
~~~

Verify the variable list in your Grafana version's editor; do not guess label names from display names.

### Clicking a Datapoint Differs from Clicking Legend/Series

Depending on visualization and configuration, Data link context may be field/series or datapoint. `__value.time`, `__value.raw`, and `__field.labels.service` do not share the same meaning:

- `__value.time`: datapoint timestamp.
- `__value.raw`: datapoint metric number.
- `__field.labels.service`: service identifier label of the series.

Do not use `__value.raw` as `var-service`; when clicking RPS=125, the destination may receive a service named 125.

## 11. Multi-Value and All When Passing to Destination

If the `service` variable allows Multi-value, the URL must preserve multiple values. Grafana URL variable syntax supports repeating the parameter with the same name:

~~~text
var-service=checkout&var-service=payment
~~~

Do not assume combining into this is equivalent:

~~~text
var-service=checkout,payment
~~~

A comma-separated string can be parsed as **one single value**, not two independent selections.

### The `queryparam` Formatter

Grafana supports the `queryparam` formatter to generate query parameters from a variable, for example:

~~~text
${service:queryparam}
~~~

For Multi-value, the formatter can generate repeated `var-service` parameters. Use the syntax suggested in your Grafana version's URL editor, then check the real URL; do not manually concatenate CSV.

### Passing `All`

When a variable has **Include All**, the URL can represent the All state as `var-service=All` per Grafana's mechanism. The destination dashboard must have a compatible All configuration; if the destination does not enable Include All or uses a different custom all value, the query may treat `All` literally and return No data.

**`All` must also preserve parent scope.** All services in `staging`/`stg-a` is not necessarily equivalent to All services across all environments. Pass `environment` and `cluster` alongside `All`, and verify the destination query still has the proper selectors.

### Keeping `All` vs Listing Every Service

`All` can be a pattern/Custom all value (e.g., regex `.*`) rather than an enumeration of all current services. When navigating to the destination dashboard:

- Check that the destination has the same meaning for All.
- Check Custom all value and query formatters.
- Do not assume source and destination share the exact same service catalog.
- If a specific list is needed, use actual Multi-value and verify repeated parameters.

## 12. Relative Time and Absolute Time: Choosing by Goal

| Goal | Suitable time range type | Reason |
|---|---|---|
| Continuous monitoring, opening link to view “past hour” | Relative now-1h to now | Updates relative to open time |
| Investigating a finished incident | Absolute timestamps | Preserves exact historical window |
| Comparing before/after deploy | Absolute or clearly defined relative ranges | Both dashboards must use identical boundaries |
| Click datapoint to view same observed window | Current range via `__url_time_range` | Does not shift scope when switching dashboards |
| Open one exact timestamp | `__value.time` or narrow absolute range | Inspects the clicked timestamp |

### Common Mistake Example

The source dashboard is viewing an incident from 10:00 to 10:15. The link only has:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout
~~~

The destination dashboard receives no `from`/`to`, so it uses its default or saved range. The user sees checkout, but at a different hour, and may falsely conclude the error disappeared.

### How to Preserve Time Range

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&${__url_time_range}
~~~

Or:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&from=${__from}&to=${__to}
~~~

### Relative Range Shifts Based on Open Time

If the source uses `now-1h to now`, the link can keep the relative range. If the user clicks at 10:15 and opens at 10:18, the destination shows 09:18–10:18, not 09:15–10:15. That is the expected behavior of a relative range.

If the requirement is to inspect the exact 10:00–10:15 incident, switch to an **absolute range** before sharing the link or use fixed epoch timestamps.

## 13. Timezone and Timestamps

Grafana handles time internally as timestamps, while timezone affects how timestamps are **displayed**. A dashboard can use browser timezone, UTC, or a supported IANA timezone.

Example:

~~~text
from=1796706000000&to=1796709600000&timezone=utc
~~~

The two values are epoch milliseconds in an illustrative example. When the destination uses the same timestamps but a different display timezone, the queried data still belongs to the same instant/range; displayed clock times may differ.

### Checking When Logs and Traces Appear Offset

1. Record `from`, `to` in the real URL.
2. Confirm the destination dashboard's timezone.
3. Check timestamps of Loki entries and Tempo spans in UTC/epoch.
4. Compare start/end times on the time picker and panels.
5. Do not add/subtract 7 hours to URL epochs just because the browser is in UTC+7.

### Same Time Range Does Not Guarantee Synchronized Data

Prometheus, Loki, and Tempo can have different ingest delays, scrape intervals, retention, or sampling. Matching `from`/`to` requests the same time window, but does not guarantee all three sources have complete data for every timestamp. When one source shows No data, check freshness/retention rather than altering the time range arbitrarily.

## 14. Preserving Context When Going from Metrics to Logs and Traces

In observability, three sources may name fields differently:

| Signal | Source | Example field/label |
|---|---|---|
| Metrics | Prometheus | service, cluster, environment |
| Logs | Loki | service_name, cluster, environment |
| Traces | Tempo | resource.service.name, trace_id, span attributes |

A dashboard variable may have the generic name `service`, yet each query must map to its source's exact field.

### From Metrics to Logs

PromQL:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Data link to logs dashboard:

~~~text
/d/LAB-LOGS/checkout-logs?var-environment=staging&var-service=${__field.labels.service}&${__url_time_range}
~~~

The destination Loki query can use:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
~~~

This is an illustrative mapping: Prometheus label `service` is passed into dashboard variable `service`, and LogQL applies it to Loki stream label `service_name`. Verify Loki actually has this label; if `service` is only a JSON field, the query needs to parse/filter per schema.

### From Logs to Trace

A log record with a valid `trace_id` can create a Data link to Tempo trace detail. The destination URL must:

- Use a **real trace ID** from the log field/structured metadata.
- Select the proper Tempo data source/organization if the URL flow requires it.
- Keep the time range or use the appropriate trace detail route.
- Never synthesize a trace ID from a service name.
- Accept that sampling/retention may mean the trace no longer exists.

### Do Not Turn Service Selection into a Trace ID

`service=checkout` identifies a service; it does not identify a request. Opening a specific trace requires `trace_id`. To find multiple traces by service/time, use trace search or TraceQL suited to your version/datasource, not an exact trace link with a service value.

## 15. Passing State When Variable Names Differ

Not every dashboard uses the same variable schema. You can map manually:

| Source variable | Destination variable | URL parameter |
|---|---|---|
| environment | env | var-env=... |
| cluster | cluster_name | var-cluster_name=... |
| service | service_name | var-service_name=... |

Example Data link from a Table:

~~~text
/d/LAB-DETAILS/service-details?var-env=${__data.fields["environment"]}&var-cluster_name=${__data.fields["cluster"]}&var-service_name=${__data.fields["service"]}&${__url_time_range}
~~~

### Mapping Rules

1. The destination must declare a variable whose Name matches the parameter.
2. The value must belong to the destination variable's valid domain.
3. The destination query must reference that variable.
4. If the destination variable depends on another variable, pass parent variables beforehand/simultaneously so dropdowns and queries have context.
5. Verify the interpolated URL and current values at the destination.

### Avoid Confusing Variable Name with Data Label

The query label name might be `service_name`, the dashboard variable might be `service`, and the Data link might read field `service`. These three names differ and can be mapped intentionally. Document the mapping clearly in the dashboard description or runbook.

## 16. Chained Variables and Initialization Order at Destination

For example:

- `environment` selects staging or production.
- `cluster` queries the cluster list based on `environment`.
- `service` queries the service list based on `cluster`.

When a link only passes `var-service=checkout` without passing `environment`/`cluster`, the destination may:

- Retain default `environment`/`cluster`.
- Refresh the query variable and drop `checkout` if it is invalid there.
- Display a stale value while the query returns no data.
- Display a different service list than the source.

### How to Design Reliably

1. Pass **parent variables** `environment` and `cluster` alongside `service`.
2. Ensure chained variables refresh properly according to parent selections, if configured to refresh on dashboard load/time range.
3. Verify `service=checkout` actually belongs to the selected cluster.
4. Check the destination's Query inspector to confirm the query interpolated properly.
5. If a value is invalid, display No data/invalid scope clearly instead of silently switching to All.

### Note on Hidden Variables

Hidden variables can still affect queries. If they must be kept to preserve tenant/namespace/region, pass them via Include current variables or explicit parameters. Do not assume hidden variables do not matter just because users cannot see the control.

**Security:** hidden variables are not a security boundary. Permissions must be enforced in Grafana RBAC and datasource/backend.

## 17. Preserving State When the Link Already Has Query Parameters

A URL may already contain `orgId`, `viewPanel`, `var-*`, or plugin parameters. When adding time range/variables:

- Use **only one `?`** to start the query string.
- Use `&` to append subsequent parameters.
- Avoid adding the same `from`/`to` parameter multiple times.
- Avoid repeating `var-service` with conflicting meanings.
- If the URL has a `#...` fragment, check the target application's fragment structure.

Example URL that already has a query string:

~~~text
/d/LAB-DETAILS/service-details?orgId=1&var-service=checkout&from=now-1h&to=now
~~~

To add `var-cluster`, append `&var-cluster=stg-a`; do not add a second `?`.

### `__all_variables` and Overriding One Variable

If using:

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&var-service=${__data.fields["service"]}
~~~

The URL may contain **multiple `var-service` parameters**: the list from the source and the value from the clicked row. Do not assume a later parameter always overrides an earlier one across every version/browser/destination. If the goal is a single service, a more testable approach is to **list parent variables explicitly** and send only `var-service` from the clicked row, omitting the old `service` selection.

## 18. URL Encoding and Values with Special Characters

Variable values may contain spaces, slashes, `&`, `+`, Unicode, or special characters. The URL query must preserve the exact value after decoding.

| Value | Illustrative encoded form | Risk if unencoded |
|---|---|---|
| checkout | checkout | Low |
| /api/v1/checkout | %2Fapi%2Fv1%2Fcheckout | Slash may be confused with a path segment |
| checkout & payment | checkout%20%26%20payment | `&` parsed as a new parameter |
| prod+blue | prod%2Bblue | `+` may be decoded as a space |
| Môi trường thử | UTF-8 percent encoding | Inconsistent across browser/proxy if mishandled |

### Using the URL Editor and Checking Final Values

Grafana may handle partial encoding when interpolating variables/built-ins. Do not encode again manually if a string is already encoded, because double encoding turns `%2F` into `%252F`. Do the following:

1. Build the Data link using built-in variables in the editor.
2. Click a value containing special characters in the lab environment.
3. Copy the generated URL.
4. Open the destination and inspect the actual variable current value.
5. If wrong, determine whether encoding failed during interpolation, browser, or proxy before fixing.

**Do not put secrets, tokens, API keys, PII, or sensitive log content into URL variables.** URLs can appear in browser history, server access logs, referrer headers, and screenshots.

## 19. Cases Where the Link Opens but Passes Wrong State

| Symptom | Possible cause | How to fix |
|---|---|---|
| Right dashboard but time range resets to default | Missing `from`/`to` or Include current time range | Enable include time range or use `__url_time_range` |
| Right service but wrong cluster | Only `service` was passed | Pass `cluster`/`environment` too |
| Destination selects All even though source chose checkout | Wrong variable name or Include current variables disabled | Check `var-Name` and actual URL |
| URL has `var-service=checkout` but query does not filter | Destination query does not reference the variable | Check PromQL/LogQL/TraceQL |
| Source `service`, destination `service_name` | Different variable names | Map to `var-service_name` |
| Multi-value merged into one literal | CSV in URL | Use repeated parameters/`queryparam` |
| All returns all of production | Missing parent variable or overly broad Custom all value | Pass environment/cluster and check matcher |
| Row click still keeps multiple old services | `__all_variables` combined with clicked service | Explicitly pass parent variables and one service |
| Link opens right hour but clock time looks shifted | Different timezone | Check timezone and timestamps |
| Datapoint link opens a single instant with no context | `from=to=__value.time` | Use current range or a destination with its own window |
| Table Data link passes empty value | Wrong field name or field dropped by transformation | Inspect Data frame, use exact field |
| Time series Data link passes a number instead of service | Used `__value.raw` instead of label | Use `__field.labels.service` |
| Loki panel shows No data after metrics link | Different label mapping or wrong selector | Map `service` to actual `service_name` |
| Tempo exact trace does not open | Empty/wrong trace ID or expired retention | Check real ID and trace search fallback |
| URL has two `?` characters | Query parameters concatenated wrongly | Use `&` after the first query string |
| Value containing `&` gets truncated | URL not encoded | Check URL editor and decoded value |
| `%252F` appears at destination | Double encoding | Remove one encoding step |
| Hidden variable lost | Hidden variable not included | Pass explicitly or include current variables |
| Service value disappears when changing cluster | Chained variable refreshed and service not in cluster | Pass parent variable, check option query |
| Link works for admin but not viewer | Different dashboard/datasource permissions | Check RBAC/backend |
| Link lost after provisioning | Edited in UI without updating managed source | Update managed dashboard JSON/provisioning |

## 20. Time and Variables Testing Matrix

| ID | Source state | Link | Expected result at destination |
|---|---|---|---|
| L01 | staging / stg-a / checkout / last 1h | Dashboard link | All three variables and relative range |
| L02 | production / prod-east / payment / absolute range | Dashboard link | Right scope and same two absolute timestamps |
| L03 | checkout + payment | Dashboard link | Multi-value preserved, not CSV |
| L04 | service=All, cluster=stg-a | Dashboard link | All within the right cluster |
| L05 | Table row checkout | Data link | Row's environment/cluster/service |
| L06 | Time series label payment | Data link | Service from field label |
| L07 | Time series datapoint | Data link | Time range preserved; if using point timestamp, destination handles instant clearly |
| L08 | Different variable names | Data link mapping | Source `service` maps to destination `service_name` |
| L09 | Cluster changed, old service invalid | Dashboard link | Clear No data/invalid selection, does not silently alter scope |
| L10 | Hidden variable holding namespace | Dashboard link | Namespace preserved if needed by query |
| L11 | UTC timezone at source, browser at destination | Dashboard link | Timestamps unchanged, timezone display explained |
| L12 | Service containing `&`/slash | Data link | Destination receives exact decoded value |
| L13 | Link already containing `orgId` | Dashboard link | Query parameters appended properly |
| L14 | Source panel has No data | Dashboard/Panel link | Still navigable, independent of datapoint |
| L15 | Viewer lacks datasource permission | Link to logs dashboard | Permissions still enforced, not bypassed |

### PASS Criteria

- URL has proper `from`/`to` or built-in time range.
- Destination time picker shows the right relative/absolute range.
- Destination variables receive exact values and exact technical names.
- Destination query references variables with accurate selectors/labels.
- Multi-value/All preserves intended semantics.
- Data links from rows/series capture the exact clicked context.
- No data and missing permissions are handled clearly.
- No duplicate parameters causing undefined behavior.

## 21. Hands-On Workflow Through Grafana UI

### Phase A — Preparation

1. Pick one lab dashboard as **Service overview** and another as **Service details**.
2. Record real UIDs, Grafana version, and base URL/subpath if applicable.
3. Record each variable's Name/Label, type, Multi-value, Include All, and dependencies.
4. Verify destination queries use the exact variables.
5. Select one relative range and one absolute range for testing.

### Phase B — Dashboard Link

6. Open Dashboard settings → Links.
7. Create a link to Service details.
8. Enable Include current time range and Include current template variable values.
9. Select staging/stg-a/checkout; open link and record target state.
10. Select production/prod-east/payment; reopen and verify values updated.
11. Set an absolute time range; open link and confirm destination preserves both timestamps.

### Phase C — Data Link

12. On a Table with `environment`, `cluster`, and `service` columns, create a Data link using `__data.fields`.
13. Click the checkout row and inspect the interpolated URL.
14. On a Time series with a `service` label, create a Data link using `__field.labels.service`.
15. Click the payment series and confirm destination receives `payment`, not the raw datapoint value.
16. Test Multi-value source: compare a link preserving the whole selection against a link opening only the clicked service.

### Phase D — Logs and Traces

17. Create a link from metrics to a Loki dashboard, mapping variable `service` to the real stream label `service_name`.
18. Keep the current time range and `environment`/`cluster`.
19. If logs have a real trace ID, create a link to Tempo exact trace; if not, use trace search/dashboard fallback.
20. Confirm the destination does not treat service name as trace ID and does not alter the time range unexpectedly.

### Phase E — Error Checks and Sign-Off

21. Test a service not belonging to the current cluster; verify No data/invalid state.
22. Test a value with special characters in the lab; verify URL encoding.
23. Test the link when the source panel has no data; the Dashboard link must still be accessible.
24. Test with a properly scoped viewer account; confirm RBAC and datasource permissions.
25. Save/reload/deploy per lab workflow and retest.
26. Record the redacted URL, source state, destination state, query, and PASS/FAIL.

### Acceptance Report Template

~~~text
Grafana version: [version]
Source dashboard UID: [UID]
Destination dashboard UID: [UID]
Source variable names: [environment, cluster, service]
Destination variable names: [record actual names]
Source values: [staging, stg-a, checkout]
Source time range: [relative/absolute, from, to]
Source timezone: [UTC/browser/IANA]
Link type: [Dashboard / Panel / Data]
Generated URL (redacted): [URL]
Destination variable state: [values]
Destination time range: [from, to, timezone]
Destination query: [selector/labels accurate or flawed]
Data source permissions: [PASS/FAIL]
Result: PASS / FAIL / NOT APPLICABLE
Finding: [evidence and remediation]
~~~

## 22. Self-Check Exercises

1. Source dashboard has `service=checkout`, `cluster=stg-a`, `environment=staging`, time range `now-1h` to `now`. Write the URL parameters needed for the destination to preserve state.
2. Destination has Name `service_name`, source has Name `service`. Which parameter must appear in the URL?
3. Source selects `checkout` and `payment`. Why might `var-service=checkout,payment` be wrong?
4. Does enabling Include current variables on a Dashboard link automatically guarantee the destination query filters properly? State the missing condition.
5. What is the difference between `__url_time_range` and `__from`/`__to`?
6. When is relative time more suitable than absolute time?
7. When is absolute time needed to reproduce an incident?
8. Why can timezone change displayed clock hours without changing the queried instant?
9. Which built-in does a Table Data link use to pull `service`?
10. Which built-in does a Time series Data link use to pull the `service` label?
11. Why is `__value.raw` unsuitable as a `service` variable?
12. What does a datapoint link setting both `from` and `to` equal to `__value.time` show you?
13. How do you preserve `environment`/`cluster` when clicking a single service in a Table?
14. When should `__all_variables` not be used for a row-click link?
15. Why might a hidden variable still need to be passed to the destination dashboard?
16. If Loki uses label `service_name` while the dashboard variable is `service`, where is the mapping performed?
17. A link has the right URL, yet the destination panel does not change service: which query needs checking?
18. Why must links never be used to bypass datasource access permissions?
19. What needs checking when the `service` variable depends on `cluster`?
20. Why does No data in a source panel not disable a Dashboard link?

## 23. Troubleshooting: Links Preserving Wrong Time or Variables

| Symptom | Cause | Resolution |
|---|---|---|
| Destination resets to default time range | Missing `from`/`to` | Include current time range or `__url_time_range` |
| Destination right service but wrong environment | Parent variable not passed | Add `var-environment` |
| Destination right environment but wrong cluster | Cluster variable omitted or mis-mapped | Pass `var-cluster`, check query |
| Dashboard link does not carry variables | Include current template variable values not enabled | Enable option or use `__all_variables` |
| `__all_variables` does not map different names | Destination variable name differs from source | Create explicit mapping |
| Table Data link produces empty | Field missing or matcher incorrect | Inspect Data frame, fix field reference |
| Time series Data link produces empty | Label dropped after aggregation | Keep label in query or use another field |
| Multi-value collapsed into one literal | CSV in URL | Use repeated params or `queryparam` |
| All is too broad | Missing parent variable/incompatible Custom all value | Restrict `environment`/`cluster` |
| Absolute incident shifts over time | Link passed relative range | Pass epoch `from`/`to` |
| Relative range differs from click time | Relative range evaluates at open time | Use absolute if reproducibility is required |
| Displayed time shifted by 7 hours | Different timezone | Check timezone, do not alter epoch |
| Tempo link receives service name | Wrong field mapped | Use real trace ID |
| URL broken due to `&` or `+` | Wrong encoding | Check URL editor and decoded value |
| Link opens panel with no data | Destination query has different scope/time | Compare source state, target variables, query |
| Link fails for viewer | Missing permissions | Check dashboard/datasource RBAC |
| Link disappears after deploy | UI edits did not update provisioning source | Update source config per workflow |

## 24. Checklist Before Sharing an Observability Link

1. **Right destination UID:** use the real dashboard UID, do not guess from title/slug.
2. **Goal-aligned time range:** relative for live, absolute for historical incidents.
3. **Clear timezone:** record UTC/browser/IANA if displayed clock times matter.
4. **Preserve current variables:** enable Include options or use built-ins.
5. **Exact Name:** URL uses `var-Name`, not Label.
6. **Explicit mapping:** if source/destination differ in variable names, create explicit target parameters.
7. **Keep parent scope:** `environment`, `cluster`, `namespace` must follow along with `service`.
8. **Destination query uses variables:** verify actual PromQL/LogQL/TraceQL.
9. **Multi-value/All:** check repeated parameters and Custom All semantics.
10. **Right Data link context:** Table uses row fields, Time series uses series labels.
11. **Do not confuse point timestamp with range:** `__value.time` is an instant, not an automatic window.
12. **URL encoding:** avoid double encoding and avoid special characters splitting query parameters.
13. **No data fallback:** Dashboard/Panel links must remain usable when no datapoints exist.
14. **Access permissions:** links grant no extra permissions; verify viewer role and datasource access.
15. **Data protection:** do not pass secrets/PII in URLs.
16. **Test real URL:** inspect source state, generated URL, target variables, target time range, and query.
17. **Maintainability:** save changes in dashboard JSON/provisioning if managed by Git/IaC.

**Remember:** A Grafana link is only reliable when **the destination receives both the right time and the right variable selections**. Dashboard links are convenient for keeping general state; Data links pass specific values from rows/series; `__all_variables` and `__url_time_range` help preserve context when variable names match. After opening the link, always check dropdowns, the time picker, and the destination query. **A valid URL is not enough; destination data must reflect the right scope and the right moment.**

### Official References

- [Grafana — Create dashboard URL variables: from, to, timezone, var-*](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Manage dashboard links: include current variables and time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links and actions: built-in variables and field values](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add and manage dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Loki data source and LogQL](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source and trace links](https://grafana.com/docs/grafana/latest/datasources/tempo/).
