# Coordinating Time Ranges and Access Permissions When Switching Signals

When a Prometheus dashboard shows rising error rates, the on-call engineer often needs to open logs in Loki and traces in Tempo to find the cause. If the target dashboard opens in a different time range, the `service` variable is lost, or the viewer lacks permissions to query the data source, switching signals can lead to misleading outcomes: logs fail to appear, traces are not found, or users see blank dashboards even though an incident was recorded.

In Grafana, **signal correlation** is the process of pivoting from one observability signal to a related signal while preserving sufficient context such as **time, service, environment, region, trace ID, and tenant**. Transitions can happen through dashboard links, panel data links, Explore, derived fields, trace-to-logs, logs-to-traces, and exemplars. However, links only pass query context; they do not automatically grant data access permissions.

This lesson belongs to the **Signal Correlation** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal correlation, access control, and provisioning to analyze system incidents. This lesson focuses on **coordinating time ranges and access permissions when switching signals**, enabling continuous investigation while respecting data boundaries.

> **Principle:** A good investigative link must preserve the **exact time range and necessary filters**, yet access permissions must be re-verified at the target dashboard, data source, and backend. Never embed tokens, passwords, or arbitrary tenants into URLs. If permissions are missing or data does not exist, the interface must reflect that state accurately.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why time, service, environment, region, and tenant are critical context to preserve when switching between metrics, logs, and traces.
2. Distinguish **dashboard links**, **panel links**, **data links**, **Explore links**, **derived fields**, and **trace-to-logs**.
3. Pass time ranges via Grafana URLs using the `from` and `to` parameters.
4. Pass dashboard variables via `var-<variable-name>` parameters and preserve current selections when opening another dashboard.
5. Use built-in data link variables to pass series timestamps and labels.
6. Understand the differences between event timestamps, span start times, log ingestion times, and display timezones.
7. Design time windows with before/after buffers to investigate causes appearing prior to or following a signal.
8. Link from metrics to traces via exemplars, from logs to traces via trace IDs, and from traces to logs via trace-to-logs.
9. Distinguish dashboard view permissions, data source query permissions, tenant permissions, and backend authorization.
10. Explain why URLs, dashboard variables, or Trace IDs are not authorization mechanisms.
11. Design links compatible with multi-tenancy, RBAC, and data source proxies.
12. Test success paths, No data, missing permissions, wrong tenants, and lost context before releasing dashboards.

## 2. Context to Preserve When Switching Signals

An incident may be detected in one system while its cause resides in another. For example:

- Prometheus shows checkout p95 latency increasing.
- Loki records `payment timeout` events.
- Tempo holds traces showing a payment span calling the database slowly.
- A new deployment affects only production in the `apac` region.

If switching from a metrics panel to Explore keeps `service` yet drops the time range, the on-call engineer may inspect logs from a completely different hour. If time is preserved yet `environment` is lost, results may mix staging with production.

### 2.1. Context Components

| Component | Example | Role During Transition |
|---|---|---|
| **Time range** | 14:00–14:15 UTC | Preserves the exact incident window |
| **Service** | `checkout` | Scopes to the right component |
| **Environment** | `prod` | Avoids mixing production and staging |
| **Region/cluster** | `apac`, `cluster-a` | Locates the right deployment scope |
| **Route/operation** | `POST /orders` | Focuses on a specific operation |
| **Trace ID** | Request ID | Opens the exact trace when ID is known |
| **Tenant** | Backend-authenticated tenant | Bounds accessible data |
| **Datasource** | Prometheus, Loki, or Tempo UID | Selects the right data source |

Not every link needs to pass all fields. Pass only values actually needed by the target query; keep URLs concise and avoid exposing unnecessary data.

### 2.2. An Investigation Journey

~~~mermaid
flowchart LR
    M["Prometheus panel<br/>checkout p95 spikes"] --> L["Loki Explore<br/>same time range + service"]
    L --> T["Tempo trace<br/>opened via trace ID"]
    T --> D["Inspect span tree<br/>and dependencies"]
    D --> M2["Return to metrics<br/>verify impact scope"]
~~~

Each step answers a different question: **impact magnitude**, **recorded events**, **specific request**, and **slow operations**. Time ranges and filters must stay consistent enough to compare across steps.

## 3. Time Ranges in Grafana

Grafana uses the dashboard/panel time range to decide which data to query. When opening links to dashboards or Explore, understand time parameters and how the system represents them.

### 3.1. Relative Time and Absolute Time

Two common types:

