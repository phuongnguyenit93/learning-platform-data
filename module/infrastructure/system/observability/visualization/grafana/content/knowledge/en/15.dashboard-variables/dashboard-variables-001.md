# How Variables Help One Dashboard Serve Multiple Services or Environments

## 1. Objectives and Context

In the **Dashboard Variables** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, engineers use Grafana to query metrics from Prometheus, logs from Loki, and traces from Tempo or compatible sources. A system may have dozens of microservices, three environments (`dev`, `staging`, `prod`), and multiple clusters. If each service–environment combination required a duplicate dashboard, administrators could easily forget to update a panel, threshold, data link, or query in one of the copies.

**Dashboard variables** (*template variables*) are selectable parameters at the top of a dashboard. Instead of creating `Checkout Production`, `Checkout Staging`, `Payments Production`, and so on, a team can maintain **one** `Service Health` dashboard with two dropdowns: `Environment` and `Service`. When the selection changes, Grafana **interpolates the variable values into queries and configurations that reference those variables**, then re-runs the panels under the new context.

After this lesson, learners can:

1. Explain the difference between a **variable definition**, the **current selection**, and a **panel query** using the variable.
2. Choose the right variable type: **Query**, **Custom**, **Data source**, **Constant**, **Text box**, **Interval**; and recognize **Ad hoc filters** where supported by the source.
3. Create two dependent **environment → service** variables so the service list changes with the environment.
4. Interpolate variables in **PromQL**, **LogQL**, and SQL; distinguish single value, multi-value, and **Include All**.
5. Design a single dashboard that displays traffic, HTTP 5xx, p95 latency, logs, and links to traces under the same selection.
6. Understand **refresh**, default values, data source variables, panel repeat, URL parameters, and query cost.
7. Distinguish **data filtering inside a dashboard** from **data authorization in Grafana/backend**.
8. Diagnose cases where changing a dropdown still causes a panel to show the wrong data or `No data`.

> The metric names, labels, services, and data sources in this lesson are **illustrative**. They only return results if your Grafana environment is connected to the data sources and has matching data. UI configuration and supported features depend on the Grafana and plugin versions.

## 2. Turning 24 Duplicate Dashboards into One Dashboard with Selections

Suppose a team has **8 services × 3 environments = 24 combinations**. Using duplicates, every change to a p95 query or a 5xx threshold requires checking dozens of dashboards. Variables let you keep a single set of panels and pass in two parameters.

| Organization approach | Example | Benefits | Risks |
|---|---|---|---|
| One dashboard per combination | `checkout-prod`, `payments-prod` | Fewer dynamic conditions | Duplication and hard version management |
| **One dashboard using variables** | `Service Health` + `environment` + `service` | Same layout, logic, thresholds, links; easy maintenance | Requires testing labels, multi-select, and permissions |
| Shared overview and deep-dive dashboard | `Service Health` → `Checkout Troubleshooting` | Shared overview, detailed drilldown | Links must preserve context and time range |

A dashboard can use variables in multiple places:

- **PromQL/LogQL/SQL:** filter metrics, logs, and tabular data.
- **Panel title, description, legend:** show the service/environment currently being viewed.
- **Data links and dashboard links:** open another page while preserving variable values.
- **Repeat panels/rows:** generate multiple panels from the same template for the chosen selections, where appropriate.
- **Data source picker:** use a Data source variable to switch between sources of the same type.

### 2.1. Context-Switching Diagram

~~~mermaid
flowchart TD
    U[User selects Environment] --> E[Variable environment]
    E --> S[Query variable service<br/>lists only matching services]
    E --> M[Prometheus panels]
    S --> M
    E --> L[Loki panels / Explore]
    S --> L
    M --> D[Data links / Tempo traces]
    L --> D
~~~

**Limitation:** if a service has not emitted a metric yet, it might **not appear** in a Query variable derived from that metric. That does not mean the service does not exist. A variable only reflects **the data source queried for options** and how the query is configured.

## 3. Structure of a Variable: Name, Value Source, and Selection

A variable typically has:

