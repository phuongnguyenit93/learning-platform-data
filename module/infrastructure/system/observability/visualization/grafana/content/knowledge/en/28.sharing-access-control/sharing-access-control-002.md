# Preserving Time Ranges and Variable Selections in Links

An on-call engineer receives an alert that the **checkout** service in **production** had an error spike over the last 15 minutes. They open Grafana, select cluster `ap-southeast-1`, service `checkout`, route `POST /orders`, and the incident time window. From an error table, they click a link to a detailed dashboard. However, the target dashboard opens showing the default service `inventory` and **Last 6 hours**. The chart still shows data, but it no longer answers the right question. When the link is sent to a colleague, the recipient also cannot reproduce what the on-call engineer just saw.

This is a **loss of investigation context** failure. A useful link does not just take the viewer to the right dashboard; it preserves the **time range**, **variable selections**, and, when possible, the **selected data item**. This lesson explains how to design, share, test, and safeguard these links in Grafana so two people can discuss the same event instead of looking at two different datasets.

This lesson belongs to the **Sharing and Access Control** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, access control, and provisioning to analyze system incidents. This content focuses on **preserving time ranges and variable selections in links**, rather than serving as a general guide to all Grafana sharing features.

After this lesson, you will be able to:

- Distinguish **dashboard path**, **time range**, and **variable values** in a URL.
- Choose **relative time** for continuous monitoring or **absolute time** to reproduce a historical incident.
- Pass `from`, `to`, and `var-<name>` parameters when sharing dashboards.
- Use built-in link variables such as `${__url_time_range}` and `${__all_variables}` in the proper context without creating duplicate parameters.
- Understand limitations of **All**, **multi-value**, **chained variables**, hidden variables, and variables named differently between two dashboards.
- Design dashboard links, panel links, and data links that retain context when drilling down by service, route, or instance.
- Share **Explore**/Loki/Tempo queries with the selected time range, datasource, and query without guessing internal URL formats.
- Distinguish a **context-preserving link** from **data access permissions**: a link does not grant permission to view a datasource, tenant, or dashboard.
- Test, troubleshoot, and hand off a reproducible set of deep links in incident response workflows.

## 1. An Investigation Link Is a Context Contract

### 1.1. Right Page Does Not Guarantee Right Data

A Grafana URL can open successfully and still be **operationally wrong**. For example:

| Component | Source context | Wrong target page | Consequence |
| --- | --- | --- | --- |
| Environment | production | staging | Viewing test environment metrics |
| Service | checkout | inventory | Investigating the wrong service |
| Cluster | ap-southeast-1 | all clusters | Errors masked by healthy regions |
| Route | POST /orders | All routes | Error ratio diluted |
| Time | 10:15–10:30 | Last 6 hours | Short spike loses visibility |
| Datasource | Prometheus production | Prometheus staging | Numbers look plausible but come from the wrong source |

Before designing a link, state the target question clearly: "Open the endpoint dashboard for **checkout / POST /orders / production** during the **exact window of the error**." Each part of that question needs a place to live or a way to be passed.

### 1.2. Four Context Layers to Distinguish

1. **Destination:** dashboard UID, panel, or Explore view.
2. **Time:** `from`–`to` range and relative/absolute semantics.
3. **Filters:** environment, cluster, namespace, service, route, and template variables.
4. **Data source and identity:** datasource, organization, tenant, access permissions, and ingestion status.

A URL can carry layers 1–3 and some identifiers from layer 4. **Actual access permissions** are still determined by Grafana, the datasource, and backend systems.

### 1.3. Investigation Journey Diagram

```mermaid
flowchart TD
    A["Checkout health dashboard<br/>production, route POST /orders<br/>10:15–10:30"] --> B["Data link: Route details"]
    B --> C["Endpoint dashboard<br/>preserves time + service + route"]
    C --> D["Explore: Loki logs<br/>filters service + time + trace ID if present"]
    C --> E["Explore: Tempo traces<br/>query/Trace ID in the same incident window"]
    D --> F["Investigation record<br/>link + description + evidence"]
    E --> F
```

If any step falls back to a default time range or variable, the investigation chain breaks. If someone lacks permission to view Loki/Tempo, the link may open Grafana and still return no data.

### 1.4. Simple Design Rules

For every link, answer:

- **Where** does the user click the link from and **where** do they want to go?
- Should time be **preserved as-is**, **locked**, or **narrowed around a point**?
- Which variables must be kept? Which variables must be replaced by the value of the selected row/series?
- Do variable names on the target dashboard match those on the source dashboard?
- Does the recipient have permission to read the appropriate dashboard, datasource, and tenant?
- After opening, can the recipient verify the time range, service, and route in the UI?

## 2. Understanding Grafana Dashboard URLs

### 2.1. Basic Components

An example dashboard URL:

```text
https://grafana.example.internal/d/checkout-health/service-health
  ?orgId=1
  &from=now-1h
  &to=now
  &var-environment=production
  &var-cluster=ap-southeast-1
  &var-service=checkout
```

The lines above are wrapped for readability; in actual use, a URL is a single continuous line. Meanings:

| Component | Role |
| --- | --- |
| `/d/checkout-health/service-health` | Accesses the dashboard; `checkout-health` is the **dashboard UID** in this example |
| `orgId=1` | Specifies organization context if the environment uses multiple orgs |
| `from=now-1h` | Starts one hour before the current time |
| `to=now` | Ends at the current time |
| `var-environment=production` | Selects the variable named `environment` |
| `var-cluster=ap-southeast-1` | Selects the variable named `cluster` |
| `var-service=checkout` | Selects the variable named `service` |

The `service-health` name after the UID is a descriptive slug to make the URL readable; the **UID** is the stable identifier that should be used for dashboard links. Do not hard-code the slug as the identifying key. A dashboard whose title changes may get a different slug, whereas the UID is designed to stay stable unless intentionally changed.

### 2.2. `var-<name>` Syntax

Grafana uses the query parameter **`var-` plus the variable name** to restore a template variable's value:

```text
var-environment=production
var-service=checkout
var-route=POST%20%2Forders
```

The value `POST /orders` is URL-encoded as `POST%20%2Forders` in the example. Spaces, `/`, `&`, `+`, `#`, and Unicode characters must be handled with proper URL encoding. Do not concatenate raw user input into links without encoding.

**Variable names must match** between the URL and the variable configured on the target dashboard. `var-env=production` will not select a variable named `environment`; if names differ, they must be mapped explicitly.

### 2.3. Passing Multiple Variables at Once

Example of a historical URL with one environment and one service:

```text
/d/checkout-health/service-health?from=1730000000000&to=1730003600000&var-environment=production&var-service=checkout
```

The two timestamps in the example are **Unix milliseconds**, separated by exactly **3,600,000 ms = 1 hour**. This is an illustrative interval, not a live incident time. The recipient will open the fixed interval even when clicking the link days later, provided the data is still within retention.

### 2.4. Dashboard UID, Panel ID, and Variables Have Different Roles

```text
/d/<dashboard-uid>/<slug>?from=...&to=...&var-service=...
```

`dashboard-uid` identifies the dashboard; `var-service` is merely an input to that dashboard. The same dashboard can display multiple services via variables, but a link cannot guess which service to pick if the parameter is missing. For panel-level sharing, Grafana may add panel-specific parameters or paths depending on the version; use the panel's Share feature to obtain the exact URL rather than guessing the structure.

### 2.5. Timezone Is Display Formatting, Not a Change in Time Meaning

Unix milliseconds represent the same absolute instant regardless of the viewer's timezone. However, time labels in Grafana may be displayed according to the dashboard timezone or browser/user profile. When writing incident records, include the timezone (e.g., UTC or Asia/Ho_Chi_Minh) to avoid confusing the event time with how it is rendered.

Do not simply write "10:15–10:30" if the team spans multiple timezones. For important incidents, also record the UTC range or absolute timestamps.

## 3. Time: Relative or Absolute?

### 3.1. Relative Time — Suitable for Current Monitoring