- **Relative:** `from=now-1h&to=now` — the past hour relative to when the link is opened.
- **Absolute:** `from=<epoch-milliseconds>&to=<epoch-milliseconds>` — two fixed timestamps.

Relative time works well for ongoing operational dashboards. Absolute time fits incident investigations where everyone must open the exact same historical interval.

Dashboard URL example:

~~~text
/d/abc123/checkout-overview?from=now-30m&to=now
~~~

URL example using absolute timestamps:

~~~text
/d/abc123/checkout-overview?from=1796712000000&to=1796712900000
~~~

The numbers in the example are illustrative epoch milliseconds. When building real links, use time values supplied by Grafana in data link variables or the Copy link feature.

### 3.2. The from and to Parameters

- `from` is the start timestamp.
- `to` is the end timestamp.
- Grafana URLs typically accept relative expressions or epoch milliseconds.
- If one parameter is omitted, the dashboard may use defaults or the current time range depending on context.
- When exact incident reproduction is needed, pass both.

Do not manually convert epoch seconds to milliseconds or vice versa. Mixing up units can open the dashboard decades off or in an unrelated window.

### 3.3. Timezones Do Not Alter Absolute Points in Time

A UTC timestamp and the same timestamp displayed in local timezone represent **one exact instant**, differing only in presentation. Grafana can display times in browser timezone, dashboard timezone, or UTC.

When sharing incidents across distributed teams:

- Use UTC in incident notes and log annotations whenever possible.
- Pass absolute timestamps in URLs when exact reproduction is required.
- State the timezone explicitly in docs/tickets.
- Never add or subtract offsets twice during conversions.

### 3.4. Event Time Differs from Ingestion Time

Logs may reach Loki late; spans may be ingested after requests finish. Log event/span timestamps describe when the event occurred per instrumentation, whereas ingestion time describes when the backend received the data.

A metrics panel at 14:05 may display a spike while related logs only become searchable slightly later. When investigating fresh data, account for ingestion delay and widen the time window slightly as needed.

## 4. Choosing the Time Window When Switching Signals

You should not always pass the entire time range unchanged. An overview dashboard may span 6 hours, yet when clicking a spike point at 14:05, the operator only needs logs/traces around that moment.

### 4.1. Keeping the Exact Time Range

Use when:
- Comparing the same period across metrics, logs, and traces.
- Target is a detail dashboard for the same service.
- Investigating a defined incident window.
- Users need to align multiple panels on one timeline.

Example:

~~~text
/d/def456/service-drilldown?from=1796712000000&to=1796712900000&var-service=checkout&var-env=prod
~~~

### 4.2. Using a Focused Window Around a Point

When clicking a point at time `t`, you can open a window from **t − 2 minutes** to **t + 5 minutes**. Buffers reveal causes appearing right before the spike and lingering effects afterward.

This is an investigative choice, not a rigid rule. Pick buffers based on:
- Request/trace duration.
- Ingestion delay.
- Queue and retry lag.
- Metric scrape intervals.
- Deployment or config change timestamps.

### 4.3. Do Not Over-Narrow

A trace starting before the spike and finishing afterward may be missed if the time range is too narrow. Likewise, downstream errors may appear before aggregated dashboards reflect latency.

When unsure, widen the window, locate exact event timestamps, and then narrow down.

### 4.4. Do Not Widen Arbitrarily

Overly wide windows can:
- Increase the volume of log entries and traces to query.
- Make results hard to read.
- Increase query cost.
- Surface events from unrelated deployments/incidents.

Use the smallest time range that still captures the journey under investigation.

## 5. Passing Dashboard Variables via URL

Grafana uses query parameters shaped like `var-<name>` to pass values into dashboard variables.

### 5.1. Variable Examples

Suppose the target dashboard has variables:
- `$service`
- `$env`
- `$region`

The URL can pass:

~~~text
/d/def456/service-drilldown?from=now-30m&to=now&var-service=checkout&var-env=prod&var-region=apac
~~~

Parameter names must match variable names on the dashboard identically. `var-service` corresponds to the variable named `service`.

### 5.2. Multi-Value Variables

If a variable supports multiple values or All, encoding and formatting depend on Grafana and variable type. Never concatenate values arbitrarily assuming the target query will understand them.

When creating panel links:
- Use built-in data link variables or the Include current template variables option if available.
- Inspect the URL generated by Grafana.
- Test links with matching dashboard variable definitions.
- Verify multi-value/All interpolate properly in target queries.

### 5.3. Include Current Template Variables

