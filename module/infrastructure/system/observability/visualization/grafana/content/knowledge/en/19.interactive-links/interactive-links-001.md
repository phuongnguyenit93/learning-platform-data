# Distinguishing Dashboard Link, Panel Link, and Data Link

## 1. The Problem: From an Error Metric to the Right Incident Trace

In the `checkout` system overview dashboard, the on-call engineer sees the HTTP 5xx rate from Prometheus rising between 14:00 and 14:20. They need to switch from the overview to the service dashboard, open the error panel's runbook, click the exact `checkout` series to view related data, and then from a Loki log row containing `trace_id`, open the exact trace in Tempo.

All four actions can be broadly called link navigation. However, Grafana has **dashboard links, panel links, and data links**, each triggered at a different level and capable of carrying different types of context. Choosing the wrong type can cause a link to open a page successfully yet lead to the **wrong service, wrong time range, or wrong trace**.

This lesson belongs to the **Interactive Links** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module scope covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; combining **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

### Learning Objectives

After this lesson, learners can:

1. Distinguish the three link types by appearance location, context level, and clicked target.
2. Create a dashboard link to switch between dashboards while preserving the time range and dashboard variables.
3. Create a panel link attached to a panel title to open a runbook or related dashboard.
4. Create a data link that captures series labels, timestamps, raw values, or **same-row** field values.
5. Use link variables supported by Grafana, knowing how to distinguish raw values from display text.
6. Construct URLs with `var-`, `from`, `to`, and `time.window` using valid syntax without dropping context.
7. Test links from metrics to logs and traces, including cases with a missing `trace_id` or no data.
8. Test Viewer permissions, information security, saving, and provisioning before publishing a dashboard.

**Principle:** A link only meets requirements when it lands on the **right destination page, right target object, right time range, right data, and right access permissions**; merely opening a URL does not prove an accurate investigation.

## 2. Comparison Table of the Three Link Types

| Characteristic | Dashboard link | Panel link | Data link |
| --- | --- | --- | --- |
| **Configuration level** | Dashboard | A single panel | Panel visualization or field |
| **Where it appears** | Dashboard navigation/controls area | Icon/link next to the panel title | Data point, line, value, bar, cell, or row depending on the panel |
| **Requires selecting a data point?** | No | No | Yes, or requires interacting with a value/object |
| **Primary context** | Dashboard, variables, time range | Dashboard variables, general panel content | Series, field, label, value, timestamp, or row |
| **Example** | Overview → Service detail | HTTP 5xx → Runbook | Click payment series → payment detail |
| **Strength** | Consistent navigation across dashboards | Resources attached to a specific panel | Accurate drilldown based on the clicked data |
| **Risk** | Failing to preserve time/variables | Assuming a panel link automatically knows the hovered point | Field/label/row missing after transformations |

**Selection rules:**

- Link serving virtually the entire dashboard → **dashboard link**.
- Link serving how to read or handle an entire panel → **panel link**.
- Link that must change depending on the **clicked service, instance, timestamp, or trace ID** → **data link**.

All three can open a dashboard or an external URL. The difference does not lie in the URL suffix, but in the **trigger point and data context capture capability**.

## 3. Navigation Diagram in an Observability Workflow

```mermaid
flowchart TD
  A["Overview Dashboard<br/>RPS, HTTP 5xx, p95 latency"] -->|"Dashboard link"| B["Detail Dashboard<br/>preserves time and variables"]
  A -->|"Panel link on title"| C["HTTP 5xx Runbook"]
  A -->|"Data link from series/point"| D["Investigate specific service"]
  D --> E["Explore Prometheus<br/>verify metric"]
  E --> F["Loki<br/>logs with same service and time"]
  F -->|"Data link from trace_id"| G["Tempo<br/>specific trace"]
  G --> H["Incident notes<br/>observations and hypotheses"]
```

Prometheus typically stores aggregated metrics by labels; Loki has logs/stream labels and parsed fields; Tempo stores traces/spans. **A link does not create missing labels or traces.** If the source lacks a trace ID, you cannot assemble an exact trace ID from the service name alone.

## 4. Dashboard Link: General Navigation for the Entire Dashboard

A dashboard link is configured at the dashboard level and typically sits at the top of the page or inside the controls menu in supported versions. It is suitable for related groups of dashboards, such as:

