# Defining Data Sources and Signal Collection Contracts

An alert is only as reliable as the input data reflecting the true state of the service. If metrics are missing, logs lack context, traces fail to connect across services, or events arrive late, a rule can miss an incident or fire false alerts. Therefore, before setting alert thresholds, operations teams need to determine where data comes from, who is responsible for producing and maintaining it, what the data means, and what guarantees the collection system must satisfy.

Within the **DEVOPS_ALERTING_STRATEGY** module, a signal collection contract is the foundation for designing actionable alerts based on service health, SLOs, and user impact. The contract aligns teams on how telemetry is emitted, transported, stored, and consumed; as a result, threshold setting, grouping, inhibition, routing to the on-call team, investigation via runbooks, and end-to-end alert pipeline testing can all rely on consistent data.

## Learning Objectives

After this lesson, you will be able to:

1. Identify data sources used for monitoring and alerting, including metrics, logs, traces, events, and synthetic checks.
2. Distinguish between data reflecting user experience and data describing infrastructure or dependency state.
3. Design a signal collection contract specifying owner, definition, schema, labels, units, timing, frequency, and quality requirements.
4. Recognize risks caused by missing data, delayed data, incorrect semantics, high cardinality, or broken correlation between signals.
5. Verify that data is sufficiently reliable before using it as a production alert condition.

## 1. Data Sources and Operational Signals

A **data source** is a component or process that generates data used by operations teams to understand service health. A source may reside in the application, infrastructure, data platform, external systems, or an active probe. An **operational signal** is data with well-defined semantics that can be used to evaluate service health, user experience, or operational risk.

Not all data is a suitable signal for alerting. A debug log entry may be useful during an investigation, yet not stable enough to serve as a paging condition. A CPU metric can describe load level, but it does not by itself prove that users are experiencing errors. You should define the operational question first, and then choose the data source and type.

### Common Data Source Types

| Data Source / Type | Contents | Questions It Can Answer |
|---|---|---|
| **Application metrics** | Counters, gauges, and histograms emitted by the application | How are error rates, latency, and successful transaction counts changing? |
| **Infrastructure metrics** | CPU, memory, disk, network, pools, and runtime resources | Which component is approaching its resource limits? |
| **Logs** | Event records with timestamps and context | Which error caused the request to fail, at which step, and with which dependency? |
| **Traces** | Spans representing a request's path across multiple components | In which service or dependency did the latency or error originate? |
| **Business/domain events** | Business events such as order created, payment completed, or transaction declined | Did the user journey complete in the expected state? |
| **Synthetic checks** | Active probes simulating user behavior | Is a critical journey working from an external perspective? |
| **External/dependency telemetry** | Status, quota, latency, or errors from dependent systems | Is a dependency degraded or throttling capacity? |
| **Pipeline/job signals** | Runtime duration, processed record count, watermark, and job status | Is data or batch work being processed on time? |

An alerting system typically combines multiple sources. Metrics are suited for evaluating trends and SLIs; logs and traces support investigation; business events verify business outcomes; and synthetic checks detect failures across an end-to-end journey. Understanding the limits of each source prevents over-interpreting any single signal in isolation.

## 2. Choosing Sources Starting from Questions and SLIs

Start by describing what you need to know. For example, for a checkout service:

- Are users completing valid transactions? You need a business event or application metric recording transaction outcomes.
- Are transactions completing within the target time? You need latency measurements with clearly defined start points, end points, and the set of included requests.
- At which step do errors occur? You need structured logs and traces connected across components.
- Is the service running out of resources? You need infrastructure metrics and saturation signals.
- Is the journey working from the outside? You need scheduled synthetic checks with regional results.

An **SLI (Service Level Indicator)** should reflect an aspect of the service that users care about, such as the proportion of valid requests completing successfully within an acceptable duration. The underlying data source must be sufficient to compute the SLI consistently. If a metric only counts HTTP 200 responses while payment processing has not actually finished, it can report healthy even when the user experience is broken.

For each SLI, specify clearly:

- Which set of requests or transactions belongs in the denominator and numerator.
- Which conditions count as success, failure, or exclusion from the calculation.
- When the measurement starts and ends.
- The data source, aggregation method, and data latency.
- How retries, duplicate requests, user cancellations, and test traffic are handled.

For instance, if the SLI is checkout success rate, the team must define what constitutes a valid transaction, which state confirms payment completion, and how to avoid counting a retried transaction multiple times. When definitions are ambiguous, teams can end up with two dashboards sharing the same SLI name but showing different numbers.

## 3. What Is a Signal Collection Contract?

A **signal collection contract** is a technical and operational agreement between the data producer, the collection platform, and the data consumer. The contract defines what the data means, how it is emitted, what minimum quality it must meet, and how changes are managed.

The contract should clarify three parties:

1. **Producer:** the application, agent, exporter, job, or external system generating the signal; responsible for semantics, schema, and emission.
2. **Collector/platform:** the agent, gateway, OpenTelemetry Collector, message broker, or ingestion backend; responsible for transporting, validating, processing, and storing data as committed.
3. **Consumer:** dashboards, SLIs, alert rules, analytics systems, or on-call engineers using the data; responsible for using the signal according to its intended meaning and understanding its limitations.

A strong contract prevents scenarios where a producer renames a metric without notice, a collector silently drops labels, or a consumer misinterprets units. It also establishes who responds when data fails to arrive, arrives malformed, or no longer meets quality standards.

### Minimum Contract Fields

| Field | Details to Align On |
|---|---|
| `signal_name` | Stable, convention-compliant, and unambiguous name |
| `description` | Business or technical meaning and what the signal measures |
| `producer` | Service, component, job, or emitting source |
| `owner_team` | Team responsible for the data and its changes |
| `signal_type` | Counter, gauge, histogram, log event, span, domain event, or synthetic result |
| `unit` | Unit such as requests, seconds, bytes, or ratio; clarify percentage vs. 0–1 ratio |
| `dimensions` | Allowed labels/attributes, their definitions, and value domains |
| `timestamp_semantics` | Whether timestamp reflects event time, measurement time, or collection time |
| `emission_frequency` | Expected emission rate or check cadence |
| `freshness_target` | Maximum delay allowed for data to be considered fresh |
| `completeness_target` | Required level of completeness or sampling coverage |
| `retention` | Retention period and data resolution if applicable |
| `transport` | Ingestion protocol, endpoint, topic, or pipeline |
| `schema_version` | Schema version and compatibility policy |
| `quality_checks` | Checks for format, value bounds, continuity, and consistency |
| `consumer_use` | SLIs, dashboards, alert rules, or workflows consuming the signal |

Not every signal requires the same level of detail across every field. However, name, semantics, owner, unit, timestamp, dimensions, and quality requirements must be clear before using a signal in critical alerts.

## 4. Metric, Log, and Trace Semantics

### Metrics

A metric must have a name, data type, unit, and interpretation rule. Three common types are:

- **Counter:** monotonically increases over time; used for requests, errors, or events. When computing rates, typically apply a rate function over a time window rather than comparing raw values across process restarts.
- **Gauge:** values that can go up or down, such as active connections, queue depth, or memory usage.
- **Histogram:** distributions of observations such as request duration or payload size; suitable for computing percentiles and tracking tail latency when configured properly.

Metric names and units must be consistent. For example, `http_request_duration_seconds` measures duration in seconds; if another source sends milliseconds under the same name, aggregations will be wrong. For counters, clarify how counter resets on process restarts are handled. For histograms, align on buckets or native histogram support so percentile calculations remain meaningful.

### Logs

Logs should be structured with stable fields such as timestamp, severity, service, environment, event name, and trace ID whenever they can be correlated with a request. Free-text message fields help humans read context, but they make fragile alert conditions. If you need to count a specific event type, use a structured event name or a dedicated metric rather than relying on matching mutable text strings.

Logs should distinguish between when the event occurred and when the collector received the record. When an application loses connectivity and backfills logs later, having both timestamps reveals delayed data. Log payloads must not contain passwords, tokens, payment details, or unnecessary personal data; policies should mask or strip sensitive fields before storage and sharing.

