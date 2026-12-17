# Leveraging Variables to Reduce Dashboards That Only Differ by Service or Environment

## Learning Objectives

After this lesson, learners can:

- Identify duplicate dashboards that only differ by `service`, `environment`, `cluster`, `namespace`, or `instance`; distinguish them from dashboards that genuinely differ in purpose, SLIs, or access permissions.
- Explain how Grafana **dashboard variables** extract varying values out of PromQL, LogQL, TraceQL, panel titles, and data links to reuse the same design.
- Select Query, Custom, Constant, Text box, Data source, Interval, and Ad hoc filters variables appropriately; understand the query cost of dynamic variables.
- Configure chained variables following `environment → cluster → namespace → service → instance`, with sensible defaults, refresh policies, and No data handling.
- Use single-value, Multi-value, Include All, regex interpolation, and `$__rate_interval` accurately in Grafana; know when to use `=` vs. `=~`.
- Write HTTP RED overview PromQL panels and Loki LogQL panels sharing the same variables without confusing log entries with requests or performing invalid p95 averaging.
- Design links preserving `service`, `environment`, and time range; consider data source variables, query backends, URLs, and Grafana provisioning.
- Control performance, label cardinality, repeated panel counts, and query scope when multiple values are selected.
- Distinguish UI filtering from access control: a variable cannot replace RBAC, tenant isolation, or data source permissions.
- Consolidate legacy dashboards through inventory, metric reconciliation, multi-environment testing, runbook updates, and reversible rollout.

## 1. The Problem: One Copy per Service

Suppose an SRE team operates **12 microservices across 3 environments**: development, staging, and production. They have a “Service Overview” dashboard containing request rate, error rate, p95 latency, CPU, memory, and error logs. Copying it for every service/environment pair forces the team to maintain **36 nearly identical dashboards**.

A single fix to the error-rate formula must be applied in 36 places. Some copies may still use old histograms, some keep wrong-environment Loki links, and some still show a renamed service's name in panel titles. The more copies exist, the harder it becomes to review and prove data consistency.

**Core idea:** most panels and measurement semantics stay identical; only selectors need to change. Replace 36 fixed URLs with **one shared dashboard per workload family**, where viewers choose environment, service, and instance.

~~~mermaid
flowchart LR
    A["12 services × 3 environments"] --> B["36 dashboard copies"]
    B --> C["Inventory queries, units, links, permissions"]
    C --> D["Choose canonical template"]
    D --> E["Environment / Service / Instance variables"]
    E --> F["One dashboard per workload family"]
    F --> G["Checkout / production"]
    F --> H["Payment / staging"]
    F --> I["Inventory / production"]
~~~

### 1.1. Do Not Aim to Cram Every System into One Dashboard

REST APIs, Kafka consumers, JVM runtimes, and PostgreSQL have **distinct characteristic signals**. Nothing is gained by forcing them into one dashboard with dozens of No data panels. Use one **dashboard template per workload type**, then parameterize instances, services, or environments of that same type.

### 1.2. Reuse Means Reducing Maintenance Points

Even when production and staging must use separate Grafana instances for permissions, the team can still reuse the same **JSON dashboard definition** via provisioning. Not every environment needs to share a single URL.

## 2. Distinguishing Invariant Parts from Variable Parts

Before creating variables, compare two dashboards slated for consolidation.

| Attribute | Usually Invariant | Usually Parameterizable |
| --- | --- | --- |
| Operational question | “Is the error rate rising?” | Service being viewed |
| Panel type | Time series, Table, Stat | Instance/route |
| Query logic | 5xx numerator / total requests | Filter labels |
| Units | `requests/s`, `%`, `seconds`, `bytes` | Specific values |
| Scales and SLOs | Measurement meaning, thresholds if same SLO | SLO if each service has distinct targets |
| Data source type | Prometheus, Loki, Tempo | Data source UID when backends are compatible |
| Layout | RED, USE, logs/traces groups | Service name in titles |
| Links | Navigation to logs/traces | Service/environment/time range |
| Permissions | View and backend query rights | Must not be simulated with variables |

Original queries of two dashboards:

~~~promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
~~~

~~~promql
sum(rate(http_requests_total{service="payment",environment="staging"}[5m]))
~~~

If metrics and labels share the same semantics, both can be replaced by:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
~~~

This is an illustrative metric schema. Replacing literals cannot fix a case where `checkout` emits `http_requests_total` while `payment` emits a counter with an entirely different definition.

## 3. The Variable Concept in Grafana

A **dashboard variable** is a value or list of values selected from the UI or fetched from a data source. The same variable can appear in:

- Query selectors (Prometheus, Loki, Tempo).
- Panel titles, descriptions, legends where supported by the visualization.
- Dashboard links and data links.
- Query or data source selection.
- Repeated rows/panels.

Example filter bar:

~~~text
Environment: production
Cluster:     prod-ap-southeast
Namespace:   commerce
Service:     checkout
Instance:    All
Time range:  Last 1 hour
~~~

Changing `Service` to `payment` causes every **properly parameterized** panel to query `payment`—no layout duplication needed.

### 3.1. Variables Are Interpolation Mechanisms, Not Data Transformations

Variables do not convert metrics, fix data source permissions, or verify that one service shares the same SLI as another. You still must use accurate queries and confirm that labels exist.

### 3.2. Consistent Naming