Dashboard links and data links can offer an option to preserve current template variables. Use this option when the target dashboard shares the same variable names and meanings.

Do not pass a `service` variable from a source dashboard to a target dashboard if the two have different semantics—for example, caller service on one and destination service on the other.

### 5.4. Variable Values Are Not Security Filters

Users can edit URLs or change `var-env=prod` to `var-env=staging`. Thus, variables merely control UI/query selection. **Authorization must be enforced at Grafana and backend data sources**, never by hiding options in dropdowns.

## 6. Dashboard Links and Panel Data Links

Grafana provides several link types. Picking the right one preserves context without creating fragile URLs.

| Link Type | Attached At | Purpose |
|---|---|---|
| **Dashboard link** | Dashboard settings | Navigate to related dashboards |
| **Panel link** | Panel options | Open dashboards/URLs related to the panel |
| **Data link** | Field/series/value inside a panel | Pivot from a specific value to details |
| **Explore link** | Panel or Explore UI | Open query in Explore |
| **Derived field link** | Loki datasource/log details | Create links from log fields, e.g., trace ID |
| **Trace-to-logs** | Tempo datasource/trace view | Find logs related to a trace |
| **Exemplar link** | Metrics panel | Open trace related to an observation if configured |

### 6.1. Dashboard Links

Used when users move from an overview dashboard to a service detail dashboard. Can preserve time range and template variables via link settings.

### 6.2. Data Links

Used when clicking a specific data point or value. For example, clicking the `checkout` series on an error rate panel to open checkout's detail dashboard.

### 6.3. Explore Links

Used when pivoting to free-form investigation. Grafana can build Explore links from the current datasource and query. Because Explore URL schemas can vary across versions, prefer Grafana's built-in link generation/Copy link over hand-crafting complex JSON URL payloads.

### 6.4. Pick Target Links by Goal

- Need more KPIs for the same service → detail dashboard.
- Need to read individual log entries → Loki Explore.
- Need to open a specific trace → Tempo trace link/Trace ID.
- Need to experiment with queries → Explore.
- Need to open a runbook → approved operational doc URL.

## 7. Using Built-In Variables in Data Links

Data links can use Grafana's internal variables to generate URLs from panel data.

### 7.1. Preserving Current Time Range

In data links, `__from` and `__to` provide the dashboard/panel's current time boundaries in epoch milliseconds.

Example:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}
~~~

When clicked, Grafana substitutes placeholders with runtime values. Typing these placeholders where data link interpolation is unsupported leaves them unreplaced.

### 7.2. Passing Series Labels

If a query returns series with a `service` label, data links can use the matching field-label variable, e.g.:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}
~~~

Field/label names must match query results and Grafana version. Check the URL preview in the editor before saving.

### 7.3. Passing Trace IDs

If a table field contains a trace ID, a data link can open the trace by ID through the Tempo datasource or an intermediate dashboard. Use link setups supported by Grafana/Tempo; do not assemble an assumed URL without verifying routes and datasource UIDs.

### 7.4. URL Encoding

Values with spaces, `/`, `?`, `&`, `#`, or special characters must be encoded properly. Use Grafana's interpolation/encoding and verify the final URL. Never append raw log messages or SQL into URLs, as doing so can break links and leak sensitive data.

## 8. Pivoting from Metrics to Logs

A Prometheus panel usually shows **what is changing**: rising error ratio, dropping request rate, or rising p95 latency. Loki helps inspect **specific events** around that time.

### 8.1. Example Source Dashboard

Panel queries by service:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", status=~"5.."}[5m])
)
~~~

When clicking the `checkout` series, the target dashboard needs:
- `service=checkout`
- `env=prod`
- `from` and `to` for the current or focused window.
- `region` if the panel groups by region.

### 8.2. Opening Loki Explore

The target query might be:

~~~logql
{env="prod", service="checkout"} |= "timeout"
~~~

This is an illustrative example; actual log labels may vary. When investigating all logs in the window, drop the `timeout` line filter so you do not miss other causes.

### 8.3. Preserving Time Range on Pivot

A dashboard link can pass `from` and `to`. To open a window around a clicked point, use the data point's timestamp in the data link with an appropriate buffer. Confirm that timestamp represents the point/field's time rather than the browser click time.

### 8.4. Metrics and Logs May Not Match Identically

- Prometheus scrapes periodically; a rate point represents an aggregated window.
- Loki stores events by log timestamp; logs may arrive late.
- Metrics may count every request, whereas logs may be sampled or dropped.
- One request can generate multiple log entries.