1. **Name:** the technical identifier, such as `environment` or `service`. Panel queries reference this name via `$environment`, `$service`, or `${service}`.
2. **Label:** the human-friendly name shown to viewers, such as "Environment" and "Service".
3. **Type/Definition:** a Custom list or query that generates options; data source, text box, and other types have their own configurations.
4. **Options:** the list of selectable values, such as `prod`, `staging`.
5. **Current value:** the currently selected value, such as `prod`.
6. **Selection settings:** multi-value and Include All, if supported by the variable type.

**Panel queries do not change automatically just because you created a variable.** For example, this query:

~~~promql
sum(rate(http_requests_total{service="checkout",environment="prod"}[5m]))
~~~

remains locked to checkout/prod. To make it use the viewer's selection:

~~~promql
sum(
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Here `:regex` is a **Grafana formatter** that interpolates the selection into an appropriate regular expression. When both variables are single-select, they may match only one value; when multi-value is enabled, they can match multiple values.

**Grafana does not create `environment`/`service` labels in Prometheus.** Labels must come from instrumentation, exporters, and the metrics collection pipeline. If a source uses different label names, the expression must be updated accordingly.

## 4. Common Variable Types

| Type | Options source | Used for | Points to verify |
|---|---|---|---|
| **Query** | Queries a data source to build the list | Dynamic service, cluster, namespace, instance | Source permissions, labels, refresh, missing data |
| **Custom** | Manually entered list; can have separate text/value | Stable environments: `prod,staging,dev` | Adding a new environment requires config updates |
| **Data source** | Configured sources of a plugin type | Switching `Prometheus Prod` ↔ `Prometheus Staging` | Panels must reference the source variable; matching schema |
| **Constant** | One fixed value | Cluster name/prefix reused across queries | Not a security boundary |
| **Text box** | User-entered value | Looking up a specific instance or controlled identifier | Escaping, query cost, untrusted input |
| **Interval** | List of time durations | Choosing window/bucket `1m,5m,15m` | Avoid values smaller than an appropriate scrape interval |
| **Ad hoc filters** | Label/field filtering mechanism of supported sources | Dynamic exploration across multiple attributes | Plugin-dependent; scope behaves differently from regular Query variables |

**Selection rule:** use **Custom** for small lists with stable conventions; use **Query** when options should reflect live data; use **Data source** when switching between backends of the same type rather than just changing a label.

### 4.1. Display Text and Value Can Differ

Some Query variable mechanisms support separate display and query value fields, commonly via `__text` and `__value` when supported by the plugin. For example, the user sees "Production" while the panel query needs `prod`. Check **Preview of values**: a clean display label is not enough if the **interpolated value** does not match actual data.

### 4.2. One Shared Backend or One Backend per Environment?

**Model A:** a single Prometheus stores metrics for multiple environments with an `environment` label. Use a Query/Custom `environment` variable and filter `environment=~"..."` in all relevant panels.

**Model B:** each environment has its own data source (`Prometheus Prod`, `Prometheus Staging`). You can then use a Prometheus **Data source variable** and pick the appropriate metrics source. To switch logs as well, you need a **Loki Data source variable** or a dedicated multi-source coordination design.

Do not assume selecting `environment=prod` automatically switches Loki to the matching tenant when Prometheus/Loki/Tempo are configured as independent data sources. An incident can be misread if production metrics are correlated against staging logs.

## 5. Practice: Creating the `environment` Variable

### 5.1. Preparing Data and Permissions

You need a Grafana instance with a test dashboard and a working Prometheus data source. Suppose an actual metric has these labels:

~~~text
http_requests_total{environment="prod",service="checkout",code="200"}
http_requests_total{environment="prod",service="payments",code="503"}
http_requests_total{environment="staging",service="checkout",code="200"}
~~~

These lines are **illustrative series representations**, not data pre-created by this lesson. Use **Explore → Prometheus** to verify actual metrics and labels first.

### 5.2. Creating `environment` with a Custom Variable

1. Create a lab dashboard `Service Health — Reusable`.
2. Open **Dashboard settings → Variables → Add variable** or the equivalent section.
3. Choose **Type: Custom**; set **Name: environment**, **Label: Environment**.
4. Enter the values `prod,staging` in the format expected by your UI version.
5. Set the **default to `prod`**; keep Multi-value/Include All disabled initially for simple verification.
6. Save the variable and dashboard, and test toggling the dropdown between prod and staging.

If the environments list should update automatically from data, you can use a Query variable on the `environment` label instead of Custom.

### 5.3. Fetching `environment` from Prometheus with a Query Variable

In the Prometheus Query variable editor, choose query type **Label values** with metric `http_requests_total` and label `environment`. A **Classic query** form in supported versions looks like:

~~~text
label_values(http_requests_total, environment)
~~~

This is **Grafana Prometheus template query syntax**, **not PromQL** to paste verbatim into the Prometheus API. Verify options in Preview of values and choose an appropriate Refresh setting. If only `up` exists without an `environment` label, the illustrative query will not return the expected list.

## 6. Creating a `service` Variable Dependent on `environment`

A multi-environment dashboard should prevent selecting `service=payments` in staging if that service **only emits data in prod**. Create **chained variables**: the query generating `service` options references `environment`.

### 6.1. Query Variable Configuration

1. Add a variable with **Type: Query**, **Name: service**, **Label: Service**.
2. Select the Prometheus data source containing the labels for the target environments.
3. Choose **Label values**, use metric `http_requests_total`, and filter `environment` by the parent variable.
4. If the editor supports Classic query, an example form is:

   ~~~text
   label_values(http_requests_total{environment=~"${environment:regex}"}, service)
   ~~~

5. Choose an appropriate Refresh mode and check **Preview of values** with `environment` set to `prod` and then `staging`.
6. Save the variable. Switch environments and verify that the service dropdown updates according to real labels.

**Query meaning:** a list of `service` label values appearing on `http_requests_total` series whose `environment` matches the current variable. It **does not list services without metrics**, and does not guarantee data is still fresh if the label-values endpoint returns historical metadata.

### 6.2. Dependency Diagram

~~~mermaid
flowchart LR
    E[environment<br/>Custom or Query] --> S[service<br/>Query dependent on environment]
    E --> P[Panel filters]
    S --> P
    P --> R[Request rate / 5xx / latency]
~~~

Grafana can update the child variable when the parent changes because its query definition references the parent variable. Still, **verify on your specific version**, especially when a previously selected service becomes invalid after switching environments. Never create a **circular dependency** where the `environment` query requires `service` while `service` requires `environment`.

### 6.3. When Multiple Selection Levels Exist

A Kubernetes setup may require **environment → cluster → namespace → service → instance**. Assuming the source has all required labels:

~~~text
cluster:
label_values(http_requests_total{environment=~"${environment:regex}"}, cluster)

namespace:
label_values(http_requests_total{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, namespace)

service:
label_values(http_requests_total{environment=~"${environment:regex}",cluster=~"${cluster:regex}",namespace=~"${namespace:regex}"}, service)
~~~

These are **three separate variable queries** shown together to illustrate the dependency chain, not a single PromQL statement. Each options query can add backend cost. Only add levels needed for investigation, and do not turn high-cardinality labels like `request_id` or `user_id` into routine dropdowns.

## 7. Using Variables in Prometheus Panels

### 7.1. Traffic: Total Requests/Second for the Selection

~~~promql
sum(
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

**Explanation:**

- `http_requests_total` is a **counter**; `rate` estimates requests/second, not total requests over the whole time range.
- `$__rate_interval` is a Grafana Prometheus macro (when supported by the plugin) that picks a rate window based on scrape interval/step configuration; it is **not** a user-created environment/service variable.
- `sum(...)` aggregates all series in the selection. If two services are selected, this is the **combined req/s of both services**, not one separate value per service.

To group by service and draw multiple lines:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Keep `environment` in the grouping whenever multiple environments can be selected; using only `sum by(service)` would **merge** checkout traffic across prod and staging.

### 7.2. HTTP 5xx Error Ratio

Assuming the counter uses a `code` label:

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

This expression calculates **HTTP 5xx % for the entire selection** on a **0–100** scale. If multiple services are selected, this is the **aggregate error ratio weighted by total requests**, not the arithmetic mean of individual ratios. If the denominator is 0 or data is missing, the result may be undefined or return no meaningful number; **No data is not 0%**.

To see a separate ratio per service:

~~~promql
100 *
sum by (environment, service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    code=~"5.."
  }[5m])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

Because the label sets in numerator and denominator match, PromQL can pair them to compute each service/environment ratio. If a group has no 5xx series, it may not appear in the numerator; showing 0 for error-free groups requires a **semantically valid** zero-filling query rather than blindly turning missing data into 0.

### 7.3. p95 Latency by Service

With a **classic histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m])
  )
)
~~~

