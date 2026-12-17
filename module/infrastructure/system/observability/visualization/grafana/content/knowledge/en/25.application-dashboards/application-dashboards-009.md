# Creating an Investigation Path from Service to Instance and Specific Operation

> **Chapter:** Application Dashboards  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

An application dashboard reports that the `checkout` service has an elevated 5xx error rate. The on-call engineer must answer quickly: **which service is experiencing issues, which instance is affected, and which specific operation/API is causing errors or latency?** If a dashboard only has a service-wide aggregated chart, viewers must manually open multiple Explore tabs, re-type filters, and remember the time range. In doing so, they risk losing environment, cluster, or incident timing.

A good application dashboard forms a **step-by-step navigable investigation path**:

1. **Service:** identify the affected service via traffic, errors, and latency.
2. **Instance:** break down the service by pod, VM, or instance to find abnormal nodes.
3. **Operation:** drill down to route, method, RPC operation, or span name to pinpoint the specific action.
4. **Evidence:** open logs and traces within the exact same scope to understand errors, dependencies, and request paths.

Each drill-down step must preserve **environment, cluster, service, and time range**; the next step adds exactly the new analytical dimension needed. Learners will design a three-tier dashboard flow, create cascading variables, write PromQL/LogQL/TraceQL, build Data links from Tables/Time series, verify destination queries, and handle No data cases.

**Learning outcomes:** Learners can design service overviews; drill down from service to instance and then operation; distinguish instance, pod, and route; name variables/labels consistently; preserve time context; link metrics to logs/traces; avoid high-cardinality labels; and hand over a dashboard with a reproducible investigation path.

## 1. Three-tier investigation model

~~~mermaid
flowchart TD
    A["Application overview"] --> B["Select service: checkout"]
    B --> C["Service detail: traffic / errors / latency"]
    C --> D["Select instance or pod"]
    D --> E["Instance detail: health / resource / restarts"]
    E --> F["Select operation / normalized route"]
    F --> G["Operation detail: latency / errors / dependencies"]
    G --> H["Logs by service + instance + operation"]
    G --> I["Traces by service + operation + time"]
    H --> J["Locate specific errors"]
    I --> J
~~~

The investigation path can be implemented as one dashboard with dynamically changing variables or as three specialized dashboards. For multi-service systems, splitting into **Service overview → Service detail → Instance/operation detail** is usually easier to read, permission, and maintain.

### Each tier answers one question

| Tier | Question | Key dimensions | Suggested visualizations |
|---|---|---|---|
| Service | Which service is abnormal? | `environment`, `cluster`, `service` | Table, Stat, Time series |
| Instance | Which instance/pod is abnormal? | `service`, `instance`/`pod`, `node` | Table, Time series, State timeline |
| Operation | Which route/RPC/span is abnormal? | `service`, `instance`, `operation`, `method` | Table, Bar chart, Time series |
| Evidence | Which request and what error? | `trace ID`, `request ID`, `timestamp` | Logs, Trace view, links |

There is no need to cram every dimension into one panel. The overview dashboard shows where to start; detail dashboards support the next decision.

## 2. Dashboard design and page scope

A practical structure can consist of:

| Dashboard | Role | Minimum variables |
|---|---|---|
| **Application overview** | Compare health across services | `environment`, `cluster` |
| **Service detail** | One service, broken down by instance and operation | `environment`, `cluster`, `service` |
| **Instance detail** | One instance/pod, broken down by operation and evidence | `environment`, `cluster`, `service`, `instance` |

If an organization has many applications, add folder/team ownership and dashboard tags. Dashboard UIDs must stay stable so Data links and provisioning resolve properly.

### Application overview

Recommended priority panels:

- Service request rate.
- Error ratio (5xx or errors per business definition).
- p95/p99 latency.
- Number of healthy or ready instances/pods.
- Service table ranked by error ratio or latency.
- Deploy/incident annotations if an event source is configured.

### Service detail

Recommended priority panels:

- Traffic/errors/latency of the selected service.
- Error ratio by status code.
- RPS and p95 by instance/pod.
- Operation/route table showing request rate, error ratio, p95.
- Related logs by service/time.
- Trace search or exemplar links.

### Instance detail

Recommended priority panels:

- CPU, memory, restarts, readiness, or health metrics if available.
- Traffic/errors/latency by instance.
- Operations table on that instance.
- Logs for the instance and service.
- Traces with matching service/operation attributes.

**Do not assume every runtime shares the same concept of instance.** In Kubernetes, an instance is typically represented by a pod; on VMs it may be a host/instance label; in a service mesh it may be a workload/pod. Clearly document the actual dimension in the dashboard description.