Prefer predictable names: `environment`, `cluster`, `namespace`, `service`, `instance`, `route`, `ds_prom`. Never use `app` on dashboard A and `svc` on dashboard B for the same concept without a solid reason.

## 4. Which Variable Types to Choose

| Type | Value Source | Example |
| --- | --- | --- |
| **Query** | From data source | Active services/instances with metrics |
| **Custom** | Declared list | `development, staging, production` |
| **Constant** | One fixed value | Shared system label or fixed namespace |
| **Text box** | User input | Free-text filter string when needed |
| **Data source** | Compatible connections by plugin type | Prometheus production/staging |
| **Interval** | List of time intervals | `1m, 5m, 15m` |
| **Ad hoc filters** | Label filter conditions if plugin supports | Extra `team`, `region` filters |

Some types exist only in supporting Grafana versions/plugins. Choose based on **meaning and access policy**, not merely because the UI offers the option.

### 4.1. Query Variable

Suitable when service/pod lists change across deployments. Grafana can query label values from Prometheus to populate dropdowns. Cost: a metadata query must execute and can return too many values if unconstrained.

### 4.2. Custom Variable

Suitable for small, governed, rarely changing sets—such as `production,staging,development`. When a new environment is added, update the configuration so a valid environment is not missing from the dropdown.

### 4.3. Constant and Text Box

Constant is helpful for a single shared value on a dashboard, yet **does not lock down permissions**. Text box offers flexible filtering; however, it is prone to typos, requires context-appropriate escaping, and must never carry secrets/PII into URLs.

### 4.4. Data Source Variable

Selects among Prometheus data sources when all related panels can share a unified schema. For Loki/Tempo, create separate data source variables or use fixed source configs; do not pretend every backend shares one query language through a single variable.

## 5. Designing Dependency Chains Between Variables

For Kubernetes applications:

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance or pod"]
    S --> R["route, if present"]
~~~

These are **chained variables**. Downstream variables depend on values selected upstream. Opening `production` should show only production clusters; picking a cluster/namespace narrows services; picking a service narrows instances.

### 5.1. Do Not Build Overly Long Chains

An operations dashboard inside a fixed namespace may need only `environment → service → instance`. Every added variable adds user clicks and metadata list queries.

### 5.2. Variable Ordering Helps Prevent Scope Mistakes

If the instance dropdown mixes staging and production pods, an on-call responder can pick the wrong pod and hit No data. Chained variables reduce such mistakes, though they do not replace data source/tenant checks.

### 5.3. Check Default Values

Do not pin a randomly generated pod name as a long-term default; after a rollout that pod disappears. Consider `All` instances within the selected service or a dynamically computed value.

## 6. Configuring the `environment` Variable

For environments with three stable values, create a **Custom** variable:

~~~text
Name:    environment
Label:   Environment
Type:    Custom
Values:  production,staging,development
Default: per team policy
~~~

General workflow:

1. Open the dashboard to standardize, go to **Settings/Variables** or your version's variable manager.
2. Select Add variable.
3. Fill Name/Label, choose Type.
4. Declare the list or Query.
5. Configure appropriate Sort, Refresh, Multi-value, and Include All options.
6. Save and confirm the dropdown renders on the dashboard.

If environments change frequently, use a Query variable fetching label values from a metric with reliable coverage.

### 6.1. Is the Environment List Accurate?

A Query variable only lists labels present in the queried data window. If an environment has not emitted the metric yet, it may not appear. Pick a representative source metric and check for No data.

## 7. Creating a `service` Variable Dependent on `environment`

For Prometheus data sources, Grafana provides a **Label values** query type. You can select metrics and labels via the query editor. In **Classic query** mode, for example:

~~~text
label_values(http_requests_total{environment=~"${environment:regex}"}, service)
~~~

**Important distinction:** `label_values(...)` here is a **Grafana Prometheus variable editor** helper syntax, **not a PromQL function** usable in panel queries or the Prometheus expression browser.

### 7.1. List Depends on Environment Value

Switching `environment=production` to `staging` must refresh the `service` list. Pick the appropriate Refresh trigger and verify downstream variables recalculate when upstream variables change.

### 7.2. Choosing a Metric for Service Discovery

If only HTTP services emit `http_requests_total`, a Kafka consumer will not show up. You can use `up` or an inventory metric with shared labels if it covers the target workloads.

### 7.3. Sorting and Filtering the List

If there are hundreds of services, use Label values with accurate `environment`/`namespace` selectors; filter at the backend first before applying UI Regex filters. Avoid showing every team's services in one dropdown.

## 8. Creating an `instance` Variable Dependent on `service`

Grafana Prometheus Classic query example:

~~~text
label_values(up{environment=~"${environment:regex}",service=~"${service:regex}"}, instance)
~~~

This schema assumes `up` has `environment`/`service`/`instance` labels; real systems might only have `job` or `app`. Inspect scrape target labels before applying.

### 8.1. `instance` Differs from `pod`

`instance` usually denotes a scrape target, e.g., `IP:port`. `pod` is the Kubernetes workload name; one pod can expose multiple scrape endpoints. Do not merge both into a single variable if they serve different purposes.

### 8.2. Avoiding Empty Dropdowns

When no instances appear:

- Check selected `environment`/`service` values.
- Check label names and casing.
- Inspect the Query variable after interpolation.
- Check whether targets/`up` metrics exist.
- Check data source/tenant permissions.