The result is the estimated p95 **in seconds** for each environment/service combination when the histogram has an `le` label and valid data. Do not average the p95 values of multiple services and call it an overall p95; if a combined quantile is needed, merge buckets appropriately before computing it.

These queries are only meaningful when metrics and labels are properly instrumented across the same population. When using multi-select or All, note the **selection** in the title/legend so viewers do not mistake an aggregate across services for a single service.

## 8. Sharing Variables Across Loki, Tempo, and SQL

### 8.1. LogQL: Different Label Names Can Still Reuse the Same Variable

Loki may use `service_name` instead of Prometheus's `service`. If logs are ingested with `environment` and `service_name`:

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"} |= "ERROR"
~~~

The query uses the same `service` variable but **matches labels according to Loki's schema**. It filters logs containing the string `ERROR`. If the source only has `job` or `app`, substitute the real label; without Loki, this query cannot produce logs.

To count error log lines over 5-minute windows by service:

~~~logql
sum by (environment, service_name) (
  count_over_time(
    {environment=~"${environment:regex}",service_name=~"${service:regex}"} |= "ERROR" [5m]
  )
)
~~~

This is the **number of log lines in 5 minutes**, not the number of failed requests. One request can emit many logs or none; do not use this metric query to replace Prometheus HTTP 5xx rate.