Examples:

```text
?from=now-30m&to=now
?from=now-1h&to=now
?from=now-24h&to=now
```

These ranges **slide with the time the user opens the link**. A recipient opening it a day later will see the most recent hour of the following day, not the original incident hour.

Use relative time when:

- Creating on-call dashboard bookmarks.
- Embedding permanent links in runbooks.
- Opening service health to observe the current state.
- An operational process always asks "in the last 15 minutes".

### 3.2. Absolute Time — Suitable for Reproducing an Incident

Example:

```text
?from=1730000000000&to=1730000900000
```

The difference between the two values is **900,000 ms = 15 minutes**. Whether opened today or days later, the recipient requests the same time window, unless data has aged out of retention or access was removed.

Use absolute time when:

- Handing off an incident between shifts.
- Sharing evidence in a ticket/postmortem.
- Comparing dashboards, logs, and traces at a known point in time.
- Asking someone else to reproduce a specific chart/event.

### 3.3. "Preserve Current Time Range" and "Freeze Current Incident Window" Differ

A link generated from a relative state can continue carrying `now-1h`. This **preserves the time range selection**, but **does not fix the absolute timestamps**. Conversely, copying the link after selecting an absolute range preserves the specific incident window.

Therefore:

1. If the goal is viewing current status: keep relative.
2. If the goal is reproducing an incident: switch the Grafana time picker to an absolute range before copying the link.
3. Test-open the link in a new tab and verify the From/To labels.
4. State the time type in the message: "fixed time link" or "Last 1 hour link".

### 3.4. Point-in-Time vs. Window Around a Point

A data link originating from a Time series data point can pass that point's timestamp. However, **a single timestamp does not replace a time range**: viewing logs at an exact 1 ms often finds no records due to clock skew/ingest delay.

In systems that support it, Grafana's `time` and `time.window` conventions can be used to create a window around a point; availability and syntax must be checked against the specific version/panel. A more controllable approach is creating an Explore link via the UI and confirming the result covers a sufficiently wide window before/after the event.

For example, an event at 10:20:00 can be investigated over 10:15:00–10:25:00 rather than at 10:20:00 exact. A 10-minute window is illustrative and must be adjusted for propagation, logging delay, and team needs.

### 3.5. Dashboard Time Range Is Not the PromQL Range Vector

A dashboard is viewing Last 1 hour, yet the query:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

still computes the **rate over a 5-minute window at each evaluation step**. Preserving dashboard `from`/`to` does not force every query to use the same range-vector window. Read the panel title and query description to know whether an SLI is computed over 5 minutes, 1 hour, or 30 days.

### 3.6. Same Time Range Can Still Show Different Data

Two people opening the same absolute link may see different results because:

- The datasource backend received late-arriving data.
- Recording rules or the query engine were updated.
- Retention/compaction deleted or altered data.
- One person has different permissions/tenant.
- Timezone only changes labels; filters or variable defaults differ.
- The panel was edited after the link was created.

A URL is a way to **recreate query conditions**, not an immutable snapshot of results. To preserve finalized evidence, include approved exports/images/records per data policy and do not confuse a snapshot with a live dashboard.

## 4. Preserving Dashboard Variable Selections

### 4.1. A Variable Has a Name, Value, and Selection Type

Grafana dashboards can use Query, Custom, Text box, Constant, Datasource, Interval, or Ad hoc filters variables (depending on version and datasource). For link passing, the most important aspects are:

- **Variable name:** URL key, e.g., `service`, not the display label.
- **Selected value:** e.g., `checkout`.
- **Selection type:** single, multi-value, or Include All.
- **Options query/source:** affects whether the value remains valid on the target dashboard.
- **Dependencies:** a service variable may depend on environment and cluster variables.

If the viewer selects a variable labeled "Service Name" whose technical name is `app`, the URL uses `var-app=checkout`, not `var-Service%20Name=checkout`.

### 4.2. Single Selection

Both source and target define the variable `service`. Pass:

```text
?var-service=checkout
```

The target dashboard will attempt to select that value. If `checkout` is not among the options returned by the datasource/query, the UI may apply different behavior depending on configuration and version; do not assume the link preserved the variable properly merely because the URL contains `checkout`.

### 4.3. Multiple Selections and Repeated Parameters

In a Grafana URL, a multi-value variable can be represented by repeated parameters:

```text
?var-service=checkout&var-service=inventory
```

These are **two values of the same variable**, not two different variable names. The target dashboard must have Multi-value enabled and its options must include both values to restore the selection accurately.

For Prometheus queries, a multi-value selection typically requires a regex matcher:

```promql
sum by (service) (
  rate(http_requests_total{service=~"$service"}[5m])
)
```

When using Grafana variables, the syntax may be written `service=~"$service"` or with explicit formatting such as `service=~"${service:regex}"` depending on context. Using an equality matcher `service="$service"` with a multi-selection string can yield empty or unexpected results.

### 4.4. Include All Does Not Mean a Fixed List

A variable can allow **All**. The All selection may be stored as a special value and expanded to the current option set, or use a **Custom all value** configured by an administrator.

Points to check:

- Does All on the source dashboard mean the same thing as on the target dashboard?
- Does Custom all value use regex `.*` or a special selector?
- Do both dashboards share the same datasource/tenant and label population?
- Has the set of services changed since the link was created?

**Do not replace All with a fixed list** just to construct a URL and call it "preserving All": a service added later will not be in the old list. Conversely, a link selecting "All" can expand according to data at the new query time, so it **does not guarantee the same historical set of series**.

### 4.5. Chained Variables Must Restore in Logical Order

Suppose a dashboard has:

```text
environment → cluster → namespace → service → route
```

The query populating `service` options depends on `namespace` and `environment`. If the link only passes `var-service=checkout` and omits `var-environment=production`, the target dashboard might default to staging and no longer have the checkout option.

A more complete link:

```text
?var-environment=production
&var-cluster=ap-southeast-1
&var-namespace=commerce
&var-service=checkout
&var-route=POST%20%2Forders
```

These lines form a single query string when concatenated. In practice, only the required variables to uniquely identify the service may be needed; however, any filter dimensions directly affecting the result must be passed or otherwise confirmed by the target dashboard.

### 4.6. Hidden Variables Still Affect Results

A variable can be hidden from the selection bar while still appearing in queries, such as `tenant`, `region`, or `datasource`. If a link omits an important hidden variable, the target dashboard may fall back to an inappropriate default.

However, **hiding a variable is not a way to protect data**. If access control relies solely on the `var-tenant` value from the URL, a user can edit the URL and request a different tenant. Enforce permissions at the backend/datasource and restrict data scope by real identity.

### 4.7. Variables Named Differently Between Two Dashboards

The source dashboard uses `service`, while the target dashboard uses `app`. Sending `var-service=checkout` will not automatically select `app`. Mapping is required:

```text
Source variable: service
Destination variable: app
Destination URL: ?var-app=checkout
```

Example when the variable value is interpolated from the source dashboard:

```text
/d/target-uid/target-dashboard?var-app=${service}
```

The `${service}` macro is the value of the `service` variable at the source. For special characters or multiple values, verify **URL encoding and formatting** in the Grafana version in use rather than assembling query strings haphazardly.

### 4.8. Text Box Variables Need Input Constraints

A Text box variable can accept a route, trace ID, or search string. If using this input to build a URL, URL-encode the value and avoid exposing secrets/PII. In queries, implementers must use proper syntax and escaping for PromQL/LogQL/TraceQL; **URL encoding does not equal safe query-language escaping**.

If the value comes from row data, do not assume it exists in the target variable's option list. Always inspect the result after opening the link.

### 4.9. Interval and Datasource Variables

A dashboard may have an `interval` variable or a variable selecting the Prometheus/Loki/Tempo datasource. If a link preserves service/time but the datasource variable resets to default, the answer may come from a different source. Check:

- Does the dataset actually exist in the target datasource?
- Does the datasource UID belong to the right environment/organization?
- Should the datasource variable be passed to the recipient or locked per deployment?
- Does the interval variable alter aggregation/rate calculations compared to the source?

