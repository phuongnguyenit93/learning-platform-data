# Documenting Meter Names, Units, Tags, Owners, and Interpretation

## Why Do You Need a Metric Catalog?

A metric is only useful when others understand exactly what it measures. A meter name can look readable yet still mislead if you do not know which event increments it, when it is recorded, its unit, tags, aggregation scope, or how to interpret it.

In a Java application using Micrometer, `Counter`, `Gauge`, `Timer`, `DistributionSummary`, and other meters can be registered across many components. Spring Boot can auto-register binders; third-party libraries can create meters; business teams can add custom instrumentation. If each team names and tags things its own way, dashboards and alerts become hard to maintain, identically named metrics can carry different semantics, and on-call engineers do not know whom to contact when numbers look abnormal.

A metric catalog documents the contract of each meter. It helps developers, reviewers, operators, and business owners understand:

- Which quantity or event the metric measures.
- Which component and code path create the meter.
- The meter type, unit, and recording rules.
- Which tags are allowed, which values can appear, and expected cardinality.
- Who owns the instrumentation and its interpretation.
- Which queries, dashboards, alerts, or SLOs use the metric.
- Known limitations, caveats, and compatibility changes to keep in mind.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this documentation applies to metrics created with Micrometer, integrated with Spring Boot, and exported to monitoring systems. A good catalog does not merely list metric names; it explains the meaning of measurements to prevent misinterpretation during incidents.

## What Fields Should a Metric Entry Contain?

A catalog entry should include at minimum the following information groups:

| Group | What to document | Question answered |
|---|---|---|
| Identity | Meter name, display name, type | Which metric am I looking at? |
| Semantics | Event/quantity definition, recording point | What does the number actually represent? |
| Unit | Base unit, conversion rules | In what unit is the value measured? |
| Dimensions | Tag keys, allow-list, default/fallback values | Along which dimensions can it be broken down? |
| Cardinality | Expected value counts, limits, histogram config | What is the time-series cost? |
| Ownership | Service, team, component, responsible owner | Who maintains and explains the metric? |
| Source | Binder, class, method, or library creating the meter | Where is the data recorded? |
| Interpretation | Formulas, aggregation, queries, caveats | How should the numbers be read? |
| Operations | Dashboards, alerts, SLOs, runbooks | Which operational workflows does it support? |
| Lifecycle | State, version, change plan | Is the metric still supported? |
| Security | Prohibited data, access controls, retention | Is there an information exposure risk? |

Not every metric needs a lengthy document. However, the fields covering semantics, unit, owner, tags, and interpretation must be clear enough that someone who did not write the original instrumentation can still use it accurately.

## Choosing Stable and Meaningful Meter Names

### Names Describe the Quantity, Not Implementation Details

Meter names should be short, stable, lowercase, and express the measured quantity or activity. In Micrometer, dot-separated hierarchical naming is typically easy to read in code:

- `orders.completed`
- `orders.processing`
- `http.server.requests`
- `jobs.queue.depth`
- `cache.requests`
- `payment.authorization`

Names should remain stable across internal refactorings as long as semantics do not change. Do not include class names, implementation method names, hostnames, pod IDs, request IDs, or tag values in the name.

For example, if you rename `OrderCompletionService` to `CheckoutFinalizer` while the metric still counts completed orders, there is no need to rename the meter just because the class name changed.

### Meter Names and Backend-Exported Names Can Differ

Micrometer uses the registry's `NamingConvention` to map names and tags to the backend's format. A logical dot-separated name can be normalized to underscores in Prometheus. A `Timer` can also be represented by samples related to `seconds`, `count`, `sum`, `max`, or histogram buckets.

Therefore, the catalog should document both:

- **Micrometer name:** the name used in code and the registry.
- **Backend representation:** sample names or data shapes received by the backend, if direct lookup is needed.

Do not assume every registry produces the same exported name. When changing registries or versions, inspect the actual exposition before updating dashboards and alerts.

### Do Not Arbitrarily Embed Units in Names

Units should be described by the meter's base unit and catalog metadata. Some registries automatically normalize or append units to exported names, especially for `Timer`. If the logical name already has a unit suffix and the registry appends the unit again, the backend name can become awkward or redundant.

Pick a consistent convention for the module and verify the output of the registry in use. For example, a `Timer` can use the logical name `orders.processing` with time units managed by Micrometer/the registry; the catalog notes that durations are exported in `seconds` if the backend specifies it.