### 8.2. SQL: Escaping and List Formatting

With the Grafana PostgreSQL plugin and an example table `request_events` containing columns `environment`, `service`, and `observed_at`:

~~~sql
SELECT
  service,
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = ${environment:sqlstring}
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY requests DESC;
~~~

This example assumes **single-select `environment`**, **multi-select `service`**, and plugin support for the `:sqlstring` formatter. The formatter escapes/quotes values according to Grafana's rules; `service IN (...)` is appropriate for lists instead of `service='$service'` when multiple values are selected. Inspect **Generated SQL / Query inspector** before production use, especially for **All** behavior and large lists.

**Security:** avoid concatenating raw Text box input into SQL, and do not treat variables as security parameters. Table/schema/tenant permissions must be enforced on the backend. A proper formatter does not automatically make every query structure safe.

### 8.3. Tempo: Using Variables as Search Context, Not Generating Trace IDs

Tempo can search traces by Trace ID or resource/span attributes using Search/TraceQL depending on the version. `environment` and `service` can help narrow **trace search queries** when supported by the data source and when telemetry carries matching attributes.

Do not assume TraceQL uses the exact same label names and formatter syntax as PromQL. Verify actual attributes, such as `service.name` or the deployment environment attribute, in Tempo/Explore. Jumping from logs to a trace requires a **real trace ID** and correlations/links configured with the right Tempo UID, tenant, and query permissions. Dashboard variables do not create traces.

## 9. Multi-Value and Include All: Same Selection, Different Semantics

### 9.1. Selecting Multiple Services

If **Multi-value** is enabled on `service` and the user picks `checkout` and `payments`:

| Query / visualization | Result | How to label clearly |
|---|---|---|
| `sum(rate(...))` in Stat | Combined req/s of both services | "Selected services — Total RPS" |
| `sum by (service) (rate(...))` in Time series | Two separate req/s lines | Legend by service |
| `sum by (environment, service)` | Lines per environment/service | Legend environment/service |
| p95 with all buckets summed | One p95 across the combined requests | "Combined p95 for selected services" |
| p95 keeping `sum by(environment,service,le)` | Individual p95 per service | "p95 by service" |