For dashboards requiring strict control, manage datasources via UID/permissions/provisioning and allow variables only within valid scopes.

## 5. Dashboard Link, Panel Link, and Data Link: When to Use Which?

### 5.1. Dashboard Links

A **Dashboard link** is typically suited for navigating from one dashboard to a related dashboard:

- From `Checkout Service Health` to `Checkout API Detail`.
- From `Application Overview` to `Kubernetes Workload`.
- From service health to an SLO or dependency dashboard.

In dashboard editing, the **Links** section lets you add links to other dashboards or URLs. When dashboard link options are available, enable the equivalents of **Include current time range** and **Include current template variable values**. Option names may vary across versions.

Do not just check the boxes and assume everything works: if the target dashboard uses different variable names, unmatched source variables may be ignored. Open the link and verify the destination time picker/variables.

### 5.2. Panel Links

A **Panel link** is attached to a panel, such as an `Inventory latency` Time series linking to a dependency dashboard or runbook. When creating the link, use Grafana-supported variables to populate the time range and variables. A panel link does not necessarily know which series the user intended to pick if the panel has multiple series; if you need to pass the exact row/series value, a **data link** is more appropriate.

### 5.3. Data Links

A **Data link** is attached to a field, point, series, or cell/record in a visualization, depending on the panel. It is ideal for:

- Clicking `POST /orders` in a Table to jump to route details.
- Clicking an error point to open a time window around the timestamp.
- Clicking an instance in a Bar gauge to open pod diagnostics.
- Clicking a Trace ID in logs to open a Tempo trace.

Data links can use contextual data values, but field macro syntax and field selection capabilities depend on the Grafana version and visualization.

### 5.4. Quick Comparison

| Link type | Target | Available context | Common risks |
| --- | --- | --- | --- |
| Dashboard link | Another dashboard | Time range and current variables | Different variable names, nonexistent options |
| Panel link | Dashboard/URL from panel | Dashboard time/variables, some panel context | Link does not know selected row/series |
| Data link | URL/dashboard/Explore from data point/field | Time, variables, field/series/value | Wrong field macro, URL encoding errors, duplicate target variables |
| Share dashboard link | Current dashboard | Current time/variables depending on share mode/version | Sending relative instead of absolute for incidents |
| Explore shared link | Explore view | Datasource/query/time range per Explore state | Guessing URL serialization, datasource/tenant mismatch |

### 5.5. Link Source Is Not a Permission Source

A properly configured dashboard link can still return **Access denied**, query errors, or No data. Dashboard permissions, Grafana organization, datasource permissions, and backend tenancy are independent layers. Troubleshoot broken links by separating **cannot open the UI** from **opens but shows wrong data**.

## 6. Useful Macros in Grafana Data Links

### 6.1. `${__url_time_range}`

This macro interpolates the dashboard/visualization's time range into URL parameters, convenient for linking to another dashboard:

```text
/d/route-detail-uid/route-detail?${__url_time_range}
```

In this example, if the source dashboard is viewing a fixed window, the target link carries the corresponding `from` and `to`. This macro avoids assembling timestamps manually.

**Separator note:** when the URL has no query string yet, put `?` before the first parameter; if `?orgId=1` is already present, append remaining parameters with `&` appropriately. Inspect the rendered link to avoid `??`, `&&`, or missing `&`.

### 6.2. `${__from}` and `${__to}`

In Grafana contexts that support them, use:

```text
/d/route-detail-uid/route-detail?from=${__from}&to=${__to}
```

These macros typically interpolate the Unix milliseconds bounds of the current range. When date formatting is needed for another system, consult format options for your Grafana version; do not convert millisecond timestamps to seconds without checking what unit the target API expects.

### 6.3. `${__all_variables}`

This macro passes existing template variables:

```text
/d/target-uid/target-dashboard?${__all_variables}
```

For example, when the source selects production, checkout, and a list of routes, the macro generates the corresponding `var-*` query parameters. When the target has matching variable names, this reduces manual mapping.

**Do not use `${__all_variables}` as a permission-bypass mechanism.** Passed values are merely filter requests; Grafana and the backend must still validate data access permissions.

### 6.4. Combining Time and All Variables

A simple pattern for a target dashboard using the **same variable names**:

```text
/d/target-uid/target-dashboard?${__url_time_range}&${__all_variables}
```

After saving the link, click to verify the actual URL looks like:

```text
/d/target-uid/target-dashboard?from=1730000000000&to=1730000900000&var-environment=production&var-service=checkout
```

Values above illustrate structure only. Actual variable names and values depend on the source dashboard, active selections, and the Grafana version's interpolation behavior.

### 6.5. Do Not Add the Same Variable Twice