Never silently drop the `environment` filter just to “get data”, as that can open the wrong scope.

## 9. Multi-Value: From One Value to Multiple Selections

For single-value, an exact matcher works:

~~~promql
http_requests_total{
  service="$service",
  environment="$environment"
}
~~~

When a variable allows multiple selections, a Prometheus regex label matcher is appropriate:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

### 9.1. Why Is a Formatter Needed?

`:regex` formats and escapes selections as a regular expression. If a service name contains a dot (e.g., `payment.v2`), an unescaped raw regex could accidentally match other names.

### 9.2. Multi-Value Does Not Make Every Addition Valid

When selecting `checkout` and `payment`, `sum by (service)` yields two separate series; that differs from `sum(...)` producing one total. Summing request rates across two hops can double-count end-to-end requests; sum only when measurement models and semantics allow.

## 10. Include All: Useful, Yet Needs Limits

Grafana supports an Include All option. With custom All value `.*`, a regex matcher can expand to all valid values within the backend scope.

~~~promql
http_requests_total{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

### 10.1. `All` Can Be Very Expensive

- Prometheus returns thousands of series.
- Loki queries match many streams.
- Repeating panels spawn hundreds of panels.
- Tempo searches easily hit limits.
- Crowded legends make signals unreadable.

Enable `All` only when useful and tested at the widest scope. Keep `environment`/`cluster`/`namespace` constrained; use top-k or drilldowns to display large lists.

### 10.2. Include All Does Not Grant Tenant Permissions

Do not treat the absence of `production` in a dropdown as a security barrier. Users can alter URL query parameters; permissions must reside at Grafana/data source/backend layers.

### 10.3. Do Not Enter All Values Carelessly

Custom All `.*` means “all values” only inside a regex matcher; with an exact matcher it evaluates as the literal string `.*`. Check query previews to verify output.

## 11. Shared PromQL: Request Rate

Assumed metrics/labels:

~~~text
http_requests_total{
  environment,
  service,
  instance,
  route,
  status_code
}
~~~

Query by service:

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

`$__rate_interval` is a built-in Grafana Prometheus interval for `rate`/`increase` tailored to scrape/resolution settings. It can change when viewers adjust the time range or query options; do not assume it is always 5 minutes.

### 11.1. By Instance

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval]
  )
)
~~~

Per-instance breakdowns help spot outliers; however, `All` instances can produce many series. Consider separating a service overview panel from an instance detail panel.

### 11.2. By Route

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Use only a `route` label with controlled cardinality. Never turn paths containing dynamic IDs into per-request labels.

## 12. Shared PromQL: HTTP Error Ratio

Example error rate `%` by service:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Numerator and denominator must share the exact same service/environment/window scope. If a service emits no `5xx` series when errors equal zero, check No data/zero semantics. When the denominator is tiny, error rates can fluctuate wildly.

### 12.1. Do Not Add Percentages Across Services

Checkout at 5% and payment at 10% do not equal a combined 15%. For a combined ratio, define a unified population and divide **total errors by total requests**—never sum or take an unweighted average of percentages.

### 12.2. A Single Request Traversing Multiple Services

If one request flows from gateway through checkout to payment, each service increments its own hop request counter. Adding those counters to infer “affected users” or total end-to-end traffic can double-count.

## 13. Shared PromQL: p95 Latency

With a classic Prometheus histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Panel title should say `p95 HTTP latency — $service / $environment`, with units in `seconds` or properly converted `milliseconds`. The `_bucket` metric and `le` label must exist; native histograms or summaries require different syntax.

### 13.1. Do Not Compute p95 by Averaging p95s

To get a combined p95 across instances, aggregate histogram buckets across the right population. Never average individual pod or service p95s.

### 13.2. `All` Changes Display Meaning

If `service=All` and the query keeps `by (service, le)`, the dashboard shows **p95 per service**, not a fleet-wide combined p95. Set legends and titles clearly; do not mislabel it “Fleet p95”.

## 14. Reusing Variables in Loki

Label names may differ between Prometheus and Loki:

| Semantics | Prometheus | Loki |
| --- | --- | --- |
| Service | `service` | `service_name` |
| Environment | `environment` | `environment` |
| Namespace | `namespace` | `k8s_namespace_name` |
| Pod | `pod` | `k8s_pod_name` |

If service name values match, one dashboard variable `service` can serve both Prometheus and Loki:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
~~~

### 14.1. Filtering JSON Error Logs

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  | json
  | level="ERROR"
~~~

Use the JSON parser only if actual log format matches. For plain-text logs:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  |= "ERROR"
~~~

### 14.2. Log Entry Count

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}",environment=~"${environment:regex}"}
      |= "ERROR" [5m]
  )
)
~~~

This is the count of **log entries** in a 5-minute window, not failed HTTP requests. One request can emit multiple log entries; duplicate ingestion can alter counts.

### 14.3. Loki Query Variables Are Not Prometheus Query Variables

The Loki data source supports fetching label names/values for template variables; query UI and syntax depend on plugin/version. Reuse a shared `service` variable when value mappings match, but do not copy Prometheus `label_values` syntax into Loki without checking.

## 15. Reusing Variables with Tempo/TraceQL

When Tempo has a `service.name` resource attribute matching service naming:

~~~traceql
{ resource.service.name =~ "${service:regex}" && status = error }
~~~

Finding slow spans:

~~~traceql
{ resource.service.name =~ "${service:regex}" && duration > 500ms }
~~~

Queries and variable interpolation must be verified in your running Grafana/Tempo version. Environment attributes in traces may follow different semantic conventions than Prometheus labels; inspect span details before adding environment filters.

### 15.1. Do Not Turn Trace ID into a Prometheus Label

Trace ID has near-per-request cardinality, unsuitable as an HTTP counter label. Use Tempo, Loki fields/structured metadata, or exemplars if the pipeline supports them.

### 15.2. One Dropdown Does Not Guarantee Equal Coverage Across Three Signals

Metrics, logs, and traces can have independent sampling, retention, ingestion delay, and permissions. When metrics have data yet logs/traces show No data, check pipelines and mappings; do not conclude no errors occurred.

## 16. Data Source Variables: When Environments Have Separate Backends

An organization may run:

~~~text
Prometheus-production
Prometheus-staging
Loki-production
Loki-staging
Tempo-production
Tempo-staging
~~~

To reuse the same query panels, you can create **Data source variables**:

~~~text
ds_prom  → Prometheus-compatible data sources
ds_loki  → Loki-compatible data sources
ds_tempo → Tempo-compatible data sources
~~~

In the panel/query editor, pick the matching data source variable if supported by the panel type and data source plugin.

### 16.1. Data Source Variables Differ from Environment Filters

`environment` is typically a **data label**. `ds_prom` selects the **connection/backend**. The two do not automatically stay in sync.

For instance, selecting:

~~~text
environment = production
ds_prom     = Prometheus-staging
~~~

can return No data or out-of-scope data. Do not assume changing the `environment` variable automatically switches the data source by matching name.

### 16.2. Choosing an Architecture

| Architecture | Advantage | Caveat |
| --- | --- | --- |
| One multi-env Prometheus, filter `environment` | Fewer variables, clear queries | Must ensure tenant/permission controls |
| Separate Prometheus per env, Data source variable | Reuses panel logic | Environment/backend mapping must be tested |
| Dashboard template deployed separately to each Grafana instance | Easier environment isolation | Multiple deployments from one source definition |
| Dashboards split by workload/tenant type | Clear schema and permissions | Avoid over-merging |

### 16.3. Rule for Production

If production has different access permissions from staging, **do not** use a dropdown as a protective layer. You can reuse a single JSON template, yet deploy it separately across RBAC, folder, org, or instance boundaries.

## 17. Using Variables in Titles, Descriptions, and Legends

A shared dashboard must still tell on-call responders **what they are looking at**.

### 17.1. Dynamic Titles

Examples:

~~~text
Request rate — $service / $environment
HTTP 5xx rate — $service / $environment
p95 latency — $service / $environment
JVM heap — $service / $instance
~~~

Exact syntax depends on where Grafana allows template interpolation; check previews. If `service=All`, the title should indicate multiple services or add a note in the description.

### 17.2. Legends Must Preserve Labels

For Prometheus:

~~~text
{{service}} / {{instance}}
{{service}} / {{route}} / {{status_code}}
~~~

Label formatting depends on the query editor. If `sum by (service)` drops `route`, the legend cannot recover the dropped `route`.

### 17.3. Do Not Change Semantics When Editing Titles

If a query returns log entries/5m, the title must say log entries—do not call it failed HTTP requests. If a Prometheus query returns seconds, choose unit `seconds` or intentionally convert to `milliseconds`.

## 18. Repeated Rows and Repeated Panels

Grafana can repeat rows or panels over a multi-value variable. For example, selecting three services:

~~~text
Service: checkout, payment, inventory

[Checkout — Request rate]
[Payment — Request rate]
[Inventory — Request rate]
~~~

### 18.1. When Repeats Improve Readability

- Comparing a small number of services/instances with **identical units and Y scales**.
- One single panel has too many series and an unreadable legend.
- Giving each instance the same memory/CPU/GC layout.

### 18.2. When Repeats Are Inappropriate

- Selecting `All` out of hundreds of services spawns hundreds of panels.
- Each panel runs multiple expensive PromQL/LogQL queries.
- The goal is simply ranking services with the highest errors.
- Viewers need an overview trend rather than 100 scrolled sections.

Replace with a capped multi-series chart, a top-k Table, or a per-service drilldown dashboard.

### 18.3. Repeated Panels Do Not Mean Valid Aggregation

Selecting Multi-value and repeat shows multiple results, yet does not validate summing error rates across services. Avoid stacking ratios, percentiles, or heap/GC averages that cannot be meaningfully summed.

## 19. Dashboard Links, Data Links, and URL Parameters

Grafana dashboard URLs accept variable values via `var-<variable-name>` parameters and time ranges via `from`, `to`.

A conceptual link:

~~~text
/d/service-overview/service-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

UID/slug must belong to a real dashboard; `from=now-1h` and `to=now` are relative time ranges. When sharing a past incident, prefer absolute ranges when exact reproducibility is needed.

### 19.1. Data Links from Tables

If a Table has `service` and `environment` columns:

~~~text
/d/service-overview/service-overview?var-service=${__data.fields["service"]}&var-environment=${__data.fields["environment"]}&${__url_time_range}
~~~

Macros like `__data.fields[...]` depend on the data frame and visualization context. Use the **variable picker** in the data link editor to select accurately and inspect the URL preview across two different rows.

### 19.2. Preserving Variable Values Across Dashboards