Do not enable multi-select just because the UI allows it: **every panel must interpret the selection consistently**. A Stat labeled "Checkout p95" that computes p95 across multiple services is misleading.

### 9.2. Exact Matcher vs. Regex Matcher

With a single selection, `service="checkout"` is straightforward. With multi-value, Grafana can interpolate into a multi-choice regex. Write:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

instead of forcing an exact matcher `service="$service"` for multiple values. The `:regex` formatter is designed to escape regex characters when needed. For example, `api.v2` contains a dot; in an unescaped regex, a dot can match any character and select the wrong series. **Inspect the interpolated query** whenever labels contain dots, plus signs, or special characters.

### 9.3. Include All Is an Option, Not a Guarantee of Complete Data

The **Include All option** can expand the options returned by the variable query or use a declared **Custom all value**. In a regex context, an All value like `.*` can match many labels, but:

- It is only valid when the query uses an appropriate **regex matcher**; SQL and other backends use different syntax.
- The options list from a Query variable may miss services that do not emit that metric, or may be capped by the source or query filter.
- `.*` can also match an **empty label value**; in PromQL, matchers that match an empty string can select series missing that label entirely. Do not treat it as "all instrumented services".
- Enabling All does not grant access to all tenants; access control is always enforced by the backend/Grafana.

In a live environment, after enabling All, open **Query inspector** to check the final expression, series count, and query cost. Never copy a Custom all value of `.*` into SQL without redefining its meaning and interpolation method.

### 9.4. Performance When All Is Too Broad

Opening a dashboard with `environment=All` and `service=All` can query thousands of series and log streams, creating heavy load. Set **narrow defaults**, a sensible time range, enable All only when viewers need it, aggregate by useful labels, and limit aggressive refresh rates. With panels repeated per service, All can multiply the number of panels and queries dramatically.

## 10. Data Source Variables and Coordinating Multiple Backends

Suppose each environment has its own Prometheus, Loki, and Tempo:

~~~text
prod:    Prometheus Prod | Loki Prod | Tempo Prod
staging: Prometheus Staging | Loki Staging | Tempo Staging
~~~

Organizational options include:

1. **One shared data source** per backend type, with appropriate `environment`/tenant labels and backend-enforced query permissions.
2. **A Data source variable** for Prometheus and a separate one for Loki when each environment uses a different endpoint; verify all selections correspond to the same environment.
3. **Separate dashboards per permission/tenant boundary** generated from the same template/provisioning to avoid manual duplication when security policy prohibits shared sources.

**Do not assume** picking `environment=prod` in a Custom variable automatically switches a Data source variable from staging to prod. Two variables have no built-in mapping logic unless explicitly defined and tested. Comparing production metrics against staging logs can lead responders to the wrong conclusion about an incident.

Data source UIDs should stay stable across dashboard JSON/provisioning and links, but **a UID identifies a source**, not schema equivalence across environments. If switching sources changes metric or label names, the same query can return No data.

## 11. Refresh, Default Values, Links, and Panel Repeat

### 11.1. Query Variable Refresh

A Query variable can refresh options on dashboard load or on time range change, depending on the **Refresh** setting and plugin support. For dependent variables, Grafana can detect parent variable references in the query and update options when the parent changes.

Test three scenarios: (1) initial dashboard load, (2) switching `environment`, (3) changing the time range. **Panel refresh** and **variable options refresh** are not the same operation. Some label-values APIs return lingering historical metadata, so deleted services may still show up in the list.

### 11.2. Good Defaults Prevent Expensive Dashboards

Choosing `environment=prod` or `staging` as the default depends on viewer goals and permissions, but **make the scope explicit**. Pick one service that has data for testing rather than defaulting to All across production. When an old selection becomes invalid after a deploy, check the current selection and handle empty lists transparently.

### 11.3. Passing Variables via URL

Grafana typically accepts URL parameters formatted as **`var-<name>=<value>`**. Example structure:

~~~text
/d/<dashboard-uid>/<dashboard-slug>?var-environment=prod&var-service=checkout
~~~

