# Dashboard by Event Type

## 1. Objectives

A Spring Boot application organized into application modules such as `orders`, `inventory`, and `payments` can publish multiple domain events within a single business flow. As traffic grows, the development team needs to know which event types occur most frequently, which modules are emitting events, how publication rates change over time, and whether any critical event type suddenly stops appearing.

Inspecting individual meters in Actuator is suitable for quick diagnostics, but makes it difficult to track trends and compare many event types. **A dashboard by event type** brings this data together into panels with filters, time-series charts, ranking tables, and alerts. Operations teams can use the dashboard to spot unusual changes in event publication activity.

This lesson **"Dashboard by Event Type"** belongs to the **Dashboard** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Explain the two families of Spring Modulith event publication counters.
2. Choose the aggregated metric for grouping by event type.
3. Connect Spring Boot Actuator with Prometheus and Grafana.
4. Write PromQL queries for rates, total event counts, and distribution by module.
5. Create Grafana variables to filter by job, module, and event type.
6. Design panels tailored to operational questions.
7. Distinguish event publication from listener completion and business outcomes.
8. Control cardinality, avoid double-counting, and configure alerts aligned with business expectations.
9. Validate the dashboard using sample data and handle no-data cases.

> **Scope:** This lesson uses Spring Modulith event metrics, Spring Boot Actuator, Prometheus, and Grafana. Metric/label names in Prometheus examples are normalized forms and may vary by registry/version. Inspect your application's scrape endpoint before copying PromQL verbatim. Illustrative numbers and charts are not output from a running system.

## 2. Understanding Event Metrics Data Before Building the Dashboard

### 2.1. Spring Modulith Provides Two Counter Families

Spring Modulith records event publications using two kinds of meters:

| Meter Name in Micrometer | Meaning | Default Tags |
| --- | --- | --- |
| `module.events.published` | Aggregated counter of event publications in the application | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Individual counter for a specific event type of a module | `module.identifier`, `module.name` |

The aggregated metric is the right choice for building a dynamic dashboard by event type because the event type resides in the `module.event.type` tag. A single query can group by that tag without knowing every event name ahead of time.

Individual metrics place the module identifier and simple event type into the **meter name**. They are useful when you need to drill down into a specific event or attach extra domain tags via `ModulithEventMetricsCustomizer`. However, individual metrics lack a default event type tag for querying generically by a single label.

### 2.2. Why Should the Main Dashboard Use the Aggregated Metric?

Suppose the application publishes three event types:

- `OrderPlaced` from the `orders` module.
- `StockReserved` from the `inventory` module.
- `PaymentAuthorized` from the `payments` module.

The aggregated metric can be represented conceptually as:

```text
module.events.published{
  module.event.type="OrderPlaced",
  module.identifier="orders",
  module.name="Orders"
}

module.events.published{
  module.event.type="StockReserved",
  module.identifier="inventory",
  module.name="Inventory"
}

module.events.published{
  module.event.type="PaymentAuthorized",
  module.identifier="payments",
  module.name="Payments"
}
```

This describes the data dimensions; actual event type values depend on how the Spring Modulith version in use represents the type. Check `availableTags` or scrape output to verify real values.

With a single metric name and an event type tag, Grafana can build dynamic dropdowns, time-series charts by event type, and top event type ranking tables.

### 2.3. Do Not Sum Both Counter Families Together

The same event publication can be reflected in both the aggregated counter `module.events.published` and its corresponding individual counter `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`.

If a dashboard sums both families to compute "total events", counts can be **double-counted**. Choose one family as the primary source for each calculation. This lesson uses the aggregated counter for the event-type dashboard.

### 2.4. Publication Does Not Mean Listener Execution Succeeded

The metric name is `published`. It reflects that event publication was recorded, not that:

- A listener has started running.
- A listener has completed successfully.
- The listener's transaction committed.
- A downstream task completed.
- The final order/payment state is valid.

The Spring Modulith Event Publication Registry tracks the publication/listener lifecycle separately. In versions supporting newer lifecycle states, publications may have states such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, or `FAILED`. To observe completion/failure, use registry data or dedicated business metrics; do not infer it from publication counters.

### 2.5. What Questions Does the Dashboard Answer?

| Operational Question | Suitable View |
| --- | --- |
| Which events were published most during the time range? | Bar chart / top-N by event type |
| How does the publish rate of each event change? | Time series by event type |
| Which modules generate the largest event volume? | Stacked time series by module |
| Which event types make up the largest share? | Table or pie/donut by total count |
| Did a critical event suddenly stop appearing? | Alert based on business expectation/frequency |
| Which target is not being scraped? | Dedicated scrape health panel |
| Did listeners finish processing the events? | Event Publication Registry or separate outcome metric |

Each panel should answer one question, with a clear time scope and unit. Do not use a single panel to replace every perspective.

## 3. Data Architecture for the Dashboard

### 3.1. Flow from Application to Grafana

```mermaid
flowchart LR
    APP["Spring Boot + Spring Modulith"] --> ACT["Micrometer MeterRegistry"]
    ACT --> EP["/actuator/prometheus"]
    EP --> PROM["Prometheus scrape"]
    PROM --> DS["Grafana Prometheus data source"]
    DS --> DASH["Event type dashboard"]
```

