# Infrastructure metrics, integration metrics, and custom metrics

A Datadog dashboard can display host CPU, Redis connection count, and successful checkouts over the same time range. All of them are metrics, yet they come from different sources, have different owners, and answer different questions.

Infrastructure metrics help understand resources and the execution platform. Integration metrics expose data collected or converted by an integration from an underlying technology. Custom metrics add quantities defined by the application or organization for specific needs.

These three groups can overlap. "Infrastructure" describes the scope of the quantity; "integration" describes the collection path or package; "custom" can describe user-defined data and also carries a specific meaning in service usage management. Keep these perspectives distinct to select the right data and avoid false assumptions about cost.

## 1. Comparing the roles of the three groups

| Group | Typical question | Common sources | Limitations to remember |
| --- | --- | --- | --- |
| Infrastructure metrics | Are resources sufficient, or are there signs of saturation or underlying faults? | Operating system, host, container, cloud platform | Do not by themselves fully describe user impact |
| Integration metrics | How is a technology or dependency behaving? | Database, cache, queue, web server, service API | Only contains data supported by the source, permissions, and integration |
| Custom metrics | Is the tracked application/business activity meeting expectations? | Application code, custom check, API, DogStatsD, or suitable metric generation mechanism | You own the definition, quality, and cardinality |

No single group suffices for every investigation. Normal CPU does not rule out checkout errors. A drop in successful checkouts does not automatically point to the database or network as the cause.

```mermaid
flowchart TD
    U[Operational question] --> I[Infrastructure: resources and limits]
    U --> D[Integration: component/dependency state]
    U --> C[Custom: application/business behavior]
    I --> R[Correlate with logs, traces, and changes]
    D --> R
    C --> R
```

## 2. Infrastructure metrics: understanding resources and runtime platform

### 2.1. Common quantity categories

| Category | Example quantities | Investigation direction |
| --- | --- | --- |
| CPU | Utilization, system time, limits/throttling when data exists | Is work consuming CPU or being throttled? |
| Memory | Process/container/host memory, pressure or allocation failures | Which scope is near its limit and which memory portion is growing? |
| Disk/filesystem | Capacity, inodes, I/O latency or throughput | Out of space or waiting on I/O? |
| Network | Traffic, errors, connections per source capability | Is communication changing or hitting network resource limits? |
| Container/platform | Allocated resources, workload count, restarts, and status | Are lifecycle or capacity changes occurring? |

A commonly seen infrastructure metric name is `system.cpu.user`. When using any specific metric, inspect the definition, unit, and scope provided by the actual source.

### 2.2. Measurement scope determines how to read it

Host CPU can include multiple applications. Container memory is bounded differently from total host RAM. Process RSS is not identical to Java heap.

Therefore, a statement like "memory is at 80%" needs additions:

- 80% of which scope?
- Is the denominator host RAM, container limit, or max heap?
- Is the value instantaneous or aggregated over what interval?
- Which processes or workloads fall within the scope?

Do not attribute a shared host metric to a single service if that relationship has no basis. You may need process/container data or application metrics to narrow it down.

### 2.3. High utilization alone is not enough to conclude an incident

A busy CPU might be efficiently processing increased workload. High memory usage might include useful cache. Conversely, an application may be slow while CPU is low because it is waiting on pools, locks, or external services.

Infrastructure metrics must be cross-checked against traffic, errors, latency, and limits. What matters is whether resources are causing or reflecting service degradation.

### 2.4. Agent data and cloud data can differ

The same VM may have metrics from the Agent and from a cloud provider. They can differ in measurement cadence, latency, normalization, and the set of included resources.

Similar names do not prove two metrics must match point-for-point. Read source definitions before using them to cross-check or replace one another.

## 3. Integration metrics: understanding components and dependencies

### 3.1. What does an integration do?

An integration can read APIs, run observation queries, poll statistics endpoints, or use other mechanisms to turn source data into metrics with context in Datadog.

For example:

```text
Redis/database/web server/cloud service
  → supported data interface
  → integration or collection component
  → metric with corresponding name, type, unit, and tags
```

Some integrations run via the Agent; some use APIs or cloud mechanisms. "Integration metrics" does not mean all of them are collected from the same place or on the same schedule.

### 3.2. Questions integration metrics support