**Problematic** example:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&${__all_variables}&var-route=POST%20%2Forders
```

If `__all_variables` already emits `var-route`, the URL has two different values for the same variable. With a single-select or multi-select variable, the outcome may not match user intent.

**How to fix:**

- Use `__all_variables` if you want to keep the source's selected route **without overriding it**.
- Or pass **explicitly** only the required variables and set `route` from the selected row.
- Or align/adjust source/target variable names to avoid collision and test the link.

Example passing only time and two source variables, then selecting `route` from the row:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

This example assumes `environment` and `service` are **single-select** at the source. For multi-value variables, verify formatting/URL encoding rather than blindly concatenating multiple values into one parameter.

### 6.6. Reading Field Values in Data Links

Data links can use contextual values; in many Grafana versions, syntax looks like:

```text
${__data.fields["route"]}
${__value.raw}
${__value.time}
```

Where:

- `__data.fields["route"]` reads the value of the field named `route` from the corresponding row/frame if present.
- `__value.raw` uses the raw value of the selected point/cell (not the formatted display string with units).
- `__value.time` uses the data point's timestamp when provided by context.

Do not assume a macro exists in every panel, query format, or data frame type. Use the **Data links editor** variable picker and Preview/Save/Test in the running version; field names can change after transformations such as Organize fields or Labels to fields.

### 6.7. Scope and Percent-Encoding

When passing values containing spaces, `/`, `&`, or Unicode, the generated link must URL-encode properly. Some Grafana variable formatting options (such as `:percentencode`) support URL encoding, though multi-value handling may differ from repeated parameters. Inspect the URL **after interpolation** and verify the result on the target dashboard.

**Do not encode the entire URL as a single value**, as that also encodes `?` and `&`, breaking the query string structure. Only encode values passed in their proper context. Do not use raw URL string interpolation as a substitute for untrusted input validation or query-language escaping.

## 7. Hands-On Link Creation and Usage in Grafana UI

### 7.1. Sharing a Filtered Dashboard

Workflow for the on-call engineer:

1. Open the source dashboard and confirm the right **Grafana organization**.
2. Select `environment`, `cluster`, `namespace`, `service`, and other relevant variables.
3. Set the time picker to the exact investigation window.
4. If handing off a **specific incident**, choose an **absolute time range**; if creating an operational bookmark, intentionally use a relative range.
5. Use **Share / Copy link** or the corresponding dashboard sharing feature in your Grafana version.
6. Open the copied URL in a new tab; check the variables toolbar and time picker **before reading the charts**.
7. Send the link along with a one-sentence summary of service, environment, time, and what the recipient needs to look at.

Example of a helpful accompanying note:

> "Checkout / production / POST /orders, fixed window 10:15–10:30 UTC; check the 5xx error ratio panel then open route details. If no data appears, verify Prometheus production permissions and retention."

**Do not rely on the label "Copy link" to assume all context fields were carried over.** Inspect the generated URL, especially when sharing from different toolbars, choosing short URLs, or across versions.

### 7.2. Adding a Context-Preserving Dashboard Link

In dashboard edit mode:

1. Open **Dashboard settings → Links** (or equivalent UI).
2. Add a link to a target dashboard or URL.
3. Give it a descriptive action title, e.g., `View checkout API details`.
4. If the UI offers options, enable **include current time range** and **include current template variable values** when context preservation is needed.
5. Choose whether to open in the same tab or a new tab based on on-call needs.
6. Save the dashboard.
7. Set the source to a **non-default** service/time range, click the link, and verify on the target dashboard.

If source/target dashboards use different variable names, use a custom URL explicitly passing `var-...`; the UI's "include current variables" cannot guess that `service` should map to `app`.

### 7.3. Adding a Panel Link

A `p95 latency — checkout` panel can link to a dependency dashboard:

1. Open panel edit and the **Links / Panel links** section depending on version.
2. Set title `Investigate dependency latency`.
3. Point to the stable dashboard UID or appropriate URL.
4. Add macros for time range and variables if the UI does not add them automatically.
5. Save and test from a dashboard filtered to production/checkout.

If the panel has multiple routes or series and users need to open the specific selected route, switch to a **Data link**.

### 7.4. Adding a Data Link from a Route Table

Suppose a Table has fields `route`, `requests_per_second`, `error_ratio`, and `service`. Goal: the on-call engineer clicks row `POST /orders` to view that exact route in the detailed dashboard.

1. Confirm the `route` field contains stable route templates (not paths with order IDs).
2. Open the panel editor and **Data links / Links**.
3. Set title `View route in detail dashboard`.
4. Add the URL with time macro and variable/route field mappings.
5. Use the editor's Insert variable helper if available, rather than typing field properties from memory.
6. Save the panel, click a real row, and inspect the target URL.
7. Test a route containing `/`, spaces, or special characters to verify encoding.

If the data link field is missing from query output or hidden/renamed by a transformation, the link may point to the wrong path or contain an uninterpolated string.

### 7.5. Testing with Non-Default Selections

Test initially with:

```text
Time range: 2 hours ago to 1 hour ago (absolute)
Environment: staging
Service: inventory
Route: GET /stock/{sku}
```

Intentionally choosing non-default values exposes bugs where links fall back to "production/checkout/Last 6 hours" immediately. Once passing, test production checkout per the exercise.

### 7.6. Save, Copy, Paste, and Short Links

A dashboard with unsaved changes may differ from what the recipient sees. When a link relies on new panel or variable configurations, **save before sending** if permitted. With short URLs, recipients see a shorter path, yet you must still verify it resolves to the right time/variables; a short URL does not prove content was snapshotted or permissions locked.

### 7.7. Linking to a Dashboard Outside the Current Grafana

An external URL can point to another Grafana instance:

```text
https://grafana.ops.example/d/target-uid/detail?from=1730000000000&to=1730000900000&var-service=checkout
```

In this case, verify **hostname, organization, datasource, and variable names**. Even for the same `checkout` service, two Grafana instances using different metric schemas or data retention can display different results. Do not send internal environment links to partners if hosts and permissions do not allow it.

## 8. Preserving Context When Moving from Metrics to Loki and Tempo

### 8.1. Signal Linking Is More Than Changing Pages

A Prometheus dashboard might show checkout's error rate spiking from 10:15 to 10:30. The on-call engineer wants to view:

- **Loki logs:** specific errors during this window, for the right service/environment.
- **Tempo traces:** slow or erroring requests during this window, or a known Trace ID.
- **Dependency dashboard:** latency/error rate of inventory, database, or payment over the same time.

Each destination represents filters differently. For instance, Prometheus uses label `service`, Loki uses stream label `service_name`, and Tempo uses resource attribute `service.name`. Passing just the string `checkout` is not enough if the query selector does not match the target schema.

### 8.2. Opening Explore from a Dashboard Using Built-in Features

To continue analyzing a query, prefer using the **Explore** action from the relevant panel:

1. Open the panel menu and select **Explore** or equivalent action if available.
2. Confirm Explore selects the right datasource UID.
3. Confirm the time picker preserves the desired investigation window.
4. Check that the query carried over and variables were interpolated.
5. Refine the query if needed, then use **Share/Copy link** from Explore to hand off to others.

Explore URLs may use query-state structures encoded per Grafana version. **Do not guess `left=...` or `panes=...` schemas** to write hardcoded links without verifying compatibility. The running version's UI is the most reliable source for generating Explore links.

### 8.3. Conceptual Example with Loki

In Loki Explore, a query for checkout might look like:

```logql
{service_name="checkout", environment="production"}
| json
| level="error"
```

This is an illustrative query; labels and the `level` field may differ in real systems. When pivoting from a dashboard to Loki, preserve the **incident window** and verify the query filters the right service/namespace/tenant.

If someone shares an Explore link with the query but the time range reverts to Last 1 hour, they may miss logs from the previous morning's incident. Conversely, logs can arrive several seconds/minutes late; deliberately widen the time range if you need to cover boundary events.

### 8.4. Linking from Logs to a Specific Trace

A Loki datasource can be configured with **Derived fields** to extract a Trace ID from log messages and link to Tempo. When using this:

- Logs must actually contain a Trace ID; a request ID is not always a Trace ID.
- The derived field regex/JSON extraction must extract the exact ID without trailing brackets or punctuation.
- The Tempo datasource UID and tenant must be correct.
- The Trace ID must still be within retention and the recipient must have read permissions.
- Where time context is available, keep a sufficiently wide window around the trace to inspect correlated metrics/logs.

A Trace ID is the key to open one specific trace, but does not replace service/environment/time range when the on-call engineer needs to correlate other signals.

### 8.5. Linking from a Trace to Logs and Metrics

Grafana Tempo can be configured with **Trace to logs** and **Trace to metrics**. When opening from Span details:

- Verify service and resource attributes.
- Confirm the time shift around the span accommodates logging delay/clock skew.
- Verify tag-to-label mapping between Tempo and Loki/Prometheus.
- If the query relies on Trace ID/Span ID, confirm real logs contain those fields.
- Compare the time window in Explore against span start/end instead of assuming the opened link is flawless.

A link filtering only by service and time may return logs from **many requests**; do not assume every log line returned belongs to the currently open trace.

### 8.6. Tempo TraceQL Search and Search Time Windows

Example finding checkout traces with errors:

```traceql
{ resource.service.name = "checkout" && status = error }
```

Or finding long traces:

```traceql
{ resource.service.name = "checkout" && trace:duration > 1s }
```

These queries use resource scope, not Prometheus label matchers. Search only returns traces within the searched time range that have data; this differs from **direct lookup of a single Trace ID**. When results do not appear, check ingestion delay, retention, datasource/tenant, and attribute names rather than merely tweaking colors/queries.

### 8.7. Time Context vs. Trace Context

| Navigation direction | Most critical key | Additional context to preserve |
| --- | --- | --- |
| Prometheus → dependency dashboard | Service/route | Environment, cluster, time |
| Prometheus → Loki | Service labels | Environment, namespace, time, route |
| Loki log → Tempo trace | Trace ID | Tenant, service, time for correlation |
| Tempo span → Loki | Span/Trace ID if supported by logs | Service, time window around span |
| Tempo → metrics dashboard | Service/operation | Environment, cluster, incident time |
| Dashboard → Explore query | Datasource/query | Time, interpolated variables |

Do not mechanically transfer a source variable into another datasource's query; each layer has its own **label/attribute contract**.

### 8.8. Do Not Put Sensitive Data into Correlation Links

If a request has `user_id`, `email`, tokens, or sensitive query strings, do not put raw values into URLs just for convenient filtering. Use a Trace ID or non-sensitive correlation ID per policy when permitted, and control log/trace read permissions at the backend. URLs can appear in browser history, proxy logs, tickets, or chat tools.

## 9. Security and Access Control When Sharing Links

### 9.1. A Link Is an Address, Not a License

A URL with `orgId`, `var-tenant`, and a datasource UID does not grant access. The recipient remains subject to:

- Session/SSO and Grafana organization membership.
- Folder/dashboard permissions, teams, and roles.
- Datasource permissions if the deployment/edition supports them.
- Authorization at the Prometheus/Loki/Tempo proxy, gateway, or backend.
- Multi-tenancy rules and specific security policies.

When a recipient gets Access denied, do **not** fix it by editing `orgId` or `var-tenant` to probe across boundaries. Request access through organizational procedures.

### 9.2. Dashboard Viewer Differs from Datasource Viewer

Someone may be able to view the dashboard shell while query panels return Forbidden/No data because the datasource denies access. Some organizations also distinguish permission to view aggregated metrics from permission to view logs/traces containing sensitive data.

During handoff:

1. Identify the dashboard folder the recipient needs.
2. Identify the relevant datasources/datasets.
3. Do not send links to tenants the recipient is not authorized to view.
4. If permissions are missing, describe the data source and request appropriate access; do not paste raw secrets/cookies into tickets.

### 9.3. URL Query Parameters Can Expose Information

In browsers and intermediate systems, URLs can be stored in:

- Browser history and bookmarks.
- Tickets, chat threads, emails, and screenshots.
- Reverse proxy/access logs.
- Intermediate service analytics or logging if configured to collect URLs.
- Referrer headers when navigating externally, depending on browser/referrer policy.

Therefore, **never put passwords, API keys, bearer tokens, session cookies, or PII** into `var-*`, query strings, or dashboard-sharing URLs. A hidden variable can still appear in the URL; hiding it in the UI does not make it secret.

### 9.4. Multi-Tenant Is a Permission Boundary, Not an Arbitrary Choice

For example, the source dashboard has `var-tenant=team-a`. When linking to Loki/Tempo, you cannot treat this value as proof that the recipient is allowed to access tenant team-a. The backend must enforce tenant identity and corresponding permissions.

A user manually changing `var-tenant=team-b` must **not** be able to access unauthorized data. This is an access-architecture requirement, not the job of a Data link macro.

### 9.5. Live Links, Snapshots, and Public Sharing Differ

A **live dashboard link** usually requires appropriate permissions to query and can change results over data/time range. **Snapshots** or public sharing mechanisms create different access experiences and data exposure levels depending on Grafana version/configuration.

Do not treat a snapshot as a live dashboard that can drill down fully. Do not use public sharing or snapshots of sensitive production data without an approval workflow; data may need to be removed or sanitized before sharing externally.

### 9.6. A Short URL Is Not a Secret

A short URL only makes the link shorter. Anyone with the URL and appropriate permissions can still open it; depending on the feature, link metadata may be stored on Grafana. **Do not use URL shortening to obscure data scope or accounts**, and do not treat an unguessable link as authorization.

### 9.7. Dashboard Provisioning and UIDs

In Git/provisioning workflows, keep dashboard UIDs stable so links from runbooks/tickets do not break when deploying new versions. If a UID changes, inspect every dashboard/panel/data link pointing to the old UID. Prometheus/Loki/Tempo datasource UIDs also need accurate mapping between staging and production.

Do not edit a provisioned production dashboard only in the UI without updating the source of truth. After deployment, run link tests to verify URLs still pass time range, variables, and permissions properly.

## 10. Common Link Patterns and How to Test Them

### 10.1. Pattern A — Service Health Monitoring Bookmark

Goal: open service health at any time to view the most recent hour.

```text
/d/checkout-health/service-health?from=now-1h&to=now&var-environment=production&var-service=checkout
```

**Expected:** the target dashboard always selects production/checkout and **Last 1 hour** from the moment opened. Recipients should not treat this link as evidence of yesterday's incident.

**Test:** open immediately and reopen after some time; confirm the time picker still displays the appropriate relative range.

### 10.2. Pattern B — Fixed-Time Incident Handoff

Goal: the next shift engineer needs to see the exact data the previous shift saw.

```text
/d/checkout-health/service-health?from=1730000000000&to=1730000900000&var-environment=production&var-service=checkout&var-route=POST%20%2Forders
```

**Expected:** same 15-minute window, same environment/service/route. If `route` is not defined as a variable on the target dashboard, the parameter will not behave as expected.

**Test:** open in a new tab, then test with an authorized viewer account; compare the time picker and variable bar. If retention has expired the data, the link may still be valid yet show no results.

### 10.3. Pattern C — Dashboard Link Between Two Pages Sharing Variable Sets

Goal: from service health to dependency health with the same selections:

```text
/d/dependency-uid/dependency-health?${__url_time_range}&${__all_variables}
```

**Expected:** the time picker and matching variables on the target dashboard restore the exact values. If the source has `route` and the target does not, that variable will not necessarily affect queries.

**Test:** select staging/inventory and a non-default absolute range before clicking.

### 10.4. Pattern D — Two Dashboards Using Different Variable Names

Goal: source dashboard has `environment`/`service`, target dashboard has `env`/`app`:

```text
/d/api-detail-uid/api-detail?${__url_time_range}&var-env=${environment}&var-app=${service}
```

**Expected:** target variables `env` and `app` are set to the corresponding values. This example assumes `environment` and `service` are single-select and values are URL-safe or properly encoded.

**Test:** switch source to a non-default service; check whether destination variable options actually contain that value.

### 10.5. Pattern E — Data Link from a Route Table

Goal: the on-call engineer clicks a row containing `GET /stock/{sku}`. Source and target share `environment`/`service` variables; only `route` comes from the row:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

**Expected:** destination `route` displays the exact route template clicked by the user, not the route currently selected on the source dashboard. Test the data link configuration against actual field names after transformations; verify URL encoding for `/`, spaces, and braces.

**Mistake to avoid:** adding both `${__all_variables}` and a row-based `var-route`, causing duplicate keys and unpredictable outcomes.

### 10.6. Pattern F — Multi-Value Service Selection

Goal: compare two services over the same window:

```text
/d/service-compare-uid/compare?from=now-1h&to=now&var-environment=production&var-service=checkout&var-service=inventory
```

**Expected:** both checkout and inventory are selected. The target dashboard must have Multi-value enabled for `service` and appropriate PromQL, e.g., `service=~"${service:regex}"`, so neither series is lost.

**Test:** verify the `service` variable displays both selections and the panel shows both series. Then test switching back to single-select.

### 10.7. Pattern G — Link from Time Series to Error Timestamp

Goal: the user clicks a spike point and wants logs around that time. This case needs the **event timestamp** rather than the full dashboard range:

- Use the field-time macro from the Data link editor if supported by the panel.
- Define an investigation window, e.g., 5 minutes before and 5 minutes after.
- Configure the link to dashboard/Explore using the around-point range mechanism supported by your Grafana version.
- Avoid hard-coding unverified Explore state structures.
- Test-click a data point and confirm logs in the window include the corresponding event.

**Note:** passing the entire time range can help preserve overall context; however, for a single point in a 30-day chart, a window around the point makes investigation much more effective. State the link's intent clearly: `View full range` vs. `View around this point`.

### 10.8. Pattern H — Runbook Link to the Reader's Service

A runbook can contain a **static** link by service and relative range:

```text
https://grafana.ops.example/d/service-health-uid/health?from=now-30m&to=now&var-service=checkout&var-environment=production
```

This link quickly opens current status. When creating an incident ticket, the on-call engineer should re-copy the link with an absolute window once the incident timeframe is confirmed. These serve two different purposes; do not use one link interchangeably without clarification.

### 10.9. Pattern I — Comparing the Same Incident Across Two Grafana Instances

If Grafana A and B use different datasources/backends, the URL:

```text
https://grafana-b.example/d/checkout-uid/health?from=1730000000000&to=1730000900000&var-service=checkout
```

may open dashboard B on the same window, but **does not guarantee identical data**. Check organization, tenant, datasource UID, retention, metric labels, and timezones. Do not copy `orgId` from Grafana A to B if the two instances have different organizations.

## 11. Investigation Case: Checkout 5xx "Disappears" After Clicking

### 11.1. Hypothetical Scenario

Yesterday at 10:15–10:30 UTC, checkout production experienced 5xx errors on route `POST /orders`. An on-call engineer sees:

| Panel/attribute | Source value |
| --- | --- |
| Time picker | 10:15–10:30 UTC, absolute |
| Environment | production |
| Cluster | ap-southeast-1 |
| Service | checkout |
| Route | POST /orders |
| Request rate | 84 req/s |
| 5xx error ratio | 4.8% |
| p95 latency | 1,420 ms |

Figures and timestamps are illustrative for learning. The on-call engineer clicks `Open route details`, but the target dashboard shows **Last 6 hours / staging / inventory / All routes**, with error ratio dropping to 0.1%. A new viewer might mistakenly conclude the incident is over or the alert was false.

### 11.2. Failure Analysis

Inspect source and target URLs:

```text
Source intent:
  from=absolute-incident-start
  to=absolute-incident-end
  var-environment=production
  var-service=checkout
  var-route=POST%20%2Forders