## 3. Standardizing data before building dashboards

Dashboards only drill down cleanly when metrics, logs, and traces can be connected through consistent dimensions.

### Recommended mapping table

| Meaning | Prometheus metric label | Loki stream label / field | OpenTelemetry resource/span attribute |
|---|---|---|---|
| Environment | `environment` | `environment` | `deployment.environment.name` |
| Cluster | `cluster` | `cluster` | `k8s.cluster.name` |
| Service | `service_name` or `service` | `service_name` | `service.name` |
| Instance | `instance` | `instance` or `pod` | `service.instance.id` / `k8s.pod.name` |
| Namespace | `namespace` | `namespace` | `k8s.namespace.name` |
| Operation | `http_route` / `operation` | `route` or parsed field | `http.route` / `rpc.method` / span name |
| HTTP method | `method` | `method` or parsed field | `http.request.method` |
| Status | `status_code` | `status` / parsed field | `http.response.status_code` |
| Trace ID | exemplar label if any | structured field/metadata | span context trace ID |

This is an **illustrative schema**, not a mandatory convention for every exporter. Before writing queries, inspect actual metric labels, Loki labels, and span attributes. You can share a common `service` variable name while still mapping each datasource to its exact field.

### Normalizing operations

Use stable route templates or operation names:

- Good: `/orders/{order_id}`
- Good: `POST /payments`
- Good: `CheckoutService/SubmitOrder`
- Unsuitable for overview dashboards: `/orders/ORD-938472`
- Unsuitable: `/users/123456/profile`

Dynamic URLs can generate millions of values. Never group dashboards by raw paths or request IDs. Use route templates provided by frameworks/instrumentation, or normalize in the application/collector.

## 4. Defining variables and dependency relationships

Using the same variable names across all three dashboards keeps URL links simple:

| Variable Name | Example | Type | Dependencies |
|---|---|---|---|
| `environment` | `staging`, `production` | Query/Custom | None |
| `cluster` | `stg-a`, `prod-east` | Query | `environment` |
| `service` | `checkout`, `payment` | Query | `environment`, `cluster` |
| `instance` | `checkout-7d9f`, `checkout-8ab2` | Query | `environment`, `cluster`, `service` |
| `operation` | `/orders/{id}`, `/payments` | Query or Custom | `environment`, `cluster`, `service`; optionally `instance` |

**Name** is the technical name used in queries and URLs. The display Label might be "Service", yet the URL still uses `var-service` if Name is `service`.

### All and Multi-value

- `environment` should usually be Single-value to prevent accidentally merging staging and production.
- `cluster` can be Multi-value if the overview compares multiple clusters.
- `service` can be Multi-value on overview; Service detail should usually select one service.
- `instance` is typically Single-value on Instance detail; Multi-value fits when comparing a group of pods.
- `operation` can be Multi-value if users compare several routes.
- Only enable Include All when queries and panels make sense with All selected.

For investigation dashboards, overly broad All selections make queries expensive and cause panels to lose source attribution. Clearly document whether All means everything in the current environment/cluster or system-wide.

### Dependent variables

Example:

1. `environment` selects `staging`.
2. `cluster` lists only clusters belonging to `staging`.
3. `service` lists only services belonging to the selected cluster.
4. `instance` lists only instances of that service.
5. `operation` lists only routes/operations with data for that service.

When a parent variable changes, child variables must refresh per appropriate configuration. After clicking a link to a destination dashboard, verify `service`/`instance` values don't reset because option lists haven't loaded yet or are no longer valid.

## 5. Starting from Service overview

Request counter metric example:

~~~promql
sum by (service_name) (
  rate(
    http_server_request_duration_seconds_count{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}"
    }[5m]
  )
)
~~~

This query computes request rate by service. Metric names/labels must match actual instrumentation. If the app uses `http_requests_total`, use that metric; do not assume identical metric names across all systems.

### Error ratio by service

~~~promql
100 *
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}"
    }[5m]
  )
)
~~~

The numerator is the rate of 5xx requests; the denominator is the rate of all requests. This is a request-weighted ratio, not an unweighted average of per-instance error ratios. If metrics lack `status_code` or business error codes differ, adjust the selector to match the schema.

### p95 latency by service

With a classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service_name, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}"
      }[5m]
    )
  )
)
~~~

If using native histograms, the query may differ. Confirm the metric is a histogram, bucket labels exist, and units are seconds before setting Unit = seconds.

### Service table as the drill-down starting point

A Table can contain:

| `service_name` | `rps` | `error_ratio` | `p95_seconds` |
|---|---:|---:|---:|
| checkout | 125 | 3.2% | 0.84 |
| payment | 42 | 0.4% | 0.31 |
| inventory | 18 | 0.0% | 0.12 |

Numbers are lab data only. The Table needs a clear `service_name` field so Data links pick up the right service when clicked.

## 6. Drilling down from Service to Instance

When selecting `checkout`, the Service detail dashboard receives variables:

~~~text
var-environment=staging
var-cluster=stg-a
var-service=checkout
from=now-1h
to=now
~~~

### Request rate by instance

~~~promql
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[5m]
  )
)
~~~

### Error ratio by instance

~~~promql
100 *
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[5m]
  )
)
~~~

If the denominator is 0, results may be NaN/Inf or missing series. Panels must handle No data/zero clearly; never substitute 0 if that misleads viewers into thinking the instance is healthy.

### p95 by instance

~~~promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

### Instance ranking table

| `instance` | `rps` | `error_ratio` | `p95` | `restart_count` |
|---|---:|---:|---:|---:|
| checkout-7d9f | 42 | 8.1% | 1.42s | 2 |
| checkout-8ab2 | 39 | 0.2% | 0.38s | 0 |
| checkout-6c31 | 44 | 0.1% | 0.35s | 0 |

Restart count may come from Kubernetes metrics or compatible sources; do not assume Prometheus has that metric without verifying. Sorting by error ratio or p95 helps on-call engineers spot abnormal instances first.

## 7. Drilling down from Instance to Operation

Instance detail receives `environment`, `cluster`, `service`, and `instance`. Operation can be route, method+route, or RPC method.

### Request rate by route and method

~~~promql
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}"
    }[5m]
  )
)
~~~

The metric must have route/operation and method labels. If the instance dimension in the metric is `pod` or `host`, change the selector to match the real label. Do not group by raw URL.

### Error ratio by operation

~~~promql
100 *
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}"
    }[5m]
  )
)
~~~

The query above measures error ratio by route and method for the selected instance. If the route label does not exist on instance-level metrics, drop the instance selector or use a query/source that carries those dimensions; do not assume every label is always present.

### p95 by operation

~~~promql
histogram_quantile(
  0.95,
  sum by (http_route, method, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}",
        instance=~"${instance:regex}"
      }[5m]
    )
  )
)
~~~

### Operations are not always HTTP routes

| Application type | Suitable operation dimension |
|---|---|
| HTTP API | Normalized route + method |
| gRPC | `service/method` or `rpc.method` |
| Message consumer | messaging destination + operation |
| Database | `db.system` + `db.operation` or normalized statement |
| Background worker | job type / task name |

Never put full SQL statements, user IDs, order IDs, or payloads into labels. Such values can expose sensitive data and cause extreme cardinality.

## 8. Creating Data links from Tables by exact row

A Table in Service overview has a `service_name` field. The Data link must take the value from **the clicked row**, not hardcode the service.

Example URL:

~~~text
/d/SERVICE-DETAILS/service-detail?var-environment=${__data.fields["environment"]}&var-cluster=${__data.fields["cluster"]}&var-service=${__data.fields["service_name"]}&${__url_time_range}
~~~

UIDs are illustrative only. Use real dashboard UIDs when configuring.

### Configuration

1. Open Table panel → Edit.
2. Open Field → Data links and actions.
3. Click Add link.
4. Set a title like **Investigate service**.
5. Use a URL template pulling `environment`, `cluster`, `service_name` from the Data frame.
6. Preserve the time range with the appropriate built-in variable.
7. Enable Open in new tab if users want to keep the overview open.
8. Save the dashboard, click at least two different rows, and verify the URL updates per row.

### Verify field names

Displayed column names may have been renamed via transformations. Open Inspect → Data to check actual field names. If the technical field is `service` while the header displays "Service name", references must use the actual name provided by the Data link context.

If a Table only contains `service_name` without `environment`/`cluster`, those two values cannot be pulled from the row. Keep current variables or add those fields to the query/table.

## 9. Data links from Time series by labels

Time series typically have one series per service/instance. When clicking a series, use field labels:

~~~text
/d/INSTANCE-DETAILS/instance-detail?var-environment=${__field.labels.environment}&var-cluster=${__field.labels.cluster}&var-service=${__field.labels.service_name}&var-instance=${__field.labels.instance}&${__url_time_range}
~~~

Data links can be configured in panel or field config. Check that the context has the matching labels; if a query aggregated and dropped a label, the link cannot recover it.