- How many connections or waiting jobs does the database currently have?
- Does the cache show changes in hit/miss or memory?
- How are queue backlog, processing rate, or consumers behaving?
- Does the load balancer have healthy backends and error responses?
- Is a managed service approaching a published limit?

An example metric name you may encounter in a Redis integration is `redis.net.clients`. Verify the actual metric and definition provided by the integration version and configuration in use.

### 3.3. Integrations do not automatically enable all data

The presence of an integration in the UI or a config directory does not prove data is flowing. The source may require enabling an endpoint, read permissions, credentials, or dedicated data-type settings.

An integration working at a basic level also does not guarantee every advanced metric is present. Some quantities require additional permissions, settings, or features from the source and collection path.

### 3.4. Read source definitions instead of guessing from names

A "connections" metric could be currently open, active, total created, or allowed limit. A "requests" metric could be an interval count, a rate, or a cumulative counter prior to conversion.

Before building a dashboard, document clearly:

| Attribute | Question |
| --- | --- |
| Definition | What is counted and what is excluded? |
| Unit | Count, percent, bytes, seconds, or another unit? |
| Type | Gauge, count/rate, or distribution data? |
| Scope | One instance, one cluster, or the whole service? |
| Cadence | How often does new data arrive and is there source delay? |
| Tags | Which dimensions can be grouped by? |

Do not use the metric name as the sole source for understanding the quantity.

## 4. Custom metrics: defining what your specific system needs to know

### 4.1. Quantities you need to emit yourself

Example in a checkout system:

```text
shop.checkout.started
shop.checkout.completed
shop.checkout.failed
shop.queue.depth
shop.checkout.duration
```

The names are illustrative and do not by themselves define type or unit. Each metric needs its own contract.

Custom metrics can reflect business outcomes or technical details that integrations do not provide. For instance, "paid and order persisted successfully" is a milestone the operating system does not know.

### 4.2. Pick the exact measurement point

For `shop.checkout.completed`, agree on what success means:

- Payment service call finished?
- Order durably persisted?
- Success response sent?
- A subsequent async step completed?

If each team chooses a different meaning, the metric total will no longer be a unified indicator. Retries must also be considered: one user action can involve multiple internal attempts.

You may need to separate "payment attempts" and "completed checkouts" into two quantities. Do not use one metric for both just because both relate to checkout.

### 4.3. Custom metric contract

Example design document:

```yaml
metric_contract:
  name: shop.checkout.completed
  meaning: checkout_completed_after_required_persistence
  type: event_count
  unit: checkout
  owner: checkout-team
  source: application
  context:
    - service
    - env
    - region_when_known
  retry_rule: count_the_defined_business_completion
```

This is neither a Datadog payload nor an exactly-once processing guarantee. It describes the intent so implementers choose the right mechanism and verify behavior.

### 4.4. Submission paths for custom metrics

| Path | Characteristics to understand |
| --- | --- |
| DogStatsD to Agent | Local/internal receiver, metric types, data batching, and potential packet loss per transport |
| Appropriate ingestion API | Authentication, schema, timestamps, batching, and retries |
| Custom Agent check | Source polling schedule, error handling, data types, and code owner |
| Metrics generated from other data when supported | Selection criteria, aggregation, completeness, and source data policies |

A different collection path does not automatically make the metric contract right. Counting logic, units, and context must still be consistent.

### 4.5. Observability metrics are not automatically a transaction ledger

Telemetry can pass through buffers, retries, sampling, or bounded pipelines. Aggregated data does not retain every individual transaction in full.

For reconciling individual checkouts or figures requiring transactional accuracy, you must have a data source and design meeting those requirements. Custom metrics help detect anomalies quickly, yet do not by default replace transactional data sources.

## 5. How the groups intersect

### 5.1. Infrastructure metrics can be collected by an integration

CPU or filesystem data collected by an integrated component remains infrastructure data from an operational-question standpoint. Therefore, classifying by scope and classifying by collection path are not mutually exclusive.

### 5.2. Integrations can collect user-defined data

A generic integration like OpenMetrics can collect application-defined metrics. A custom check can also read proprietary sources and emit metrics.

Having the word integration in the path does not automatically place every metric into a fixed usage or billing bucket. You must inspect which metrics are collected and what configuration applies.