### Do Not Reuse the Same Name for Different Semantics

If one `Counter` measures handler invocations and another `Counter` measures committed orders, they must not share the same name. A metric name must have one unique definition within the same system scope.

Similarly, do not change a meter from counting attempts to counting business completions while keeping the old name, tags, and dashboards. That is a semantic change, even though the meter type remains `Counter`.

## Documenting Meter Type and Semantics

### Counter

A `Counter` represents a cumulative quantity that increases with events. The catalog must specify which event increments the counter and whether a single business operation can be counted multiple times due to retries.

Examples:

- `orders.completed`: incremented after an order commits successfully.
- `payments.failed`: incremented for each failed payment attempt.
- `messages.consumed`: incremented when the consumer receives a message, not necessarily when processing succeeds.

Do not use a `Counter` for state that can go up and down, such as active connections or pending jobs. Those quantities fit a `Gauge`.

When interpreting a `Counter`, you normally examine `rate` or `increase` over a time range. The absolute value can reset when the process restarts or the meter is recreated.

### Gauge

A `Gauge` represents the current value at the moment it is read, for example:

- `jobs.queue.depth`: number of pending jobs.
- `worker.active`: number of active workers.
- `database.connections.active`: number of connections currently in use.

The catalog must identify the data source, update timing, synchronization, and whether reading is thread-safe. A `Gauge` is not an event counter; do not sum snapshots over time to infer total events.

For object-backed gauges, retain a strong reference to the source throughout the measurement lifecycle because a Micrometer `Gauge` typically holds a weak reference. The gauge callback must be lightweight and perform no blocking I/O.

### Timer

A `Timer` measures execution durations and provides `count` and `total time`; depending on configuration, it may also provide `max`, histogram buckets, or percentiles.

The catalog should record:

- From which point to which point measurement occurs.
- Whether `count` includes successes, failures, or both.
- The time unit.
- Enabled histogram/SLO boundaries and percentiles.
- Which `count`/`sum`/`bucket` or equivalent structure the backend uses.

Do not assume a `Timer` counts only successes. If a `Timer` wraps a method and the method throws an exception, that execution can still be recorded. To distinguish outcomes, use a bounded `outcome` tag or separate meters with clear semantics.

### DistributionSummary

A `DistributionSummary` records the distribution of numeric values such as payload size, batch size, or records per batch. The catalog must specify the unit of recorded values and how to interpret `count`, `total amount`, `max`, histograms, or percentiles.

Do not use tags to store measured values. For example, payload sizes of 100, 200, and 500 bytes are observations of the same `DistributionSummary`; do not create tags `size=100`, `size=200`, `size=500` when the goal is measuring a distribution.

### FunctionCounter, FunctionTimer, and LongTaskTimer

If a meter reads a counter or statistic managed by another library, the catalog must specify the data source and the function's semantics. For `FunctionCounter`, the source is typically a monotonically increasing cumulative value. For `FunctionTimer`, the source provides cumulative count and total time.

`LongTaskTimer` fits active long-running tasks where you need to observe how many tasks are currently running and the duration of unfinished tasks. Do not substitute it for a regular `Timer` when the goal is measuring completed operations.

The meter type governs interpretation and aggregation. State the type clearly in the catalog so users do not apply `rate` to a `Gauge` or sum snapshots like a `Counter`.

## Units: Specify the Quantity and Conversion Rules

Units must describe the quantity actually measured, not merely the display format on dashboards.

| Quantity | Suggested unit | Example |
|---|---|---|
| Duration | `seconds` | `Timer` measuring processing time |
| Size | `bytes` | `DistributionSummary` measuring payloads |
| Item count | `items`, `jobs`, `orders` | Queue depth `Gauge` or completion `Counter` |
| Ratio | `ratio` or `percent` by consistent convention | CPU usage |
| Batch size | `records` | `DistributionSummary` recording record count |
| Connections | `connections` | Active connection `Gauge` |

Use standard units consistently across components. Avoid having one meter record milliseconds on one instance and seconds on another. Micrometer `Timer` accepts durations and converts them to the registry's base time unit; code should use unit-explicit APIs such as `record(duration, TimeUnit)` or `Duration`.

For `Gauge` and `DistributionSummary`, document whether the source value is bytes, kilobytes, records, or another unit. The backend cannot infer units if code and the catalog do not declare them accurately.