Thus, preserving time range lets you compare the same period without guaranteeing identical coverage or observation units across both sources.

## 9. Pivoting from Logs to Traces via Trace ID

A log entry may contain a Trace ID. This provides a fast path from a specific event to the entire distributed trace.

### 9.1. Example Log with Trace ID

~~~json
{
  "timestamp": "2026-12-08T14:05:12Z",
  "service": "checkout",
  "env": "prod",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

### 9.2. Derived Fields in the Loki Datasource

The Grafana Loki datasource can configure **Derived fields** to detect trace IDs in log lines and create links to Tempo.

A typical setup requires:
- Display field/label name, e.g., `TraceID`.
- Regex extracting the trace ID from log text or parsed fields.
- Target Tempo datasource or appropriate URL.
- Method to pass the trace ID to the trace view.
- Internal link/external link selection as needed.

Exact regex syntax and config fields depend on datasource plugin/Grafana version. Use the datasource settings UI and test links against sample logs.

### 9.3. Opening the Exact Trace

When clicking a trace ID:
1. Grafana extracts the ID from the log entry.
2. The link opens the configured Tempo datasource/trace view.
3. The trace view looks up the trace matching that ID.
4. The user needs permissions to query Tempo and the tenant holding that trace.

If the trace ID is truncated, logs change format, or the trace expired past retention, the link may open without finding a trace.

### 9.4. Trace ID Does Not Replace Time Range/Tenant

A trace ID is usually sufficient to identify a trace, yet the backend still requires tenant context and permissions. With multiple tenants, link setups must use the authorized datasource/tenant rather than pulling tenant names from user-controlled log fields.

## 10. Pivoting from Traces to Logs

The trace viewer helps spot slow or failing spans. **Trace-to-logs** opens log entries related to that trace or span.

### 10.1. Configuring Trace to Logs

The Tempo datasource in Grafana can configure mappings to Loki, typically based on:
- Loki datasource UID.
- Resource attributes or span attributes converted into log filters.
- Trace ID/span ID if the log schema records them.
- Required tags/labels like service, namespace, environment.
- Relative time window around the span/trace.

Option names and support levels vary by Grafana/Tempo datasource version. Inspect the Trace to logs section in datasource settings.

### 10.2. Example Log Query by Trace ID

~~~logql
{env="prod", service="checkout"} |= "4bf92f3577b34da6a3ce929d0e0e4736"
~~~

This query illustrates matching when the trace ID appears in the log line. If trace ID is a JSON field, use appropriate JSON parsers/filters or derived fields. If trace ID is not logged, you cannot create exact request-level correlation merely by passing service name.

### 10.3. Picking the Time Window Around a Span

A trace may last seconds or minutes. When opening logs:
- Keep a window covering span start/end.
- Optionally add before/after buffers to catch logs preceding the error.
- Use trace ID to narrow more accurately.
- Do not filter by a single service alone if the trace spans multiple services.

### 10.4. Span ID and Trace ID Have Different Scopes

Trace ID finds all log events across the entire journey if services log the same ID. Span ID narrows focus to one specific operation if apps log span IDs. Do not assume every logger records both.

## 11. Pivoting from Metrics to Traces via Exemplars

An **exemplar** is an observation sample linked to a trace, commonly helpful when investigating histogram latency.

### 11.1. Prerequisites

To click from metrics to a trace:
- Instrumentation must emit exemplars/trace context.
- Client/exporter and Prometheus must support storing exemplars.
- Grafana panels must enable/display exemplars appropriately.
- Trace IDs in exemplars must be retained in Tempo.
- Tempo datasource and trace links must be configured.

Not every request carries an exemplar; exemplars do not replace trace sampling policies.

### 11.2. Latency Investigation Example

1. Open the checkout p95 or histogram panel.
2. Pick an exemplar marker near the latency spike.
3. Open the linked trace.
4. Inspect the span tree and locate the critical-path operation.
5. Open related logs to read exceptions or dependency messages.

### 11.3. Exemplars Do Not Represent All Traffic

Exemplars let you pick one specific observation to investigate. Do not use a single exemplar to infer the cause of an entire spike or represent the whole request population.

## 12. Coordinating Multiple Signals on One Timeline

When sources share time alignment, dashboards can show:
- Request rate and error ratio from Prometheus.
- Log event rate or log volume from Loki.
- Trace searches/results or exemplars from Tempo.
- Deployment annotations and incident markers.

### 12.1. Use Consistent Timezones and Reference Points

Ensure panels share the same dashboard time range or intentional time overrides. If one panel uses its own relative time override, note it explicitly because it will not stay synchronized with other panels.

### 12.2. Use Annotations for System Changes

Mark deployments, config changes, feature flags, or incident starts. When pivoting to logs/traces, keep timestamps near annotations to determine which signal shifted first.

### 12.3. Do Not Confuse Display Time with Processing Time

- Metrics have scrape/evaluation intervals.
- Logs have event timestamps and ingestion delays.
- Traces have span timestamps across multiple services.
- Dashboards have display timezones.

When comparing, check delays and clock skew. One signal appearing earlier visually did not necessarily occur earlier if timestamp sources are unsynchronized.

## 13. Access Permissions: Dashboard, Data Source, and Backend

A link may open a dashboard yet fail to execute queries. Or a user may view dashboards yet be barred from querying Explore. That happens because permissions span multiple layers.

| Permission Layer | What It Controls | Example |
|---|---|---|
| **Authentication** | Who is logged in | SSO, OAuth, local account |
| **Organization** | Which Grafana organization the user is in | Org A or Org B |
| **Folder/dashboard permissions** | Who can view/edit dashboards | Viewer, Editor, Admin, or team permissions |
| **Datasource permissions** | Who can query data sources per edition/config | Team permitted to use Loki |
| **RBAC** | Granular operational permissions | Query datasource, edit datasource, manage alerts |
| **Backend authorization** | Which data is actually returned | Tenant, namespace, project, account |
| **Network/proxy policy** | Path to backends | Grafana server proxy, gateway, private network |

### 13.1. Dashboard View Permission Does Not Grant Data Source Permission

Someone might view shared panels yet lack permission to run ad-hoc queries in Explore. Depending on Grafana configuration, panel queries may run via a server-side datasource proxy using Grafana's credentials/identity or via dedicated auth mechanisms.

Verify your organization's actual policy: who views dashboards, who queries datasources, and which identity/tenant the backend evaluates.

### 13.2. Datasource Permissions Depend on Edition and Configuration

Fine-grained data source permissions and RBAC capabilities differ across Grafana OSS, Enterprise, and Grafana Cloud, as well as by version and deployment setup. Do not assume every instance shares identical permission controls.

Use the mechanisms deployed by your organization; if datasource-level permissions are absent, enforce isolation via organizations, proxies, backend auth, or infrastructure layers.

### 13.3. Explore Permissions May Differ from Dashboard Permissions

Explore typically lets users author arbitrary queries. Someone who only needs to view dashboards may not need Explore or broad query permissions. Grant access based on job role and required data sources.

## 14. Multi-Tenancy: Keeping the Right Tenant Across Signal Transitions

Loki and Tempo are frequently deployed with tenant isolation. Prometheus-compatible backends can also partition data by tenant/project.

### 14.1. Tenant Context Must Be Trustworthy

Some Loki/Tempo deployments use headers like `X-Scope-OrgID` set by a gateway or reverse proxy. Tenant propagation depends on architecture. Never let users type arbitrary tenants into dashboard variables forwarded directly to backends.

### 14.2. Dashboard Variables Are Not Tenant Authorization

For example, `$tenant=team-a` is merely a query value. If a backend trusts a client-controlled header, users could attempt to switch tenants. Tenants must be established/verified by a trusted authentication layer.

### 14.3. Links Must Open Within Granted Tenants

When pivoting from Loki to Tempo:
- Use a Tempo datasource configured with the right tenant/auth.
- Never take tenant IDs from log bodies or untrusted query parameters.
- Verify the user has access to the target tenant.
- If unauthorized, surface access denied cleanly.

### 14.4. Do Not Mix Data Across Tenants

Do not build cross-tenant aggregate dashboards without explicit authorization and clear purpose. A link can pass service name and time, yet tenant boundaries must still be enforced independently.

## 15. URLs, Secrets, and Sensitive Information

URLs can appear in browser history, reverse proxy logs, audit logs, referrer headers, or be shared in tickets/chat.

Never put into URLs:
- Passwords, API keys, bearer tokens, or session cookies.
- Authorization headers.
- Raw log messages containing PII.
- SQL statements containing user data.
- Tenant credentials or secrets used to switch tenants.
- Sensitive request/response payloads.

Pass only necessary query parameters such as time range, service, environment, region, or trace ID per internal policy.

### 15.1. Trace IDs Can Be Contextually Sensitive

Trace IDs are generally not credentials, yet traces can expose internal metadata. Share links only with authorized users. Avoid placing trace IDs in public URLs or external channels unless permitted.

### 15.2. Use Datasource Proxies and Secret Management

Data source credentials belong in Grafana's configuration/secret store or deployment platform. Never place credentials inside dashboard JSON, data link URLs, or unprotected provisioning files.

### 15.3. Sharing a Link Does Not Share Permissions

Recipients must sign in and hold permissions. A dashboard URL only identifies resources and query context; it must never carry credentials or escalate privileges.

## 16. Building Data Links from Panels to Detail Dashboards

Suppose an overview dashboard has an error ratio panel by service. The on-call engineer clicks the `checkout` series to open a detail dashboard.

### 16.1. Source Prerequisites

The panel query returns labels:
- `service`
- `region`
- `env`

The target dashboard defines variables with matching names and semantics.

### 16.2. Configuring the Link

In the panel editor:
1. Open **Data links**.
2. Add a link to the service detail dashboard.
3. Enable keeping the time range if available.
4. Enable including current template variables if appropriate.
5. If needed, use field-label variables to pass service/region.
6. Set a clear title, e.g., **Open service investigation**.
7. Preview the URL and verify interpolated values.

Illustrative URL example:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}&var-region=${__field.labels.region}&var-env=prod
~~~