### Preserving labels in PromQL

Example:

~~~promql
sum by (service_name, instance) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

If instead you use:

~~~promql
sum(rate(http_requests_total{environment="staging"}[5m]))
~~~

only the total remains, leaving no `service`/`instance` labels for Data links to forward to the destination page.

## 10. Building a path from operations to Logs

The Instance detail dashboard can include a Logs panel or link to a specialized Loki dashboard. LogQL queries must use real labels:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", instance=~"${instance:regex}"}
  |= "error"
~~~

If Loki uses label `pod` instead of `instance`:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", pod=~"${instance:regex}"}
  |= "error"
~~~

If operation only exists inside the JSON body, parse fields:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", pod=~"${instance:regex}"}
  | json
  | __error__ = ""
  | http_route = "/orders/{order_id}"
  |= "error"
~~~

JSON keys, labels, and pipelines must match the actual schema. If operation is already a stream label, selectors can use it directly; avoid unnecessary JSON parsing.

### Creating Data links for operation rows

If the operation table has `http_route` and `method` fields:

~~~text
/d/OPERATION-DETAILS/operation-detail?var-service=${__data.fields["service_name"]}&var-instance=${__data.fields["instance"]}&var-operation=${__data.fields["http_route"]}&var-method=${__data.fields["method"]}&${__url_time_range}
~~~

The destination can use these variables to filter Loki/Prometheus/Tempo. If field names or variable names differ, mapping must be explicitly defined.

## 11. From Operation to Trace

Metrics can pinpoint a slow route; logs can hold a trace ID; Tempo displays the span tree and dependencies.

### Searching traces by service and operation

TraceQL example:

~~~traceql
{ resource.service.name = "checkout" && span.http.route = "/orders/{order_id}" }
~~~

Attribute paths must be checked against real spans in Tempo. Route names may sit in span attributes or span names depending on instrumentation/version. Do not assume every trace carries a route attribute.

### Filtering by instance

If spans carry a pod resource attribute:

~~~traceql
{ resource.service.name = "checkout" && resource.k8s.pod.name = "checkout-7d9f" }
~~~

This example follows OpenTelemetry Kubernetes resource attributes. If the app runs on VMs, use the actual instance/host attribute.

### Opening a trace from a log line

If logs contain a trace ID, configure Loki Derived fields pointing to the Tempo datasource. If logs lack trace IDs, never fabricate links by guessing from service/instance. You can run a TraceQL search by service/operation/time to find retained traces, though results do not prove a trace belongs to that exact log line.

### Opening a trace from metric exemplars

If a metric carries exemplars and the Prometheus datasource has links to Tempo configured, click an exemplar to inspect the sample trace. Exemplars are references only; sampling and retention may mean the trace no longer exists.

## 12. Preserving context during drill-down

Dashboards need shared variable names or explicit mappings:

| Source | Destination | Query parameter |
|---|---|---|
| `environment` | `environment` | `var-environment` |
| `cluster` | `cluster` | `var-cluster` |
| `service` | `service` | `var-service` |
| `instance` | `instance` | `var-instance` |
| `operation` | `operation` | `var-operation` |
| `method` | `method` | `var-method` |

### URL template preserving state

~~~text
/d/SERVICE-DETAILS/service-detail?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

In Data links/Panel links, you can use:

~~~text
${__all_variables}&${__url_time_range}
~~~

Only use this when the destination uses identical variable names and meanings. If clicking a row must override the current service, pass parent variables and the row's service value explicitly; avoid appending the old current service and creating duplicate parameters.

### Relative vs. absolute time

- Relative time such as `now-1h` to `now` suits live monitoring; the window shifts when the link is opened.
- Absolute time suits completed incidents that require exact reproduction.
- Identical `from`/`to` does not guarantee Prometheus, Loki, and Tempo hold equally complete data; check ingest delay, sampling, and retention.

## 13. Query variables for instance and operation

Query variables fetch value lists from datasources. Prometheus label values query example:

~~~text
label_values(http_requests_total{environment="$environment", service_name="$service"}, instance)
~~~

Exact variable query syntax varies by Grafana version and datasource editor. If your query editor uses a different query type, pick the equivalent label values feature and check results.

### Operation list

~~~text
label_values(http_requests_total{environment="$environment", service_name="$service"}, http_route)
~~~

Not every metric has an `http_route` label. If operation only exists in spans/log bodies, you can:

- Use a custom variable with a managed list of operations.
- Use a query variable from a datasource supporting the corresponding field.
- Use Table Data links from operation rows instead of a full dropdown of operations.