### 5.3. Custom metric is not a separate data type

A custom metric can be a gauge, count/rate, or distribution. Infrastructure and integration metrics also have corresponding types.

| Classification lens | Examples |
| --- | --- |
| Scope | Infrastructure, application, business |
| Source/collection path | Agent, cloud integration, API, DogStatsD, custom check |
| Data type | Gauge, count/rate, histogram/distribution per supported mechanism |
| Usage management | How the product and account actually meter the metric |

Separating these lenses helps you speak precisely. For example, a queue depth read by a custom check is a gauge of a technical state, collected via the Agent, with usage metering that should be checked against the account.

## 6. Do not infer cost solely from the group name

In technical design, custom metrics usually refer to data defined by the organization. In service management, custom metric scope or usage category also depends on product definitions, sources, configuration, and account terms.

Points to remember:

- Do not assume every metric collected by an integration is excluded from custom metrics.
- Do not assume one metric name equals one single usage unit.
- Tag and source combinations can generate multiple series under the same name.
- Metrics generated from logs, traces, or other sources may have separate usage accounting per feature.
- Collection, indexing, or queryability by tag dimensions can be governed by different settings.

When managing cost, use actual usage reporting and active configuration. Technical examples in this lesson do not replace commercial account definitions.

### Cardinality has its own design cost

A single custom metric named `shop.checkout.completed` attached to continuously new customer IDs or request IDs can generate many contexts. A metric of the same name with stable tags like service/env/region is far easier to manage.

Granular identifiers may belong in logs/traces. Do not add them to metrics merely because the source data happens to contain that field.

## 7. Building an initial set of metrics with purpose

Instead of collecting every possible metric, select along a chain of questions.

### 7.1. Application impact layer

You need to know traffic, errors, latency, and key service outcomes. Data can come from instrumentation, integrations, or custom metrics depending on the system.

### 7.2. Dependency layer

Select quantities that can explain behavior: connections, queues, upstream latency, limits, or errors of databases/caches/dependent services.

### 7.3. Infrastructure layer

Inspect resources and limits of relevant processes, containers, or hosts. You do not need every metric on every machine without a clear question or operational owner.

An initial table might be:

| Goal | Metric or quantity group | Owner |
| --- | --- | --- |
| Know checkout still serves well | Traffic, errors, latency, completion outcomes | Checkout team |
| Know if waiting on dependencies | Queues, connections, upstream response time | Service team with dependency team |
| Know if resources are constrained | CPU, memory, I/O, container limits | App/infra team per scope |
| Know observability pipeline works | Collector errors, silent sources, data latency | Observability platform team |

## 8. Example queries by source

### 8.1. Infrastructure metric

Given a source with the corresponding metric and tags:

```text
avg:system.cpu.user{env:prod} by {host}
```

The query helps compare hosts. Read the unit, normalization, and host source before concluding which application's CPU is high.

### 8.2. Integration metric

If the Redis integration emits this metric and the context matches:

```text
avg:redis.net.clients{env:prod}
```

Averaging across the entire scope is just one query choice. If you need connections per instance or the sum of independent sources, choose the corresponding grouping and aggregation. One host can run multiple instances, so `host` is not always enough to distinguish them.

### 8.3. Custom metric counting outcomes

Suppose `shop.checkout.completed` is emitted with an appropriate counting type, such as a counter via DogStatsD:

```text
sum:shop.checkout.completed{env:prod,service:checkout-api}.as_count()
```

The query illustrates viewing interval volume aligned with the source's count/rate semantics. Do not mechanically apply `.as_count()` to a snapshot gauge that does not share that meaning.

### 8.4. Keep the same scope when correlating

If checkout metrics filter one region while Redis metrics pull all regions, correlations can become blurred. If infrastructure uses a wide window while application metrics use a short window, peaks may not align.

Match service, environment, resource, time, and version where appropriate. Only assign dimensions that have a real basis in the source; shared data may require a different correlation approach.

## 9. Investigation example: completed checkouts drop

Suppose during the same time range:

| Observation | Source | Initial inference |
| --- | --- | --- |
| Incoming requests nearly flat | Application traffic metrics | Drop in outcomes is not explained solely by less traffic |
| Completed checkouts drop, errors rise | Custom/application metrics | Service delivery is impacted |
| Connections or queues at dependency rise | Integration metrics | Dependency or serving capacity needs inspection |
| Host CPU has not risen noticeably | Infrastructure metrics | No evidence yet that host CPU is the main bottleneck |

These observations form a hypothesis about dependency waiting or pool limits. They are not yet enough to prove root cause.

Use traces to see where requests spend time, logs to confirm timeouts/retries, and change events to check for new configurations. If requests wait on a pool before calling the dependency, looking only at dependency-side processing time may miss the wait time.

After tuning within permitted scope, verify that traffic, outcomes, errors, and latency recover together. A queue metric dropping once traffic has stopped does not prove the issue is fixed.

The example shows each metric group contributes one part of the story: impact, component, and resource.

## 10. Establishing a minimal metric catalog

A catalog keeps dashboard authors and on-call engineers from guessing:

| Field | Content to record |
| --- | --- |
| Metric name | Actual name queried |
| Meaning | Quantity and counted cases |
| Type/unit | Gauge, count/rate, distribution; consistent unit |
| Source | Agent, integration, application, API, or specific pipeline |
| Scope | Host, instance, service, queue, or resource set |
| Required tags | Service/env and dimensions valid for the source |
| Cadence/latency | Source frequency and update characteristics |
| Owner | Person/team owning definition and troubleshooting |
| Consumers | Related dashboards, monitors, reports |
| Limits | Sampling, missing data, double-counting, or precision |

For integration metrics, rely on source definitions and configuration. For custom metrics, the emitting team must write and maintain the contract.

### Metric lifecycle

When changing name, unit, tags, or emission logic, check dependent resources. Old data can retain its previous meaning; do not let the same name hold two conflicting units or definitions without a plan.

When a service is retired, review collectors, custom checks, and monitors to avoid keeping failing sources or orphaned metrics.

## 11. Data quality must be verified

A useful metric must pass four layers:

```text
Accurate source measurement
  → accurate collection
  → accurate context
  → accurate query
```

### Accurate source measurement

Appropriate definition, unit, measurement point, and retry logic.

### Accurate collection

Source is readable/submittable, permissions and network work, and limits do not drop data unexpectedly.

### Accurate context

Service, env, resource source, and tags do not conflict. A shared metric is not misattributed as belonging solely to one application.

### Accurate query

Aggregations across sources and over time make sense. Do not average local p95s as system-wide p95; do not take unweighted averages of error rates when traffic across groups differs.

Any layer can break a dashboard even while the other layers keep running.

## 12. Common classification mistakes

| Misconception | Appropriate understanding |
| --- | --- |
| Infrastructure and integration metrics are mutually exclusive | An infrastructure metric can be collected by an integration |
| Integrations always expose every metric of a technology | Depends on source capabilities, permissions, and config |
| Custom metric is a type like gauge | Custom describes source/definition, whereas gauge is a data type |
| Low CPU means the application is healthy | The app may be failing or waiting on other resources |
| Having many metrics means good observability | Needs the right questions, context, and actionability |
| One metric name equals one usage unit | There are multiple source/tag combinations and specific metering |
| All metrics via integrations share the same billing | Check definitions alongside actual usage configuration |
| No data means value 0 | Could be a source, collection, or query issue |
| Two paths from the same source can be summed | Check overlap, units, and semantics |

## 13. Hands-on exercise: selecting and explaining metrics

Choose a test service together with a dependency you are permitted to observe.

1. List one infrastructure metric, one integration-provided metric, and one user-defined or needed custom metric.
2. For each metric, record name, source, type, unit, scope, and owner.
3. Explain where the groups overlap.
4. Write an operational question each metric helps answer.
5. State a question each metric cannot answer on its own.
6. Query the sources within the same environment and matching time range.
7. Check tags and cross-source aggregations.
8. Pick an overall failure scenario and describe how to use all three layers to investigate.
9. Identify one cardinality or double-counting risk.
10. Check actual usage accounting of the metrics in the account rather than inferring from group names.

The lesson is complete when you can select metrics by role, understand their contract and source, and combine the layers to test hypotheses. Infrastructure metrics, integration metrics, and custom metrics complement one another so Datadog reflects runtime conditions, component health, and service delivery outcomes.