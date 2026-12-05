# Avoiding Dashboards with High-Cardinality Tags

## 1. Why Should Dashboards Care About Cardinality?

In a Spring Boot application using **Spring Modulith**, application modules such as **orders**, **payments**, **inventory**, and **notifications** can publish domain events, call other modules' APIs, and process asynchronous work. Operations teams typically build dashboards to monitor published event counts, processing duration, error rates, and active modules.

A useful dashboard must answer operational questions quickly:

- Which module is emitting the most events?
- Which event type spiked abnormally after the latest deployment?
- How are module error rates and processing durations changing?
- When a metric looks abnormal, can we open related traces or logs to investigate?

A common mistake is adding **user ID, order ID, request ID, or trace ID** as a metric tag/label, then creating dashboard variables to filter by those values. Doing so causes every new value to potentially create a new time series. As users and transactions grow, series counts grow alongside them, inflating memory usage, storage capacity, query latency, and monitoring costs.

This lesson **"Avoiding Dashboards with High-Cardinality Tags"** belongs to the **Dashboard** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The goal is to design dashboards around dimensions with bounded value sets, spot queries and dashboard variables that create heavy load, and use logs/traces for drill-down when investigating a specific transaction.

After this lesson, you will be able to:

- Explain metric labels, time series, and cardinality.
- Distinguish cardinality created by instrumentation from the number of results displayed by a dashboard panel.
- Design Spring Modulith dashboards by module, event type, outcome, and environment.
- Write PromQL and Grafana variables using bounded dimensions.
- Recognize dangerous query patterns such as listing all user IDs or grouping by request ID.
- Combine metrics, traces, logs, and exemplars to move from an aggregated chart to a specific case.
- Put guardrails in place in Micrometer, Prometheus, and dashboard review processes.

## 2. Metric Labels and Time Series

A metric typically has a name and a set of key-value labels. In Micrometer, labels are usually called **tags**; when exported to Prometheus, they become **labels**.

Example counter recording domain event publications:

~~~text
module_events_published_total{
  module_identifier="orders",
  module_event_type="OrderPlaced",
  channel="web"
}
~~~

The metric name and label set identify a time series. When the counter increments, new samples are recorded on that same series. If a label changes value, the new combination can create a distinct series.

**Cardinality** is the number of distinct value combinations that can occur for a metric. Given labels with value set sizes V1, V2, ..., Vk respectively, the theoretical upper bound is:

\[
N_{\text{series}} \leq \prod_{i=1}^{k} V_i
\]

Example:

| Label | Possible Value Count |
| --- | ---: |
| `module_identifier` | 5 |
| `module_event_type` | 8 |
| `channel` | 3 |
| `outcome` | 2 |
| Theoretical total combinations | 240 |

240 is an upper bound before accounting for real-world constraints. Not every event type is emitted by every module or every channel.

If you add a `user_id` label with 100,000 users, the upper bound jumps to 24 million combinations. If `request_id` changes on nearly every request, series counts scale with traffic volume rather than architectural size.

### 2.1. Labels That Commonly Have High Cardinality

| Label | Example Values | Why Is It Dangerous? |
| --- | --- | --- |
| `user_id` | UUID or account ID | Value set grows with user count. |
| `order_id` | Order ID | Nearly every transaction introduces a new value. |
| `request_id` | Per-request UUID | Grows with request count. |
| `trace_id`, `span_id` | Tracing IDs | Every trace/span has its own identifier. |
| Email, phone number | Contact values | Both high cardinality and risk of exposing personal data. |
| Raw URL | `/orders/10001`, `/orders/10002` | Every path parameter can create a different label. |
| Exception message | Message text with dynamic data | Unbounded distinct strings. |
| Raw SQL statement | Statements with dynamic literals | Every parameter value can create a new string. |
| File name or session ID | Unique file/session names | Values are generated continuously. |

Labels that are usually easier to keep controlled:

- `module_identifier`: module name declared in the application.
- `module_event_type`: name from a known set of event classes.
- `outcome`: `success`, `failure`, `unknown`.
- `channel`: `web`, `mobile`, `store`.
- `environment`: `dev`, `staging`, `prod`.
- `region`: configured list of regions.
- `http_method`: `GET`, `POST`, `PUT`, `DELETE`.
- `http_route`: route template such as `/orders/{orderId}`, not a URL with concrete IDs.

A label that looks small in a dev environment can still explode in production. Evaluate **maximum value set size and growth rate**, not just a handful of test records.

## 3. How Can Dashboards Make the Problem Worse?

Distinguish two issues:

1. **Cardinality at the metric source:** instrumentation creates many series because labels have too many values. This is the root cause driving up ingestion and storage costs.
2. **Query/dashboard cost:** panels, variables, and filters query too many series or return too many results. Dashboards can slow down Prometheus/backends even though dashboards themselves do not create new labels.

Example of a Grafana variable listing every user ID:

~~~text
Variable: user_id
Query: label_values(module_events_published_total, user_id)
~~~

If the metric holds hundreds of thousands of user IDs, the dropdown must fetch and process a massive value set. Panels using that variable must also query across a high-cardinality dimension. Operators struggle to pick values, the dashboard loads slowly, and the backend executes heavier queries.

A panel like the following is also inappropriate:

~~~promql
sum by (user_id) (
  rate(module_events_published_total[5m])
)
~~~

The query asks the backend to aggregate and return a series per user. `topk(10, ...)` may limit displayed rows, yet **does not delete series already ingested**, does not reduce storage costs, and does not turn the label into a low-cardinality dimension.

### 3.1. Dashboard Anti-Patterns to Avoid

- Dropdown variables listing every `user_id`, `order_id`, `request_id`, or `trace_id`.
- Panels with one line per customer/transaction when the goal is monitoring system health.
- `group by` on unique request, order, or session IDs.
- Broad regex filters matching all values of a high-cardinality label.
- Tables displaying all raw series over a long time range.
- Multiple panels querying the same high-cardinality metric across different label combinations.
- Using exception messages or raw URLs as legends.
- Using `user_id` as a default dashboard variable with an `All` option matching all users.

Dashboards should not become per-record business data query tools. When you need to inspect a single order or request, use trace/log search or an access-controlled business screen.

## 4. Designing Dashboards Around Operational Questions

Before creating a panel, write down the question it must answer. Then choose metrics and labels with bounded value sets.

| Question | Metric / Data Source | Dimensions to Use |
| --- | --- | --- |
| Which module emits the most events? | Spring Modulith event publication counter | module, event type |
| Which channel has an abnormal event surge? | Counter with custom `channel` tag | channel, module |
| Which module has the most processing errors? | Instrumented consumer outcome/error metric | module, outcome, event type |
| Which route has slow HTTP requests? | HTTP server request timer | service, method, route template, status |
| Which module has high processing duration? | Module observation timer if registry exports matching meter | module, invocation type |
| Which modules did a specific request cross? | Trace backend | trace ID in tracing tool |
| Which exception occurred during a request? | Trace/span-correlated logs | trace ID, span ID in log search |

### 4.1. Suggested Dashboard Layout

An overview dashboard for Spring Modulith can be organized into rows:

| Row | Panel | Purpose |
| --- | --- | --- |
| Overview | Request rate, error rate, p95 latency | Assess service health |
| Module | Event publication rate by module | Compare activity across modules |
| Event | Top event types by module | Spot anomalous event flows |
| Processing | Listener success/failure and duration | Track processing results if app instruments consumer metrics |
| Tracing | Links from exemplars or panels to traces | Investigate a specific sample |
| Architecture | Link to module graph or `/actuator/modulith` | Cross-check structural dependencies |

Overview panels should prioritize figures by module, event type, route template, outcome, and environment. An on-call dashboard should quickly answer "which system/module is abnormal?" before opening detailed log/trace search tools.

