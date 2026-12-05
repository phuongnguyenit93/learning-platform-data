# Bounding Metric Labels to Avoid High Cardinality from instance_id

In a service broker, the number of service instances and bindings can grow continuously across tenants, environments, and time. Each instance typically has a unique `instance_id`; each binding and operation also has its own ID. These IDs are essential when investigating a specific request, yet placing them directly into metric labels can cause the monitoring system to create hundreds of thousands or millions of time series.

With Prometheus and time-series metrics systems, each combination of metric name and label values forms a distinct time series. A label whose value changes per instance causes series count to grow with resource count, even though the types of work the broker performs do not change. As a result, Prometheus consumes more RAM, CPU, storage, and query time; dashboards and alerts also become hard to manage.

In the `SPRING_CLOUD_SERVICE_BROKER` module, metrics must answer operational questions such as how long provisioning takes, which provider is failing, how many operations are running, and what the bind success rate is. Those questions rarely require a separate time series per `instance_id`. This lesson covers designing bounded-value labels, moving granular identifiers to logs/traces, measuring cardinality, and testing to prevent uncontrolled metric growth.

## Learning Objectives

After this lesson, you will be able to:

- Explain time series and label cardinality in Prometheus.
- Identify `instance_id`, `binding_id`, `operation_id`, and dynamic values that risk creating high cardinality.
- Estimate time series count from label dimensions and metric types.
- Design metrics for provision, update, bind, unbind, deprovision, and provider calls using bounded label sets.
- Use Micrometer in Spring without creating dynamic per-instance tags.
- Move specific identifiers to structured logs, traces, or exemplars.
- Understand the limits of relabeling and how to reduce ingestion cardinality for emergency mitigation.
- Build dashboards, alerts, and tests to detect abnormal cardinality growth.

## 1. What Are Time Series and Cardinality?

In Prometheus, a time series is uniquely identified by its metric name and complete label set. For example:

```text
service_broker_operations_total{
  operation="provision",
  outcome="success",
  service="postgresql"
}
```

This time series represents the total number of successful provision operations for the `postgresql` service. As the counter increases over time, Prometheus stores new samples for that same series.

If you add an `instance_id` label, every service instance can create a separate series:

```text
service_broker_operations_total{
  operation="provision",
  outcome="success",
  service="postgresql",
  instance_id="a7d1..."
}
```

The next instance with a different ID produces a different label set and therefore a new time series. If the broker manages 100,000 instances, this metric can reach 100,000 series for just one combination of operation/outcome/service.

**Cardinality** of a label is the number of distinct values that label can take. The cardinality of a metric depends on the number of realized label-set combinations. A label with a few fixed values is easy to control; a label holding unique per-request or per-resource IDs usually has very high cardinality.

### 1.1. Cardinality Multiplies Across Label Combinations

Suppose a metric has these dimensions:

- `operation`: 5 values (`provision`, `update`, `deprovision`, `bind`, `unbind`).
- `outcome`: 3 values (`success`, `failure`, `retry`).
- `service`: 4 offerings.
- `instance_id`: 50,000 values.

The maximum combinations from the Cartesian product of dimensions is:

```text
5 × 3 × 4 × 50,000 = 3,000,000 time series
```

This is an upper-bound estimate if every combination occurs. Actual counts may be lower, yet a single unique ID label still causes series count to scale nearly linearly with instance count. When multiple metrics carry that label, the cost multiplies across every metric.

### 1.2. Cardinality Differs from Sample Count

One time series can ingest thousands of samples over time without creating thousands of new series. The core issue with dynamic labels is that every new value creates a new series, increasing active series count and churn as resources are created and deleted.

Consequently, a counter incremented on every request is usually fine if its label set remains stable. Adding `request_id` or `instance_id` so each request/instance spawns a distinct series is what drives cardinality growth.

## 2. Why Is `instance_id` Unsuitable as a Metric Label?

`instance_id` is typically a platform-assigned identifier for each service instance. It has these characteristics:

- Nearly every instance has a distinct value.
- Instance counts grow across tenants and over time.
- Deprovisioned instances still leave old series alive through the retention window.
- Test environments continuously creating/deleting instances drive high series churn.
- Every metric carrying that ID creates yet another set of series.