Broken target:
  /d/route-detail-uid/detail

Result:
  destination applies its own default time and variables
```

The broken link fails to carry context; the target dashboard opens the right page, yet no longer reflects the right investigation.

### 11.3. Fixing the Link

Suppose both dashboards share the names `environment`, `cluster`, `service`, `route`. In the dashboard link, enable options to include the current time range and variables; or design a data link with macros:

```text
/d/route-detail-uid/detail?${__url_time_range}&${__all_variables}
```

If the source route is chosen from **a Table row** while the source dashboard lacks a `route` variable or has `All` selected, use an explicit field macro instead of `__all_variables` for `route`:

```text
/d/route-detail-uid/detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

Note that `service`/`environment` in this example are single-select. The `route` value must be URL-encoded and verified on the target dashboard.

### 11.4. Re-Testing with the Exact Incident Window

1. Return to the source dashboard and re-select the absolute window.
2. Select production/checkout/route.
3. Click the link after saving the configuration.
4. Compare `from`, `to`, and variables in the target URL.
5. Check the toolbar time picker and variable selections visually.
6. Cross-check RPS/5xx/p95 across the same event population and datasource.
7. If values still differ, check query windows, filters, status semantics, and recording rules rather than blaming the link alone.

### 11.5. Correlating Loki and Tempo