## 5. Using Spring Modulith Event Metrics Without Dynamic Tags

Spring Modulith provides metrics for domain event publications. Meters can include the aggregated `module.events.published` counter and per-module/event-type individual counters. Default tags describe module and event type, which are dimensions controllable by the application model.

If you need to add a business dimension, use a small predefined value set such as `channel=web|mobile|store` or `outcome=success|failure`. Never add user ID, order ID, or trace ID to counters.

Example of a safe customizer for the `OrderPlaced` event type:

~~~java
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderChannelCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class,
            (event, counter) -> counter.tag(
                "channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            ));
    }
}
~~~

This example assumes `OrderPlaced` has a `channel` field that is an enum with a fixed set of values. Perform null checks or normalize values before publishing the event. The customizer applies to the event's individual counter per the Spring Modulith API; do not assume the new tag automatically appears on every aggregated counter.

Dashboard examples should group by module and event type:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

Metric and label names in Prometheus may be normalized from Micrometer names/tags. Check `/actuator/prometheus` to verify real names in your application before putting queries into a dashboard. If your version or registry uses different names, substitute the observed names/labels.

### 5.1. Measuring Listeners Is a Separate Question

The publication counter tells you an event was published; it does not assert that every listener handled it successfully. If a dashboard needs consumer success/failure, instrument the listener processing point separately using a counter/timer with bounded tags, such as:

- `module_identifier`
- `event_type`
- `outcome`
- `listener_group` if groups are statically declared

Do not attach `event_id`, `user_id`, `order_id`, or exception messages to consumer metric tags. Use logs/traces to inspect details of an individual execution.

## 6. Writing PromQL with Bounded Output

Examples of aggregated dashboard queries:

### 6.1. Event Publication Rate by Module

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
~~~

This panel produces one line per module instead of one line per event/user. If you want to compare event types, you can add `module_event_type` when it is a known, bounded set of events.

### 6.2. Hourly Event Count by Module

~~~promql
sum by (module_identifier) (
  increase(module_events_published_total[1h])
)
~~~

`increase` estimates counter growth over the time window. Use it to show hourly event counts; do not sum both the aggregated counter and per-event counters if they represent the same publications, to avoid double-counting.

### 6.3. HTTP Error Ratio by Route Template

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

This follows common Spring Boot Prometheus metric names; the route label on default HTTP metrics is usually named `uri`. Values of `uri` must be bounded route templates, not URLs containing path IDs. If the application normalizes routes into a separate `http_route` label, replace `uri` with that key. Handle zero denominators when implementing real panels.

### 6.4. p95 HTTP Latency by Route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This query requires histogram buckets and the matching `uri` label to be exported. It computes p95 per route template; never group by `request_id` or `user_id`.

### 6.5. Limiting Results When Top Modules Are Needed

~~~promql
topk(
  10,
  sum by (module_identifier) (
    rate(module_events_published_total[5m])
  )
)
~~~

`topk` is useful to limit displayed modules when many modules exist. However, this only limits panel output; it is **not a fix for cardinality at the source**. If a metric already has millions of series due to user IDs, `topk` does not eliminate ingestion and storage costs.

## 7. Designing Safe Grafana Variables

Dashboards commonly use variables to filter by environment, service, or module. Choose dimensions with small, stable value sets.

| Variable | Suggested Query | Should You Use It? |
| --- | --- | --- |
| `environment` | `label_values(up, environment)` | Yes, if `environment` is a fixed config set |
| `service` | `label_values(up, job)` or normalized `service` label | Yes, if service count is controlled |
| `module` | `label_values(module_events_published_total, module_identifier)` | Yes, if limited to declared modules |
| `event_type` | `label_values(module_events_published_total, module_event_type)` | Yes, if event type set is finite |
| `channel` | `label_values(module_events_published_total, channel)` | Yes, if an enum/allowlist |
| `user_id` | `label_values(metric, user_id)` | No |
| `request_id` | `label_values(metric, request_id)` | No |
| `trace_id` | `label_values(metric, trace_id)` | No |