### Traces

Traces require consistent trace IDs and span IDs to link steps of the same request. Spans should capture service, operation, start/end timestamps, status, and relevant dependencies. Context propagation must be maintained across HTTP, message queues, and asynchronous boundaries to connect the full journey.

Sampling can reduce storage costs, but its impact must be understood. If only a fraction of traces are retained, observed trace counts cannot be assumed to equal total request counts or serve as a complete count for SLIs. Critical errors may require tail-based sampling or dedicated retention policies; decisions should be validated against traffic volume and cost.

## 5. Controlled Label and Attribute Design

Metric labels and log/trace attributes slice data by service, environment, region, version, or dependency. They aid investigation and routing, yet every dimension increases the number of time series or data volume.

**Cardinality** is the number of distinct combinations of label values. Continuously varying values such as user IDs, email addresses, session IDs, request IDs, or URLs with dynamic IDs can create unbounded cardinality, driving up costs and putting pressure on storage backends. Do not put per-request or per-user identifiers into metric labels. When detailed lookup is needed, use logs or traces with appropriate access controls and retention policies.

A baseline label set often includes:

- `service`: stable service identifier.
- `environment`: environment such as production or staging.
- `region` or `zone`: deployment region from a finite value set.
- `version`: running version or release following a clear convention.
- `operation`: normalized operation name without dynamic path parameters.
- `status` or `error_type`: outcome category with a bounded set of values.

You do not need to attach every label to every signal. Keep only dimensions that serve operational questions. Owning team names can be looked up from a service catalog based on `service`, avoiding inconsistent `team` label values across multiple producers for the same service.

## 6. Data Quality: Completeness, Accuracy, Freshness, and Consistency

A signal can exist and still be too unreliable for alerting. At a minimum, evaluate the following dimensions:

| Dimension | Verification Question | Failure Symptoms |
|---|---|---|
| **Completeness** | Are expected events or samples present? | Gaps in metrics, missing logs in a region, abnormally low event counts |
| **Accuracy** | Do values accurately reflect events and units? | Double counting, wrong units, success status mislabeled |
| **Freshness** | Does data arrive within the allowed delay? | Stale timestamps, pipeline lag, stalled watermark |
| **Consistency** | Do sources share the same definitions and states? | Dashboards and SLIs compute different numbers, inconsistent service names |
| **Validity** | Does data conform to the schema and value bounds? | Invalid labels, negative values on non-negative metrics, events missing required fields |
| **Uniqueness** | Is a single event recorded multiple times unexpectedly? | Duplicate events or retries inflating transaction counts |
| **Availability** | Are the source and pipeline available to emit and ingest data? | Collector disconnected, exporter stopped, backend not receiving samples |

Quality thresholds should be defined for every critical signal. For example, if a request rate metric stops updating for several minutes, an alert rule might see no errors simply because no new samples arrived. A "no data" alert or freshness check must detect this condition. If you only check metric values without checking data presence, a broken pipeline can make dashboards look quiet while the service is actually failing.

For asynchronous events, specify how late, out-of-order, duplicate, and retried events are handled. For counters, understand resets. For aggregated data, document time windows and gap handling. These rules directly affect alert thresholds and reliability.

## 7. Example Signal Contract for Checkout

The following example describes a contract for a checkout request error rate metric. It illustrates structure and conventions; actual metric names, exporters, and thresholds must be confirmed by the owning team.

```yaml
signal_name: checkout_request_errors_total
description: "Total checkout requests ending in error by standard classification"
producer: checkout-api
owner_team: commerce-platform
signal_type: counter
unit: requests
dimensions:
  service: [checkout-api]
  environment: [production, staging]
  region: [region-a, region-b]
  error_type: [timeout, dependency, validation, internal]
timestamp_semantics: event_time
emission_frequency: on_each_request_completion
freshness_target: "new samples visible within 60 seconds"
schema_version: "1.0"
quality_checks:
  - counter_is_monotonic_between_resets
  - label_values_match_allowed_set
  - no_request_or_user_identifiers_in_labels
  - samples_present_for_active_instances
consumer_use:
  - checkout_error_ratio
  - checkout_slo_burn_rate_alert
```