From the route detail dashboard, open Explore Loki and inspect checkout logs within the incident window. If a log contains a Trace ID, open the corresponding Tempo trace and use span details to locate inventory/database/payment dependencies.

Linking the right time window and variables helps the engineer find the **right set of evidence**; it does not by itself prove the database is root cause. You still must inspect logs, status codes, span durations, saturation metrics, and release context.

### 11.6. Reproducible Handoff

The incident ticket message should state:

> "Fixed window 10:15–10:30 UTC; Grafana production, service checkout, route POST /orders. Error dashboard and route details dashboard use the same absolute window. Route 5xx ratio is ~4.8%; inspect Loki logs and Tempo traces via links from route details. If data differs, verify datasource/tenant and query window before concluding."

Attach the verified link and describe the context in prose so recipients spot immediately if the link opens wrongly.

## 12. Common Errors and Troubleshooting

| Symptom | Possible cause | How to verify/fix |
| --- | --- | --- |
| Link opens right dashboard but wrong time range | `from`/`to` omitted; target uses default | Check URL, enable include current time or add macro; compare time picker |
| Recipient sees Last 1 hour instead of yesterday's incident | Relative link `now-1h` | Select absolute range before copying; confirm millisecond timestamps |
| Absolute link opens with no data | Time range aged out of retention or wrong datasource/tenant | Check availability and permissions, do not silently switch to current time |
| Selected checkout but target shows inventory | Missing `var-service` or target uses different variable name | Inspect source/target variable names and mapping |
| `var-env` has no effect on `environment` | Variable name mismatch | Use `var-environment` or map to exact target name |
| Link passes environment but service is still wrong | Chained variables restore against different options | Pass all parent variables, check refresh/dependencies |
| Both checkout and inventory selected yet panel shows one series | Query uses equality matcher with multi-value | Use appropriate matcher/format, inspect interpolated query |
| Link selects All yet target shows a different set of services | All depends on target options/query/tenant | Compare Custom all value, datasource, and time range; document scope |
| Link creates two unintended route selections | Duplicate `var-route` between `__all_variables` and field override | Pass route once; use explicit parameters |
| `&` in route drops subsequent variables | Value not URL-encoded | Encode the **value**; inspect URL after interpolation |
| Link has `??` or `&&` | Incorrectly combining macros with `?`/`&` | Split query string and check parameter delimiters |
| Link displays literal `${__url_time_range}` | Macro unsupported in that slot or link bypassed Grafana renderer | Use Data link editor/official feature; check macro context |
| Data link from Table route is blank | Field renamed/hidden or missing from data frame | Check Inspect data, field path, and transformations |
| Link from Time series opens wrong point | Used raw value instead of timestamp, or field lacks time | Check Data link variables; select time field and verify result |
| Dashboard opens but panel says Forbidden | Missing datasource/backend permissions | Verify role and datasource/tenant permissions |
| Link returns 404 after deploy | Dashboard UID changed or deleted | Check dashboard UID and provisioning/source of truth |
| Link to another Grafana opens wrong org | Copied `orgId` from another instance | Select proper org at target; verify login and datasource |
| Loki Explore link only searches recent logs | Time range not shared or query reset | Copy link from Explore with right window set; check time picker |
| Loki query includes logs from another service | Wrong `service`/`service_name` mapping or missing tenant | Check stream labels, scope, and generated query |
| Trace ID exists yet Tempo reports not found | Not ingested, retention expired, wrong datasource/tenant, or bad ID | Verify ID, Tempo datasource, and ingestion/retention |
| Numbers differ despite identical URL time | Different query windows, intervals, or recording rules | Compare PromQL/TraceQL/LogQL and per-panel time range |
| Recipient sees UTC vs. local time discrepancy | Different Grafana/browser timezone | State timezone clearly, compare absolute timestamps |
| Shared short URL fails to reproduce | Link generated from different state, untested | Open fresh link and compare variables/time before handoff |
| Hidden variable still affects query | URL omits important hidden variable | Check all variables/query filters; enforce scope in backend |
| Logs link exposes sensitive data in ticket | Query string contains PII/token | Never share raw secrets; use correlation ID and permission controls |
| Link works initially then results shift minutes later | Ingestion delay/retention/backend update | Record check timestamp, fixed time window, and evidence if needed |

### 12.1. Layered Troubleshooting Workflow

When told "the link is wrong," check in order:

1. **Destination:** are hostname, dashboard UID/panel/Explore correct?
2. **Organization/permissions:** is the user logged into the right org with permissions?
3. **Time:** are `from`/`to` relative or absolute? Are units milliseconds?
4. **Variables:** are all `var-*` present with exact target names? Any duplicate keys?
5. **Values:** do the options exist at the destination? Are All/multi-value consistent?
6. **Dependencies:** did environment/cluster/namespace cause `service` to reset?
7. **Datasource:** which UID/tenant does the target panel read from?
8. **Query:** are label scopes, time windows, and intervals equivalent?
9. **Rendering/interpolation:** were macros properly interpolated and URL-encoded?
10. **Data:** is there ingest delay, retention expiry, or missing metrics/traces/logs?

Do not change multiple settings at once. Record the URL and variables before and after a single change to isolate which layer caused the issue.

### 12.2. Empty Data Differs from a Broken Link

A valid link can open to **No data** when:

- There was no traffic in the time range.
- A metric label ceased to exist in a newer version.
- Trace sampling did not store that specific request.
- Logs/metrics/traces have not been ingested yet or aged out of retention.
- The viewer lacks permissions.

Distinguish **a link failing to restore context** from **a link restoring context properly with no matching data**. Do not convert No data to 0 or switch to another service just to get a chart.

### 12.3. Matching Variable Names Do Not Guarantee Identical Meaning

Both dashboards have `service`, yet one defines it as the Kubernetes workload name while the other uses OpenTelemetry `service.name`. Values may differ or map many-to-one. When linking to a detailed dashboard, define the **service identity contract**: which name, which environment, which namespace, and whether normalization applies.

### 12.4. Right Time Range Yet Route Still Lost