In Grafana, creating a query variable for `module` can use a query such as:

~~~text
label_values(module_events_published_total, module_identifier)
~~~

Exact syntax depends on the Grafana version and query variable mode. Confirm the label exists on the real metric before saving the dashboard.

### 7.1. Be Careful with `All` Selections and Regexes

If a variable allows `All`, Grafana may substitute a broad regex like `.*`. On high-cardinality labels, this option can force panels to query all series. Even with low-value labels, combining multiple multi-select variables can generate large queries.

Guidelines:

- Enable multi-value only when users genuinely need to compare multiple modules/events.
- Use a custom `All` value suited to the query rather than expanding unnecessarily across unneeded dimensions.
- Choose sensible time ranges; a panel does not need months of raw data to show the last 5-minute trend.
- Set refresh intervals suited to metric update frequency; do not refresh too aggressively just to make a dashboard look real-time.
- Avoid chained variables depending on other high-cardinality variables.
- Do not use ad hoc filters on `user_id`, `request_id`, or `order_id` in general metrics dashboards.

### 7.2. A Dashboard Is Not a Search Tool for Every ID

When an operator needs to find a specific request, use:

- Trace UI to search by trace ID or span conditions.
- Log search to filter by trace ID/span ID and exception text.
- Access-controlled business screens/APIs to look up orders/users.
- Links from metric exemplars to traces if the metrics pipeline and backend support them.

Do not build a metric variable over millions of IDs just to provide a search box. Log/trace tools are built for that detailed querying.

## 8. Connecting Metrics Dashboards to Traces with Exemplars

An **exemplar** is a reference sample attached to a metric observation, usually holding a trace ID so operators can jump from an aggregated chart to a specific trace. An exemplar is not a regular label and does not create a time series per trace ID the way adding trace ID as a metric tag does.

An investigation flow might be:

~~~mermaid
flowchart LR
    A["Dashboard: p95 latency rises"] --> B["Select data point / exemplar"]
    B --> C["Open trace with traceId"]
    C --> D["Inspect module entry spans"]
    D --> E["Search logs by traceId/spanId"]
    E --> F["Cross-check business state"]
~~~

Prerequisites for using exemplars:

- Registry/exporter and metrics backend support exemplars.
- Tracing is configured to produce corresponding trace IDs.
- Dashboard data source has a trace datasource and exemplar link configured.
- The trace still exists in the backend; sampling/retention can cause exemplars to point to traces no longer queryable.

Not every metric or every histogram point carries an exemplar. Check the specific configuration of the Micrometer registry, Prometheus, and Grafana in use.

## 9. Identifying High Cardinality in the System

### 9.1. Checking at the Application

When using Spring Boot Actuator, you can inspect the meter list and tag values:

~~~bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
~~~

The metrics endpoint can display tag keys and available values for a meter. This is the starting point to spot which tag is accumulating a large value set. Results depend on the registry, created meters, and endpoint configuration.

When using the Prometheus registry, inspect output:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Expose only necessary endpoints and restrict access/management networks in production.

### 9.2. Checking Series Counts in Prometheus

Prometheus provides the internal metric `prometheus_tsdb_head_series` for the number of series currently in the head block. You can track total series trends and compare them against deployments or instrumentation changes.

To count series in a metric group, for example:

~~~promql
count({__name__=~"module_events_published.*"})
~~~

To view series counts by module if the label exists:

~~~promql
count by (module_identifier) (
  {__name__=~"module_events_published.*"}
)
~~~

Diagnostic queries should be run selectively and should not be placed on continuously refreshing panels if the query itself is expensive. If you suspect a specific high-cardinality label, inspect metrics/labels in Prometheus TSDB status or your platform's cardinality analysis tool. Do not build a permanent dashboard grouping by the bad label just to monitor it.