In the Dashboard link editor, if supported by your version, enable preserving **current template variable values** and **current time range**. When building manual URLs, pass only variables that actually exist on the target dashboard.

### 19.3. Sharing a Contextual View

Sequence:

1. Select `environment`, `service`, and `instance`.
2. Set the absolute time range of the incident.
3. Use Share/Copy link.
4. Test opening as a Viewer or in another authorized session.
5. Verify right data source, selectors, time range, and URL encoding.

### 19.4. Do Not Put Secrets in URLs

Never pass API tokens, credentials, customer emails, session IDs, or sensitive payloads. URLs may be logged in browser histories, proxy logs, or chat tools.

## 20. Choosing One Template or Multiple Templates?

This is an architectural decision, not merely a UI preference.

### 20.1. Consolidate When:

- Services share the same SLIs and compatible metric schemas.
- Panel logic, units, and histogram boundaries align.
- Variables only change resource scope, not measurement definitions.
- Access permissions allow sharing the view safely.

### 20.2. Do Not Consolidate If:

- A consumer needs queue lag/backlog while an API needs request latency.
- Production has a different tenant/security model.
- One group uses summary quantiles while another uses histograms without simple conversion.
- Thresholds/SLOs, data source schemas, or panel ownership differ too sharply.
- A dashboard with too many options becomes harder to operate than separate ones.

### 20.3. Multi-Tier Model

~~~text
Fleet Overview
  ├── HTTP Service Dashboard (service / environment / route)
  ├── JVM Runtime Dashboard (service / instance)
  ├── Consumer Dashboard (service / topic / group)
  └── Database Dashboard (cluster / instance / database)
~~~

Each type has one canonical template; variables share consistent naming and link from overview down to deep dives.

## 21. Dashboard Inventory Checklist Before Consolidation

Never compare only dashboard titles. Review:

1. Dashboard UID, folder, owners, and active consumers.
2. Data source UID, plugin type, tenant/environment.
3. Panel list, metric names, query expressions.
4. Units, thresholds, titles/legends, and transformations.
5. Aggregation, rate windows, histogram/summary semantics.
6. Existing variables and default values.
7. Dashboard links/data links/external links.
8. Alert rules and annotations tied to dashboards or panels.
9. Runbooks, bookmarks, and shared URLs.
10. Provisioning source, export/import workflow, and version.

### 21.1. Classifying Differences

| Differs Only By | Usually Suitable Solution |
| --- | --- |
| Service/environment literal | Query variables |
| Specific instance/pod | Instance variable, drilldown |
| Compatible backend data sources | Data source variable or deployment mapping |
| Default time range | Keep a sensible default; share links carry time range |
| One domain-specific panel | Separate template or drilldown dashboard |
| Significantly different SLOs | SLO metadata or separate templates |
| Tenant/permission boundaries | Deploy separate templates per permission boundary |

### 21.2. Choosing the Canonical Dashboard

Pick the version whose queries/SLIs/links were verified by owners as the baseline. “Newest” is not automatically most accurate.

## 22. Step-by-Step Consolidation Workflow

### Step 1 — Pick a Test Copy

Back up/export existing dashboards per workflow and create a lab copy. Never bulk-edit a production dashboard actively used by on-call.

### Step 2 — Build Variables

Create `environment`, `service`, `instance` matching actual data sources. If `cluster`/`namespace` are needed, place them between `environment` and `service`. Check dependencies and refresh behavior.

### Step 3 — Replace Hardcoded Selectors

Replace:

~~~promql
http_requests_total{
  service="checkout",
  environment="production"
}
~~~

with:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

Apply across **every parameterizable panel**, not just the first one. Document any queries kept hardcoded for business reasons.

### Step 4 — Preserve Panel Semantics

Check units, label grouping, thresholds, and aggregations. Never let p95 latency become a fleet average or Multi-value variables accidentally double-count requests.

### Step 5 — Update Titles and Links

Add service/environment names to titles/legends. Update links to Loki/Tempo, target dashboards, and time ranges.

### Step 6 — Compare Two Services and Two Environments

Set identical time ranges, data sources, and variables in old and new dashboards; compare raw numbers via Explore/Table. If they differ, investigate before publishing.

### Step 7 — Test Edge Cases

Select `All`, multi-select, a service with zero errors, an environment without histograms, a freshly restarted instance, and a restricted Viewer. Confirm the dashboard never queries outside intended scope.

### Step 8 — Migrate Links and Owners

Update runbooks/bookmarks/alert annotations holding old URLs. Notify teams and prepare a rollback path. Do not hastily delete dashboards still referenced by operational runbooks.

## 23. JSON Provisioning and GitOps

Dashboard variables are part of the dashboard definition (typically in `templating.list` of dashboard JSON). Managing the canonical definition in version control allows updating a query or unit from one shared source.

### 23.1. Conceptual Structure Example

~~~json
{
  "title": "HTTP Service Overview",
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "production,staging,development"
      },
      {
        "name": "service",
        "type": "query",
        "query": "label_values(http_requests_total, service)"
      }
    ]
  }
}
~~~

This is **not** a complete importable dashboard JSON. Real JSON depends on schema and Grafana version, adding IDs, data source references, options, and metadata. Export from your target Grafana version rather than hand-crafting a file assumed complete.

### 23.2. Same Definition, Multiple Deployments