Similar identifiers to avoid as metric labels:

| Value | Risk Reason |
|---|---|
| `instance_id` | A unique value per service instance. |
| `binding_id` | Each binding typically has its own ID; binding counts can be very large. |
| `operation_id` | Every provision/update/deprovision can generate a new operation. |
| `request_id`, `correlation_id`, `trace_id` | Typically unique per request or trace. |
| `tenant_id`, `organization_guid`, `space_guid` | Can grow with customer/organization count and system lifetime. |
| `resource_name`, `pod_name`, `namespace` | Can vary per deployment or per tenant. |
| Full URL, hostname, SQL, exception message | Dynamic values, hard to bound, and may contain sensitive data. |

Hashing or truncating `instance_id` does not solve cardinality. If each ID still maps to a distinct value, the number of series stays nearly unchanged; only the label string gets shorter.

### 2.1. Not Every Multi-Valued Label Is Wrong

A label is useful when it represents an analytical dimension with a controlled value set. For instance, `operation=provision|update|bind`, `outcome=success|failure`, `provider=postgres|redis` are valuable for dashboards and alerts.

However, an apparently bounded dimension can still become dynamic if values come directly from tenant configuration or user-created catalogs. Define limits on allowed services/plans/providers and normalize values before emitting metrics.

## 3. Choosing Low-Cardinality Labels with Operational Meaning

A good metric answers a specific operational question. Add a label only when dashboards, alerts, or queries genuinely need to slice by that dimension.

Labels typically suitable for a service broker when bounded:

| Label | Recommended Values | How to Control |
|---|---|---|
| `operation` | `provision`, `update`, `deprovision`, `bind`, `unbind` | Code enum, not arbitrary method names. |
| `outcome` | `success`, `failure`, `retrying` | Normalized from internal state. |
| `state` | `queued`, `running`, `retry_wait`, `reconciling`, `succeeded`, `failed` | Fixed state set in the broker. |
| `service` | `postgresql`, `redis`, `rabbitmq` | Only allowlisted service keys with bounded offerings. |
| `plan` | `small`, `standard`, `large` | Only controlled plan keys; consider omitting if plans are dynamic. |
| `provider` | `aws-rds`, `azure-db`, `kubernetes-operator` | Fixed aliases, not endpoints or account IDs. |
| `error_code` | `rate_limited`, `timeout`, `unauthorized`, `quota_exceeded` | Map exceptions to a stable enum. |
| `http_status_class` | `2xx`, `4xx`, `5xx` | Group status codes rather than storing every code or response text. |

A practical rule: every label must have a maximum value set you can enumerate and review. If you cannot answer “what is the maximum number of values for this label in production?”, do not add it to a metric until clear bounds exist.

### 3.1. Labels Must Not Contain Secrets or Free-Form Text

Do not use passwords, tokens, connection URIs, emails, SQL, exception messages, or raw request parameters as labels. Beyond cardinality, these values can leak sensitive data through Prometheus, Grafana, remote write, or alert notifications.

Do not use user-configured `description` fields as labels. To group errors, map them to a bounded broker-defined `error_code`.

### 3.2. Distinguishing the `instance` Target Label from OSB `instance_id`

Prometheus commonly uses an `instance` label to identify the scraped target—usually the host:port address of the broker or exporter. This is target metadata attached to samples by Prometheus. It is different from OSB's service instance `instance_id`.

Do not repurpose the target `instance` label as a list of service instance IDs. For a multi-replica broker, target labels distinguish broker replicas; `instance_id` should still stay out of metric labels.

## 4. Bad vs. Good Metric Examples

### 4.1. High-Cardinality Design

```text
service_broker_operation_duration_seconds{
  operation="provision",
  instance_id="f89a2e7c-...",
  operation_id="op-7b3d...",
  tenant_id="tenant-9482",
  provider="postgres"
}
```

Every instance/operation/tenant creates a new label set. This metric also combines multiple unique IDs, causing combinations to grow with each execution.

### 4.2. Bounded-Label Design

```text
service_broker_operation_duration_seconds{
  operation="provision",
  service="postgresql",
  provider="postgres",
  outcome="success"
}
```