If dashboards convert units for display, document the conversion formula. For example, if the backend stores seconds while dashboards display milliseconds, readers must not compare dashboard numbers directly against raw values in exposition.

## Tag Design and Allow-Lists

### Tags Are Dimensions for Aggregation

Tags allow slicing the same meter by meaningful groups. For example, `orders.completed` can break down by `channel` or `region` if value counts are controlled.

Tag keys should be stable and clearly named:

- `channel`
- `outcome`
- `operation`
- `region`
- `provider`
- `cache`
- `pool`

The catalog must list each tag, its meaning, allowed values, and fallback value. Do not merely state that a tag is a string; document the bounded set of values that can appear.

### Document Concrete Allow-Lists

Example catalog table for an order metric:

| Tag key | Meaning | Allowed values | Out-of-set value |
|---|---|---|---|
| channel | Order creation channel | `web`, `mobile`, `partner` | `other` |
| outcome | Processing result | `success`, `failure`, `rejected` | `unknown` |
| region | Deployment region | `ap-southeast-1`, `eu-west-1` | `other` |

Fallback values prevent creating new series when upstream sends an unrecognized value. However, fallbacks must be used deliberately and may warrant a separate metric/log to detect invalid data.

Normalize casing, whitespace, aliases, and null values before recording meters. If the same outcome appears as `SUCCESS`, `success`, and `ok`, dashboards can split into multiple series despite identical meaning.

### Do Not Put IDs or Free-Form Data in Tags

Do not use the following values as metric tags:

- request ID, trace ID, span ID.
- user ID, order ID, payment reference.
- full URLs containing resource IDs.
- SQL statements or exception messages.
- arbitrary filenames, message IDs, or keys.
- emails, tokens, session cookies, or personal data.

Unique values drive rapid cardinality growth and can leak sensitive information. Use route templates instead of full URLs, normalized error types instead of exception messages, and exemplars/log/trace correlation instead of trace ID tags.

High-cardinality attributes in traces also require data protection policies; simply not being a metric tag does not allow sending arbitrary contents.

## Estimate Cardinality Before Adding Tags

Series count grows with the product of tag value counts. If a meter has 4 methods, 3 outcomes, 5 regions, and 2 providers, the maximum combinations are:

~~~text
4 x 3 x 5 x 2 = 120 series per base meter identity
~~~

With histograms, each tag combination can generate multiple buckets plus associated count/sum series. Multiplied across instances and metrics, total series counts grow quickly.

The catalog should document expected cardinality, the source of each value set, and histogram budgets. If cardinality cannot be estimated because a tag has unbounded values, that tag is unsuitable for metrics.

Resource attributes such as `service.name`, `service.instance.id`, and deployment environment may be added at the registry/exporter layer. The catalog should clarify where they originate and whether they apply at resource scope or as meter tags to avoid confusion during aggregation.

## Ownership and Metric Sources

### Owners Must Be an Accountable Group

Every metric should have an owner able to answer when semantics change or dashboards show anomalies. At minimum, document:

- Owning service or module.
- Team responsible for instrumentation.
- Component/binder creating the meter.
- Code location or convention name.
- Support channel or internal runbook if available.
- Person/group approving semantic changes.

Do not list a single individual as sole owner unless handoffs are managed. Ownership should be tied to the operations or development team maintaining the service.

### Document the Instrumentation Source

Sources can include:

- Spring Boot auto-configured binders.
- Application-authored Micrometer `MeterBinder`.
- `ObservationConvention` or `ObservationHandler`.
- `@Timed`/`@Counted` via AOP.
- Library client/server instrumentation.
- Business code calling `Counter`, `Timer`, or `Gauge` directly.

The catalog must state the exact recording point—for example, after transaction commit, when a consumer receives a message, when message processing completes, or when a request finishes. This determines whether the metric counts attempts or business outcomes.

For auto-configured binders, note key dependencies and bean conditions. For business meters, note the class/method or triggering event so reviewers can find where updates occur.

## Catalog Template for a Metric

The example below is an illustrative documentation structure, not a mandatory Micrometer configuration file:

~~~yaml
metric:
  name: orders.completed
  display_name: Completed orders
  type: counter
  description: Number of unique orders committed successfully
  base_unit: orders
  event_definition: Increment once after the order transaction commits
  source:
    service: checkout-service
    component: OrderCompletionMetrics
    instrumentation: explicit-counter
  tags:
    channel:
      description: Order acquisition channel
      allowed_values: [web, mobile, partner, other]
      fallback: other
    region:
      description: Deployment region
      allowed_values: [ap-southeast-1, eu-west-1, other]
      fallback: other
  cardinality:
    max_tag_combinations: 12
    histogram: false
  ownership:
    team: commerce-platform
    contact: checkout-oncall
  interpretation:
    primary_use: Completed order throughput
    query_example: increase(orders_completed_total[5m])
    caveat: Retries do not increment again after idempotent commit
  operations:
    dashboard: Checkout business overview
    alert: Unexpected drop in completed order rate
  lifecycle:
    state: active
    introduced_in: 1.4
    review_owner: commerce-platform
  security:
    prohibited_attributes: [order_id, user_id, payment_reference]
~~~

Team names, service names, versions, dashboards, and contacts in this example are illustrative values only. When applying this template, replace them with real system details. Do not copy the example verbatim into metric tags or runtime configuration.

## Interpretation Rules by Meter Type

### Counter: Rate, Increase, and Resets

Counters accumulate over time. With Prometheus, you typically use `rate` for average speed over a window or `increase` to estimate total growth in the window.

Example:

~~~promql
sum by (channel) (
  rate(orders_completed_total[5m])
)
~~~

This query aggregates throughput by channel. Actual sample names depend on naming conventions and the registry. The catalog should note whether the metric is a cumulative counter, which allow-list applies to `channel`, and whether queries should drop the `instance` dimension before or after `rate`.

Counters can reset on process restarts or meter re-creation. Apply `rate`/`increase` per series before aggregating so the system detects resets properly. Do not compare raw counters across restarts as if they were durable historical totals.

### Gauge: Snapshots, Not Rates

A `Gauge` represents a value at scrape/export time. For example, queue depth equal to 12 means at read time there were approximately 12 pending jobs according to the Gauge source.

Do not apply `rate` to a `Gauge` unless the quantity is specifically defined as a time-meaningful signal. Do not sum snapshots of the same queue across multiple scrapes to compute total processed jobs.

When aggregating across multiple instances, choose `sum`, `max`, `min`, or `avg` based on semantics. System-wide queue depth can use `sum` if each job lives in only one queue; `max` helps detect a single congested instance.

### Timer: Count, Total Time, and Latency Distribution

A `Timer` records observation `count` and `total time`. Mean can be calculated as total time divided by count, though mean cannot replace percentiles when understanding tail latency.

If histograms are enabled, buckets can be used to compute aggregated percentiles:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

The catalog must document route/status/outcome dimensions, histogram boundaries, and aggregation queries. Do not compute percentiles by averaging per-instance p95s; aggregate buckets properly before computing quantiles.

### DistributionSummary: Distribution of Numeric Values

A `DistributionSummary` records `count`, `total amount`, and distribution statistics for quantities such as bytes or records. The catalog must clarify whether recorded values are payload sizes, batch sizes, or item counts; do not confuse total amount with operation count.

If measuring payload size in bytes, total amount is total bytes across observations within the corresponding interval/temporality. Mean is total amount divided by count. Max or percentiles depend on configuration and statistical windows.

## Documenting Queries, Dashboards, and Alerts

The metric catalog should link to where the metric is used. A metric does not need its own dashboard, but if it supports an SLO or alert, its query and interpretation rules must be documented.

For each dashboard/alert, documentation should specify:

- Primary query or expression.
- Time window and aggregation.
- Tags kept or dropped when grouping.
- Alert thresholds and rationale.
- Conditions for missing data or zero traffic.
- Runbook to open when the alert fires.

Do not create alerts on a single metric value without understanding traffic baselines. For example, a zero rate could be an outage or simply zero requests during that window. Alerts should incorporate availability, traffic, or business schedule conditions as appropriate.

If a metric calculates an SLO, the catalog must define the numerator, denominator, counted outcomes, and handling of excluded requests. Operators need to know precisely whether the ratio measures successful requests, completed operations, or committed transactions.

## Security and Privacy in Metric Metadata

Tags and resource attributes can be shipped to backends, retained long-term, indexed, and shared across groups. The catalog must list prohibited data:

- Credentials, tokens, cookies, or secrets.
- Request/response payloads.
- Emails, phone numbers, addresses, or unnecessary personal data.
- User/order/payment identifiers without an approved use case and policy.
- SQL literals or exception messages that may contain input data.