An illustrative Prometheus query for the five-minute error ratio:

```promql
sum(rate(checkout_request_errors_total{environment="production"}[5m]))
/
sum(rate(checkout_requests_total{environment="production"}[5m]))
```

This query is meaningful only if both metrics share the same request population, classification labels, counting unit, and retry handling. If the error metric counts every attempt while the total metric counts each final transaction, the ratio will be distorted. Define the denominator, retry behavior, and exclusion cases clearly before using the query as an SLI or alert condition.

## 8. Data Collection, Transport, and Storage

A contract does not stop at data definition. It must describe the path from producer to consumer:

1. The application or exporter emits the signal with the agreed schema and labels.
2. The agent or collector receives the data, attaches required environment metadata, and validates the format.
3. The pipeline transports data to the backend over a supported protocol with appropriate retry or buffering mechanisms.
4. The backend confirms data is stored at the specified resolution and retention.
5. Dashboards, SLIs, and alert rules read data from the designated source.
6. The pipeline's own health checks confirm that data continues arriving on time.

For each stage, define behavior during connection loss, full buffers, overload, authentication failures, or schema incompatibility. Unbounded retries can amplify load when the backend recovers; finite buffers can drop data during prolonged outages. Choose policies appropriate to signal criticality and know whether the pipeline guarantees at-most-once, at-least-once, or another delivery semantic.

For data feeding urgent alerts, collection latency must be significantly smaller than the desired response time. If a metric only becomes visible after ten minutes while an alert must detect issues within two minutes, the source or pipeline violates the contract. Account for scrape intervals, batch intervals, processing delays, and alert rule evaluation intervals.

## 9. Managing Schema Changes and Versioning

Metric names, log fields, span attributes, or domain events evolve as applications change. Incompatible changes can leave dashboards blank, break queries, or silently disable alerts without anyone noticing.

Apply these principles:

- Schema changes must have an owner, rationale, version, and list of impacted consumers.
- Prefer adding optional fields before removing or repurposing existing fields.
- Never reuse a metric name for a different meaning or unit.
- For breaking migrations, maintain a parallel transition period so consumers can migrate to the new schema.
- Verify dashboards, SLIs, alert rules, and runbooks before releasing changes.
- Monitor both old and new signals during the transition window, then deprecate the old signal according to plan.

A change can be valid in code yet break operational contracts. Instrumentation and schema reviews should therefore be part of the service change process alongside testing related alerts.

## 10. Verifying the Contract Before Alerting

For each critical signal, confirm:

1. Is there a specific operational question or SLI that the signal answers?
2. Are the producer, owner, and consumers identified?
3. Are the name, semantics, data type, unit, and timestamp semantics clear?
4. Do labels and attributes use controlled value sets without creating excessive cardinality?
5. Are freshness, completeness, and availability requirements aligned with detection time targets?
6. Does the pipeline observe collection health and detect no-data conditions?
7. Is the schema versioned with a compatible change process?
8. Is data protected, access-controlled, and stripped of unnecessary sensitive information?
9. Have SLI queries or alert rules been tested with sample data, retries, counter resets, and missing-data scenarios?
10. Has the end-to-end path from producer to backend, alert rule, and notification to the right on-call team been tested?

If a signal lacks a clear definition or fails to meet required freshness, record the gap and remediate it before relying on it for paging. When contracts are maintained, teams can evolve applications and platforms while preserving the meaning of operational data.

## Conclusion

Defining data sources is the first step toward building reliable operational signals. Collection contracts align producers, collectors, and consumers on semantics, schemas, units, labels, timestamps, frequency, freshness, quality, and change management. When metrics, logs, traces, business events, and synthetic checks are collected properly with checks for completeness and continuity, operations teams have a solid basis for calculating SLIs/SLOs, setting alert thresholds, and investigating incidents without being misled by bad or missing data.