If the organization requires separating production and staging permissions/backends, one template can be deployed via GitOps to two Grafana instances. This reduces **the number of definitions to maintain** even though two deployment URLs remain.

### 23.3. Do Not Edit in UI and Forget the Source of Truth

Provisioned dashboards can be overwritten on the next sync/redeploy. When systems use provisioning, update the source in the repository via workflow rather than editing solely in the UI.

### 23.4. Check Datasource UIDs

UIDs may differ across clusters/instances. During export/import/provisioning, verify data does not accidentally point to production Prometheus from staging or vice versa.

## 24. Performance: Query Variables Also Consume Resources

A dashboard with six Query variables, each querying hundreds of thousands of label values, can load slowly even with only three panels. Chained variables are not free; design selective metadata queries.

### 24.1. Constrain Scope Early

For Kubernetes, prefer:

~~~text
Environment → Cluster → Namespace → Service → Pod
~~~

rather than listing every pod across every cluster and filtering afterward.

### 24.2. Refresh Policy

Depending on variable type and version, Grafana can refresh `On dashboard load` or `On time range change`. Stable service inventories rarely need refreshing on every time range change; volatile pod/instance inventories may warrant adjustment.

### 24.3. High Cardinality

Do not use request IDs, trace IDs, user IDs, or dynamic paths as Query variables on overview dashboards. They hold huge value counts and do not help responders pick a service.

### 24.4. `All` and Repeats Need Limits

Test selecting `All` in production: series counts, query duration, memory usage, and generated panel counts. Switch to a top-k Table or drilldown link when counts grow too large.

### 24.5. Compare Before/After Performance

Record:

- Dashboard load / service-switch time.
- Number of Query variable requests.
- Number of panel queries and returned series.
- Timeout/limit statuses.
- Refresh/auto-refresh cost over wide time ranges.

Reducing dashboard count does not lighten backend queries if the new dashboard selects too many services by default.

## 25. Security: Variables Never Replace RBAC

An `environment=production` or `service=checkout` filter is **query and display context**. It does not stop someone authorized to edit URLs or queries from querying other subjects.

Access control must be enforced at:

- Grafana organization/folder/dashboard.
- Data source permissions and credentials.
- Backend tenant isolation and authorization.
- Network/access policies.
- Explore/query API restrictions per organization policy.

### 25.1. `environment` Label Differs from Tenant Boundary

`environment` may simply be a label in Prometheus/Loki. Tenants may be enforced by a separate backend mechanism. Never use regex filters or dropdowns as tenant data boundaries.

### 25.2. Viewer Permissions Must Be Tested

Log in as a Viewer with valid scope and open the shared link. Verify dashboard view/datasource query access works properly and leaks no out-of-policy data.

### 25.3. Do Not Pass Secrets via URLs

Never place tokens, passwords, session IDs, or sensitive customer data in variable values/query parameters, as URLs can persist in browser histories or proxy logs.

## 26. Troubleshooting: Changing Variable Yet Panel Stays Unchanged

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Service dropdown empty | Source metric lacks `service` or selector too narrow | Variable query, labels |
| Service populated yet panel shows No data | Hardcoded query or missing metric | Explore, panel query inspector |
| Changing environment fails to update service list | Wrong chained dependency/refresh | Variable editor |
| Panel stays stuck on `checkout` | A query/transform/link still has literal `checkout` | Search panel editor |
| Selecting two services fails to match | Used `=` with multi-value | Switch to `=~` + `:regex` |
| `All` returns No data | Custom All incompatible with matcher | Check interpolated query |
| `All` returns too much | Regex scope too wide | Constrain env/cluster, avoid unbounded repeats |
| Loki panel empty | Wrong `service` vs. `service_name` mapping | Loki stream labels |
| Tempo search empty | Different resource attribute naming | Span details/TraceQL |
| Links lose service or time range | Missing `var-...`/time macro | URL preview/Share |
| Production panel queries staging | DS variable out of sync with env | Data source UID and Query inspector |
| Viewer sees No data, Editor sees data | Permission/tenant difference | Check permissions; never drop filters |
| Old pod stays selected | Stale default value | Reset/select All within service scope |
| Provisioned dashboard reverts | Edited UI instead of source of truth | Update Git/provisioning source |

### 26.1. Diagnostic Procedure

1. Check selected variables in the header.
2. Open the Query variable editor and check the value list.
3. Use panel Query Inspector/Explore to see actual interpolated queries.
4. Verify exact metric names/labels/schemas.
5. Cross-check data source UID/tenant/permissions.
6. Test single service, then Multi-value and All.
7. Check time range/refresh/scrape gaps.
8. Only after understanding the cause, fix queries or defaults.

Do not resolve No data by dropping `environment` or querying unauthorized tenants.

## 27. Case Study: From 18 Dashboards to One Dashboard Family

**Hypothetical context:** a team has six HTTP services across three environments, one eight-panel dashboard per pair—18 copies total.

### 27.1. Inventory

15 dashboards share the same schema:

~~~text
http_requests_total
http_request_duration_seconds_bucket
process_cpu_usage
process_resident_memory_bytes
~~~

Three legacy dashboards use different metric naming. The team does not blindly assume equivalence.

### 27.2. Building the Canonical Template

~~~text
HTTP Service Overview
  Environment | Cluster | Service | Instance | Time range

  Row 1 – RED
    [Request rate] [Error rate] [p95 latency]
  Row 2 – HTTP detail
    [Requests by status class] [Top routes]
  Row 3 – Capacity
    [CPU] [Memory] [Target health]
  Row 4 – Correlation
    [Loki logs] [Tempo traces / links]