- Service overview → Service detail.
- HTTP SLO → Dependency health.
- Regional operations → Cluster diagnostics.
- Production overview → Runbooks and general related resources.

### 4.1. Two Common Usage Forms

**Links to dashboards by tags:** Grafana can display a list of dashboards carrying one or more selected tags. This is appropriate when a navigation menu across a group of dashboards is needed.

**URL links:** point to a specific dashboard UID or an approved external website. This is appropriate when there is only one destination page to open.

Options commonly provided in Grafana documentation:

- `Include current time range`: passes the source time range.
- `Include current template variable values`: passes the currently selected variable values.
- `Open link in new tab`: opens the destination in a new tab.
- `Show as dropdown`: groups dashboard links together.
- `Show in controls menu`: places the link in the controls menu in supported UIs.

### 4.2. Configuration Steps

1. Open the dashboard in Edit mode.
2. Open Dashboard options/settings → Links, or Add new element → Link if supported by the version in use.
3. Choose the Dashboards or URL Link type.
4. Set a clear title and specify the target tag/URL.
5. Enable passing the time range and template variables if the same context needs to be reproduced.
6. Choose the display style and new tab option if helpful.
7. Save link, Save dashboard, and exit edit mode.
8. Open the link as a Viewer, verifying that the destination receives the correct time range and variables.

Menu names and button locations may differ across Grafana versions; operations must follow the actual deployed version.

### 4.3. When a Dashboard Link Is Not Enough

If a Time series has three lines—`checkout`, `payment`, and `catalog`—a dashboard link cannot automatically detect which line the user cares about. It can pass the `service` variable selected on the dashboard, but it **cannot automatically capture the label of the clicked point/line**.

If you want the link to carry the service of a specific line in a Time series, use a data link.

## 5. Panel Link: Link Attached to the Panel Title

A panel link is usually opened from the link icon/menu near the **panel title**. It leads to a runbook, dashboard, or external site related to the **entire panel**.

Example on the `Checkout — HTTP 5xx (%)` panel:

| Panel link | Meaning |
| --- | --- |
| Runbook — HTTP 5xx | Response guide for error rate |
| SLI Definition | Documentation on the metric and SLO |
| HTTP diagnostics Dashboard | Opens the specialized deep-dive dashboard |
| PromQL Guide | Explains the formula and input data |

### 5.1. How to Configure a Panel Link

1. Open the panel menu → Edit.
2. Locate **Panel options → Panel links**.
3. Select Add link.
4. Set Title and URL; dashboard template variables can be used.
5. Choose to open in a new tab if the on-call engineer needs to keep the original panel visible.
6. Save changes to the panel and dashboard.
7. Verify the panel link icon/menu when viewing the dashboard in View mode.

### 5.2. Can a Panel Link Access the Hovered Value?

**It should not be assumed to.** A panel link is triggered at the panel title, not at a data point, so there is no value-selection event like a data link.

If the dashboard has a `service` variable currently set to checkout, the panel link can use `$service` to open the checkout page. However, if the panel has **multiple series** and the on-call engineer clicks the payment line, the panel link is not triggered from that line to carry the payment context.

Example panel link using a dashboard variable:

```text
https://grafana.example/d/service-detail/service-detail?var-service=$service
```

This is an illustrative URL, not a valid UID for a real system. With Multi-value or All, proper variable formatting must be handled.

### 5.3. Panel Description Is Not a Panel Link

- **Description:** explains the query, units, thresholds, and limitations of the measurement.
- **Panel link:** takes the viewer to related documentation/dashboards.

A panel can have both; do not use links to cover up a missing description.

## 6. Data Link: Linking by Clicked Object or Value

A data link lets you leverage **data context**, such as:

- Clicking the payment line to open the payment dashboard.
- Clicking the point at 14:05 to investigate the window around the spike.
- Clicking a Table row with `service=checkout` to filter the dashboard.
- Clicking a `trace_id` cell from Loki to open the trace in Tempo.
- Clicking a bar in a Bar gauge to open the corresponding service.

### 6.1. Interaction Capability Depends on the Visualization

According to Grafana documentation, Time series typically displays data links when clicking a line/point; Stat, Gauge, and Bar gauge can open the link menu when clicking the visualization area; Table typically links by cell/field. Some visualizations allow **One click** to open quickly when there is only one matching link.

There is no guarantee that every third-party plugin uses the same menu, supports the same variables, or has the same One click mode. You must test with the panel type being used.