Role of each component:

- **Spring Modulith:** registers event publication counters.
- **Micrometer MeterRegistry:** holds meters and tags in the application.
- **Spring Boot Actuator:** exposes metrics endpoints for diagnostics and scraping.
- **Prometheus registry:** converts meters into Prometheus format.
- **Prometheus:** scrapes each application instance and stores time series.
- **Grafana:** queries Prometheus and renders panels, variables, and alert rules.

Grafana does not read `MeterRegistry` inside the JVM directly. It queries a datasource, typically Prometheus or a PromQL-compatible backend.

### 3.2. Required Dependencies

Gradle example for a Spring Modulith application:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Enable Spring Modulith module actuator and observability support.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Registry to expose metrics in Prometheus format.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Use a compatible Spring Boot BOM and Spring Modulith BOM to manage versions. If the project already declares Actuator/Modulith observability separately, do not add redundant starters.

`spring-modulith-starter-insight` provides Spring Modulith's actuator and observability support. The Prometheus registry is a separate component for scraping metrics. Having the Insight starter without the Prometheus registry is not enough to expose the Prometheus scrape format.

### 3.3. Exposing Required Endpoints

Example local/staging configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
```

- `/actuator/metrics` is used to inspect meter names and tags inside the application.
- `/actuator/prometheus` provides the scrape format for Prometheus.
- `/actuator/modulith` presents the module structure if actuator support is enabled.

Only expose required endpoints and protect them with appropriate network policies/Spring Security. Do not open management endpoints publicly just for Grafana access; Prometheus scraping should traverse a controlled monitoring network.

### 3.4. Configuring Prometheus Scraping

Example `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: "shop-service"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "shop-service:8080"
```

The host/port must be reachable from Prometheus. In Kubernetes, service discovery is typically used instead of a static targets list. Each application instance must be scraped properly so Prometheus retains `job` and `instance` labels.

### 3.5. Connecting Grafana to Prometheus

In Grafana:

1. Open **Connections → Data sources**.
2. Add a **Prometheus** datasource.
3. Enter the Prometheus URL reachable by Grafana.
4. Save and test the connection.
5. Create a new dashboard and select this datasource in your panels.

If Grafana and Prometheus run in separate containers/networks, the datasource URL must use the appropriate internal hostname. `localhost` inside a Grafana container refers to the Grafana container itself, not necessarily Prometheus or the host machine.

## 4. Discovering Actual Metric Names and Tags

### 4.1. Viewing Meter Names in Actuator

Call the metrics endpoint:

```bash
curl -s http://localhost:8080/actuator/metrics
```

Look up the aggregated meter:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

Illustrative result:

```json
{
  "name": "module.events.published",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 1250.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.event.type",
      "values": ["OrderPlaced", "StockReserved"]
    },
    {
      "tag": "module.identifier",
      "values": ["orders", "inventory"]
    },
    {
      "tag": "module.name",
      "values": ["Orders", "Inventory"]
    }
  ]
}
```

This is a hypothetical response. A meter may appear only after the application has published the corresponding event type. If no events have been published yet, the endpoint may not list the expected meter or tag values.

### 4.2. Filtering an Event Type with Actuator

You can drill down by tag:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced"
```

You can filter further by module identifier:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced&tag=module.identifier:orders"
```

The meter name used in Actuator is the original Micrometer name with dots. In Prometheus, naming conventions may normalize dots into underscores. Do not use the Prometheus-normalized name when calling the Actuator metrics endpoint.

### 4.3. Inspecting Scrape Output

Call:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

An illustrative output:

```text
# TYPE module_events_published_total counter
module_events_published_total{
  module_event_type="OrderPlaced",
  module_identifier="orders",
  module_name="Orders"
} 1250.0
```

Hypothetical example of Prometheus naming conventions:

| Micrometer Name/Key | Common Prometheus Name/Label |
| --- | --- |
| `module.events.published` | `module_events_published_total` |
| `module.event.type` | `module_event_type` |
| `module.identifier` | `module_identifier` |
| `module.name` | `module_name` |

Exact names depend on the registry, version, and naming convention. **Use the actual output of `/actuator/prometheus` as the source of truth** before writing queries. If the real metric lacks the `_total` suffix, adjust your PromQL to match the scraped name.

### 4.4. Verifying Event Type Tag Values

The `module.event.type` tag represents the type of event emitted. Values may appear as simple names or whatever type format the version/configuration uses. Do not assume it is always a fully qualified class name or always a simple class name.

Record some real values from Actuator/Prometheus, for example:

```text
module_event_type="OrderPlaced"
module_event_type="StockReserved"
module_event_type="PaymentAuthorized"
```

Then use those exact values in dashboard variables, queries, alerts, and operational runbooks.

## 5. Designing the Dashboard by Event Type

### 5.1. Overall Layout

An easy-to-use dashboard can be organized into rows:

```text
DASHBOARD: Event publications

[Filters: environment | job | module | event type | time range]

ROW 1 - Overview
  Total publications | Active event types | Publishing modules

ROW 2 - Trend
  Event publication rate by event type