When linking from a Table for a specific route while the source dashboard has `route=All`, the `__all_variables` macro preserves **All** rather than knowing which row the user clicked. You must pull `route` from **row data**. This is one of the key differences between dashboard-context links and data-point-context links.

### 12.5. Target Query Variables May Change When Time Range Changes

Some variables are configured to refresh on time range change. When opening a link with an old incident window, the service/route list may only contain labels present during that window. If the passed value does not exist in the option list, the destination might not display the intended selection. Inspect query variables and time ranges when diagnosing, not just the URL.

## 13. Pre-Publication Link Testing Matrix

### 13.1. Goal-Based Testing, Not Just One Click

Build a matrix so links are tested under conditions likely to expose bugs:

| Case | Time | Variables | Expected |
| --- | --- | --- | --- |
| Operational bookmark | Relative `now-1h` | production/checkout | Link always opens the most recent hour |
| Historical incident | Absolute 15 min | production/checkout/route | Opens exact historical window |
| Non-default variables | Absolute | staging/inventory | Target does not fall back to production/checkout |
| Multi-value | Relative or absolute | checkout + inventory | Both selections preserved |
| Include All | Relative | All services | Target uses All with documented semantics |
| Chained variables | Absolute | environment/cluster/namespace/service | Child has valid options per parent |
| Row data link | Absolute | route from row | Target selects clicked route |
| Renamed variable across dashboards | Absolute | source service → target app | Mapping aligns |
| Prometheus → Loki transition | Absolute | service + environment | Logs match stream and time |
| Loki → Tempo transition | By Trace ID | tenant + trace | Correct trace opens |
| Unauthorized user | Any | Any | Access denied per policy, no data leak |
| No data | Absolute beyond retention | Any | Reports No data, does not silently alter scope |

### 13.2. Four Acceptance Questions

A link passes acceptance if:

1. **Right destination:** did it open the requested dashboard/Explore/panel?
2. **Right time:** do From/To match the source or incident window semantics?
3. **Right filters:** do environment, service, route, cluster, and relevant variables match?
4. **Right permissions and data:** are datasource/tenant correct; does the recipient see data within granted scope?

An **Access denied per policy** result does not mean "the link itself is completely broken"; it means permissions must be handled separately. However, a link cannot be accepted for a target audience if they cannot complete their required workflow.

### 13.3. Recording Test Evidence

Sample handoff table:

| Field | Example record |
| --- | --- |
| Link source | Checkout Service Health, panel 5xx by route |
| Link target | Checkout Route Detail, UID `route-detail-uid` |
| Action | Click row `POST /orders` |
| Source time | Absolute 10:15–10:30 UTC |
| Destination time | Absolute 10:15–10:30 UTC |
| Source variables | production/checkout |
| Destination variables | production/checkout/POST /orders |
| Datasource/tenant | Prometheus production / permitted tenant |
| Link access | PASS with authorized account |
| Data match | Verified query/event population |
| Result | PASS / FAIL / NOT_VERIFIED |

Do not record API tokens, cookies, session IDs, or URLs containing secrets in the acceptance table.

### 13.4. Syntax Checks vs. Behavioral Checks

- **Syntax:** URL has `from`/`to`/`var-*` with proper separators/encoding.
- **UI:** destination time picker/variables restore accurately.
- **Data:** the same operational question yields comparable results.
- **Permissions:** authorized users can access; unauthorized users receive no data exposure.

Passing only the first step does not mean the link works during an incident. Check all four layers before publishing critical links.

### 13.5. Guidelines for Documenting Links in Runbooks

Runbooks should include two link types:

- **Live context:** a `now-30m` bookmark to start a shift or triage ongoing issues.
- **Incident replay:** instructions guiding the engineer to pick an absolute window and copy the URL with selected values; an illustrative example can be provided.

Document which dashboards use different variable names and which links require Loki/Tempo permissions. Whenever UIDs change, variables are renamed, or provisioning updates, re-review this section.

## 14. Lab Exercise: Sharing a Dashboard Preserving Time and Variables

### 14.1. Objective and Prerequisites

In an authorized Grafana lab, design and test links between:

- **Dashboard A:** `Checkout Service Health`, with variables `environment`, `cluster`, `service`.
- **Dashboard B:** `Checkout Route Detail`, adding variable `route`.
- **Table Panel:** listing routes and error ratios, with a Data link to Dashboard B.
- **Explore:** Prometheus as metrics source; Loki/Tempo optional for opening logs/traces.

Lab prerequisites:

- **View** permission on both dashboards and **edit** permission on lab dashboards/panels if creating links.
- A Prometheus datasource or lab-managed test data.
- At least two valid service/environment values to test **non-default** selections.
- If Loki/Tempo or sufficient permissions are absent, mark **NOT_VERIFIED** instead of claiming the link works.
- Do not modify folders, permissions, production dashboards, or real datasources without authorization.

### 14.2. Test Context Set

Use **hypothetical values to construct test cases**:

```text
Source dashboard: Checkout Service Health
Target dashboard: Checkout Route Detail
Source variables:
  environment = production
  cluster = ap-southeast-1
  service = checkout
Selected row:
  route = POST /orders
Incident window:
  fixed 15-minute interval (absolute, UTC)
Secondary test:
  environment = staging
  service = inventory
  relative time = now-1h to now
```

Replace with actual lab values. Do not assume these routes/services already exist in Prometheus/Loki/Tempo without checking.

### Part A — Inspect Data and Design Variables

1. Record Grafana version, organization, and lab dashboard folder.
2. Record source/target dashboard UIDs, distinct from dashboard title or slug.
3. Identify the actual Prometheus datasource UID for both dashboards.
4. Identify technical names and display labels of all source variables.
5. Identify technical names and options of all target variables.
6. Note which variables are single-select, multi-value, or Include All.
7. Check parent dependencies: environment → cluster → service → route.
8. Confirm routes in the Table are route templates without sensitive request IDs.

### Part B — Create a Reproducible Fixed URL

9. Open Dashboard A, select production/checkout or valid lab values.
10. Select a 15-minute absolute time range in the time picker.
11. Confirm FROM/TO display in the intended timezone.
12. Copy the dashboard link using the current UI; record the URL in authorized lab notes.
13. Verify the URL contains time parameters and required `var-*`.
14. Open the link in a new tab or authorized browser session; confirm identical time range and variables.
15. If the link loses context, fix the sharing method and retest; do not merely change dashboard defaults.
16. Separately record a `now-1h` relative link as a bookmark and explain why it will not reproduce the incident window a day later.

### Part C — Create a Context-Preserving Dashboard Link

17. In Dashboard A, open the appropriate Dashboard Links/Settings section.
18. Create a link to Dashboard B with a clear action title: `View checkout route details`.
19. Enable include current time range if supported by the UI.
20. Enable include current template variables when dashboards share variable names.
21. If variable names differ, map via `var-<destination-name>` URL parameters.
22. Save settings and click the link while source is on **non-default** time/variables.
23. Compare From/To and selected variables on Dashboard B against Dashboard A.
24. Record PASS/FAIL for cases where the service or route does not exist in target variable options.

### Part D — Create a Row-Based Data Link

25. In Dashboard A, select the Table panel containing `route` and inspect frame/field names.
26. Create a Data link titled `Investigate selected route`.
27. Add `${__url_time_range}` or the UI equivalent.
28. Pass `environment` and `service` from source variables, or use `${__all_variables}` if no duplicate override is needed.
29. Pass `var-route` from the clicked row's `route` field, avoiding accidentally picking `route=All` from the source dashboard.
30. Verify the URL does not contain two conflicting `var-route` parameters.
31. Click a row with special characters such as `POST /orders` and verify URL encoding.
32. Confirm Dashboard B displays the exact route and absolute time window.

### Part E — Test Multi-Select and Datasources