### 6.2. Creating a Data Link

1. Open Edit panel.
2. Locate **Data links and actions** or the Data links section appropriate for the version.
3. Click Add link, and enter a Title that clearly describes the destination.
4. In the URL field, type `$` to view suggested variables.
5. Select variables that actually exist in the panel's field/data frame.
6. Consider Open in new tab and One click when supported by the visualization.
7. For Table, use **field overrides** to attach the link to the exact clickable column.
8. Save, then test with **two different series/rows**.
9. Inspect the interpolated destination URL and verify queries/permissions.

### 6.3. Distinguishing Data Link from Action

Grafana has a **Data links and actions** section. An action can send configured API calls; it is **not synonymous** with a data link navigating to a URL. This lesson only covers links for observation/investigation and does not use actions to mutate production system state.

## 7. Variables to Know When Creating a Data Link

| Variable | Meaning | Usage example |
| --- | --- | --- |
| `${__series.name}` | Name of the clicked series | Identifying a line on a chart |
| `${__field.name}` | Technical field name | Field-dependent linking |
| `${__field.displayName}` | Displayed field name | Human-readable label |
| `${__field.labels.service}` | `service` label on the field | Prometheus drilldown by service |
| `${__field.labels["service.name"]}` | Label containing a dot in the key | Specific key if the real field has that label |
| `${__value.raw}` | Raw value | Unformatted status code, number, ID |
| `${__value.text}` | Formatted display string | Display content; do not default to using as an ID |
| `${__value.numeric}` | Value in numeric form | Destination requiring a number |
| `${__value.time}` | Point timestamp, Unix epoch milliseconds | Opening a window around a spike |
| `${__value.calc}` | Value calculation if present | Distinguishing Last, Max… |
| `${__data.fields["trace_id"]}` | Value of the `trace_id` field in the same row | Loki Table → Tempo |
| `${__data.fields[1]}` | Field value by position | Fragile if field order changes |
| `${__from}` | Start of time range | Preserving From in the URL |
| `${__to}` | End of time range | Preserving To in the URL |
| `${__url_time_range}` | Current time range query parameter string | Joining `?` and `&` properly |
| `${__all_variables}` | Current set of template variables | Passing multiple selections at once |

**Note:** Which variables are available depends on the visualization, data frame, field, and Grafana version. `__data.fields["trace_id"]` is not automatically available if a transformation removed the `trace_id` field. `__field.labels.service` is not automatically available if a PromQL aggregation dropped the service label.

### 7.1. Field Name, Display Name, and Raw ID

A Table has a field named `trace_id`, but the designer changed its display name to “Trace”. When creating a link, rely on the **raw field** when an identifier is needed. If you use display text truncated to `4bf92…`, Tempo will not receive the full trace ID.

Similarly, an error-rate panel has raw `0.025` but displays “2.5%”. A link passing `__value.text` to an API expecting a raw fraction can have the wrong scale. Check the raw value and what type the destination expects.

### 7.2. Value Timestamp Is Not the Dashboard Time Range

`__value.time` represents the timestamp of a point that has a timestamp, whereas `__from`/`__to` represent the dashboard range. With a Stat that has been Reduced/Maxed, you cannot always infer the peak timestamp from the displayed Max number if time data was dropped.

## 8. Dashboard Variables via URL: `var-` and the Actual Variable Name

Grafana uses query parameters prefixed with `var-` to assign variable values on the destination dashboard:

```text
https://grafana.example/d/service-detail/service-detail?var-service=checkout&var-environment=prod
```

This is a hypothetical lab URL; actual UID, slug, domain, and data source must be replaced with verified values.

### 8.1. Variable Name Differs from Display Label

If a variable has:

```text
Name: environment
Label: Environment
```

then the URL must use `var-environment`. Do not use the label (such as a localized display label) in the URL expecting Grafana to map it automatically.

If the source dashboard uses `service` but the destination uses `app`, explicit mapping is needed:

```text
/d/service-detail/service-detail?var-app=${__field.labels.service}
```

### 8.2. Passing Multiple Values

A Multi-value variable can appear as:

```text
?var-service=checkout&var-service=payment
```

In a data link, a template variable supports the `:queryparam` formatter:

```text
${var-service:queryparam}
```

When combining multiple variables, add an explicit `&` between expressions:

```text
/d/service-detail/service-detail?${var-service:queryparam}&${var-environment:queryparam}
```

The All format may be passed as `var-service=All`. Check what All means on the destination dashboard; do not assume two dashboards share the same source scope or the same list of services.

### 8.3. Passing All Variables and One Specific Variable

`${__all_variables}` can pass the current set of selections; however, if the URL also appends `var-service=checkout`, **two var-service parameters** may appear.

Grafana documentation instructs for **panel-to-panel filtering** to place Include all variables before the variable you want to set explicitly. During implementation, verify the actual applied URL/values rather than relying solely on parameter order to infer behavior.

## 9. Time Range Is an Essential Part of an Investigation Link

### 9.1. `from` and `to`

Grafana supports `from` and `to` to set time bounds in a dashboard URL. When sharing a historical incident, pass a **verified absolute range** instead of always using Last 15 minutes.

Example URL with `from`/`to` in epoch milliseconds:

```text
/d/service-detail/service-detail?var-service=checkout&from=1796713200000&to=1796714400000
```

These numbers only illustrate how time is passed; do not assign unverified timestamps. In incident notes, state the date and timezone clearly.

### 9.2. Time Range from the Dashboard

A data link can write:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&from=${__from}&to=${__to}
```

The URL already has `?` beforehand; subsequent parameters are separated by `&`.

`__url_time_range` can produce a string like `?from=now-6h&to=now`. If the URL already has a `?`, do not append a second `?`. When explicit control is needed, use `&from=${__from}&to=${__to}`.

### 9.3. Ten Minutes Around a Specific Point

If the on-call engineer selects a spike on a Time series, they may need a **10-minute window around the point** rather than the entire 24 hours currently viewed:

```text
/d/service-detail/service-detail?time=${__value.time}&time.window=600000
```

`600000` milliseconds = 10 minutes, corresponding to a window of about ±5 minutes around the timestamp. Use this only when the visualization and data point provide `__value.time`.

### 9.4. Time Override / Time Shift

A panel may have a **Relative time** or **Time shift** different from the dashboard time picker. `__url_time_range` is described according to the **dashboard time range**, so it cannot always be treated as the panel's effective data range.

When a panel views data from “one week ago”, a link to another dashboard must be specifically tested: verify whether the source time picker, panel effective range, clicked point timestamp, and destination time range match the investigation intent.

## 10. Data Link from Prometheus by Service

Suppose Prometheus has `http_requests_total` with labels `service` and `environment`. Time series query:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

From the two data lines, create a data link:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

**Testing:**

1. Click checkout; verify the destination receives service checkout.
2. Click payment; verify the destination receives payment.
3. Change the time range; verify from/to also change.
4. Change the environment label if an appropriate source exists; verify production/staging are not mixed.
5. If `__field.labels.service` is empty, check whether the query uses `sum by(service,environment)` or dropped the labels.

Do not use `__series.name` as a business key if the legend can be changed to “Checkout (prod)” or have additional text.

## 11. Data Link from Loki to Tempo by Trace ID

An illustrative Loki JSON line:

```json
{
  "timestamp": "2026-12-08T07:05:01Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Example LogQL:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

If a Table displays each log event as a row and has a `trace_id` field, a data link on the Trace column can capture the same-row value:

```text
${__data.fields["trace_id"]}
```

### 11.1. Using an Intermediate trace-detail Dashboard

An illustrative URL to an **organization-created custom dashboard**:

```text
/d/trace-detail/trace-detail?var-trace_id=${__data.fields["trace_id"]}&from=${__from}&to=${__to}
```

That dashboard must actually exist and have a `trace_id` variable/appropriate Tempo query. This is **not** a default built-in Explore/Tempo URL. If you want to open Explore directly, obtain the schema/deep link from the exact version/plugin and test it rather than guessing the `/explore` URL structure.

### 11.2. When Same-Row Is No Longer Accurate

If the Table was **Joined** incorrectly by service, a row may contain metrics from another request with a different trace ID, or a **Reduce** transformation may have merged multiple logs. You cannot use a data link to fix an inaccurate table.

Keep one row = one log event or use an appropriate matching key, verifying the raw `trace_id`, source, and timestamp before linking.

### 11.3. When There Is No Trace

A log missing `trace_id`, or Tempo no longer having the trace due to retention/sampling/permissions, must be presented honestly. Do not generate an empty `var-trace_id=` and treat the absence of a trace as the cause of an application error. You can provide a path back to Loki/Explore.

## 12. Data Link Back to the Same Dashboard to Filter Other Panels

In an overview Table with multiple service rows, the on-call engineer wants to click checkout so the dashboard variable `service` changes to checkout and the other panels filter accordingly.

This is **panel-to-panel filtering via a data link**, not a general dashboard link.

Conceptual URL pattern:

```text
/d/service-overview/service-overview?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Conditions:

- The destination dashboard has a variable named `service`.
- The Table still retains the correct `service` field per row after transformations.
- Time and other meaningful variables must be preserved.
- Check for duplicate `var-service` if `__all_variables` already contains service.
- Viewers can only see data permitted by the backend, even if they edit the URL.

Click two different rows and confirm the destination panels update to match each row. If clicking checkout and payment both yield checkout, the link may be reading a fixed value instead of the same-row field.

## 13. Dashboard Links and Panel Links Can Also Pass Variables

A panel link on the title can use `$service` from a dashboard variable. A dashboard link has the Include current template variable values option. However:

- A **global variable** only reflects the dashboard-level selection.
- A **data link** can capture the value of a point or row different from the global variable.
- With Repeat panels, each instance may have a scoped variable value; test the link from at least two different instances to confirm proper interpolation.
- If the destination uses a different name, map it explicitly. Do not assume `service` is equivalent to `app` or `service_name`.

With multiple `service` selections, a panel link may pass the selection set rather than a single specific object. If clicking a single service is needed, a data link by field label is usually clearer.

## 14. URL Encoding: Punctuation Can Change Meaning

Suppose the actual service value is `payment&gateway`. Direct concatenation:

```text
?var-service=payment&gateway
```

can cause the destination to receive only `var-service=payment` and interpret `gateway` as another parameter.

Use the appropriate formatter/encoding mechanism in Grafana or inspect the generated URL-encoded value. Test characters such as:

- Spaces.
- `&`, `?`, and `#`.
- Slashes and equals signs.
- Unicode characters in dashboard/field names.
- Regex characters `.`, `*`, `+`, `[`, `]` when the variable is used in a query.

Do not pass raw user input into external URLs or sensitive query parameters without escaping/policy. `:queryparam` for dashboard template variables is helpful, but it does not solve every scenario of capturing dynamic values from rows/fields.

## 15. Explore/Tempo URLs Are Fragile If You Guess the Schema

Grafana Explore has query panes, data source UIDs, queries, and time ranges. Explore's URL state or a plugin deep link can change across versions.

**Do not invent an `/explore` URL, attach `service=checkout`, and assume Grafana automatically knows which PromQL/LogQL/Tempo query to run.**

Safe workflow:

1. Open Explore through the actual UI with the needed data source.
2. Set the right query, time range, and source/tenant.
3. Use the Share/Copy link feature or the deployed version's schema documentation.
4. Verify the generated URL uses the right data source UID and permissions.
5. If dynamic parameters are needed, replace them with placeholders supported by Grafana and test again.
6. Retest after upgrading Grafana or the Tempo/Loki plugins.

Sometimes an **intermediate detail dashboard** with documented variables is easier to maintain than a direct link to Explore with complex JSON state.

## 16. A Data Link Cannot Fix Panel Semantics

Three examples to distinguish:

**Red Time series:** may simply be the color assigned to identify a service, not proof that the service is failing. A data link to Loki must use metrics/labels/time, not infer root cause from color.

**Stat Max latency:** the panel shows the Max value over a range. If Reduced and the timestamp is dropped, `__value.time` is not guaranteed to accurately represent when the Max occurred. To inspect the spike, open a Time series and pick the point.

**Table after Join:** a row may be duplicated or hold mismatched fields if the join key is not unique. `__data.fields["trace_id"]` will take the field of the current row, but that row's semantics may already be wrong. Inspect transformations first.

A good link only carries **real context**, not proof of root cause or a data-repair tool.

## 17. Security and Authorization When Navigating

Links **do not replace RBAC, LBAC, data source permissions, or tenant isolation**. A viewer seeing a link to Tempo does not mean they are authorized to read traces from another tenant.

### 17.1. Do Not Put Secrets in URLs

Avoid passing:

- Passwords, tokens, API keys, session cookies.
- Connection strings containing credentials.
- Log payloads containing PII or unapproved customer data.
- Internal confidential information sent to unapproved domains.

URLs can be saved in browser history, access logs, proxies, screenshots, or tickets. Pass only the minimum necessary context.

### 17.2. External Links

If a dashboard/panel link points to a runbook, ticketing system, or external website:

1. Verify HTTPS and that the target domain is approved.
2. Review the content sent in query parameters.
3. Check whether the link requires SSO and permissions at the destination.
4. Do not embed credentials to automatically bypass login steps.
5. Open in a new tab when the dashboard needs to stay open, though a new tab is not a data security control.

### 17.3. Default Variables Are Not Permissions

`var-environment=prod` is only a UI parameter. Users can modify the URL; the backend must still block unauthorized queries. Do not use hiding dropdowns or passing only `prod` as a security policy.

## 18. Links and Provisioning: Configuration Must Survive Redeploy

| Link type | Usually attached in | What to check on import/provision |
| --- | --- | --- |
| Dashboard link | Dashboard settings/controls | Tags, URL, time/variable options |
| Panel link | Panel options | Title, URL, template variables |
| Data link | Panel field config/overrides | Field matcher, placeholders, same-row data |
| Plugin deep link | Data source/plugin config | Plugin version, UID, permissions, and schema |

If dashboards are managed via **Git/provisioning**, link edits made in the UI may be overwritten if the source configuration is not updated. Dashboard JSON imported into another environment may also retain absolute URLs pointing to the old Grafana instance.

Workflow:

1. Inventory important dashboard UIDs and links.
2. Test on staging using real labels/fields.
3. Update the version-controlled source configuration.
4. Save/redeploy following the proper workflow.
5. Reopen as a Viewer and test two different services/traces.
6. After a Grafana upgrade or datasource UID change, run a link regression check.

Do not just screenshot that the link opened: record the interpolated URL and destination context.

## 19. Practice A: Dashboard Link from Overview to Detail

**Objective:** navigate at the whole-dashboard level while preserving the time range and `environment`.

**Assumptions:** Two valid dashboards exist, Overview and Service detail, both declaring the `environment` variable.

### Step 1 — Select Test Data

On Overview, select `environment=prod` and an absolute time range covering a period with data; record the timezone.

### Step 2 — Configure Dashboard Link

Go to dashboard settings/Links or Add new element/Link depending on the version. Point to Service detail; enable Include current time range and Include current template variable values if supported. Save.

### Step 3 — Verify

- Click and check `environment=prod` at the destination.
- Check that from/to match the selected period.
- Change environment and click again to verify the variable is not hardcoded.
- Test with Viewer permissions.
- If the destination uses variable `env` instead of `environment`, adjust the mapping accordingly.

**Pass criteria:** the learner explains why a dashboard link does not need a data point and can pass shared context verifiably.

## 20. Practice B: Panel Link to HTTP 5xx Runbook

**Objective:** add a documentation link independent of any series/point.

### Step 1 — Create Metric Panel

If the `http_requests_total` counter and appropriate labels exist, reference PromQL:

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Unit Percent (0–100); check the denominator and No data. Metric/labels are examples and not present on every Prometheus instance.

### Step 2 — Add Link

Panel options → Panel links → Add link. Set Title **Runbook — HTTP 5xx**, point to an approved internal document, and select open in new tab if helpful. Save/reload.

### Step 3 — Evaluate

Test the link when the panel has multiple points or when the time range changes; the runbook remains a panel-level resource rather than tied to a single point. Document why a data link is not used for this function.

**Pass criteria:** recognize that the link sits on the panel title/menu and does not automatically capture the hovered point's value.

## 21. Practice C: Data Link from Two Time Series Lines

**Objective:** from a panel containing checkout and payment, clicking the two lines opens two different service scopes.

### Step 1 — Preserve Labels

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Verify both series have the expected labels in Explore. If the lab lacks these metrics, use a real source with two series and equivalent labels.

### Step 2 — Create Data Link

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

Use a real dashboard UID/slug; the destination must have matching variables.

### Step 3 — Test

1. Click checkout, record the URL and destination data.
2. Click payment, verify `var-service` differs from checkout.
3. Change time, confirm from/to update.
4. To open a window around the point, try `__value.time` and `time.window` where supported.
5. Try a query with `sum(...)` dropping the service label, and note why the link is no longer accurate.

**Pass criteria:** the clicked data determines the service, not a fixed URL.

## 22. Practice D: Loki Table and Tempo Trace ID

**Objective:** link by the raw trace ID of a single log row.

### Step 1 — Data and Table

Use Loki JSON logs containing a real `trace_id`. Example query:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Put Time, Service, Message, and trace_id fields into a Table; keep **one row = one log event**. If the lab lacks Tempo, use two mock records to test the URL and mark N/A for live trace verification.

### Step 2 — Create Link on the trace_id Field

```text
/d/trace-detail/trace-detail?var-trace_id=${__data.fields["trace_id"]}&from=${__from}&to=${__to}
```

The trace-detail dashboard here is a custom dashboard **created by the learner** and must have a suitable `trace_id` variable/Tempo query, not a default endpoint.

### Step 3 — Verify

- Click two rows with different trace IDs; verify the URLs do not share the same ID.
- Compare the raw trace ID against the original JSON log in Explore.
- If Tempo is available, cross-check trace/service/time and permissions.
- Test a row missing an ID; do not conclude a trace “does not exist” solely from an empty URL.

**Pass criteria:** the link captures the exact row field without truncating the ID and preserves the investigation time range.

## 23. Practice E: Click Table to Filter the Same Dashboard

**Objective:** replace the `service` variable with the clicked row's value while preserving environment/time.

Example Table with two rows:

| service | rps |
| --- | ---: |
| checkout | 120 |
| payment | 80 |

Create a data link back to the same dashboard:

```text
/d/service-overview/service-overview?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Before testing, check whether `__all_variables` produces a duplicate `var-service`. If so, adjust according to the Grafana version's mechanism or pass only the necessary variables.

Click both rows and verify the `service` variable/other panels' data update accordingly. If the destination stays on All or payment when clicking checkout, review variable names, URL, and row context.

## 24. Common Troubleshooting

| Issue | Possible cause | Check / Resolution |
| --- | --- | --- |
| Dashboard link opens the right page but wrong time range | Include current time range not enabled | Inspect actual from/to at destination |
| Link from a Time series point always opens the same service | Hardcoded value or global variable used | Use field label/series context |
| Panel link does not know the hovered point | No data point context | Switch to data link when needed |
| Link displays uninterpolated characters | Wrong variable name or field has no data | Use editor suggestions, inspect frames |
| Clicking two Table rows opens the same trace | Fixed ID or wrong field used | Check `__data.fields["trace_id"]` |
| Trace ID in URL is truncated | Formatted value/ellipsis used | Use full raw ID |
| Link to Tempo returns 404 | Wrong UID/URL schema or trace expired retention | Check destination, source, permissions, time |
| URL has two `?` characters | `__url_time_range` joined incorrectly | Use `&` or explicit from/to |
| Data link from Stat Max does not open peak time | Reduction dropped timestamp | Pick a point in Time series or query keeping time |
| Service containing `&` breaks the URL | Not URL-encoded | Check formatter and rendered link |
| URL passes `var-env` while dashboard has `environment` | Wrong variable name | Map to the exact Name, do not use Label |
| Viewer gets 403 | Destination permissions differ from source | Verify RBAC/data source/tenant |
| Link points to old instance after import | Absolute URL or different UID | Manage configuration per environment |
| Link disappears after redeploy | Provisioning overwrote UI edits | Update dashboard source |
| Destination shows No data despite correct link | Different retention/labels or source error | Verify in Explore and check time range |
| Repeat panel clicks checkout but opens payment | Scoped variable not used properly | Test from two repeat instances |
| Red HTTP 5xx line leads to wrong conclusion | Threshold color is not proof of cause | Verify with raw query/logs/traces |
| Table after Join links to wrong row's trace | Join key is not unique | Check row grain and transformations |
| One click opens immediately without menu | Visualization/data link mode | Check number of links and One click config |
| Tag-based link misses new dashboard | Tag mismatch | Check tags and folder/permissions |

## 25. Pre-Production Checklist for Links

1. **Scope:** did you choose the right type—dashboard link, panel link, or data link?
2. **Destination:** is the URL/UID real, stable, and in the right environment?
3. **Source:** are the data source UID and tenant correct?
4. **Context:** is service taken from a dashboard variable, series label, or Table row?
5. **Fields:** do transformations still preserve required raw IDs, labels, and timestamps?
6. **Time:** is dashboard from/to or point time used according to the goal?
7. **Time shift:** do panel overrides cause the link to point to the wrong historical timestamp?
8. **Variables:** is the actual Name used rather than the display label?
9. **Multi-value:** is All/multi-selection formatted properly at the destination?
10. **URL syntax:** have `?`, `&`, encoding, and duplicate parameters been verified?
11. **Two targets:** have both checkout/payment and two trace IDs been tested?
12. **Raw value:** are IDs and numeric values free from truncation or misformatting?
13. **No data:** does failure handling distinguish missing source data from a bad URL?
14. **Permissions:** can Viewers access properly without crossing tenants?
15. **Security:** does the URL avoid passing tokens, secrets, or unauthorized PII?
16. **Runbook:** do external links have an owner and still exist?
17. **Version:** has the link been tested on the actual Grafana/plugin version?
18. **Save/reload:** is the configuration saved persistently?
19. **Provisioning:** has the source config been updated so deploys do not overwrite it?
20. **Rollback:** if the link breaks, is there a manual Explore investigation path?
21. **Documentation:** do on-call engineers understand where the link goes and what context it preserves?

## 26. Self-Check Questions

**Question 1.** What type of link at the top of a dashboard switches between Overview and Service detail while preserving variables/time range?

*Answer:* Dashboard link.

**Question 2.** What type of link next to a panel title opens the HTTP 5xx runbook without requiring a specific point click?

*Answer:* Panel link.

**Question 3.** Clicking the payment line on a Time series must open payment detail instead of checkout. Which link type is suitable?

*Answer:* A data link that captures the label/series context of the clicked line.

**Question 4.** In a Loki Table, which variable retrieves the trace ID belonging to the same row?

*Answer:* `${__data.fields["trace_id"]}` when that field actually exists.

**Question 5.** Why should `__value.text` not be used to pass a trace ID displayed as `4bf92…`?

*Answer:* Formatted text may be truncated; the full raw ID is required.

**Question 6.** What is wrong with the link `?var-service=checkout?from=...`?

*Answer:* Only one `?` opens the query string; subsequent parameters must be joined with `&`.

**Question 7.** To view 10 minutes around the 14:05 point from a dashboard currently open to 24 hours, what should be used?

*Answer:* When supported by the visualization, `time=${__value.time}&time.window=600000`, instead of defaulting to passing the entire 24 hours.

**Question 8.** If a panel link and a data link open the same dashboard, are they identical?

*Answer:* No. A panel link is triggered at the panel level; a data link can depend on the clicked data.

**Question 9.** Does passing `var-environment=prod` prevent a viewer from editing the URL to staging?

*Answer:* No. Permissions must be enforced at Grafana/data source/backend.

**Question 10.** A data link opens the right trace ID, but Tempo no longer has the trace due to retention. Is the link definitely broken?

*Answer:* Not necessarily. You must check the URL, permissions, and trace storage/collection separately.

## 27. Official Documentation for Version Reference

- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): differences among the three link types, creating dashboard links and panel links, passing time/variables.
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): supported visualizations, data link variables, URL parameters, and panel-to-panel filtering.
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-`, multi-select values, filters, from/to, and time.window.
- [Grafana — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): location of links/controls in newer interfaces.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Panel links and panel configurations.

URLs in this lesson use the `grafana.example` domain or hypothetical UIDs and are **not directly openable endpoints**. Menu names, Explore URL generation methods, and data link options must be tested on the running Grafana version and data source plugins.

## 28. Summary

**Dashboard links** serve general navigation for an entire dashboard; **panel links** attach to a panel's title/purpose; **data links** use the value context of the **clicked series, point, label, or row** to open the right related data. All three can lead to other dashboards or URLs, but they do not have the same context-capture capability.

A Grafana investigation path is valuable when it preserves the **exact service, environment, data source, time range, and trace ID** while respecting data viewing permissions. Links do not fix missing instrumentation, do not replace alert rules, do not turn No data into 0, and do not recreate traces past retention. Before handing a dashboard over to on-call engineers, test **two different values**, inspect the actual URL, check time overrides, Viewer permissions, and durability across Save/provisioning.

A good dashboard does more than let on-call engineers see errors; it lets them move from Prometheus metrics to Loki logs and then Tempo traces **without swapping the target object, timestamp, or investigative evidence**.