ROW 3 - Distribution
  Top event types | Event volume by module and type

ROW 4 - Drill-down
  Event type table | Module × event type detail

ROW 5 - Telemetry health
  Prometheus target health | Last scrape / missing series
```

Not every application has labels like `environment` or `cluster`. Only create filters when those labels exist in actual Prometheus series.

### 5.2. Overview Row

Stat panels can display:

- **Total publications:** total event publications during the selected time range.
- **Active event types:** number of event types with data during the time range.
- **Publishing modules:** number of modules that published events during the time range.

These panels are statistics over the time window, not listener status. When there is no data, display `No data` or a default value with an explanation; do not treat the absence of an event type as an error if the business domain does not expect it to appear.

### 5.3. Trend Row

Use a Time series panel to view event publication rates by event type. You can enable legends by event type name and use a stacked display when you want to see total volume by type.

A chart should have:

- Units of events/second when using `rate`.
- Clear time range and query window.
- Legend by event type.
- Module/job filters if needed.
- Tooltips allowing inspection of individual series when many event types exist.

If there are too many event types, display only top-N or let users select event types via a variable; do not create a single panel with hundreds of unreadable series.

### 5.4. Distribution Row

Use a Bar chart/Table to answer:

- Top 10 event types by publish count in the time range.
- Event counts by module and event type.
- Share of each event type in total publication volume.

Pie/donut charts are only suitable when the number of event types is small and viewers need to compare proportions. When there are many event types, a ranking table or bar chart is easier to read.

### 5.5. Drill-Down Row

A table may include these columns:

| Column | Meaning |
| --- | --- |
| Event type | Value of `module_event_type` |
| Module | `module_identifier` |
| Publications | Total increase in the selected range |
| Rate | Recent average rate |
| Share | Percentage of total event publications |
| Target | Job/instance if scrape investigation is needed |

Do not include `instance` in an overview table if the goal is to view service-wide volume; it makes the table long and repeats the same event type across many instances. Use `instance` in a dedicated drill-down panel.

## 6. PromQL for the Dashboard

The queries below assume the scraped name is `module_events_published_total` and labels are `module_event_type` and `module_identifier`. If actual output differs, replace metric/label names before using them.

### 6.1. Total Event Publication Rate

```promql
sum(
  rate(module_events_published_total[$__rate_interval])
)
```

This query sums the counter increase rate across all event types, modules, and instances. The unit is **publications per second**.

Use `rate` on counters instead of taking differences manually. The function handles counter resets caused by instance restarts; apply `rate` before aggregation so Prometheus detects resets on each individual series.

### 6.2. Rate by Event Type

```promql
sum by (module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
```

This is the main query for the **Event publication rate by event type** Time series. Each output series corresponds to one event type. `sum by` merges instances and modules sharing the same event type label.

If the same event type can be emitted by multiple modules, this aggregation merges them. To retain the module dimension as well, use the next query.

### 6.3. Rate by Module and Event Type

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
```

Use for stacked time series or detailed tables. The query preserves two classification dimensions:

- `module_identifier`: module publishing the event.
- `module_event_type`: type of event published.

You can switch `module_identifier` to `module_name` if you want display names, though the technical identifier is usually more stable for queries and alerts.

### 6.4. Total Publications by Event Type Over a Time Range

```promql
sum by (module_event_type) (
  increase(module_events_published_total[$__range])
)
```

`increase` estimates counter growth over the currently selected dashboard time range. Results may be decimals because Prometheus extrapolates to the window boundaries; this is normal behavior for the function.

Use this query for Bar charts/Tables with query type **Instant** to get a single total value for the selected time range. If run as a range query, Grafana re-evaluates the `$__range` window at every step, which changes the chart's meaning away from "total across the entire selected range".

### 6.5. Top 10 Event Types

```promql
topk(
  10,
  sum by (module_event_type) (
    increase(module_events_published_total[$__range])
  )
)
```

Use an Instant query for top-N tables or bar charts. `topk` selects the 10 event types with the largest volume in the selected range.

Top-N reflects **volume**, not necessarily importance. A rare yet critical event may need its own panel or alert according to business expectations.

### 6.6. Event Type Share

Conceptual query to compute each event type's share of total publications:

```promql
100 *
sum by (module_event_type) (
  increase(module_events_published_total[$__range])
)
/
scalar(
  sum(increase(module_events_published_total[$__range]))
)
```

Use an Instant query for Pie/Donut or Table panels. When total volume is 0 or no series exist in the selected range, the result may not produce useful values; configure the panel to show `No data` rather than interpreting every type as 0%.

### 6.7. Total Publications by Module

```promql
sum by (module_identifier) (
  increase(module_events_published_total[$__range])
)
```

This query is useful for a Bar chart comparing modules. If you want to see which event types make up each module's volume, retain both labels:

```promql
sum by (module_identifier, module_event_type) (
  increase(module_events_published_total[$__range])
)
```

### 6.8. Counting Active Event Types

```promql
count(
  sum by (module_event_type) (
    increase(module_events_published_total[$__range])
  ) > 0
)
```

The result is the number of event types with positive growth in the selected window. This represents "active event types in the range", not the total number of event classes declared in source code.

### 6.9. Filtering by Job/Module/Event Type

When Grafana defines `job`, `module`, and `event_type` variables:

```promql
sum by (module_event_type) (
  rate(
    module_events_published_total{
      job=~"$job",
      module_identifier=~"$module",
      module_event_type=~"$event_type"
    }[$__rate_interval]
  )
)
```

With variables supporting multi-value/All, the regex operator `=~` allows selecting one or multiple values. Configure the All value as `.*` if you want to bypass filtering along that dimension.

### 6.10. Checking Scrape Health

To check whether Prometheus is scraping active targets:

```promql
up{job=~"$job"}
```

A value of `1` means the target was scraped successfully at the last scrape; `0` means the scrape failed. This reflects target health, not event publication health.

If the target is down, event metrics may have no new samples even while the application continues processing business work. The dashboard should separate the scrape health panel from event volume panels so viewers do not confuse the two causes.

## 7. Creating Variables in Grafana

### 7.1. The `job` Variable

Create a query variable:

| Field | Value |
| --- | --- |
| Name | `job` |
| Type | Query |
| Data source | Prometheus |
| Query type | Label values |
| Metric | `module_events_published_total` |
| Label | `job` |
| Multi-value | Enable if needed |
| Include All | Enable if needed; All value is `.*` |

If your Prometheus uses a different label to identify the application, replace `job` with the real label such as `application` or `service`. Do not assume every system has a `service` label.

### 7.2. The `module` Variable

Create a second variable:

| Field | Value |
| --- | --- |
| Name | `module` |
| Query type | Label values |
| Metric | `module_events_published_total` |
| Label | `module_identifier` |

This variable supplies the list of module identifiers that have event publications in Prometheus data. If you want to show friendly names, you can create a variable from `module_name` or use mapping/aliases in the panel.

### 7.3. The `event_type` Variable

Create a variable for event types:

| Field | Value |
| --- | --- |
| Name | `event_type` |
| Query type | Label values |
| Metric | `module_events_published_total` |
| Label | `module_event_type` |
| Multi-value | Enable if needed |
| Include All | Enable if needed; All value is `.*` |

Grafana supports **Label values** query variables to retrieve available label values. In newer UI versions, select the proper query type and label field; you do not necessarily have to use the classic `label_values(metric, label)` syntax.

### 7.4. Using Variables in Panel Queries

After creating the variables, queries can filter with them:

```promql
sum by (module_event_type) (
  rate(
    module_events_published_total{
      job=~"$job",
      module_identifier=~"$module",
      module_event_type=~"$event_type"
    }[$__rate_interval]
  )
)
```

If variables contain special characters or multiple selected values, use the appropriate Grafana variable interpolation escaping format. Inspect the rendered query in Query Inspector to verify the regex filter is correct.

### 7.5. When to Use Repeating Panels?

Grafana can repeat a panel for each value of a multi-value variable. For example, create a rate panel by event type and repeat by `event_type` to get a separate panel per type.

Use this only when the number of event types is small and intentional. With dozens or hundreds of types, repeating panels create an overly long dashboard and increase query count. In that case, use a single Time series with legends by event type, top-N, or dropdown filters.

## 8. Configuring Each Key Panel

### 8.1. Stat: Total Publications

- **Title:** Total event publications
- **Visualization:** Stat
- **Query:** `sum(increase(module_events_published_total[$__range]))`
- **Query type:** Instant
- **Unit:** `short` or `events`
- **Description:** Total number of event publications in the selected time range.

If the actual Prometheus metric name differs, substitute the name verified at `/actuator/prometheus`. Do not sum the aggregated counter together with individual per-event counters.

### 8.2. Time Series: Rate by Event Type

- **Title:** Event publication rate by type
- **Visualization:** Time series
- **Query:** `sum by (module_event_type) (rate(module_events_published_total[$__rate_interval]))`
- **Query type:** Range
- **Unit:** `events/sec`
- **Legend:** `{{module_event_type}}`
- **Display:** Lines or stacked area if you need to see volume share over time.

If many series overlap, add an event type variable and select only key types by default. Do not hide the legend completely because viewers need to know which line belongs to which event.

### 8.3. Bar Chart: Top Event Types

- **Title:** Top event types by publication count
- **Visualization:** Bar chart
- **Query:** `topk(10, sum by (module_event_type) (increase(module_events_published_total[$__range])))`
- **Query type:** Instant
- **Unit:** `events`
- **Category:** `module_event_type`
- **Value:** result value

Sort descending by count. If you want to see top event types within each module, keep `module_identifier` in the grouping and design the panel by module/event type pairs.

### 8.4. Stacked Time Series: Module × Event Type

- **Title:** Event publication rate by module and type
- **Visualization:** Time series
- **Query:** `sum by (module_identifier, module_event_type) (rate(module_events_published_total[$__rate_interval]))`
- **Legend:** `{{module_identifier}} / {{module_event_type}}`
- **Display:** Stacked if you want to see overall volume and each pair's contribution.

Stacking helps show the big picture, but can obscure fluctuations in a smaller series. Allow toggling stacking off or filtering to a single module/event type during investigation.

### 8.5. Table: Event Type Detail

Use an Instant query:

```promql
sum by (module_identifier, module_event_type) (
  increase(module_events_published_total[$__range])
)
```

Display columns:

- `module_identifier`
- `module_event_type`
- Value renamed to `Publications`

You can add a second query for recent rate and join on labels in a Grafana transformation if needed. Do not merge queries with different labels without verifying join keys; an improper join can duplicate rows or drop event types.

### 8.6. Donut: Event Type Share

Use the share query from section 6.6, select Pie chart with Display name set to event type. A donut chart only works well when the number of event types is moderate; with many types, thin slices are hard to distinguish. Use a table or top-N instead when needed.

### 8.7. Scrape Health: Targets

- **Title:** Prometheus scrape health
- **Visualization:** Stat or Table
- **Query:** `up{job=~"$job"}`
- **Value mapping:** `1 → UP`, `0 → DOWN`

If a target does not appear in the query, check service discovery/scrape config; a non-existent target can produce `No data` rather than a `DOWN` value.

## 9. Reading the Dashboard with the Right Semantics

### 9.1. Rate and Count Are Different Measurements

- `rate(counter[window])` represents the average per-second rate of increase in the window.
- `increase(counter[window])` represents the estimated growth over the window.
- Raw counter values are cumulative totals since startup/meter registration; they are unsuitable for direct comparison across restarted instances.

Use `rate` to inspect trends and `increase` to inspect totals over a range. Prometheus automatically handles counter resets in both functions.

### 9.2. Apply Rate Before Aggregating

Correct:

```promql
sum by (module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
```

Do not aggregate counters across instances first and then take `rate`. When one instance restarts and its counter resets, the calculation can no longer handle resets properly for each underlying series.

### 9.3. Choosing an Appropriate Rate Window

Grafana provides `$__rate_interval` to adjust the rate window according to the time range and scrape interval. This is usually the convenient choice for dashboard panels.

If you use a fixed window such as `[1m]` while the scrape interval is 60 seconds, there may not be enough samples to compute a rate. Choose a window long enough relative to the scrape interval and traffic characteristics; for infrequent events, too short a window makes the chart choppy or full of gaps.

### 9.4. Counter Resets When an Instance Restarts

A counter can return to 0 after an application restart. That is why you use `rate`/`increase` instead of subtracting two counter values manually. If the dashboard displays a negative spike or abnormal values, check whether the query applies counter functions in the right order and whether scrape targets changed.

### 9.5. No Data Is Not the Same as Zero

Different cases:

- **Zero:** Series exist and the increase in the window equals 0.
- **No data:** No matching series/samples exist for the query to return results.
- **Target down:** Prometheus scrape failed, `up` equals 0.
- **Target missing:** Target is no longer in service discovery or the query does not match labels.

A new event type that has never been published may not have a series yet. You cannot conclude it has zero publications solely from an empty query result. Dashboards should distinguish `No data` from zero and include a scrape health panel.

## 10. Alerting by Event Type

### 10.1. Alert Only When Expectations Are Clear

Not every event type must appear continuously. For example, `OrderPlaced` may have steady traffic, whereas `YearlySettlementStarted` only occurs on schedule. A "no events in 5 minutes" alert will cause false positives if the event is not expected during that period.

Before creating an alert, determine:

- Is the event type a continuous stream or scheduled?
- Are there operating hours/seasonality?
- Can one module or multiple instances publish it?
- What delay between publications is acceptable?
- Does `No data` mean no publications, or that the target is not being scraped?
- Who receives the alert and what action is expected?

### 10.2. Example Alert When an Expected Event Type Stops Appearing

If the metric series already exists and the event type must have publications in every 15-minute window, you can use:

```promql
sum(
  increase(
    module_events_published_total{
      job="shop-service",
      module_event_type="OrderPlaced"
    }[15m]
  )
) == 0
```

If the series has never appeared, the expression may return no data instead of zero. You must define a separate policy for handling missing series, such as checking `absent_over_time` or verifying target scrape health. Do not treat no data as zero without an explicit rule.

### 10.3. Alert When Scrape Target Is Down

```promql
up{job="shop-service"} == 0
```

This is a scrape health alert, not an event-type alert. Separating them lets the responder know whether the application is failing to be scraped or events genuinely stopped being emitted.

### 10.4. Alerting on Sudden Spikes

You can use hourly/daily baselines or rate thresholds validated by the operations team to detect abnormal increases in event volume. There is no single publications/second threshold valid for every application. Consider business traffic, batch schedules, campaigns, and retry behavior before enabling alerts.

### 10.5. Do Not Infer Listener Failure from the Publication Dashboard

If event publications rise while listeners fail to complete, this dashboard can still look normal. Use the Event Publication Registry, `FAILED` status, or application-emitted outcome metrics to monitor listener processing. The publication dashboard reflects only the input side of the event flow.

## 11. Cardinality and Tag Quality

### 11.1. The Event Type Tag Has a Bounded Value Set

`module.event.type` typically represents the set of event classes defined in code. This is a suitable classification dimension for an event-type dashboard when the number of types is managed.

Do not attach dynamic values such as:

- A unique `event.id` per publication.
- `order.id` or `customer.id`.
- Raw payloads, error messages, or timestamps.
- URLs containing transaction IDs.

These values make time series grow with every event and consume excessive Prometheus/Grafana resources.

### 11.2. Customizers Affect Individual Counters

`ModulithEventMetricsCustomizer` lets you add domain-specific tags to **individual per-event-type counters**. For example, a bounded channel enum can be useful when drilling down into an individual metric.

However, this customizer does not mean custom tags automatically appear on the aggregated `module.events.published` metric. If the primary dashboard uses the aggregated metric, verify that meter's tags and choose the right data source.

### 11.3. Do Not Duplicate the Module Dimension

The aggregated metric already includes `module.identifier` and `module.name`. There is no need to add another custom tag containing the same module info. If a custom tag uses dynamic module names or non-standard variants, the dashboard can generate duplicate-meaning series.

### 11.4. Limiting Series Count in the Dashboard

One `event type × module × job × instance` multiplies into many series. As instance counts grow, series counts grow too. Dashboards should aggregate away unnecessary labels in overview panels and keep `instance` only in drill-down panels.

Do not use `count(metric)` to measure event publication volume; it counts the number of series. Use `increase` to compute publications in a window and `rate` to view the rate.

## 12. Testing the Dashboard Before Production Use

### 12.1. Checking the Metric Source

1. Start the application with Spring Modulith observability and the Prometheus registry.
2. Publish at least two different event types through real flows.
3. Call `/actuator/metrics/module.events.published`.
4. Confirm `module.event.type` and `module.identifier` appear in `availableTags`.
5. Call `/actuator/prometheus`.
6. Confirm the actual metric name and label names.
7. Verify the Prometheus target is in `UP` state.

Do not create mock meters using a standalone `SimpleMeterRegistry` and conclude that real auto-configuration works. Verify the application's Spring-managed registry.

### 12.2. Testing PromQL Independently Before Creating Panels

In the Prometheus expression browser or Grafana Explore, run sequentially:

```promql
module_events_published_total
```

```promql
sum by (module_event_type) (
  increase(module_events_published_total[1h])
)
```

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

Verify label names, series counts, and sensible results before copying queries across multiple panels.

### 12.3. Using Intentional Test Fixtures

For example, generate publications:

| Event Type | Module | Assumed Publish Count |
| --- | --- | ---: |
| `OrderPlaced` | `orders` | 120 |
| `OrderCancelled` | `orders` | 12 |
| `StockReserved` | `inventory` | 115 |
| `PaymentAuthorized` | `payments` | 110 |

The numbers above are fixtures for testing the dashboard. Expected results:

- Total publications equals the sum of fixture-generated events within the same metric scope.
- Top event types display in the correct order.
- Filtering by module `orders` keeps only the two event types belonging to `orders`.
- Filtering by `StockReserved` displays only the selected event type.
- Time series rises as the fixture emits additional events.
- No series exist per event UUID.

### 12.4. Testing Multiple Instances

Run or simulate multiple targets to verify:

- Prometheus scrapes all instances.
- Aggregated panels do not undercount instances.
- Instance drill-down panels display appropriate labels.
- When one instance restarts, `rate`/`increase` does not produce false negative results.
- When a target is down, the `up` panel surfaces the issue separately.
- The same instance is not accidentally scraped by two jobs.

### 12.5. Testing Grafana Variables

Select each variable:

- `job` selects one service/job.
- `module` selects one module.
- `event_type` selects one event type.
- Select multiple event types if multi-value is enabled.
- Select All and verify the All regex value works.
- Change the time range and verify `$__range`/`$__rate_interval` queries render properly.

Use Query Inspector to inspect the final PromQL after Grafana substitutes variables.

## 13. Diagnosing Missing Data or Wrong Numbers on the Dashboard

| Symptom | Possible Cause | Troubleshooting Direction |
| --- | --- | --- |
| Metric missing in Prometheus | Missing registry or endpoint not exposed | Dependencies, scrape endpoint, target |
| Metric exists but lacks event type label | Viewing individual counter or a different metric | Use aggregated `module.events.published` |
| Grafana query returns No data | Wrong metric/label name or no publications yet | Scrape output, query browser, time range |
| Actuator has meter but Prometheus does not | Registry/exporter inactive or wrong scrape | Prometheus dependency, target, endpoint |
| Dashboard double-counts | Summing aggregated counter and individual counters | Choose only one counter family |
| Event type dropdown is empty | Query variable uses wrong label or metric | Label values query, metric selector |
| All filter does not work | Incorrect multi-value/All configuration | `=~`, All value `.*`, Query Inspector |
| Rate panel has gaps | Rate window too short or sparse scrapes | `$__rate_interval`, scrape interval |
| Panel spikes after restart | Query does not handle counter resets properly | `rate`/`increase` before aggregation |
| Total count differs from fixture | Insufficient scrapes, wrong range, or duplicate/missing targets | Scrape interval, range, targets |
| Target down yet event panel empty | No new samples due to scrape failure | `up`, Prometheus target status |
| Publications exist but no listener outcome | Metric measures publication only | Event Publication Registry / listener metrics |
| Event type has too many series | Tag contains IDs or dynamic text | Meter tags, customizer, cardinality |
| Event names hard to read in Grafana | Tag value uses class/package name | Alias/label mapping, naming convention |
| Top-N panel shifts at each timestamp | Using range query with `topk` | Use Instant query for top-N over range |
| Pie chart has too many slices | Too many event types | Top-N or table/bar chart |

### 13.1. Troubleshooting Order

1. Call Actuator metrics and confirm the aggregated meter.
2. Confirm the event type tag has values.
3. Read scrape output to see normalized metric/label names.
4. Check Prometheus target and last scrape timestamp.
5. Run queries directly in Prometheus/Grafana Explore.
6. Check variables and interpolation.
7. Check Instant vs. Range query type.
8. Cross-check numbers with fixtures or the Event Publication Registry.
9. Check whether the dashboard accidentally sums both counter families.

Start at the data source before tweaking visualizations. If PromQL already returns wrong data, changing colors or panel types will not fix the problem.

## 14. Hands-On Exercise: Building a Storefront Dashboard

### 14.1. Context

A modular monolith contains these modules:

```text
orders
  - OrderPlaced
  - OrderCancelled

inventory
  - StockReserved
  - StockRejected

payments
  - PaymentAuthorized
  - PaymentDeclined
```

The operations team needs a dashboard displaying event publications by event type over the last 24 hours, filterable by module.

### 14.2. Preparation

- Enable Spring Modulith observability.
- Include the Prometheus registry.
- Expose `/actuator/prometheus`.
- Configure Prometheus scraping.
- Add the Prometheus datasource to Grafana.
- Publish fixtures for all six event types.
- Verify `module.event.type` and `module.identifier` tags on the aggregated metric.

### 14.3. Creating Variables

Create three query variables:

| Variable | Metric | Label |
| --- | --- | --- |
| `job` | `module_events_published_total` | `job` |
| `module` | `module_events_published_total` | `module_identifier` |
| `event_type` | `module_events_published_total` | `module_event_type` |

Select query type **Label values**. Enable multi-value and All for `module`/`event_type` if viewers need to combine multiple selections.

### 14.4. Creating Panels

**Panel A — Total Publications in Selected Range**

```promql
sum(
  increase(
    module_events_published_total{
      job=~"$job",
      module_identifier=~"$module",
      module_event_type=~"$event_type"
    }[$__range]
  )
)
```

Set Instant query, Stat visualization, and Unit to `events`.

**Panel B — Rate by Event Type**

```promql
sum by (module_event_type) (
  rate(
    module_events_published_total{
      job=~"$job",
      module_identifier=~"$module",
      module_event_type=~"$event_type"
    }[$__rate_interval]
  )
)
```

Set Range query, Time series visualization, and legend by event type.

**Panel C — Top 5 Event Types**

```promql
topk(
  5,
  sum by (module_event_type) (
    increase(
      module_events_published_total{
        job=~"$job",
        module_identifier=~"$module"
      }[$__range]
    )
  )
)
```

Set Instant query, Bar chart, and sort by value descending.

**Panel D — Module × Event Type**

```promql
sum by (module_identifier, module_event_type) (
  increase(
    module_events_published_total{
      job=~"$job",
      module_identifier=~"$module",
      module_event_type=~"$event_type"
    }[$__range]
  )
)
```

Set Instant query, Table visualization, and rename Value to `Publications`.

**Panel E — Scrape Health**

```promql
up{job=~"$job"}
```

Set Stat/Table to detect targets that are not being scraped.

### 14.5. Expected Results

With the hypothetical fixture:

- Panel A shows total publications over 24 hours per the filters.
- Panel B shows the growth rate for each event type.
- Panel C ranks event types with the largest volume.
- Panel D shows which module publishes which event type.
- Panel E shows whether targets are being scraped successfully.

If you select module `orders`, panels B/C/D keep only `OrderPlaced` and `OrderCancelled`. If you select event type `StockReserved`, panels A/B/D show only publications of that event within the selected job/module scope.

### 14.6. Evaluation

The dashboard passes when:

1. All panels use the correct aggregated metric.
2. Individual per-event counters are not summed alongside it.
3. Variable values match real labels.
4. Total count matches the fixture within the same time range and scrape window.
5. Rate changes as additional events are emitted.
6. Module/event type filters work properly.
7. Target-down states are shown separately from event rates.
8. The dashboard does not attach dynamic IDs to metric labels.
9. Viewers understand publication count is not listener completion count.

## 15. Operational Conventions and Dashboard Maintenance

### 15.1. Clear Panel Naming and Descriptions

Panel names should clearly state the measurement and grouping dimension:

- `Event publication rate by type`.
- `Publications by module and type`.
- `Top event types by count`.
- `Total publications in selected range`.
- `Prometheus scrape health`.

Panel descriptions should state the source metric, calculation method, unit, and semantic limitations. For example: "Counter increments when an event is published; does not reflect listener completion."

### 15.2. Document Metric Sources and Labels

In the dashboard description or panel descriptions, document:

- Metric source: `module.events.published`.
- Label mapping: `module.event.type`, `module.identifier`, `module.name`.
- Verified Prometheus normalized name/labels.
- Service/job and environment labels in use.
- Dashboard owner and update date.

When upgrading Spring Boot, Spring Modulith, or Micrometer, re-verify scrape output and queries before deploying a new dashboard.

### 15.3. Managing Event Type Changes

When adding or renaming an event class:

1. Confirm the new event type tag appears in the aggregated metric.
2. Check that dashboard variables pick up the new value automatically.
3. Check whether any alerts hardcode a fixed list of event types.
4. Update display name mappings if needed.
5. Evaluate cardinality and retention.
6. Do not delete old panels/alerts before confirming no traffic remains for the old event type.

### 15.4. Managing Query Cost

`increase` queries across the entire service over long time ranges can be resource-intensive if there are many series. You can:

- Aggregate along necessary labels, omitting `instance` from overview panels.
- Use recording rules for heavy repeated queries.
- Limit top-N results.
- Set reasonable time ranges.
- Use variables to constrain `job`/`module`.
- Avoid overly broad regex queries across all metric names unless necessary.

### 15.5. A Dashboard Is Not the Only Source of Truth

When the dashboard shows abnormal volume spikes or drops, cross-reference with:

- Application logs carrying trace/correlation IDs.
- The tracing backend to inspect runtime flows.
- The Event Publication Registry for listener completion/failure.
- Business databases/state to confirm business outcomes.
- Prometheus target/scrape health to verify data collection.

An accurate chart only proves that the measurement was collected and displayed accurately; it does not by itself explain the business root cause.

## 16. Common Mistakes

1. **Using individual counters as the source for a dynamic event-type dashboard.** Event type is embedded in the metric name, not a default tag; use the aggregated counter.
2. **Summing both the aggregated metric and individual metrics.** This can double-count the same publication.
3. **Treating publication count as listener success.** The two concepts have distinct lifecycles.
4. **Using Prometheus metric names to call Actuator metrics.** Actuator uses original meter names; Prometheus applies naming normalization.
5. **Measuring event volume with `count(metric)`.** `count` counts the number of series, not the number of publications.
6. **Aggregating counters before calling `rate`.** Apply `rate`/`increase` on each series before summing to handle resets.
7. **Using range queries for overall period top-N.** Use Instant queries with `increase` over the selected range.
8. **Using a rate window shorter than the scrape interval.** This can lack sufficient samples and create gaps.
9. **Treating No data as zero.** A metric that has never appeared, a down target, and zero publications are different situations.
10. **Creating variables from non-existent labels.** Verify label names in scrape output first.
11. **Creating a separate panel for every event type.** Dashboards become too long as event types grow.
12. **Putting event IDs/order IDs into tags.** Cardinality and time-series costs skyrocket.
13. **Alerting on every event type when there is no traffic.** Only alert when there is an expected frequency or emission schedule.
14. **Checking only Grafana panels.** Queries should be verified directly in Prometheus/Explore.
15. **Ignoring target health.** An event dashboard can be empty due to scrape failures rather than the application stopping publications.

## 17. Self-Assessment Questions

1. What two families of event publication counters does Spring Modulith provide?
2. Why is `module.events.published` better suited than individual counters for building event-type dropdowns?
3. What are the three default low-cardinality tags on the aggregated metric?
4. Which default tags do individual counters have, and where is the event type represented?
5. Why should the aggregated metric and individual counters not be summed in the same total?
6. Does the publication metric prove that listeners completed?
7. Why should you inspect `/actuator/prometheus` before writing PromQL?
8. How do metric/label names in Actuator differ from Prometheus naming conventions?
9. How do `rate` and `increase` differ?
10. Why must `rate` be applied before aggregation?
11. When should an Instant query be used for `topk` and `increase`?
12. Where does a Grafana Label values query variable obtain the list of event types?
13. When selecting All in a multi-value variable, why is the `.*` regex useful?
14. How do you distinguish No data, zero publications, and a down scrape target?
15. Why should you avoid creating a metric tag for event ID?
16. When should you use the Event Publication Registry instead of the event publication dashboard?
17. Which panel does a dashboard need to distinguish event volume from scrape health?
18. When adding a new event type, which queries/variables/alerts should be checked?

## 18. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two event publication counter families, tags on aggregated and individual counters, `ModulithEventMetricsCustomizer`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication registry, listener lifecycle, and publication states.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Prometheus registry, `/actuator/prometheus`, `/actuator/metrics`, common tags, and metric naming.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing Actuator endpoints.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and counter handling.
- [Prometheus — Querying Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `count`, `topk`, and grouping.
- [Grafana — Prometheus Template Variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Label values query variables and dynamic dropdowns.
- [Grafana — Configure Panel Options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): panel options and repeating panels.
- [Grafana — Dashboard Controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): creating variables and dashboard filters.

> **Takeaway:** A dashboard by event type should use **`module.events.published`** as its primary source because the aggregated metric includes `module.event.type`, `module.identifier`, and `module.name` tags. Use `rate` for velocity, `increase` for totals in a range, create Grafana variables from label values, and always monitor scrape health. Keep a clear boundary between **events published** and **listeners succeeding**, and avoid summing both counter families or putting dynamic IDs into metric tags.