~~~

### 27.3. Parameterization

Every panel uses `environment`/`service` variables in selectors. Logs map `service` to Loki `service_name`. TraceQL queries `resource.service.name` if real instrumentation provides that attribute. Titles adjust dynamically by service/environment.

### 27.4. Testing Difficult Conditions

- Service with zero `5xx` in the viewing window.
- Staging lacking histogram metrics.
- Freshly restarted instance.
- Selecting `All` in production producing very high series counts.
- Viewer lacking production permissions.
- Old dashboard with hardcoded links to one service.

### 27.5. Conclusion

The 15 compatible dashboards move onto one canonical template. The three legacy dashboards remain separate or await instrumentation standardization. Copy counts shrink while full metric verification and security checks stay intact. Do not label this “18 to 1” when schemas/permissions genuinely differ.

## 28. Guided Hands-On Lab

**Prerequisites:** Grafana lab with Prometheus containing at least two services or an equivalent sample dataset, plus dashboard edit rights. Loki/Tempo are optional extensions if available. Do not directly edit production dashboards actively used by others.

### Part A — Analyze Copies

1. Open two lab dashboards differing only by service/environment.
2. Record panel types, queries, metric names, units, thresholds, and data sources.
3. Highlight hardcoded selectors.
4. Inspect links to logs/traces and current URLs.
5. Pick one canonical copy and back up/export per workflow.

### Part B — Create Variables

6. Create `environment` as a Custom or Query variable.
7. Create `service` as a Query variable dependent on `environment`.
8. Create `instance` dependent on `service`/`environment`.
9. Verify sort, refresh, default, and Multi-value/Include All.
10. Test service names containing dots, hyphens, and newly added services.

### Part C — Convert PromQL

11. Replace `service`/`environment` selectors in request rate.
12. Replace error rate and p95 latency queries while preserving semantics.
13. Use `$__rate_interval` where appropriate for Prometheus.
14. Use `:regex` inside regex matchers for Multi-value.
15. Update panel titles/legends to reflect variable selections.
16. Verify no hardcoded selectors remain in panels meant to be reusable.

### Part D — Logs, Traces, and Navigation

17. If Loki is available, verify `service`/`service_name` label mapping.
18. Write a Loki query using `service`/`environment` variables.
19. Create a link between overview and logs dashboards preserving time range.
20. If Tempo is available, search traces by service and inspect resource attributes.
21. If a Data source variable is needed, test both matching and mismatched `environment`/backend pairs.
22. Test the shared link under a valid Viewer role.

### Part E — Reconciliation

23. Select `checkout`/`production`, fix the time range, and compare against the old dashboard.
24. Select `payment`/`staging` and compare again.
25. Test single, Multi-value, All, and No data cases.
26. Record series count, query duration, or perceived load on `All`.
27. Test missing data/metrics and restarted service cases.
28. List dashboards eligible for deprecation and runbooks needing link updates.

### Acceptance Table

| Criterion | Required Evidence | Result |
| --- | --- | --- |
| `environment` variable | Selects right environment | PASS / FAIL / NOT TESTED |
| Chained `service` | Depends on `environment` | PASS / FAIL / NOT TESTED |
| Chained `instance` | Depends on `service` | PASS / FAIL / NOT TESTED |
| PromQL | No unintended hardcoding left | PASS / FAIL / NOT TESTED |
| Multi-value/All | Accurate regex, no overly broad queries | PASS / FAIL / NOT TESTED |
| Error rate/p95 | Semantics/units and grouping preserved | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Accurate mapping and queries if present | PASS / FAIL / NOT TESTED |
| Links | Service/environment/time range preserved | PASS / FAIL / NOT TESTED |
| Data source | Backend matches environment | PASS / FAIL / NOT TESTED |
| Viewer | Stays within permission boundaries | PASS / FAIL / NOT TESTED |
| Performance | No overload from All/repeat | PASS / FAIL / NOT TESTED |
| Number reconciliation | Matches old dashboard or discrepancies explained | PASS / FAIL / NOT TESTED |
| Lifecycle | Owner, rollback, updated links/runbooks | PASS / FAIL / NOT TESTED |

## 29. Self-Assessment Questions

### Question 1

Two dashboards differ only by `service="checkout"` and `service="payment"`. When can they be merged?

**Hint:** When they share metric definitions, query semantics, units, and permissions allow it. Replace selectors with variables.

### Question 2

Is `label_values(metric, service)` a standard PromQL function?

**Hint:** No; it is a helper in the Grafana Prometheus template variable editor, not usable as a function in PromQL panels.

### Question 3

Why does Multi-value require `=~"${service:regex}"`?

**Hint:** So multiple values are formatted and escaped for a regex matcher rather than exact-matching a single string.

### Question 4

If `All` services are selected, can fleet p95 be computed by averaging each service's p95?

**Hint:** No. p95 does not sum or average linearly; aggregate distributions/histograms across the right population.

### Question 5

Does selecting `environment=production` automatically switch `ds_prom=Prometheus-production`?

**Hint:** No. The two variables have different semantics and require controlled mapping.

### Question 6

The Prometheus label is `service` while the Loki label is `service_name`. Can the variable be reused?