### Refresh and dependencies

Set dependent variables to refresh on dashboard load or when parent variables change, as needed. If the instance list only refreshes on dashboard load while `service` changes afterward, the dropdown can hold instances from the previous service.

Check the ordering:

1. `environment`
2. `cluster`
3. `service`
4. `instance`
5. `operation`

After changing any parent variable, confirm child values remain valid. Never silently replace a nonexistent instance with All.

## 14. Designing panels around investigation tasks

| Panel | Visualization | Question |
|---|---|---|
| Service RPS | Time series | When did traffic change? |
| Error ratio | Time series / Stat | Does error ratio exceed thresholds? |
| p95/p99 latency | Time series | Where did latency increase? |
| Instance ranking | Table | Which instance is abnormal? |
| Pod readiness/restarts | State timeline / Table | Did an instance restart or lose readiness? |
| Operation ranking | Table / Bar chart | Which route/method causes errors or latency? |
| Logs | Logs | What are the error details and context? |
| Traces | Trace view / links | Which span/dependency is slow? |

### Arranging the dashboard

1. Place variables and the time picker at the top.
2. Place Service/Instance summary right below.
3. Place drill-down tables ahead of detailed panels.
4. Place Logs/Trace links near operation tables to minimize navigation.
5. Use panel descriptions to explain units, query scope, and what All means.

### Units and thresholds

- RPS: requests/second.
- Error ratio: percent (0–100) if query multiplies by 100; percent unit must match scale.
- Latency: seconds or milliseconds, never mix both units.
- Restart count: count in interval or counter depending on metric; distinguish total counter from restarts within the time range.
- CPU: cores or percent matching actual metrics.
- Memory: bytes or MiB/GiB per unit.

Do not pick red thresholds arbitrarily. Use agreed SLO/alert thresholds or operational standards.

## 15. Verifying queries and results after every drill-down

Opening the right dashboard via a link is not enough. Learners must check:

1. Destination dashboard UID is correct.
2. URL carries all required variable parameters and time range.
3. Dropdowns receive the right values.
4. Query inspector shows properly interpolated PromQL/LogQL/TraceQL.
5. Resulting labels retain needed drill-down dimensions.
6. Time range and timezone are accurate.
7. No data is distinguished from zero or query errors.

### Comparison example

Selected source:

~~~text
environment=staging
cluster=stg-a
service=checkout
instance=checkout-7d9f
operation=/orders/{order_id}
~~~

Expected destination queries must contain matching matchers. If Query inspector shows `service=payment` or `cluster=prod-east`, link/variable mapping is broken even though the dashboard opened cleanly.

### Using Inspect

- **Inspect → Data:** view actual field names and values Data links can reference.
- **Inspect → Query:** view exact queries sent to the datasource.
- **Inspect → Stats:** view execution time and stats if returned by the datasource.
- **Explore:** run small queries to verify labels and timestamps independently of panel transformations.

## 16. Instance, pod, and operation: common modeling mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating pod name as service name | Queries group/filter at the wrong layer | Keep `service` and `pod` as distinct dimensions |
| Using different instance labels across metrics and logs | Logs panel cannot find the instance | Map `instance` → actual `pod`/`host` label |
| Grouping by raw URL | Cardinality explosion | Use normalized routes |
| Grouping by request ID | Series explosion | Use IDs only for single-item drill-down in logs/traces |
| Merging multiple clusters without showing cluster | Unclear where an instance lives | Keep `cluster` in tables/links |
| Averaging p95 values | Wrong overall percentile | Sum histogram buckets before `histogram_quantile` |
| Averaging per-instance error ratios | Low-traffic instances weighted equally with busy ones | Compute ratio from total errors / total requests |
| Query `sum` drops labels | Data links cannot extract `service`/`instance` | Keep needed labels in `group by` |
| Assuming operation equals span name everywhere | Cannot find HTTP routes | Inspect actual route/method/RPC attributes |

## 17. Cardinality and performance of the investigation path

Every added grouping dimension can multiply series count and query cost. Dashboards should use only dimensions useful at each tier:

| Dimension | Overview | Service detail | Instance detail |
|---|---|---|---|
| `environment` | Yes | Yes | Yes |
| `cluster` | Optional | Yes | Yes |
| `service` | Yes | Filter/label | Filter |
| `instance`/`pod` | Do not group by default | Yes | Filter |
| `operation`/`route` | Do not group by default | Top-N table | Yes |
| `request_id`/`trace_id` | No | Do not group | Single-item drill-down |

### Top-N for large dashboards