If `env` is also a series label, pull it from its matching field label instead of hardcoding `prod`. Hardcoding only fits when the panel is dedicated exclusively to production and its title says so clearly.

### 16.3. Verify the Target Dashboard

- Variables exist with exact matching names.
- `from`/`to` are not swapped or using mismatched units.
- Service/region interpolate cleanly.
- Users have permissions to view the dashboard and query target datasources.
- Target dashboard does not overwrite passed time ranges by default.

## 17. Building the Link Flow from Loki to Tempo

### 17.1. Verify Log Schema

Confirm logs carry a stable trace ID field, such as `trace_id`, `traceID`, or `trace.id`. Naming may vary across applications.

### 17.2. Configure Derived Fields

In the Loki datasource:
1. Open datasource settings with edit permissions.
2. Locate **Derived fields**.
3. Set a display field name.
4. Add a regex or mapping extracting the trace ID.
5. Choose the target Tempo datasource if the UI supports internal links.
6. Save and test on a sample log entry.

### 17.3. Verify the Link

Click the link and confirm:
- Full Trace ID is passed.
- Target Tempo datasource UID is right.
- Tenant/auth context is right.
- Trace remains within retention.
- User has permission to query Tempo.

If the link fails, copy the Trace ID and run a direct lookup in Explore to separate link bugs from data/permission gaps.