When opening the link, the dashboard can apply those values if the variable and permissions allow. For data links between dashboards, carry over the **time range** (e.g. `from`/`to`) and service/environment variables using the mechanism supported by your version. Built-in variables `${__from}` and `${__to}` in Grafana can carry the time range (epoch milliseconds by default when used in numeric form).

**Note:** the query string is no place for tokens, passwords, or personal data. Users can edit `var-environment` in the URL, so **URL variables are not a security control**.

### 11.4. Panel Repeat vs. Multi-Service Queries

| Need | Typically sensible design |
|---|---|
| One chart comparing 5 services | Multi-select and `sum by (service)` |
| One Stat totaling the entire selection | Multi-select and `sum(...)`, clearly titled as total |
| Each service needs an identical group of panels | **Repeat panels/rows** if supported by version |
| Comparing 30 services in a table | Table or Bar gauge, not necessarily 30 repeated Stats |

Repeat creates display instances of the same panel based on the variable selection—it does **not** create 30 separate dashboard files. However, panel and query counts can grow quickly with All; benchmark performance before production rollout.

### 11.5. Variables with Dashboard JSON/Provisioning

Variable definitions typically live under the **templating** section of dashboard JSON. Renaming `service` to `application` can break queries, titles, and `var-service=...` URLs. Keep variable names stable or update **every** reference; test legacy URLs and provisioned templates across environments.

## 12. Variables Are Not an Authorization Boundary

Showing only `staging` in a dropdown **does not** mean users cannot read `prod` if their backend credentials allow production queries. Hiding a variable, filtering option lists, or setting defaults **is not** access control.

Proper controls depend on your architecture:

- **Grafana RBAC**, dashboard/folder permissions, and **data source permissions** where supported by your edition/version.
- Authorization enforced directly at the **Prometheus-compatible backend, Loki/Tempo tenant, SQL database**, credentials, and network layer.
- Never include sensitive labels, logs, or URLs in dashboards accessible to unauthorized users.
- Test the same queries as a **Viewer** or actual target role, not only as Admin.

**Text box variables** allow free-form input, so pay special attention to regex escaping, SQL quoting, and query cost. Never grant broad query credentials and expect a dropdown variable to restrict access. An `environment` variable helps select the right dataset; **it does not decide who is allowed to view that dataset**.

## 13. Diagnosing When Variables Do Not Work

### 13.1. Inspection Workflow

~~~mermaid
flowchart TD
    A[Change environment/service] --> B{Dropdown options correct?}
    B -->|No| C[Check variable query,<br/>data source, labels, refresh]
    B -->|Yes| D{Does panel data update?}
    D -->|No| E[Check query variable references]
    D -->|Yes, but No data| F[Check matcher, formatter,<br/>All, time range, ingestion]
    C --> G[Inspect interpolated query]
    E --> G
    F --> G
    G --> H[Compare in Explore, check UID & backend permissions]
    H --> I[Verify metrics/logs/traces in same context]
~~~

Steps:

1. Check the **current values** of `environment` and `service`.
2. In the variable editor, check **Preview of values** and verify whether `service`'s query definition references `environment`.
3. Open the panel query editor: is there still a hardcoded `environment="prod"` filter? Is there a typo like `$services` instead of `$service`?
4. Open **Query inspector** (or equivalent Inspect feature) to inspect the **post-interpolation** expression, data source, time range, and errors.
5. Run the concrete query without variables in **Explore**, using the exact same environment/service/time range.
6. Check multi/All handling, regex escaping, and label differences like `service` vs. `service_name`.
7. If Prometheus has data while Loki does not, verify the ingestion pipeline, data source UID, tenant, and timestamps before blaming the application.

### 13.2. Common Errors Table