### 9.3. Warning Signs

- Series count jumps sharply after adding a new customizer or instrumentation.
- `prometheus_tsdb_head_series` climbs steadily even though module/event type counts have not changed.
- Dashboard variables take a long time to load values.
- Panels display too many legend items or tables have thousands of rows.
- Queries time out or backends return too many samples.
- Application memory grows because the registry retains many meter IDs.
- Ingestion, retention, or storage costs increase without corresponding traffic growth.

## 10. Guardrails in Micrometer

Good dashboard design starts at instrumentation. Do not emit high-cardinality tags and hope the dashboard will filter them out.

### 10.1. Dropping Unsuitable Tags

Micrometer provides `MeterFilter.ignoreTags(...)` to drop tags by key before meters are registered:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricTagGuardConfiguration {

    @Bean
    MeterFilter ignoreIdentityTags() {
        return MeterFilter.ignoreTags("userId", "requestId", "traceId");
    }
}
~~~

This is an extra safety layer. Fix the instrumentation/customizer source first, because global filters can affect other meters and key names must match actual tag keys exactly (e.g., `user_id`).

### 10.2. Capping Value Sets of a Tag

For tags expected to have small cardinality, you can use `MeterFilter.maximumAllowableTags(...)`:

~~~java
@Bean
MeterFilter limitChannelValues() {
    return MeterFilter.maximumAllowableTags(
        "module.events.published.",
        "channel",
        4,
        MeterFilter.deny()
    );
}
~~~

This example caps `channel` at four distinct values on meters matching the prefix. When the cap is exceeded, new meters with out-of-bounds tag values can be denied by the filter. Denied data will not be recorded; therefore add logging/alerts and choose caps aligned with business allowlists.

Filters do not replace proper tag design. Do not set an arbitrarily high cap to legitimize a `user_id` tag.

## 11. Naming Conventions and Panel Design Rules

| Element | Do | Avoid |
| --- | --- | --- |
| Metric name | Stable name reflecting what is measured | Embedding user/order/request IDs in the name |
| Label/tag | Module, event type, outcome, channel | Unique IDs, raw URLs, dynamic messages |
| Legend | Display module or route template | Displaying every user ID |
| Variable | Environment, service, module, event type | User ID, trace ID, session ID |
| Panel | Aggregate along bounded business dimensions | One row/series per transaction |
| Time range | Matched to the dashboard's purpose | Scanning unnecessary long-term data |
| Drill-down | Exemplar, trace, or log search links | Adding every identifier into metric labels |
| Alert | Thresholds on rate, ratio, latency, or errors | Per-user or per-order alerts |

On-call dashboards should have few panels with clear goals. A good panel has a title stating the metric, unit, grouping dimensions, and time range. Legends should aid comparing modules, not force viewers to parse thousands of series.

## 12. Process for Refactoring a Dashboard Using High-Cardinality Tags

If you discover a dashboard with a `user_id` variable or a panel grouping by `request_id`, handle it in this order:

1. **Find the tag source:** identify which metric carries that label and which customizer/instrumentation produces it.
2. **Measure impact:** check series count, memory, scrape samples, query latency, and when growth started.
3. **Fix instrumentation:** remove dynamic IDs from metric tags/names; replace with bounded enums or business categories if a valid aggregation question exists.
4. **Fix queries:** aggregate by module, event type, outcome, or channel.
5. **Fix dashboard variables:** remove variables listing dynamic IDs; keep only small-value-set variables.
6. **Redirect drill-down needs:** use trace/log search or access-controlled business screens.
7. **Verify new data:** inspect `/actuator/metrics`, `/actuator/prometheus`, series counts, and panels after deployment.
8. **Handle historical data:** retention and cleanup of old series depend on the backend; removing a label in code does not automatically delete stored data.
9. **Add review gates:** require declaring expected cardinality for new metric tags and reviewing dashboard queries/variables.