## 18. Building the Link Flow from Tempo to Loki

In Tempo datasource settings, locate **Trace to logs** or the equivalent feature.

Mappings typically include:
- Loki datasource UID.
- Service/resource attributes corresponding to Loki labels.
- Environment/namespace/region.
- Trace ID field or query mapping.
- Time range around spans.

Conceptual mapping example:

| Trace/Resource Field | Loki Label/Field |
|---|---|
| `service.name` | `service` |
| `deployment.environment.name` | `env` |
| `k8s.namespace.name` | `namespace` |
| `trace_id` | Field in log body/structured metadata if present |

Exact keys must match actual schemas. Once configured, open a trace and trigger the find-logs action; inspect the query in Loki Explore.

## 19. Preserving Context When Opening Explore

Explore is where users test new queries and expand investigations. Explore links should carry:
- Exact data source.
- Helpful starter query.
- Time range.
- Relevant variables or labels.
- Trace ID if inspecting a specific log/trace.

Grafana can generate Explore links from panel queries. Explore URL structure and query state vary by version; prefer Grafana's **Explore** or **Copy link** features to produce valid URLs.

Do not hand-encode long JSON query states into URLs without verifying your version's schema.

## 20. Common Errors When Switching Signals

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Target dashboard opens at wrong time | Missing `from`/`to` or wrong timestamp units | Inspect URL and epoch milliseconds |
| Dashboard opens Last 1 hour instead of incident window | Link drops time range | Enable keep time range or pass both timestamps |
| Service variable is blank | Missing `var-service` or wrong name | Compare variable name against URL parameter |
| Region is lost | Link passes only `service` | Pass `var-region` as well |
| Multi-value variable filters incorrectly | Wrong encoding/formatting | Preview link and check interpolated query |
| Logs show no events despite metric spike | Skewed time range, log lag, sampling, or different labels | Widen window and verify log coverage |
| Tempo fails to find trace | Wrong Trace ID, retention, sampling, or tenant | Direct lookup and check tenant |
| Log link fails to work | Wrong derived field regex/mapping | Inspect extracted trace ID |
| Trace-to-logs returns another service's logs | Wrong label/resource mapping | Inspect service/environment mapping |
| Link opens dashboard yet panels show No data | User lacks query permission or wrong datasource | Check datasource permissions and backend auth |
| Viewer opens dashboard yet cannot use Explore | Dashboard permissions differ from Explore/query permissions | Check role and datasource access |
| Another tenant appears | Misconfigured tenant context | Check gateway/proxy/backend policies |
| URL contains tokens or PII | Link passes sensitive data | Strip sensitive fields from link, rotate exposed secrets |
| Displayed timezones differ | Differing browser/dashboard timezones | Pick UTC or explicitly state timezone |
| Trace starts outside log window | Window too narrow or long span | Widen before/after buffers |
| Broken Explore query state | Hand-built URL using another version's schema | Use Copy link/Explore UI |
| Data link fails to interpolate | Placeholder in wrong context or missing field | Check preview and field labels |
| Overly broad link slows queries | Passes wide time range without filters | Narrow range, add service/region |
| User edits variable to access other data | Relying on UI variables for security | Enforce authorization at backend |