| Symptom | Possible cause | Fix |
|---|---|---|
| Changing `environment` leaves panel unchanged | Query still has hardcoded value without variable | Interpolate variable into the right label matcher |
| Selecting staging still shows prod services | `service` variable does not depend on `environment` or did not refresh | Check dependent query and Preview |
| Multi-select produces No data | Query uses exact matcher or wrong quoting | Use `=~"${service:regex}"` and inspect actual query |
| All is very slow | Regex matches too many series/log streams or too many panels | Narrow defaults, time range, query aggregation |
| Prod and staging series merged together | `sum by(service)` dropped the `environment` label | Keep `sum by(environment,service)` |
| Stat summing two services is titled "Checkout" | Panel title does not reflect selection | Update title/description or split series |
| Abnormal HTTP 5xx % on multi-select | Numerator/denominator scope mismatch or wrong % unit | Compare selectors, group labels, ratio math |
| Logs empty while metrics exist | Loki uses `service_name` or a different backend | Check actual labels, source UID, and tenant |
| Old URL fails to select service | Variable name changed or old option invalid | Check `var-service`, defaults, and links |
| Service missing from dropdown | Metric used by variable query is not ingested | Choose an appropriate metric or discovery source |
| Dropdown includes deleted service | Label values from historical data or cache | Review refresh and options query window |
| Viewer sees different results from Admin | Different data source/backend/tenant permissions | Check RBAC and actual credentials |
| SQL query fails when 2 values selected | Missing `IN`/proper formatter | Inspect Generated SQL, use `:sqlstring` if supported |
| Tempo link opens staging while viewing prod | Data source variable out of sync | Verify UID, link target, and trace context |

**Do not equate No data with 0.** A service that emitted no metrics in the last 5 minutes is different from a service with a valid metric at 0 req/s. If a variable query returns no options, inspect scope and ingestion rather than filling in `All` to mask the failure.

## 14. Integrated Lab: One Dashboard for Multiple Services and Environments

### 14.1. Objective

Build a `Service Health — Variables Lab` dashboard featuring:

- **Environment** dropdown: `prod`, `staging`.
- **Service** dropdown: Query variable dependent on Environment; multi-value enabled.
- **Request rate by service** Time series.
- **HTTP 5xx % by service** Time series.
- **p95 latency** Time series if a histogram exists.
- Logs panel or **Explore Loki** link if data exists; path to **Tempo** if trace IDs exist.

### 14.2. Build Steps

1. In Explore, confirm Prometheus has the expected metrics and labels; check Loki/Tempo if used.
2. Create Custom variable `environment` and Query variable `service` per Sections 5–6.
3. Switch environments to verify the service list updates.
4. Build panels using the queries in Section 7, using **group by (environment, service)** to separate series on multi-select.
5. Configure legends showing both labels and units (`req/s`, `Percent (0–100)`, `seconds`) per query.
6. If Loki is available, use the LogQL from Section 8 with matching time range; if logs are missing, let it show No data rather than swapping sources.
7. Add data links/drilldowns and verify they carry over service/environment/time range when opened.
8. Save the dashboard; reload and test under a Viewer role.

### 14.3. Mandatory Test Matrix

| Current selection | Result to verify |
|---|---|
| `prod` + `checkout` | Panels/queries scoped to checkout production |
| `prod` + `payments` | No checkout filter left behind; service label updates |
| `staging` + `checkout` | Actual query and options switch to staging |
| `staging` + `payments` (if no data) | No data / no option; never silently falls back to production |
| `prod` + `checkout, payments` | Both services grouped separately; any selection total clearly labeled |
| Reload or URL with `var-service=checkout` | Selection stays valid and links work properly |

When production and staging have separate data sources, add a verification step confirming **Prometheus, Loki, and Tempo point to the same environment**. Open Query inspector to check the expression, UID, series count, and time range. Never use assumed figures to diagnose an incident.

### 14.4. Recording Results

A reproducible test log can follow this format:

~~~text
Dashboard: Service Health — Variables Lab
Environment: prod
Service selection: checkout, payments
Time range (UTC): 2026-12-08T03:00:00Z to 2026-12-08T03:30:00Z
Prometheus data source: actual name/UID used
Loki/Tempo data sources: actual name/UID if present
PromQL: interpolated query verified via Query inspector
Results: series count, units, presence/absence of No data, tested links
~~~

This is a **recording template**, not real lab output. When filing tickets, strip internal URLs, credentials, sensitive logs, and restricted trace IDs.