This metric answers how long successful PostgreSQL provisions take via the Postgres provider. You can aggregate p50/p95/p99 by service, provider, and operation without creating a series per instance.

### 4.3. Example Metrics for Broker Activities

```text
service_broker_requests_total{
  operation="bind",
  service="postgresql",
  outcome="success"
}

service_broker_operations_in_progress{
  operation="provision",
  service="postgresql"
}

service_broker_operation_duration_seconds_bucket{
  operation="deprovision",
  service="postgresql",
  outcome="success",
  le="30"
}

service_broker_provider_requests_total{
  provider="postgres",
  operation="create_database",
  outcome="rate_limited"
}
```

Metric and label names here are illustrative conventions. Standardize naming conventions across the broker—for example, counters ending in `_total`, durations in seconds, and `outcome` having a fixed set of values.

## 5. Estimating and Budgeting Cardinality

Before adding a new metric, list the maximum number of values for each label and multiply them to estimate combinations. For example:

| Metric | Label Dimensions | Max Estimated Combinations |
|---|---|---:|
| Request counter | 5 operations × 3 outcomes × 4 services | 60 |
| Operation gauge | 5 operations × 4 services × 6 states | 120 |
| Provider latency | 4 providers × 5 operations × 3 outcomes | 60 |
| Metric with instance ID | 5 operations × 3 outcomes × 4 services × 50,000 instances | 3,000,000 |

This estimate excludes extra series from histograms, quantiles, or instrumentation-generated metrics. Classic histograms add multiple bucket series plus `_sum` and `_count` per label set; thus a histogram with the same label set costs far more series than a simple counter or gauge.

### 5.1. Budgeting per Metric and Broker-Wide

Base your budget on:

- Number of allowed advertised service offerings and plans.
- Number of fixed operation types and states.
- Number of provider adapters.
- Number of broker replicas and scrape targets.
- Number of counter/gauge/timer/histogram meters created.
- Histogram bucket counts and how the backend stores native/classic histograms.
- Instance creation/deletion frequency and retention period of old series.

No single cardinality threshold fits every Prometheus cluster. Budgets must reflect actual resources, scrape intervals, retention, remote write, and tenant count. Crucially, monitor trends in active series and series churn rather than taking a single point-in-time snapshot.

### 5.2. Watch Series Churn

Even when active instance counts stay steady, creating new instances with new ID labels and deprovisioning old ones continually spawns new series. Old series persist throughout the retention window. Thus, a metric keyed by `instance_id` incurs storage costs proportional to total instances ever created, not just currently active instances.

## 6. Instrumentation in Spring with Micrometer

Spring Boot Actuator commonly uses Micrometer as its metrics facade. When creating a `Counter`, `Timer`, or `Gauge`, tags become labels in the Prometheus backend. Therefore, never pass dynamic IDs into `.tag()` or `.tags()`.

### 6.1. Safe Counter Example

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class BrokerMetrics {

    private final MeterRegistry registry;

    public BrokerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordOperation(String operation, String service, String outcome) {
        Counter.builder("service_broker_operations_total")
                .description("Number of service broker lifecycle operations")
                .tag("operation", normalizeOperation(operation))
                .tag("service", normalizeService(service))
                .tag("outcome", normalizeOutcome(outcome))
                .register(registry)
                .increment();
    }

    private String normalizeOperation(String value) {
        return switch (value) {
            case "provision", "update", "deprovision", "bind", "unbind" -> value;
            default -> "other";
        };
    }

    private String normalizeService(String value) {
        return switch (value) {
            case "postgresql", "redis", "rabbitmq" -> value;
            default -> "other";
        };
    }

    private String normalizeOutcome(String value) {
        return switch (value) {
            case "success", "failure", "retrying" -> value;
            default -> "other";
        };
    }
}
```

These normalize methods are allowlist examples. In production, you can use enums or metric keys configured at broker startup. Crucially, tag values must never come verbatim from request IDs, parameters, or error text.

### 6.2. Timer Example Without Instance ID

```java
Timer.builder("service_broker_operation_duration")
        .description("Duration of service broker operations")
        .tag("operation", operationType.metricValue())
        .tag("service", serviceMetricKey)
        .tag("outcome", outcome.metricValue())
        .register(meterRegistry)
        .record(duration);