## 21. Procedure for Testing a Signal Handoff

Before releasing dashboards, test both success and failure paths.

### 21.1. Context Tests

1. Open the source dashboard with a known absolute time range.
2. Select a service, environment, and region.
3. Click the data link.
4. Confirm URL passes exact `from`, `to`, `var-service`, `var-env`, `var-region`.
5. Confirm the target dashboard displays the matching time range.

### 21.2. Signal Tests

1. Pick a metric point with a known timestamp.
2. Open Loki logs for the same window.
3. Locate a log entry with a trace ID.
4. Open the trace in Tempo.
5. From the trace, pivot back to logs if trace-to-logs is configured.
6. Compare timestamps, service, environment, and operation.

### 21.3. Permission Tests

Use provisioned test accounts/groups:
- User permitted to view dashboards and query data sources.
- User permitted only to view dashboards.
- User lacking access to the target tenant.

Confirm each group sees results matching policy. Never use high-privilege accounts to conclude links work for everyone.

### 21.4. Failure Case Tests

- Nonexistent Trace ID.
- Log lacking a trace ID.
- Time range with no data.
- Unauthorized tenant.
- Disabled or failing datasource.
- Variable with empty value.
- Un-ingested or retention-expired trace/log.

Each case must surface a clear status: No data, permission denied, datasource error, or missing context.

## 22. Lab A — Building a Dashboard Link Preserving Time and Variables

**Objective:** From an overview dashboard, open a service detail dashboard while keeping service, environment, region, and time range.

1. Build a source dashboard with `service`, `env`, `region` variables.
2. Build a metrics panel returning matching series labels.
3. Add a Data link or Dashboard link to the detail dashboard.
4. Enable keeping time range/current variables if supported by the UI.
5. If using a custom URL, pass `from`, `to`, and `var-` parameters.
6. Preview link with service `checkout`, env `prod`, region `apac`.
7. Click the link and verify values on the target dashboard.
8. Switch service and confirm the link updates accordingly.

Illustrative URL example:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}&var-env=prod&var-region=${__field.labels.region}
~~~

**Pass criteria:** Target dashboard receives exact time range and variables; learner explains why variables are not an access-control mechanism.

## 23. Lab B — From Log to Trace and Back

**Lab prerequisites:** App logs trace IDs; Grafana has authorized Loki and Tempo datasources.

1. Open Loki Explore and search for `payment timeout` logs.
2. Confirm the trace ID field is complete.
3. Use a derived field link or copy Trace ID.
4. Open the trace in Tempo.
5. Inspect the payment span, duration, status, and child spans.
6. Use Trace to logs to return to Loki if configured.
7. Confirm time range and service filters match.
8. Test a nonexistent trace ID and observe the message.

**Pass criteria:** Learner transitions logs → trace → logs and identifies link, data, and permission as three separate prerequisites.

## 24. Lab C — Testing Permissions During Dashboard Transitions

**Objective:** Confirm links do not bypass recipient permissions.

1. Use a dashboard shared with the Viewer group.
2. Open the detail dashboard via a data link.
3. Confirm the Viewer sees panels allowed by granted permissions.
4. Open Explore and check datasource query permissions per policy.
5. Use a test account lacking Tempo tenant permissions to click a trace link.
6. Confirm the backend rejects access properly without leaking metadata outside permissions.
7. Document minimum required permissions for each step.