## 15. Self-Check Exercises

### Exercise A — Dropdown Created, Panel Unchanged

A panel uses:

~~~promql
sum(rate(http_requests_total{environment="prod"}[5m]))
~~~

The dashboard already has an `environment` variable. Why does choosing staging still show prod data? Write the fix.

**Sample answer:** the query still hardcodes the environment; use `environment=~"${environment:regex}"` in the matcher (after confirming the data's label name) and check the interpolated expression.

### Exercise B — Why Are Chained Variables Needed?

`payments` only exists in prod; `checkout` exists in both prod and staging. A viewer has prod/payments selected, then switches `environment` to staging.

**Question:** if `service` options do not refresh, what can happen?

**Sample answer:** the query may return No data because `payments` does not exist in staging, or the viewer may misread the selection. The `service` variable must depend on `environment` and handle stale invalid selections.

### Exercise C — Two Services and Aggregation

A Stat panel uses `sum(rate(...))` with `service=checkout,payments`. It displays 250 req/s. Does each service handle 250 req/s?

**Answer:** no. That is the total for the selection (assuming no double counting). Use `sum by (service)` in a Time series or table to see each service individually.

### Exercise D — Why Is `All` Not Authorization?

A Viewer only sees `staging` in the dropdown, yet the same data source credentials allow querying production. Does hiding `prod` from the dropdown satisfy tenant isolation?

**Answer:** no. Variables are UI controls; authorization and isolation must be enforced at the backend/Grafana layer and tested with an actual Viewer account.

### Exercise E — Prometheus and Loki Use Different Label Names

Metrics use `service`, while log streams use `service_name`. Must you create two separate dropdowns?

**Sample answer:** no. You can share the `service` variable's values with **each backend's respective matcher**, provided the values align.

### Exercise F — SQL Multi-Value Error

An author wrote `WHERE service = '$service'`, but `service` allows selecting three values. What goes wrong?

**Sample answer:** multiple values cannot be compared with a single-string equality check. For PostgreSQL, use `IN (${service:sqlstring})` if supported by the plugin; check the interpolated query, All behavior, and permissions.

### Exercise G — Time Range vs. Rate Window

The dashboard range is **Last 6 hours**, while PromQL uses `rate(...[5m])`. Explain the role of each duration and why Stat's Last calculation is not total requests over 6 hours.

**Sample answer:** 6 hours is the dashboard viewing window; 5 minutes is the rate calculation window at each evaluation step. Last picks the final data point of the rate result rather than summing all requests over 6 hours.

### Exercise H — Renaming a Long-Used Variable

An admin renames `service` to `application`, but an existing link still passes `var-service=checkout`. Predict the issue.

**Sample answer:** old queries and links may fail to select the right value or break; update all references consistently or keep variable names stable.

### Completion Checklist

- [ ] Created an `environment` variable and an environment-dependent `service` Query variable.
- [ ] Distinguished variable definition and selected value from queries referencing the variable.
- [ ] Configured correct PromQL/LogQL matchers and formatters for single/multi/All.
- [ ] Distinguished a multi-service total Stat from a grouped Time series.
- [ ] Selected a Data source variable when environment backends are separate.
- [ ] Verified actual Prometheus/Loki labels instead of assuming identical names.
- [ ] Understood refresh, defaults, URL variables, and panel repeat trade-offs.
- [ ] Never used variables or URLs as an authorization mechanism.
- [ ] Diagnosed No data using Preview, Explore, and Query inspector.
- [ ] Tested multiple environment/service combinations before publishing the dashboard.

## 16. Official References

- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Loki template variables](https://grafana.com/docs/grafana/latest/datasources/loki/template-variables/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

**Takeaway:** variables enable **one dashboard to serve multiple services and environments** by interpolating parameters into queries, titles, and links. Good design requires **consistent data labels**, sound variable dependencies, accurate multi/All syntax, proper data source management, and clear labeling of each number's scope. Variables do not generate telemetry and **are not an authorization mechanism**: every incident conclusion must be verified through Explore, metrics, logs, and traces in the right environment.