33. If the dashboard supports multi-value, select two services and copy the link; verify both restore at the target.
34. Test Include All; document what All means on source/target and verify queries use `=~` where needed.
35. Switch environment to staging; confirm chained variables do not fall back to wrong defaults.
36. Open Panel menu → Explore if available; verify time range and Prometheus datasource UID.
37. If Loki is available, open logs for the matching service/time range; verify stream labels, query, and permissions.
38. If Tempo is available, open a valid Trace ID or TraceQL search; verify tenant, time range, and permissions.

### Part F — Security, Error Testing, and Handoff

39. Verify the link contains no passwords, tokens, cookies, emails, or sensitive request payloads.
40. Use an authorized viewer account (if provided by the lab) to test the link and confirm proper permissions; do not attempt privilege escalation.
41. Test a time window with no data or beyond retention; distinguish No data from wrong link context.
42. Retest the link after changing variables/routes and confirm no stale values or duplicate keys remain.
43. Record results across the matrix: destination, time, variables, query/datasource, and permissions.
44. Complete the results sheet and hand off the verified link along with a context description.

### 14.3. Results Sheet

| Item | Record |
| --- | --- |
| Grafana version / organization | … |
| Source/target dashboards and UIDs | … |
| Datasource UID/tenant | … |
| Source and target variables | … |
| Chained variables | PASS / FAIL / NOT_APPLICABLE |
| Absolute time link | PASS / FAIL |
| Relative bookmark | PASS / FAIL |
| Dashboard link preserves time | PASS / FAIL |
| Dashboard link preserves variables | PASS / FAIL |
| Data link gets route from row | PASS / FAIL |
| Any duplicate `var-*`? | YES / NO |
| URL encoding of special values | PASS / FAIL |
| Multi-value / All | PASS / FAIL / NOT_APPLICABLE |
| Explore preserves datasource/query/time | PASS / FAIL / NOT_VERIFIED |
| Loki correlation | PASS / FAIL / NOT_VERIFIED |
| Tempo correlation | PASS / FAIL / NOT_VERIFIED |
| Access per permissions | PASS / FAIL / NOT_VERIFIED |
| No sensitive query parameters exposed | PASS / FAIL |
| Link opened past retention | No data explained / FAIL / NOT_VERIFIED |
| Accompanying context documentation | PASS / FAIL |
| Final verdict | PASS / FAIL / NOT_VERIFIED |

**Pass Criteria:** another person opens the URL with the **exact same absolute time window and environment/service/route**; row links preserve the clicked route; no secrets are exposed and links are not used to bypass permissions. When multi-value/All is used, selections restore with accurate semantics instead of falling back to defaults. Steps that cannot be tested against real datasources/tenants must be marked **NOT_VERIFIED**, never PASS based solely on a syntactically valid URL.

## 15. Self-Check Questions

**1. Why can a link that opens the right dashboard still mislead an investigation?**  
Because the dashboard may use default time ranges, services, routes, environments, or datasources different from the source. Opening the right page does not mean opening the right dataset.

**2. Which components should be considered part of a link's context?**  
Destination (dashboard UID/panel/Explore), time, variables/filters, datasource/tenant, and access permissions.

**3. How does `from=now-1h&to=now` differ from absolute time?**  
A relative range slides with the time of opening. An absolute range fixes timestamps, making it suitable for reproducing incidents.

**4. When handing off an incident that occurred yesterday, which time type should be used?**  
Choose an **absolute window**, note the timezone, and reopen the link to verify. Do not use a relative link if the goal is viewing yesterday's exact incident.

**5. What unit does Grafana commonly use for absolute timestamps in dashboard URLs?**  
Unix **milliseconds** for `from`/`to` parameters in standard dashboard URL patterns; verify the target system's contract when linking to external applications.

**6. What is the syntax for passing a `service` variable in a dashboard URL?**  
`var-service=checkout`. The part after `var-` must match the **technical variable name** on the target dashboard.

**7. Does a link with `var-env=production` select a variable named `environment`?**  
Not automatically. You must use `var-environment=production` or map explicitly to the target variable name.

**8. Why must parent variables be passed for chained variables?**  
Because child variable option lists may depend on environment/cluster/namespace. Missing a parent can make the child invalid or reset it to default.

**9. How can a multi-value variable appear in a URL?**  
For example `var-service=checkout&var-service=inventory`. The target dashboard must support multi-value selection and an appropriate query selector.

**10. Why is All not a fixed list?**  
All expands according to currently available options/datasource/tenant. The set of values can change over time and does not guarantee the same services remain selected.

**11. What does the `${__url_time_range}` macro solve?**  
It interpolates the current time range into appropriate URL parameters when navigating between dashboards, avoiding manual copying of `from`/`to`.

**12. What does the `${__all_variables}` macro solve?**  
It passes existing template variables, useful when source and target dashboards share variable names. Options and mappings still need verification.

**13. Why shouldn't you append `var-route` after `${__all_variables}` if the source already has a `route` variable?**  
Because it can produce **duplicate parameters** or conflicting values. Choose either keeping the variable or setting route from the row in one consistent way.

**14. How does a dashboard link differ from a data link?**  
A dashboard link navigates based on dashboard context; a data link can also capture context from the **row/field/series/value** clicked by the user.

**15. Why use a Data link for a top-routes Table?**  
Because the user wants to open the **route of the clicked row**, not necessarily the route variable currently selected for the whole dashboard.

**16. Why does a route containing `&` need URL encoding?**  
Because `&` in a query string separates parameters. If unencoded inside a value, the URL can be parsed incorrectly.

**17. Why shouldn't you construct Explore URLs manually from memorized parameters?**  
Because serialized Explore state and query pane structures can change across versions. Use the Grafana UI to generate links, then verify datasource/query/time.

**18. What does linking from a Loki log to Tempo require besides a Trace ID?**  
The Trace ID must be valid and present in Tempo; datasource/tenant, retention, and permissions must align. Verify the log actually contains a Trace ID, not merely a request ID.

**19. Does a link with `var-tenant=team-a` grant access to tenant team-a?**  
No. Authorization must be enforced by Grafana/datasource/backend, never based on URL values editable by users.

**20. What are the four basic checks before publishing a link?**  
Right destination, right time, right variables/filters, and right permissions/datasource. Test the link from a non-default context and clearly record any `NOT_VERIFIED` cases.

## 16. References and Version Scope

Official documentation for verifying UI, macros, and access models:

1. [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): variable names, selections, multi-value, All, dependent variables, and URL parameters.
2. [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): data links, global/time macros, field/value variables, and configuration.
3. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): creating, managing, and navigating dashboards.
4. [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/): getting/copying links, sharing dashboards/panels, and export methods.
5. [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/): working with queries/datasources, time ranges, and sharing Explore views.
6. [Grafana — Configure Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): Tempo, TraceQL, trace-to-logs/metrics, and integration options.
7. [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): selector syntax, pipelines, and log filtering.
8. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label matchers, range/instant selectors, and query semantics.
9. [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): roles and permissions in Grafana.
10. [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): managing dashboards and datasources as code, identifier stability.

**Version note:** menu names like `Dashboard settings → Links`, option labels like Include current time range/Include current template variables, Explore state encoding, macro contexts, and administrative permissions can vary by Grafana version, plugin, and edition. Use the **UI of your running version** and corresponding documentation to create/verify links, especially across multiple Grafana instances or different datasources. URLs, UIDs, labels, and timestamps in this lesson are **illustrative examples**, not verified resources in your production environment.

## Key Takeaways

**A good Grafana link preserves the investigation question.** Use `from`/`to` to preserve time, distinguishing relative bookmarks from absolute incident replays; use `var-<name>` to pass variable selections using **exact target dashboard names**. For dashboards sharing variable schemas, macros like `${__url_time_range}` and `${__all_variables}` simplify data links, but you must verify multi-value, All, chained variables, URL encoding, and avoid duplicate parameters. When drilling down from metrics to Loki/Tempo, carry the right service/route/time context and verify datasource, query, and tenant. **A URL does not grant access**, is not an immutable snapshot, and must never contain secrets/PII. Finally, test links from a non-default selection and confirm **destination, time, variables, and data/permissions** before sending them to others.