**Pass criteria:** Distinguishes dashboard access, datasource query access, and tenant/backend authorization; does not rely on variables to protect data.

## 25. Self-Check Questions

**Question 1.** When pivoting from a Prometheus dashboard to Loki Explore, why must `from` and `to` be preserved?

**Question 2.** What does the Grafana URL parameter `var-service=checkout` do?

**Question 3.** How do relative time and absolute time differ when sharing an incident?

**Question 4.** Why should before/after buffers be added when opening logs around a spike point?

**Question 5.** What are `__from` and `__to` used for in data links?

**Question 6.** Can dashboard variables be used to restrict tenant access?

**Question 7.** How do derived fields in Loki help pivot from logs to traces?

**Question 8.** What mappings does Trace-to-logs require to find the right logs?

**Question 9.** Do exemplars represent every request?

**Question 10.** Why might a user who can view a dashboard still be unable to use Explore?

**Question 11.** A link opens Tempo yet fails to find the trace. What should be checked?

**Question 12.** Why must bearer tokens or tenant secrets never be placed in URLs?

**Question 13.** How do event timestamps differ from ingestion timestamps?

**Question 14.** Why should you use Grafana's Copy link/Explore features rather than hand-encoding Explore URLs?

### Suggested Answers

1. So logs are queried within the exact same incident window as metrics.
2. Sets the value for the dashboard variable named `service`.
3. Relative shifts with when the link is opened; absolute fixes the exact two incident timestamps.
4. To cover causes occurring before the spike and lingering effects afterward.
5. Pass current start/end timestamps of the dashboard/panel into the target URL.
6. No. Variables are UI/query filters; backend authorization must enforce tenant boundaries.
7. Extract trace IDs from logs and create links opening the corresponding Tempo trace.
8. Loki datasource UID, trace ID/field mappings, service/environment labels, and an appropriate time range.
9. No. Exemplars are sample observations with trace links, not full traffic coverage.
10. Dashboard viewing permissions and datasource/Explore query permissions are separate layers.
11. Complete Trace ID, tenant, retention, sampling, ingestion, and permissions.
12. URLs can be stored in browser history, logs, referrers, or shared unintentionally.
13. Event timestamp is when the event occurred; ingestion timestamp is when the backend received the data.
14. Explore URL/query state schemas change across versions; UI-generated links stay compatible.

## 26. Checklist Before Releasing Signal Links

- [ ] Links preserve exact time ranges using `from` and `to`.
- [ ] Timestamps use valid epoch milliseconds or relative expressions.
- [ ] Timezones and incident timestamps are clearly documented.
- [ ] Appropriate time buffers exist for logs/traces.
- [ ] `var-<name>` parameters match variable names and semantics on target dashboards.
- [ ] Multi-value variables are encoded and checked post-interpolation.
- [ ] Data links use accurate fields/labels and built-in variables.
- [ ] Dashboard links, panel links, data links, and Explore links match their intended goals.
- [ ] Derived fields extract exact trace IDs from logs.
- [ ] Tempo trace-to-logs mappings use the right datasource and labels.
- [ ] Exemplar links are tested on real observations.
- [ ] Dashboard access, datasource access, and backend authorization are tested separately.
- [ ] Tenant context is established by a trusted authentication layer.
- [ ] Tenant IDs are never taken from log bodies or user-editable variables.
- [ ] No tokens, passwords, PII, or raw log messages are embedded in URLs.
- [ ] Unauthorized users receive proper denied states.
- [ ] No data is distinguished from permission denied and datasource errors.
- [ ] Links are tested with both privileged and restricted accounts.
- [ ] Explore URLs are generated via version-compatible UI mechanisms.
- [ ] Dashboards are saved and re-opened to verify the entire signal handoff.

## 27. Key Takeaways

Switching signals in Grafana is only helpful when operators preserve **accurate context**: time range, service, environment, region, trace ID, and required datasources. Use `from`/`to` to keep incident windows, `var-<name>` to pass dashboard variables, data links to pivot from specific series/fields, derived fields to open traces from logs, trace-to-logs to return to log context, and exemplars to investigate metric observations.

**Access permissions are an independent layer from links.** Users must be authenticated and authorized across dashboards, data sources, organizations/tenants, and backends. Variables, Trace IDs, or URLs do not grant permissions; never embed secrets in URLs and never let clients pick tenants arbitrarily. Test success paths, No data, wrong tenants, and missing permissions. When time ranges and authorization align, the metrics → logs → traces path becomes a seamless, repeatable, and secure investigation workflow.