## 13. Example Overview Dashboard for Spring Modulith

A design might use bounded variables:

~~~text
environment: dev | staging | prod
service: shop-backend | payment-worker
module: orders | payments | inventory | notifications
event_type: OrderPlaced | PaymentAuthorized | StockReserved
channel: web | mobile | store
~~~

Panels:

| Panel | Query / Source | Legend |
| --- | --- | --- |
| Event publication rate | `rate` of publication counter | `module` |
| Event type distribution | `sum by (module_identifier, module_event_type)` | `module + event type` |
| HTTP error ratio | HTTP request metrics | `route template` |
| HTTP p95 latency | HTTP timer histogram | `route template` |
| Listener outcomes | Consumer metrics if instrumented | `module + outcome` |
| Module invocation duration | Observation timer if registry exports matching meter | `module` |
| Trace drill-down | Exemplar / trace datasource | trace opened in backend |

The table above is a design template. Exact metric/label names must be verified against your registry and Spring Boot/Spring Modulith version. Do not assume every project automatically includes consumer outcome metrics or module duration histograms; if needed, instrument them explicitly with bounded tags.

The module graph can be viewed at `/actuator/modulith` when the corresponding endpoint and integration are configured. The dashboard can link to that endpoint or module graph documentation so operators can compare static structure against modules appearing in metrics/traces.

## 14. Pre-Publish Dashboard Checklist

| Question | Passing Criterion |
| --- | --- |
| Which operational question does each panel answer? | Every panel has a clear goal |
| Do labels have bounded value sets? | Backed by enums, allowlists, or architectural bounds |
| Are any unique IDs in metric tags/names? | No user/order/request/trace/session IDs |
| Are URLs normalized? | Route templates used instead of dynamic paths |
| Do variables list too many values? | Only `environment`/`service`/`module`/`event`/`channel` used |
| Can multi-select and `All` over-expand queries? | Bounded with appropriate time ranges |
| Do any queries group by high-cardinality labels? | No |
| Is `topk` mistaken for a cardinality fix? | Display limit clearly distinguished from source series count |
| Are drill-down links present? | Traces/logs/exemplars used for specific cases |
| Were series counts and query latency checked? | Trends inspected before and after changes |
| Is sensitive data controlled? | No PII/tokens leaked via labels, logs, or dashboards |
| Were endpoints checked? | Actuator/Prometheus open only to authorized users and networks |

## 15. Takeaway

**A good dashboard uses low-cardinality dimensions to summarize system health.** In Spring Modulith, module identifier, event type, outcome, and channel are useful dimensions when their value sets are controlled. User IDs, order IDs, request IDs, trace IDs, session IDs, and dynamic strings should never become metric tags or dashboard variables.

Dashboards can make queries heavier if they list too many values or group by high-cardinality labels, yet the root cause usually lies in instrumentation generating too many series. `topk` only caps displayed results; it does not remove ingested series. Fix the metric source, constrain variables, and aggregate by module/event type.

When you need to investigate a specific request or user, pivot from the dashboard to trace/log search or access-controlled business data. Combining event metrics, module spans, exemplars, and the module graph lets you track system-wide trends and zoom into a single journey without forcing the metric backend to store a series per identifier.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): event publication metrics, module observations, and module metadata.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, Actuator metrics, and export.
- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter ID, tags, and cardinality.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `ignoreTags` and `maximumAllowableTags`.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): time series identified by metric name and label set.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, aggregation, and PromQL.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): query variables and label values.
- [Grafana — Prometheus exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): linking metric samples to traces.

> **Limitations:** Metric and label names in PromQL examples follow common Prometheus conventions for illustration; verify actual `/actuator/prometheus` output before using them. Exemplar capabilities, variable queries, and Actuator endpoints depend on the registry, backend, and version. This lesson belongs to STEP 4; technical review and content refactoring will be performed in the next QA step.