You can use `topk` to show only high-traffic or high-error instances/operations:

~~~promql
topk(
  10,
  sum by (instance) (
    rate(
      http_requests_total{
        environment=~"${environment:regex}",
        service_name=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

Top-N keeps dashboards tidy, yet does not prove series outside the top-N are error-free. When prioritizing error ratio, build a ranking query over error counts/ratios rather than substituting top request rate for top errors.

### Query range and refresh

- Use `$__rate_interval` for rate queries when suited to the datasource/query.
- Pick reasonable refresh intervals; avoid refreshing heavy dashboards/panels too frequently.
- Narrow time ranges when drilling down deeply.
- Prefer datasource-side aggregation over pulling millions of raw rows to the browser.
- Monitor Query inspector and backend query metrics if available.

## 18. Permissions and data safety

Dashboard drill-downs must never become a bypass around access controls. Links only pass state; actual authorization remains enforced by Grafana RBAC, datasource permissions, and backend tenant/access controls.

- Never put API keys, bearer tokens, passwords, or secrets into URL variables.
- Never treat hidden variables as security controls.
- Never turn emails, user IDs, order IDs, or sensitive data into high-cardinality labels.
- Restrict dashboard/folder access by team and environment.
- If viewers lack read permissions on Loki/Tempo, links should surface a clear permission error.
- Redact sensitive identifiers in screenshots and incident reports.
- Use normalized routes to avoid leaking paths containing personal data.

## 19. Troubleshooting: drilling into the wrong tier or wrong data

| Symptom | Possible cause | Check |
|---|---|---|
| Service link opens dashboard at All | Missing `var-service` or wrong variable Name | Check URL and variable Name |
| Instance detail shows multiple services | Destination query doesn't filter `service` | Check PromQL matcher and variable interpolation |
| Instance list belongs to old service | Dependent variable didn't refresh | Configure refresh when parent variable changes |
| Clicking any row opens the same service | Hardcoded value in URL | Use Data link field context |
| Data link fails to grab instance | Query aggregated and dropped label | Keep `instance` in `group by` |
| Logs can't find instance | Metrics `instance` label differs from Loki `pod` label | Map `instance` → `pod`/`host` |
| Very long operation list | Raw URL/ID used as dimension | Use normalized routes or top-N |
| Service p95 unusually low | Wrong percentile aggregation | Sum histogram buckets before quantile |
| Instance error ratio doesn't match service | Averaged ratios instead of weighted ratio | Compute total errors / total requests |
| TraceQL lacks operation | Different attribute key or spans lack route | Inspect span attributes/semantic conventions |
| Logs have trace ID yet Tempo lacks trace | Sampling, retention, or ingest issue | Direct trace lookup and check pipeline |
| Destination dashboard right scope yet No data | Wrong labels/time range or datasource | Query inspector, Explore, and retention |
| No data converted to zero | Wrong null handling/transform | Distinguish zero, null, no series |
| One cluster mixed into another | Missing cluster selector/label | Keep `cluster` in variables/queries |
| Slow dashboard when opening instance detail | Overly broad/high-cardinality query | Limit time range, dimensions, top-N |
| Viewer cannot open Logs/Traces | Missing datasource permissions | Check RBAC/tenant |
| Links lost after provisioning | Changes saved only in UI | Update dashboard JSON/provisioning source |

### Debugging order

1. Check URL and target dashboard UID.
2. Check variables and dependencies.
3. Check interpolated queries.
4. Check labels/`group by` still retain needed dimensions.
5. Run queries in Explore to separate query issues from panel transformations.
6. Check time range, tenant, retention, and datasource permissions.
7. Check mappings across metrics, logs, and trace attributes.
8. Tune cardinality/refresh after identifying the exact cause.

## 20. Investigation path acceptance matrix

| ID | Step | Action | Expected result |
|---|---|---|---|
| A01 | Overview → Service | Click `checkout` in Table | Service detail receives exact `environment`/`cluster`/`service` |
| A02 | Service → Instance | Click `checkout-7d9f` | Instance detail receives exact `instance` |
| A03 | Instance → Operation | Click `/orders/{order_id}` | Operation filter receives exact route/method |
| A04 | Preserve time | Use absolute range | Dashboards keep identical `from`/`to` |
| A05 | Relative time | Use `now-1h` to `now` | Destination evaluates relative range upon opening |
| A06 | Table field | Reorder/rename columns | Data link still uses the right field |
| A07 | Time series labels | Click instance series | URL extracts exact field labels |
| A08 | Variable dependency | Switch cluster | Service/instance options refresh validly |
| A09 | Multi-value | Select two services | URL/query preserves multiple values cleanly |
| A10 | All | Select All in cluster | Query stays within `environment`/`cluster` scope |
| A11 | Metrics → Logs | Open Logs by instance | Loki selector uses accurate label mapping |
| A12 | Operation → Trace | Search by route/service | Tempo query uses accurate attributes |
| A13 | Missing trace | Trace sampled out/expired | Metrics/logs fallback clearly states limitations |
| A14 | No data | Select instance with no data | UI does not mistake No data for zero |
| A15 | Permissions | Use Viewer role | Cannot bypass datasource access |
| A16 | Cardinality | Dataset with many routes | Dashboard uses normalized routes/top-N |
| A17 | Query performance | Open wide time range | Query stats and latency verified |
| A18 | Provisioning | Reload/deploy dashboard | Links/variables remain intact |

### PASS criteria

- Service overview identifies abnormal services.
- Service detail shows only the matching service/environment/cluster.
- Instance links pass exact instance/pod.
- Operation links pass exact normalized route/method.
- Time range is preserved and displayed accurately.
- PromQL/LogQL/TraceQL have valid selectors and existing labels.
- Logs/Traces open when data exists and permissions allow.
- When traces are absent, the dashboard explains fallbacks rather than pretending traces exist.
- High-cardinality IDs are not used as overview dimensions.

## 21. Hands-on lab: building dashboards from service to operation

**Lab context:** Prometheus, Loki, Tempo, and sample applications including `checkout`, `payment`, and `inventory`. A service has multiple instances; each service has multiple HTTP routes. The dataset must provide metrics by service/instance/route, logs with environment/service/pod, and trace attributes sufficient to look up service/operation.

### Phase A — Inspect schemas

1. Record Grafana version and datasource UIDs.
2. Use Prometheus Explore to find request counter and histogram metrics.
3. Record actual labels: `environment`, `cluster`, `service`, `instance`, `status`, `route`, `method`.
4. Use Loki Explore to inspect labels and JSON fields.
5. Use Tempo trace details to inspect resource attributes and span attributes.
6. Build a three-source mapping table; clearly note missing or differently named labels.

### Phase B — Application overview

7. Create overview dashboard with `environment` and `cluster` variables.
8. Create RPS, 5xx ratio, and p95 by service.
9. Create a Table with `service`, `RPS`, `error ratio`, `p95`.
10. Create a Data link from service rows to Service detail; pass `environment`, `cluster`, `service`, and current time range.
11. Test at least two services and verify destination queries.

### Phase C — Service detail

12. Create dashboard variables `environment`, `cluster`, `service`.
13. Create RPS/error ratio/p95 by instance.
14. Create an instance-ranking Table.
15. Create a Data link from instance rows to Instance detail.
16. Confirm links preserve time range and do not lose `service`/`cluster`.

### Phase D — Instance and operation

17. Create `instance` and `operation` variables dependent on `service`.
18. Create a table of RPS/error ratio/p95 by normalized route and method.
19. Create a Data link from operation rows to filter exact route/method.
20. Verify queries do not group by raw URL or request ID.

### Phase E — Linking logs/traces

21. Create a Logs panel by service/instance and operation if schema supports it.
22. Configure trace ID derived fields or exemplar links if the lab has trace IDs.
23. Create a TraceQL search by service/operation.
24. Test a trace ID missing from Tempo; record classification (sampling/retention/unknown) with evidence.
25. Verify identical time range across metrics, logs, and traces.

### Phase F — Acceptance testing

26. Run matrix A01–A18.
27. Use Inspect → Data/Query/Stats to verify fields, queries, and timing.
28. Test the Viewer role and verify permissions.
29. Save/reload or provision dashboards per lab workflow.
30. Record redacted URLs, source/target values, queries, and PASS/FAIL results.

### Evidence to submit

| Evidence | Criteria |
|---|---|
| Schema mapping | Has service/instance/operation mapping across metrics/logs/traces |
| Overview | Has traffic, error ratio, latency by service |
| Service detail | Has per-instance breakdown |
| Instance detail | Has operation/route breakdown |
| Variables | Has proper dependencies and refresh behavior |
| Data links | Pulls exact fields/labels from clicked row/series |
| Time range | Preserves relative/absolute range as required |
| Query validation | Inspector shows accurate selectors |
| Correlation | Logs/trace links configured and tested |
| Cardinality | Uses normalized routes, does not group dynamic IDs |
| Permissions | Viewer access tested |
| Reproducibility | Includes test matrix and redacted URLs |

## 22. Dashboard handover template

~~~text
Dashboard overview UID: [UID]
Dashboard service detail UID: [UID]
Dashboard instance detail UID: [UID]
Grafana version: [version]
Datasource UIDs: [Prometheus, Loki, Tempo]
Variable names: [environment, cluster, service, instance, operation]
Label mapping: [metrics / logs / traces]
Time range policy: [relative / absolute]
Service drill-down: [PASS/FAIL]
Instance drill-down: [PASS/FAIL]
Operation drill-down: [PASS/FAIL]
Logs link: [PASS/FAIL/NOT AVAILABLE]
Trace link/search: [PASS/FAIL/NOT AVAILABLE]
No data behavior: [expected / unexpected]
Cardinality review: [PASS/FAIL]
Viewer permissions: [PASS/FAIL]
Provisioning/reload: [PASS/FAIL]
Open issues: [details]
Evidence URL (redacted): [URL]
~~~

## 23. Self-assessment questions

1. Why should an investigation path start at service before instance and operation?
2. How do the responsibilities of overview/service detail/instance detail dashboards differ?
3. Distinguish service, instance, pod, and operation.
4. Why must routes be normalized before grouping metrics?
5. How does Variable Name differ from Display Label?
6. Why must `environment` and `cluster` be preserved during drill-down?
7. How do you make the `instance` variable depend on `service`?
8. Why should error ratio be calculated from total errors divided by total requests rather than averaging ratios?
9. Why must histogram buckets be aggregated before `histogram_quantile`?
10. From which field does a Table Data link pull `service`?
11. From where does a Time series Data link pull `instance`?
12. What happens if PromQL `sum` drops labels before creating a Data link?
13. When do you use normalized routes vs. RPC methods?
14. Why are raw URLs/request IDs unsuitable as metric labels?
15. How do you map a metrics `instance` label to a Loki `pod` label?
16. When do you use TraceQL search by service/operation?
17. Why does a trace ID in a log not guarantee the trace still exists in Tempo?
18. How do you preserve time range across dashboard links?
19. Distinguish No data, zero, and query error.
20. Why do Dashboard links not replace RBAC?
21. When do you use `topk` and what are its limits?
22. Why must you check Query inspector after clicking a link?
23. How do you verify the `operation` field still exists after transformations?
24. What evidence is required before concluding an instance is the cause of failures?

## 24. Checklist before publishing application dashboards

1. **Service overview:** has traffic, errors, and latency by service.
2. **Instance detail:** has per-instance/pod breakdown and preserves service scope.
3. **Operation detail:** uses normalized routes/RPC/job operations.
4. **Schema mapping:** `environment`, `cluster`, `service`, `instance`, `operation` are consistent or explicitly mapped.
5. **Variables:** accurate Names, logical dependencies, and sensible refresh behavior.
6. **Time range:** preserves relative/absolute suited to investigation goals.
7. **Data links:** Tables pull row fields; Time series pull series labels.
8. **Queries:** destination queries actually reference variables and preserve required dimensions.
9. **Error ratio:** computed as total errors/total requests, avoiding unweighted averages.
10. **Latency:** uses proper histogram aggregation and consistent units.
11. **Logs:** selectors match real labels; operation filters use real schemas.
12. **Traces:** accurate service/operation attributes; trace IDs used only when real values exist.
13. **No data:** distinguishes zero, null, missing telemetry, and permission/query errors.
14. **Cardinality:** never groups by raw URL, user ID, request ID, or trace ID.
15. **Performance:** caps time ranges, dimensions, refresh rates, and top-N sensibly.
16. **Permissions:** viewers can only read authorized datasources/dashboards.
17. **Security:** no secrets/PII in URLs, labels, or screenshots.
18. **Provisioning:** changes to dashboard links/variables are saved in managed sources.
19. **Testing:** execute the service → instance → operation matrix and verify Query inspector.
20. **Handover:** record UIDs, datasources, variables, label mappings, redacted URLs, and open issues.

**Remember:** A useful application dashboard must guide operators from **the abnormal service** to **the specific instance**, and then to **the problematic operation/route** without dropping `environment`, `cluster`, or `time range`. Use metrics to localize, logs to read events, and traces to inspect request paths; keep required dimensions in queries, configure Data links to pull accurate fields/labels, and verify queries at every destination. When data is insufficient or traces do not exist, state limitations clearly rather than creating the illusion of a complete investigation path.

### Official references

- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Template variables and variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Prometheus — Querying basics and aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/).
- [Grafana — Provision dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).