Do not assume a simple hash makes sensitive data safe by default. Stable hashes can still permit linkage or value inference, especially over small input domains. If correlation is truly required, use pseudonymous identifiers designed and governed under security policy.

The catalog should specify which metric backends are accessible by whom, retention durations, and which data is allowed to be indexed. High-cardinality trace data requires similar assessment because it can also be stored and searched.

## Versioning, Changes, and Deprecating Metrics

### When Is a Change Considered Breaking?

The following changes can break dashboards, alerts, or consumers:

- Renaming a meter.
- Changing meter type or semantics.
- Changing unit or scale.
- Renaming a tag key.
- Changing a tag allow-list or normalization logic.
- Changing the event recording point.
- Changing histogram buckets or temporality.
- Changing aggregation scope or resource identity.

Even when code compiles, semantic changes can cause chart discontinuities. Never rename or alter semantics silently.

### Deprecation Process

When a metric must change:

1. Create the new metric with a clear definition and catalog entry.
2. During transition, optionally record both old and new metrics if cost permits.
3. Update dashboards, alerts, SLOs, and consumer queries.
4. Notify owners and dependent teams.
5. Verify the new metric produces adequate data across an appropriate operational cycle.
6. Mark the old metric deprecated with a planned retirement date.
7. Remove the old instrumentation after consumers have migrated.
8. Keep notes referencing the old name and replacement metric for historical lookup.

Do not reuse an old name for different semantics after deprecation. Users may still query historical data within the retention window and misinterpret it if the name changed meaning.

### Periodic Reviews

The catalog should be reviewed when adding tags, enabling histograms, changing exporters, changing owners, or modifying business workflows. Periodically audit for unqueried metrics, ownerless metrics, tags exceeding allow-lists, or abnormally growing series.

Unused metrics should be deprecated in a controlled manner rather than deleted arbitrarily during a refactor. Before removal, check dashboards, alerts, SLOs, and consumers outside the service.

## Review Checklist for a New Metric

Before merging instrumentation, reviewers should verify:

1. Is the meter name stable and descriptive of the measured quantity?
2. Does the meter type match the semantics?
3. Are the unit and conversion rules clear?
4. Are the recorded event and recording point accurately described?
5. Do counters distinguish attempts from business outcomes?
6. Do timers clearly define start/stop boundaries and the counted operation set?
7. Do gauges have stable, thread-safe sources and lightweight callbacks?
8. Do tag keys/values have allow-lists and fallbacks?
9. Are there any unique IDs or sensitive data in names or tags?
10. Are cardinality and histogram buckets within budget?
11. Are the service, component, and owning team documented?
12. Are related queries, dashboards, alerts, or runbooks linked?
13. Are resource attributes kept distinct from meter tags?
14. Is the metric tested for semantics, tags, and exporter output?
15. Is there a versioning/deprecation plan if changing an existing metric?

## Operations and Metric Reading Checklist

When using a metric in a dashboard or incident investigation, verify:

1. Are you looking at the right service, environment, and instance scope?
2. Does the backend name match the Micrometer name in the catalog?
3. Does the displayed unit match the base unit?
4. Is a `Counter` read via `rate`/`increase` or as a raw value?
5. Is a `Gauge` interpreted as a snapshot at scrape time?
6. Do `Timer` count/sum/buckets share the same scope and temporality?
7. Are histogram percentiles calculated after proper bucket aggregation?
8. Do tag values follow the allow-list without splitting due to casing/formatting differences?
9. Did the metric reset or lose data due to an instance restart?
10. Are the owner and runbook still accurate for the current service?

## Conclusion

Metric documentation must describe a measurement contract, not merely list meter names. Every metric needs a stable name, appropriate type, clear unit, event definition, allow-listed tags, expected cardinality, instrumentation source, owner, and interpretation guidance. This information helps developers record the right data and helps operators read signals accurately.

Document the semantics of `Counter`, `Gauge`, `Timer`, and `DistributionSummary` separately; distinguish Micrometer names from backend-exported names; clarify resource attributes vs. meter tags; and link queries, dashboards, alerts, and runbooks. The catalog also needs security, review, versioning, and deprecation rules so instrumentation changes do not silently break monitoring. When metrics have clear contracts and concrete owners, dashboards and alerts become reliable operational tools rather than hard-to-explain numbers.