```

`serviceMetricKey` must be a bounded-value key, not `instance_id` or an arbitrary resource name. `Timer` may export as a histogram or summary depending on registry settings; inspect actual series counts after enabling histograms.

### 6.3. Bad Example: Tagging Per Instance

```java
Counter.builder("service_broker_provision_total")
        .tag("instance_id", request.getServiceInstanceId())
        .register(meterRegistry)
        .increment();
```

This code creates a separate meter for every `instance_id`. As instances grow, `MeterRegistry` holds more meters and Prometheus receives more series. Do not hash or take substrings of the ID to dodge the issue; remove the ID from metric dimensions altogether.

### 6.4. Avoiding Dynamic Tags in Exception Handlers

Do not write:

```java
.tag("error", exception.getMessage())
```

Exception messages can contain resource names, URLs, SQL, provider request IDs, or per-request data. Map them to an enum instead:

```java
String errorCode = switch (providerError.category()) {
    case RATE_LIMITED -> "rate_limited";
    case TIMEOUT -> "timeout";
    case UNAUTHORIZED -> "unauthorized";
    case QUOTA_EXCEEDED -> "quota_exceeded";
    default -> "other";
};
```

Keep sanitized exception details in access-controlled logs/traces; metrics should use only a bounded `error_code`.

## 7. Moving `instance_id` to Logs and Traces Instead of Metric Labels

Omitting `instance_id` from metrics does not mean giving up the ability to investigate a specific instance. Logs and traces are far better suited for events carrying unique identifiers.

### 7.1. Structured Logs

Structured logs can hold fields such as:

```json
{
  "event": "service_instance_provision_completed",
  "instance_id": "instance-123",
  "operation_id": "op-456",
  "tenant_id": "tenant-acme",
  "service": "postgresql",
  "outcome": "success",
  "duration_ms": 8420,
  "correlation_id": "req-abc"
}
```

This is an internal log example, not a metric sample. The log store can search by `instance_id` during investigations. Restrict access, configure retention, and protect identifying data; never put credentials or tokens in logs.

### 7.2. Distributed Tracing

A trace can connect a request from the platform to the broker, worker, and provider adapter. Spans can carry attributes such as `osb.instance_id`, `osb.operation_id`, `osb.service_id`, and `provider.request_id` to locate a specific workflow.

These attributes should not be automatically converted into metric labels. Some tracing backends allow querying attributes, though indexing every unique value also carries cost. Apply appropriate sampling, retention, and indexing policies; never record secrets in span attributes.

### 7.3. Exemplars Linking Metrics to Traces

Exemplars let a histogram/counter sample carry a reference to a trace ID without turning the trace ID into a label across the entire time series. When supported by the backend and instrumentation, dashboards can jump from an anomalous latency point directly to a representative trace.

Exemplars do not replace log/trace storage and are not guaranteed to work identically across all backends. Still, they are a useful way to keep metric cardinality low while preserving a path to a specific request execution.

## 8. Designing Metrics for the OSB Lifecycle

A metric set can cover key questions without identifying individual instances.

| Metric | Type | Suggested Bounded Labels | Question Answered |
|---|---|---|---|
| `service_broker_operations_total` | Counter | `operation`, `service`, `outcome` | How many operations by type and outcome? |
| `service_broker_operation_duration_seconds` | Timer/Histogram | `operation`, `service`, `outcome` | How long do provision/update/bind take? |
| `service_broker_operations_in_progress` | Gauge | `operation`, `service`, `state` | How many operations are in each state? |
| `service_broker_provider_requests_total` | Counter | `provider`, `operation`, `outcome` | Which provider is failing or rate-limited? |
| `service_broker_provider_request_duration_seconds` | Histogram | `provider`, `operation`, `outcome` | How is provider latency changing? |
| `service_broker_last_operation_polls_total` | Counter | `state`, `operation` | At what rate and states is the platform polling? |
| `service_broker_outbox_pending` | Gauge | `event_type` | How many events are waiting to be dispatched? |
| `service_broker_active_instances` | Gauge | `service`, `plan`, `state` | How many active instances exist by offering/plan? |

The `active_instances` metric must be computed periodically from an aggregate or state store, not by creating a separate `Gauge` meter per instance. If services/plans can be created unboundedly by tenants, do not use raw names as labels; normalize to bounded categories or drop that dimension.

### 8.1. Measuring Running Operations Without Per-Instance Meters

You can use a gauge for total operations by type and state. When an operation starts, update the gauge; when it finishes or changes state, update the corresponding counter/gauge. Ensure metric updates do not drift across worker restarts; an in-memory-only gauge is not durable. For figures that must remain accurate across multiple replicas, compute from the operation store and export aggregates periodically.

### 8.2. Do Not Create Labels per Endpoint URL

For HTTP metrics, use route templates like `/v2/service_instances/{instance_id}` instead of URLs with placeholders substituted by real IDs. Use HTTP method and status class or bounded status codes. Never put query strings, operation IDs, or tenant path segments into labels.

## 9. Histograms and Cardinality

Histograms measure latency distributions, yet each label set generates multiple bucket series. If a metric has 10 label sets and a histogram has 12 finite buckets, classic histograms also emit `+Inf`, `_sum`, and `_count` series; actual series count is much higher than for a counter with the same label set.

Therefore:

- Keep fewer label dimensions on histograms than on counters unless deep breakdown is required.
- Choose buckets aligned with SLAs and real latency instead of creating hundreds of unnecessary buckets.
- Never key histograms by `instance_id`, `operation_id`, or `tenant_id`.
- Check how Micrometer exports histograms and how your backend stores them.
- Consider native histograms if your entire stack supports them and the workload benefits; switching histogram types does not make dynamic label cardinality safe.

For instance, a provision histogram by `service` and `outcome` is often enough to detect rising p95. You do not need a separate histogram per database instance.

## 10. Multi-Tenant Metrics Without Exposing Tenant IDs

In a multi-tenant service broker, operations teams may want to compare load across tenants. Putting `tenant_id` directly on every metric is usually a poor choice if tenant counts are large or constantly changing.

Options:

- Use a `tenant_tier` label with a small set such as `free`, `standard`, `enterprise` if tiers are operationally meaningful.
- Aggregate by bounded provider, service, region, or plan class.
- Use dashboards/queries on log analytics or billing systems whose data models are designed for per-tenant analysis.
- Export tenant-specific metrics only for an explicitly allowlisted set of tenants with a dedicated series budget, if strictly necessary.
- Isolate tenant observability into separate metrics systems when strict isolation and quotas apply.

Hashing tenant IDs does not reduce cardinality. Adding a tenant label to a metric multiplies series count by the number of tenants. Evaluate dashboard access permissions and the risk of inferring customer activity from metrics.

## 11. Reducing Cardinality in Prometheus During Emergencies

The best fix is updating instrumentation so dynamic labels are never emitted. While waiting for a release, Prometheus can use metric relabeling to strip unneeded labels or drop problematic metrics entirely.

Example dropping a high-cardinality debug metric during scrape:

```yaml
scrape_configs:
  - job_name: service-broker
    static_configs:
      - targets: ["broker:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "service_broker_instance_debug_info"
        action: drop
```

This is a temporary measure to discard non-essential metrics. It does not fix instrumentation and may lose investigative data. Document dropped metrics, monitor dashboard/alert impact, and remove the rule once code is fixed.

### 11.1. Caution When Using `labeldrop`

The `labeldrop` action can remove a label name like `instance_id`, but evaluate it carefully before applying. If multiple distinct series differed only by `instance_id`, stripping the label gives them the identical metric name and label set; data can merge or cause sample collisions. Do not treat `labeldrop` as a safe default fix.

If you must use it:

1. Check whether post-relabel series will have colliding label sets.
2. Confirm the desired aggregation semantics when multiple instances collapse together.
3. Watch for duplicate/out-of-order samples and ingestion warnings.
4. Test in staging first.
5. Fix instrumentation to emit bounded metrics at the source as soon as possible.

Metric relabeling happens on the Prometheus side after scraping; it does not reduce the number of meters the broker allocates in the JVM or the payload size the endpoint must serialize. Thus, it is an ingestion relief valve, not a substitute for fixing code.

## 12. Dashboards and Alerts Should Use Aggregates

Broker operational dashboards typically focus on overall trends:

- Request rate by operation/service.
- Success/failure/retry ratios.
- p50/p95/p99 latency by operation/provider.
- Running operations by state.
- Provider rate limits and error rates.
- Outbox backlog, queue lag, and operation wait times.
- Active instance counts by service/plan class.
- Prometheus active series and series churn.

Alerts should detect issues at the service or provider level—for example, provision failure rate exceeding threshold for 10 minutes or rising p95 provider latency. Avoid per-`instance_id` alert rules unless you have an incident routing system built for that scale.

### 12.1. Aggregate PromQL Examples

Provision rate by service:

```promql
sum by (service) (
  rate(service_broker_operations_total{operation="provision"}[5m])
)
```

Provision failure rate:

```promql
sum by (service) (
  rate(service_broker_operations_total{
    operation="provision",
    outcome="failure"
  }[5m])
)
/
clamp_min(
  sum by (service) (
    rate(service_broker_operations_total{operation="provision"}[5m])
  ),
  1e-9
)
```

Running operations:

```promql
sum by (operation, state) (
  service_broker_operations_in_progress
)
```

These queries assume metrics are exported with the example labels. They aggregate along bounded dimensions without needing `instance_id`.

### 12.2. Drilling Down from Dashboards

When metrics show rising provision p95, operators can:

1. Select the anomalous time range on the dashboard.
2. Open the linked exemplar/trace if supported by the backend.
3. Search structured logs by `operation_id` or `instance_id` from the trace/log context.
4. Cross-check provider request IDs and operation state.

This keeps metrics compact while preserving a detailed investigation path. You do not need to turn every ID into a metric label just to search during incidents.

## 13. Measuring Cardinality and Detecting Abnormal Growth

In Prometheus, internal server metrics can monitor series counts. A common query:

```promql
prometheus_tsdb_head_series
```

Track series creation rate:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Exact internal metric names and availability depend on your Prometheus version and configuration. Verify actual metrics on the server. Use the Prometheus UI/TSDB status page or your metrics platform's cardinality explorer to see which metric names and labels dominate series count.

Warning signs to watch for:

- Active series growing rapidly while request rate and broker replica count remain steady.
- A metric whose series count tracks closely with service instance or binding count.
- High series churn after test/provision/deprovision bursts.
- Increasing Prometheus memory, WAL, compaction, or remote write backlog.
- Slower dashboard queries after adding a new label.

Do not look only at total active series. Identify the exact metric spawning series and inspect its label values. A new metric might represent only a fraction of total series yet still incur heavy cost if it uses a histogram.

## 14. Testing Cardinality in Spring Applications

Cardinality must be tested as an instrumentation property, not solely as a Prometheus configuration concern.

### 14.1. Checking Meter Count When Instance IDs Vary

With Micrometer `SimpleMeterRegistry`, invoke the same operation with many distinct IDs and verify meter count does not grow with ID count:

```java
@Test
void instanceIdsDoNotCreateNewMeters() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    BrokerMetrics metrics = new BrokerMetrics(registry);

    for (int i = 0; i < 1_000; i++) {
        metrics.recordOperation("provision", "postgresql", "success");
    }

    assertThat(registry.find("service_broker_operations_total")
            .tags("operation", "provision", "service", "postgresql",
                  "outcome", "success")
            .counter())
            .isNotNull();
    assertThat(registry.getMeters()).hasSize(1);
}
```

This example verifies the metrics method accepts only bounded labels. If code design requires passing an instance ID for logging, do not pass it into the meter-recording method; keep logger/tracing APIs separate from metrics APIs.

### 14.2. Checking Forbidden Tag Keys

In tests, iterate through registered meters and assert that tag keys such as `instance_id`, `binding_id`, `operation_id`, `request_id`, `trace_id`, or `tenant_id` do not appear on controlled broker metrics.

Do not ban Prometheus's `instance` target label globally because it carries its own meaning as the scrape target. Test assertions should distinguish application metric instrumentation from external/target labels.

### 14.3. Testing the Scrape Endpoint

In integration tests, scrape the metrics endpoint after creating many test instances. Verify:

- No label value contains individual instance IDs.
- Lifecycle metric series count scales with the designed bounded combinations, not instance count.
- Histograms expose only configured buckets.
- Error codes are normalized and never contain exception messages.
- No credentials or tenant secrets appear in exposition output.

A test generating thousands of mock IDs is usually enough to catch regressions before deployment; you do not need to provision thousands of real provider resources.

## 15. Common Design Pitfalls

- **Attaching `instance_id` to every metric:** series count scales with instances and across each metric.
- **Hashing IDs to reduce cardinality:** hashing still yields a distinct value per instance.
- **Attaching `operation_id` or `request_id`:** every request spawns a new series.
- **Attaching unbounded `tenant_id`:** cardinality scales with tenants and can leak customer structure.
- **Using exception messages as labels:** unstable values that can expose sensitive data.
- **Using full URLs as labels:** dynamic paths/queries explode series counts.
- **Adding too many finite dimensions:** the product of dimensions can still produce huge combination counts.
- **Forgetting the histogram multiplier:** buckets, `_sum`, and `_count` inflate series counts beyond expectations.
- **Relying solely on relabeling:** the broker still allocates dynamic meters and Prometheus still scrapes pre-relabel payloads.
- **Alerting per instance:** creates excessive alert instances and operational noise.
- **Lacking cardinality tests:** regressions are discovered only after Prometheus is overloaded.

## 16. Metric Design Checklist for Service Brokers

- [ ] Every metric answers a clear operational question.
- [ ] Label values belong to bounded, enumerated, and controlled sets.
- [ ] `instance_id`, `binding_id`, `operation_id`, `request_id`, and `trace_id` are never used as metric labels.
- [ ] Raw tenant IDs, namespaces, resource names, URLs, and exception messages are never used as labels.
- [ ] Service/plan/provider labels use allowlisted keys with an explicit budget.
- [ ] Cardinality is estimated by multiplying label dimensions.
- [ ] Histogram bucket counts are factored into the series budget.
- [ ] Per-instance details are recorded in access-controlled structured logs/traces.
- [ ] Drill-down from metrics to traces/logs works via correlation IDs or exemplars.
- [ ] Dashboards and alerts prioritize aggregates by operation/service/provider/state.
- [ ] Active series and series churn are actively monitored.
- [ ] Tests verify meter counts do not grow with instance ID count.
- [ ] Exposition endpoint checks confirm no unexpected IDs or secrets appear.
- [ ] Relabeling is used only as a temporary mitigation after evaluating series collisions.

## 17. Practice Exercises

### Exercise 1: Calculating Cardinality

A metric has 5 `operation` values, 3 `outcome` values, 6 `service` values, and 20,000 `instance_id` values. Calculate the upper bound of time series and propose ways to reduce label dimensions.

### Exercise 2: Designing Provision Metrics

Design a counter and a histogram to measure provision count and latency by service/provider/outcome. Specify which labels have bounded value sets and which labels must be excluded.

### Exercise 3: Choosing Where to Store instance_id

An operator wants to inspect all operations for `instance-123`. Describe how to use aggregate metrics to spot anomalies and then use traces/logs to locate the exact operations without placing the ID into metric labels.

### Exercise 4: Analyzing Histograms

A histogram has 8 label-set combinations and 10 finite buckets. Estimate the number of classic histogram series per label-set combination, including `+Inf`, `_sum`, and `_count`; then propose ways to reduce bucket count or dimensions.

### Exercise 5: Regression Testing

Write a test generating 1,000 mock instance IDs and recording metrics for the same operation/service/outcome. Define assertions proving that meter count does not increase with the number of IDs.

## Conclusion

`instance_id` is vital identifying data for tracing a service instance, yet it is unsuitable as a label on metrics with long lifetimes and large populations. In Prometheus/Micrometer, every unique label set creates a time series; therefore, keep labels restricted to bounded dimensions such as operation, outcome, service, provider, and state. Per-instance details belong in structured logs, traces, or exemplars. By budgeting cardinality upfront, testing meter counts, and monitoring active series, a service broker keeps monitoring stable as instances, bindings, and operations scale.

## References

- [Prometheus Documentation — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus Documentation — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus Documentation — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus Documentation — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Micrometer Documentation — Meter concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)
- [Micrometer Documentation — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