**Hint:** Yes, if service name values align and the Loki query uses the exact Loki label name.

### Question 7

Why are `All` + repeated panels risky?

**Hint:** Many queries/panels, heavy load, hard to read, and can cause backend timeouts.

### Question 8

Does an `environment` variable replace RBAC or tenant isolation?

**Hint:** No. Filters are UI/query context; permissions must live at backend/Grafana layers.

### Question 9

Why shouldn't a Kafka consumer dashboard be merged into an HTTP API dashboard simply by swapping the `service` variable?

**Hint:** SLIs, metric schemas, and operational goals differ; keep templates per workload family.

### Question 10

What preconditions are needed before deleting legacy dashboards?

**Hint:** Verify numbers/permissions/links, inventory UIDs/runbooks/alerts, establish an owner, and have a rollback plan.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating one dashboard per service | Repetitive edits everywhere | One canonical dashboard + variables |
| One template for all workloads | No data panels or wrong measurements | Template per service family |
| Query variable sourced from narrow metric | Missing services in dropdown | Use metadata metric with full coverage |
| Incorrectly chained variables | Mixes instances/environments | Chain `environment → service → instance` |
| Typing `label_values` into panel PromQL | Parse error | Use only in variable editor |
| Exact matcher with Multi-value | Empty or wrong queries | Use `=~` and `:regex` |
| Unbounded `All` | Backend overload | Scope, query limits, top-k |
| Regex without escaping dots | Matches unintended labels | Use formatter and test |
| Averaging per-pod p95s | Wrong p95 | Aggregate histograms properly |
| Summing `%` error rates | Wrong denominator | Divide errors by total requests |
| Using `service` label in Loki when Loki uses `service_name` | Logs No data | Map label names |
| DS variable misaligned with environment | Wrong-scope data | Check DS UID and context |
| Title still hardcodes Checkout | Misleads on service | Dynamic titles/legends |
| Links fail to pass variables | Opens wrong service or range | Data links/query parameters |
| Querying `All` and repeating hundreds of panels | Query/render overload | Cap repeats, use drilldowns |
| Deleting old dashboards before updating runbooks | Broken links | Migration plan/rollback |
| Editing provisioned dashboards only in UI | Overwritten on deploy | Edit Git source of truth |
| Using variables to protect production | Risk of unauthorized access | RBAC/backend tenant isolation |

## 31. Pre-Handover Checklist

- [ ] Selected owner and canonical dashboard per workload.
- [ ] Metrics/labels across services are compatible or standardized.
- [ ] Variable names are clear and consistent.
- [ ] Chained variables have proper dependencies and refresh behavior.
- [ ] Service/instance dropdowns exclude out-of-scope choices.
- [ ] Single, Multi-value, and All are all tested.
- [ ] Regex formatter does not mis-match labels.
- [ ] No unintended hardcoded `service`/`environment` selectors remain.
- [ ] PromQL request rate/error rate/p95 have accurate semantics and units.
- [ ] Multi-service views do not improperly average/sum quantiles or percentages.
- [ ] Loki/Tempo mappings verified on real data if applicable.
- [ ] Panel titles, legends, and tooltips show current scope.
- [ ] Dashboard/data links preserve `service`, `environment`, and time range.
- [ ] Data source/backend matches environment.
- [ ] `All`/repeats do not generate excessive query load.
- [ ] Trace ID, request ID, or user ID are not used as high-cardinality dropdowns.
- [ ] No data follows diagnostic workflow rather than dropping filters.
- [ ] Viewer, data source, and backend tenant permissions tested per policy.
- [ ] URLs contain no secrets/PII.
- [ ] Dashboard JSON/provisioning source updated if applicable.
- [ ] New numbers reconciled against legacy dashboards across services/environments.
- [ ] Runbooks/alerts/bookmarks using old UIDs inventoried.
- [ ] Link migration and rollback plan documented.
- [ ] Deployment not declared successful based solely on lab.

## 32. References

- [Grafana: Add variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/) — building template variable types and configurations.
- [Grafana: Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/) — variable value formatting and interpolation.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — Label values, Classic queries, and interval variables.
- [Grafana: Dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/) — passing context across dashboards.
- [Grafana: Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — field variables, URLs, and time ranges.
- [Grafana: Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards) — managing dashboards as configuration.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — PromQL selectors/labels.
- [Grafana Loki: LogQL](https://grafana.com/docs/loki/latest/query/) — log stream selectors and metric queries.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — finding spans/traces by resource attributes.

Variable query syntax, menu labels, and interpolation capabilities may vary by Grafana/data source plugin/version. Metrics, labels, data source names, and URLs in this lesson are **illustrative examples**; test in your actual environment and deployed version.

## 33. Key Takeaways

**Leveraging variables is not about packing a dashboard with the most dropdowns; it is about preserving the right questions, measurements, units, and links across services or environments.** Separate invariant panel/query logic from variable selectors, build variable dependencies, pick proper regex interpolation for Multi-value/All, and preserve context when jumping from Prometheus to Loki or Tempo.

A shared dashboard is useful only when services have compatible metric schemas, without confusing users or overloading query backends. When SLIs or permission boundaries differ, reusing **the same template source** with separate deployments is safer than cramming everything under one URL. Above all: **a dashboard variable is a filter, not an access control mechanism**. Test two or more services/environments, reconcile raw numbers, update runbooks/links, and keep a rollback plan before retiring legacy copies.