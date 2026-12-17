# Standardizing Service Names, Environment Labels, and Identifiers Across Sources

## Lesson Objectives

A Grafana dashboard combines metrics from Prometheus, logs from Loki, and traces from Tempo. When the on-call engineer filters service to `checkout-api` and environment to `production`, the metrics panel displays data while the Logs panel is blank; trace-to-logs also finds no matching logs. Investigation reveals the same application is recorded as `checkout-api` in traces, `checkout_api` in metrics, and `checkout` in logs; environment is recorded as `prod`, `production`, and `prd` respectively.

All sources contain data, yet they do not refer to the same entity under a shared convention. Signal correlation starts from a consistent identity contract:

- **Service identity:** identifies the logical service, stable across deployments.
- **Environment label:** identifies production, staging, development, or organization-defined environments.
- **Instance and infrastructure identifiers:** distinguish pods/processes/hosts/clusters without turning them into service names.
- **Trace/span/request identifiers:** connect a log record or exemplar to the exact trace/span when context exists.

This lesson belongs to the **Signal Correlation** chapter of the OBSERVABILITY_VISUALIZATION_GRAFANA module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal correlation, access control, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Establish canonical conventions for service name, service namespace, environment, version, and instance ID.
2. Distinguish service identity from pod, container, host, cluster, and request identities.
3. Map OpenTelemetry Resource attributes to metric labels, Loki labels/structured metadata, and Tempo resource attributes.
4. Normalize aliases like `prod`, `prd`, and `production` without losing raw data needed for traceability.
5. Correlate metrics, logs, and traces using service/environment alongside trace ID/span ID.
6. Use Prometheus labels, Loki selectors, Tempo search, and Grafana variables consistently.
7. Avoid high cardinality, label explosion, and placing sensitive data into labels.
8. Plan migrations when changing naming conventions and verify results across all three sources.
9. Diagnose why dashboard variables or trace-to-logs return empty results despite signals existing.
10. Design dashboards supporting drill-down across metrics, logs, and traces.

> **Principle:** Use one service identifier and one environment convention throughout; keep instance IDs and trace IDs in their proper scopes. Standardization must have clear rules, be verifiable, and avoid unnecessary cardinality.


---

## 1. Why Standardize Identifiers Across Signals?

### 1.1. Each Backend Has Its Own Representation

A service may appear across three systems:

| Source | Example Identifier | Role |
| --- | --- | --- |
| Prometheus | `service_name="checkout-api"` | Associates metric series with service |
| Loki | `{service_name="checkout-api"}` | Selects log streams |
| Tempo / OpenTelemetry | `resource.service.name="checkout-api"` | Identifies span producer |
| Grafana dashboard | `$service = checkout-api` | Selects the same service across panels |

Field names may differ due to label syntax constraints and exporter mappings. What matters is that **canonical values** and semantics align.

### 1.2. What Happens Without Standardization?

- Dashboard variable selects `checkout-api`, yet Loki stores `checkout`.
- Metrics panel filters `environment="prod"`, while Tempo stores `deployment.environment.name="production"`.
- Trace-to-logs builds selectors that fail to match Loki labels.
- Logs-to-traces extracts trace IDs from the wrong field or wrong format.
- One service is split into multiple groups across alerts/dashboards.
- Release comparisons or error rates by service get fragmented.
- On-call engineers must memorize per-backend aliases during incidents.

### 1.3. Standardization Does Not Mean Forcing Every Field into One String

Related identifiers serve distinct meanings:

- `service.name` identifies the logical service.
- `service.instance.id` identifies one instance of the service.
- `k8s.pod.name` identifies the pod.
- `host.name` identifies the host.
- `trace_id` identifies the trace.
- `span_id` identifies the span.
- `request.id` identifies the application-level request, if present.

Putting pod names into `service.name` causes every pod replacement to look like a new service on dashboards. Putting trace IDs into Loki index labels or Prometheus labels causes cardinality to surge.

### 1.4. Identity Contract

A solid contract specifies:

1. Canonical name of each attribute.
2. Meaning and scope.
3. Data type.
4. Value formatting rules.
5. Source responsible for emitting the value.
6. Alias/migration rules.
7. Which backend stores it as a label, resource attribute, structured metadata, or log body field.
8. Who owns changes and how verification is performed.

The contract must be enforced at instrumentation/collector/agent and ingestion pipelines; Grafana simply consumes standardized fields for querying and correlation.

---

## 2. Designing Canonical Service Identity

### 2.1. service.name

`service.name` is the logical service name. Pick a short, stable, readable value, for example:

- `checkout-api`
- `payment-api`
- `inventory-worker`
- `edge-gateway`

Recommended rules:

- Use lowercase.
- Use hyphens for compound words.
- Do not embed environment, pod ID, version, or region into the name.
- Do not use hostname in place of service name.
- Do not change the name on every deployment.
- Avoid generic names like `app` or `unknown_service` in production whenever a specific name can be configured.

Canonical names need clear owners and consistent usage across SDK Resources, metric labels, Loki labels, and dashboard variables.

### 2.2. service.namespace

`service.namespace` groups services by business domain or organization, such as `commerce`, `identity`, or `platform`. It is not necessarily the Kubernetes namespace.

Example:

~~~text
service.namespace = commerce
service.name      = checkout-api
~~~

A Kubernetes namespace might be named `commerce-prod`; that is infrastructure metadata, not an automatic replacement for `service.namespace`.

### 2.3. service.version

`service.version` identifies the service version emitting telemetry, e.g., `2.14.0` or a standardized commit/build version.

Use version to:
- Compare errors across releases.
- Detect bugs appearing only on a single version.
- Cross-check deployment annotations.
- Analyze rollouts/canaries.

Do not embed version in `service.name`, as that splits one logical service into multiple distinct names on every release.

### 2.4. service.instance.id

`service.instance.id` identifies a specific instance during its lifetime. Examples include a pod UID, a platform-assigned instance identifier, or a stable ID for the process instance.

Do not use an ID that can be reused simultaneously by concurrent instances. If derived from hostname or pod name, understand its reusability and lifecycle.

### 2.5. Identity Is a Tuple, Not an Arbitrary Concatenated String

A helpful perspective:

~~~text
Service identity:
  service.namespace = commerce
  service.name = checkout-api

Deployment context:
  deployment.environment.name = production
  service.version = 2.14.0

Runtime instance:
  service.instance.id = checkout-pod-7d9a
  k8s.cluster.name = cluster-a
  k8s.namespace.name = commerce-prod
  k8s.pod.name = checkout-api-7d9a
~~~

This tuple allows dashboards to group by service, filter environment/version, and drill down to instances without mixing concepts.

### 2.6. Avoid Using Display Names as Machine Identifiers

Friendly names like `Checkout API (Production)` work as panel titles or display names. Queries require stable identifiers like `checkout-api`. Changing UI language or formatting should never change machine identifiers.

---

## 3. Standardizing Environment Labels

### 3.1. Choose a Canonical Vocabulary

A sample value set:

| Canonical Value | Aliases to Map |
| --- | --- |
| `production` | `prod`, `prd`, `live` |
| `staging` | `stage`, `stg`, `preprod` |
| `development` | `dev`, `develop` |
| `test` | `testing`, `qa` |
| `local` | `localhost` |

This is an example. Organizations must define an official vocabulary; do not automatically map `preprod` to `staging` if the two environments have distinct operational meanings.

### 3.2. Modern Attributes

Modern OpenTelemetry semantic conventions use `deployment.environment.name` to describe environment. Older systems may use `deployment.environment` or custom keys. Inspect SDK versions, Collectors, and actual schemas before migrating.

In Prometheus/Loki, labels follow backend conventions, e.g.:

~~~text
deployment_environment = "production"
environment = "production"
~~~

Label names may differ, but they must have documented mappings and identical canonical values.

### 3.3. Do Not Infer Environment from Service Name

Names like `checkout-api-prod` mix service identity and deployment context. When filtering staging/prod, you need a dedicated environment field.

When environment is baked into service names, dashboards struggle to:
- Compare the same service across environments.
- Build an independent `environment` variable.
- Group alerts by service.
- Share service identities across Tempo and logs.

### 3.4. Unknown Environments

Do not force every unfamiliar value to `production`. Apply clear rules:
- Recognized values: map aliases to canonical values.
- Invalid values: route to quarantine/unknown per policy.
- Missing field: flag explicitly as missing rather than defaulting to `production`.
- Keep raw values in pipeline/audit fields if needed for migration investigation.

`unknown` can be useful for spotting unstandardized data, though it should never serve as a silent default masking configuration bugs.

---

## 4. Standardizing Instance and Infrastructure Identifiers

### 4.1. Separating Logical Service from Runtime

| Attribute | Meaning | Example |
| --- | --- | --- |
| `service.name` | Logical service | checkout-api |
| `service.instance.id` | Specific instance | pod UID or instance ID |
| `k8s.cluster.name` | Kubernetes cluster | cluster-a |
| `k8s.namespace.name` | Kubernetes namespace | commerce-prod |
| `k8s.pod.name` | Pod | checkout-api-7d9a |
| `k8s.container.name` | Container | app |
| `host.name` | Host | node-17 |
| `cloud.region` | Region | ap-southeast-1 |

Not every deployment uses Kubernetes. For VMs, serverless, or managed services, choose corresponding Resource attributes while keeping the same semantics for service identity and environment.

### 4.2. Instance IDs Have a Lifecycle

A new pod may be created during rollouts, autoscaling, or rescheduling. That does not create a new logical service. Instance ID should change when a new instance spins up; `service.name` stays stable.

### 4.3. Avoid High Cardinality in Metric Labels

Instance, pod, and container labels help with debugging, yet series count scales with instances and combined dimensions. Only add necessary labels to critical metrics; never add `trace_id`, `request_id`, or `user_id` as metric labels.

### 4.4. Separate Cluster and Region

Cluster names can repeat across cloud accounts or regions. When global uniqueness is needed, retain cloud account/region or platform context rather than stuffing everything into `service.name`.
## 5. Mapping Identifiers Across Prometheus, Loki, and Tempo

### 5.1. Reference Mapping Table

A contract may specify:

| Canonical Meaning | OpenTelemetry Resource | Prometheus Label | Loki Label/Metadata | Tempo |
| --- | --- | --- | --- | --- |
| Service name | `service.name` | `service_name` | `service_name` | Resource `service.name` |
| Service namespace | `service.namespace` | `service_namespace` | `service_namespace` if needed | Resource `service.namespace` |
| Environment | `deployment.environment.name` | `deployment_environment` | `environment` | Resource `deployment.environment.name` |
| Version | `service.version` | `service_version` if needed | Controlled metadata or label | Resource `service.version` |
| Instance | `service.instance.id` | Label only if needed | Structured metadata/field | Resource `service.instance.id` |
| Cluster | `k8s.cluster.name` | `cluster` | `cluster` | Resource attribute |
| Kubernetes namespace | `k8s.namespace.name` | `namespace` | `namespace` | Resource attribute |
| Pod | `k8s.pod.name` | `pod` when needed | Controlled metadata or label | Resource attribute |
| Trace ID | Trace context | Exemplar reference, not regular label | Structured metadata/log field | Trace ID |
| Span ID | Span context | Do not use as label | Structured metadata/log field | Span ID |

This table is a sample contract, not an automatic default mapping for every exporter. Prometheus/Loki names must obey backend label naming rules; OTel semantic attribute names contain dots and are therefore usually converted to underscores when exported as Prometheus-style labels.

### 5.2. Prometheus: Labels Are Time Series Dimensions

Prometheus identifies a time series by metric name and its full label set. Thus:

~~~promql
http_server_request_duration_seconds_count{
  service_name="checkout-api",
  deployment_environment="production"
}
~~~

This example assumes the pipeline exports those labels. Actual metric and label names depend on instrumentation/exporters.

Standardize service/environment at target discovery, exporters, or Collectors before scraping/ingesting. Avoid relying on dashboard regexes to merge dozens of non-standard service names.

### 5.3. Resource Attributes in Metrics

OpenTelemetry metrics have Resource attributes and datapoint attributes. When converted to Prometheus, Resource attributes do not always automatically become labels on each metric series. Promoting/copying them depends on exporter/receiver configuration and attribute selection.

Some deployments use the Collector's Prometheus exporter with resource-to-telemetry conversion; others use OTLP ingestion and configure resource attribute promotion at a Prometheus-compatible backend. Verify exact configurations, as promoting too many attributes can sharply increase cardinality.

### 5.4. Loki: Labels for Stream Selection, Metadata for the Rest

A log stream is identified by its label set. Moderate-cardinality labels work well:

~~~logql
{service_name="checkout-api", environment="production", cluster="cluster-a"}
~~~

Fields such as `pod`, `version`, or `instance ID` should become indexed labels only when there is a clear query need and stream cardinality has been evaluated. Trace ID, span ID, request ID, user ID, and order ID usually fit better in structured metadata or the log body.

### 5.5. Tempo: Keep Resource Attributes in the Right Semantic Scope

Tempo stores spans with Resource attributes, Span attributes, events, and status. Resource identities such as `service.name`/`environment`/`version` belong in the Resource scope. Operation fields such as HTTP method/status belong in the Span scope.

If a Collector moves Resource attributes into span attributes or vice versa inconsistently, TraceQL and Grafana correlations may fail to behave as expected.

### 5.6. Correlation Keys Across Three Signals

A practical key set:

- `service.name` or mapped `service_name`.
- `deployment.environment.name` or mapped `environment`.
- `service.namespace` if grouping is needed.
- `k8s.cluster.name`/`cluster` and `k8s.namespace.name`/`namespace`.
- `trace_id` and `span_id` for specific links.
- `service.version` for release comparisons.

Not every datasource has to store every key. The contract must state which fields filter, which fields display, and which fields solely link.


---

## 6. Standardizing at the Source and Ingestion Pipeline

### 6.1. Prefer Emitting Canonical Values Early

A manageable rollout sequence:

1. Define the canonical vocabulary.
2. Configure SDKs/agents to emit accurate service Resources.
3. Enrich environment/cluster/namespace from the deployment platform.
4. Standardize labels in the metrics scrape/export pipeline.
5. Standardize labels and metadata in the logs pipeline.
6. Verify Tempo Resource attributes.
7. Configure Grafana variables/correlations against canonical values.

If every dashboard maintains its own alias mapping, dashboards quickly drift apart.

### 6.2. Resource Processor and Attributes Processor

OpenTelemetry Collector can use resource/attributes/transform processors to add, rename, delete, or transform attributes. Exact configuration depends on Collector distribution and processor version.

Conceptual transformation rule:

~~~text
Input Resource:
  service.name = "checkout_api"
  deployment.environment = "prod"

Canonical Resource:
  service.name = "checkout-api"
  deployment.environment.name = "production"
~~~

Before transforming, verify alias mappings are unambiguous. Never hardcode a single service name onto a pipeline receiving telemetry from multiple services.

### 6.3. Prometheus Relabeling

When scraping Kubernetes targets, relabeling extracts target metadata to build consistent labels:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

This illustrates pulling namespace/pod from Kubernetes service discovery. Mapping `service_name` and `environment` should rely on actual deployment labels/annotations/target metadata. Never assume Kubernetes namespace equals environment or service name.

### 6.4. Logs Pipeline

Collectors/agents can parse metadata from containers/runtimes or log fields and attach labels/structured metadata. Standardize before sending to Loki so streams share consistent keys/values.

If source logs contain `service`, `app`, and `application_name`, designate which field is authoritative. Document mappings explicitly; do not pick the first existing field automatically, as you may grab a display name or container name by mistake.

### 6.5. Do Not Standardize by Deleting Raw Evidence Too Soon

During migration, retaining raw values in secondary/audit fields helps trace where data came from. However, raw aliases do not belong in Loki indexes or Prometheus labels. Keep them in log bodies, controlled structured metadata, or pipeline diagnostics.

### 6.6. One Canonical Value per Signal

After normalization, sources for the same service/environment should agree:

~~~text
Prometheus:
  service_name = checkout-api
  deployment_environment = production

Loki:
  service_name = checkout-api
  environment = production

Tempo:
  resource.service.name = checkout-api
  resource.deployment.environment.name = production
~~~

Different field names are acceptable if documented cleanly. Canonical values and semantics must be equivalent.


---

## 7. Standardizing Trace, Span, and Request Identifiers

### 7.1. Trace ID

Trace ID identifies a distributed trace, usually represented as 32 hexadecimal characters in W3C Trace Context. It links spans belonging to the same trace.

Do not make Trace ID a Prometheus label or Loki index label due to very high cardinality. In logs, store trace ID in a queryable field or structured metadata; in metrics, use exemplar references when supported by instrumentation/backends.

### 7.2. Span ID

Span ID identifies one span within a trace, usually 16 hexadecimal characters. Combining Trace ID and Span ID opens the exact operation from a log record.

Ensure loggers and tracing SDKs pull IDs from the same active context rather than generating unrelated random strings.

### 7.3. Request ID

Request ID is an application/gateway-tier identifier. It can differ from Trace ID:

- One request ID might map to one trace.
- One trace might span multiple service requests.
- One batch span might process multiple message/request contexts.
- Retries might preserve or rotate request IDs depending on contract.

Document the source and semantics of request ID. Do not substitute Request ID for Trace ID when configuring Grafana trace links.

### 7.4. Standardizing Encoding

Some systems log Trace IDs lowercase, others uppercase; some add prefixes or different JSON formats. Pick one canonical format—typically lowercase hexadecimal with no prefix—and normalize at the logger/collector if safe.

Before modifying, check:
- Does Trace ID have the right length/hex format?
- Does Span ID have the right length?
- Is the ID field quoted or prefixed?
- Are there whitespace characters or newlines?
- Could log fields be parsed as numbers, stripping leading zeros?

IDs should always remain strings.

### 7.5. Do Not Confuse Baggage with Identity

OpenTelemetry Baggage propagates key/value context across boundaries. Baggage is not a substitute for Resource attributes or Trace IDs. Propagate only necessary keys; avoid putting PII, secrets, or large payloads into baggage because they propagate across many services.

---

## 8. Designing Shared Grafana Variables

### 8.1. One Variable per Dimension

Dashboards can provide variables:

- `$service` — canonical service name.
- `$environment` — canonical environment.
- `$cluster` — cluster.
- `$namespace` — Kubernetes namespace.
- `$version` — service version for release comparisons.

Keep variable names and meanings consistent across dashboards. If one dashboard uses `$app` while another uses `$service` for the same dimension, users easily pass wrong values in links.

### 8.2. Variable Values Must Match Datasources

The `service` variable should return the same canonical value set across Prometheus, Loki, and Tempo. If one datasource stores `checkout_api` while another stores `checkout-api`, the dropdown works in one panel and fails in another.

You can use per-datasource queries, provided outputs normalize to the same vocabulary. Do not treat one datasource's label values as authoritative if that source holds stale or incomplete metadata.

### 8.3. Multi-Value and All

If a variable supports multiple values, queries must use compatible syntax:

~~~promql
http_requests_total{service_name=~"$service", deployment_environment=~"$environment"}
~~~

For Loki, selectors can use regex matchers when Grafana variable interpolation is configured properly:

~~~logql
{service_name=~"$service", environment=~"$environment"}
~~~

These examples assume multi-value/All interpolate to regex-compatible values. Use appropriate formatting options in the Grafana variable editor and verify queries post-interpolation. Do not concatenate variable strings manually if values contain regex special characters.

### 8.4. Dependent Variables

You can chain cascades:

- Select `environment` first.
- `service` list shows only services with data in that environment.
- Select `service`.
- `version`/`instance` lists narrow to that service.

Verify variable refresh behavior when changing parent variables. If a child variable retains a stale value that is no longer valid, panels may return empty or show wrong context.

### 8.5. Preserve Semantics Across Datasources

If a dashboard uses Prometheus for metrics, Loki for logs, and Tempo for traces, `$service` must mean the exact same thing across all three. If one datasource lacks a matching label, define an explicit mapping or hide unsupported panels; never reuse a differently defined field merely because its name looks similar.


---

## 9. Configuring Links Between Logs and Traces

### 9.1. Trace-to-Logs

In Grafana, configuring Trace to logs on the Tempo datasource uses trace context and Resource attributes to locate matching logs in Loki. Configuration typically requires:

- Loki datasource UID.
- Field containing Trace ID in logs.
- Mapping Resource attributes to Loki labels.
- Time range around span/trace.
- Additional query filters like service and environment.
- Target datasource access permissions.

Mapping example:

| Tempo Resource | Loki Label |
| --- | --- |
| `service.name` | `service_name` |
| `deployment.environment.name` | `environment` |
| `k8s.namespace.name` | `namespace` |
| `k8s.cluster.name` | `cluster` |

If mappings are wrong, links generate non-matching queries. Inspect the generated query before concluding Loki lacks logs.

### 9.2. Logs-to-Traces via Derived Fields

The Loki datasource can configure derived fields to detect Trace IDs in log lines/structured metadata and build links to Tempo. Determine:

- Regex or JSON field extraction matching the log format.
- Actual field name.
- Tempo datasource UID.
- Trace ID format.
- Whether service/environment context should be passed.

Avoid overly broad regexes that accidentally match request IDs or span IDs. Prefer explicit JSON field parsing for structured logs.

### 9.3. Trace ID Is Not a Mandatory Indexed Label

To open traces from logs, Trace ID can live in the log body/structured metadata and be extracted at display time. There is no need to make Trace ID a Loki stream label. Doing so creates a distinct stream for massive numbers of trace IDs and drives cardinality sky-high.

### 9.4. Linked Time Range

Trace-to-logs usually selects a window around the span/trace. If log timestamps use ingest time while traces use event time, windows can drift. Check clock synchronization, timestamp parsing, and ingestion delay.

### 9.5. Permissions and Tenants

A user may be able to view traces yet lack permission to read corresponding logs, or the two datasources may use different tenants. Links opening empty queries may stem from permissions/tenant mappings rather than missing telemetry.

Do not widen tenant-wide permissions just to make correlation work. Configure datasource access and tenant routing per policy.

---

## 10. Linking Metrics with Traces via Exemplars

### 10.1. Metrics Show Trends, Traces Show One Example

Metrics show latency increasing by service/version/environment. Traces provide a single request sample to inspect which spans took time.

An **exemplar** can attach a Trace ID to a metric observation/sample, letting Grafana open the corresponding trace when supported by backend and instrumentation.

### 10.2. Do Not Turn Trace ID into a Metric Label

Never create metrics like:

~~~promql
http_requests_total{trace_id="4bf92f3577b34da6a3ce929d0e0e4736"}
~~~

Every request can generate a new trace ID, exploding time series counts. Use exemplars or supported correlation mechanisms instead.

### 10.3. Verifying the Exemplar Pipeline

For exemplars to work, confirm:

1. Instrumentation records exemplars or the backend emits exemplars.
2. Metrics exporters/remote write preserve exemplars.
3. Prometheus-compatible backend supports storing/serving exemplars.
4. Grafana datasource has the corresponding feature enabled.
5. Trace ID format matches Tempo.
6. Traces remain within retention and the user has access permissions.

If a panel shows metrics without exemplars, trace links will not appear; that does not mean tracing itself is broken.

### 10.4. One Exemplar Does Not Represent the Population

An exemplar is one reference sample. Do not use a single slow trace to conclude every request is slow. Use histograms/quantiles and request volume to assess the population; use traces to analyze specific cases.

---

## 11. Alias Normalization and Migration

### 11.1. Build an Alias Table Before Changing Anything

Example:

| Field | Raw Value | Canonical Value | Action |
| --- | --- | --- | --- |
| service name | `checkout_api` | `checkout-api` | Rename/normalize |
| service name | `checkout` | `checkout-api` | Map once confirmed same service |
| environment | `prod` | `production` | Normalize |
| environment | `prd` | `production` | Normalize |
| environment | `preprod` | Per organization vocabulary | Verify first |
| service version | `v2.14` | `2.14.0` | Normalize only if version rules are clear |

Do not map via fuzzy matching. Two similar names may belong to two distinct services. Confirm owner/repository/deployment before merging.

### 11.2. Distinguish Rename from Merge

- **Rename:** an old identifier changes to a new identifier for the same entity.
- **Merge:** multiple aliases genuinely refer to a single entity.
- **Split:** one old name is divided into multiple new services.

Merges/splits strongly affect historical metrics, logs, and dashboards. Record effective timestamps for mappings if historical analysis is required.

### 11.3. Migration Phases

A safe plan typically includes:

1. Inventory existing values in each datasource.
2. Confirm the canonical vocabulary with service owners.
3. Add mappings at ingestion/collectors.
4. Keep queries compatible with both old aliases and canonical names during transition.
5. Update dashboard variables, alerts, and correlations.
6. Monitor the share of data still emitting old aliases.
7. Retire old aliases once emitters have migrated.
8. Document cutover timestamps and rollback steps.

### 11.4. Do Not Rewrite History Arbitrarily

Stored metrics, logs, and traces retain old values. Do not assume changing pipelines today fixes past data.

Options:
- Query both aliases compatibly during the transition period.
- Use a mapping layer for historical reporting.
- Reprocess data only when backend and retention policies permit.
- Clearly note pre/post-migration cutover timestamps.

### 11.5. Avoid Two Competing Canonical Sources

If the SDK emits `service.name=checkout-api`, the collector overwrites it to `checkout`, and dashboards alias it back to `checkout-api`, you end up with three layers of fragile logic. Designate one canonical owner, and downstream layers only map per the published contract.

---

## 12. Cardinality and Label Selection

### 12.1. What Is Cardinality?

Cardinality is the number of distinct values or distinct label-set combinations a system must track. In Prometheus, each label combination on a metric creates a separate time series. In Loki, label combinations create streams and impact indexes. In Tempo, searchable attributes/index dimensions impact index size and search cost.

### 12.2. Examples of Dimensions with Different Cardinalities

| Dimension | Typical Cardinality | Usage |
| --- | --- | --- |
| environment | Low | Label/resource attribute |
| service.name | Low to medium | Label/resource attribute |
| cluster | Low to medium | Label if needed |
| namespace | Low to medium | Label/resource attribute |
| service.version | Can grow across releases | Selective |
| pod/instance ID | Can be high and churn constantly | Use when needed for debug, weigh backend cost |
| trace_id/span_id | Very high | Field/metadata/exemplar |
| request_id/user_id/order_id | Very high | Structured metadata/log body, do not index by default |

These are relative assessments. Actual cardinality depends on service count, deployments, instances, tenants, and retention.

### 12.3. Not Every Dimension Belongs in Every Signal

A field may be:
- A Resource attribute in Tempo.
- A label in Prometheus if cardinality is controlled.
- Structured metadata in Loki.
- A display field in Grafana.

The contract must specify **meaning** and **storage location**, rather than forcing every backend to index every field.

### 12.4. Beware Multiplicative Label Combinations

Suppose Prometheus has:
- 100 services.
- 5 environments.
- 20 versions.
- 200 instances.
- 10 status values.

Combining all dimensions on one metric scales potential series as the product of occurring values. Not every combination occurs simultaneously, yet casually adding labels “just in case” can heavily strain storage and memory.

### 12.5. Checklist Before Adding a Label

Ask:
1. Does any specific query/alert require this dimension?
2. Is the value set bounded?
3. Does the value change per request?
4. Can structured metadata or exemplars be used instead?
5. What is the expected number of series/streams/search indexes?
6. Are there tenant/privacy policies involved?


---

## 13. Designing Dashboards That Support Cross-Signal Correlation

### 13.1. Start from a Shared Context

An operational dashboard should present a consistent context:

- Service.
- Environment.
- Cluster/namespace when appropriate.
- Version when investigating rollouts.
- Time range.

Every related panel must share the same variable meaning. Avoid metrics panels filtering environment by one field while logs panels filter by a differently scoped field with a similar name.

### 13.2. Reference Dashboard Layout

~~~text
Dashboard: Service Overview
  Variables:
    $environment
    $service
    $cluster
    $version

  Row 1 — Health
    Request rate
    Error ratio
    p50 / p95 / p99 latency

  Row 2 — Dependencies
    Downstream latency
    Database errors
    Queue lag

  Row 3 — Logs
    Recent error logs
    Link to Loki Explore

  Row 4 — Traces
    Exemplars / slow trace links
    Link to Tempo Explore
~~~

Summary dashboards show impact magnitude. Explore/Tempo/Loki provide investigation detail.

### 13.3. Panel Queries Must Use Canonical Values

Prometheus panel example:

~~~promql
sum by (service_name) (
  rate(http_server_requests_total{
    service_name="$service",
    deployment_environment="$environment"
  }[5m])
)
~~~

Loki panel example:

~~~logql
{service_name="$service", environment="$environment"} |= "error"
~~~

Conceptual TraceQL example:

~~~traceql
{
  resource.service.name = "checkout-api"
  && resource.deployment.environment.name = "production"
}
~~~

These illustrative queries assume label/attribute mappings and variable interpolation are configured. Verify in the query editor against your actual datasource, version, and syntax before deploying to production.

### 13.4. Data Links and Dashboard Links

Links can jump from:
- Metric panels to detail dashboards preserving service/environment/time range.
- Log rows to Tempo traces by Trace ID.
- Trace spans to Loki queries by service/environment and time window.
- Spans/traces to runbooks or deployment records.

When passing variables via URL, encode values properly and never pass secrets, raw log bodies, or PII. Links should open the right datasource/tenant and preserve useful time ranges.

### 13.5. Correlations vs. Data Links

Grafana Correlations define context transitions across datasources; data links attach actions to visualizations/fields. Dashboard variables preserve context; datasource-specific trace-to-logs/logs-to-traces bridge logs and traces.

Not all Grafana versions share identical UIs or capabilities. Pick mechanisms supported in your deployed version and test with sample traces/logs.

### 13.6. Provisioning and Reusability

When provisioning dashboards from files or repositories:
- Version-control variables and data source UIDs.
- Apply appropriate dashboard folders/permissions.
- Keep query mappings consistent across dashboards.
- Test datasource UIDs in every environment.
- Do not hardcode specific services/environments if dashboards are reused across multiple services.

---

## 14. Verifying the Identity Contract

### 14.1. Generate an End-to-End Test Request

A helpful test sends a single request across multiple services and generates all three signals:

1. Prometheus records request counters/histograms for the service.
2. Loki receives log records containing service/environment and `trace_id`.
3. Tempo receives spans with Resource service/environment and Span attributes.
4. Exemplars or trace links reference the Trace ID if supported by the pipeline.

Use staging or test environments to avoid generating artificial errors in production.

### 14.2. Consistency Verification Table

| Check | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| Service name | Canonical label | Canonical label | Resource `service.name` |
| Environment | Canonical label | Canonical label | Resource `environment` |
| Version | Label if needed | Metadata/label if needed | Resource `service.version` |
| Instance | Only if needed | Metadata/label if needed | Resource `service.instance.id` |
| Trace ID | Exemplar reference | Log field/metadata | Trace identifier |
| Span ID | Do not use as label | Log field/metadata | Span identifier |

### 14.3. Step-by-Step Test

- Pick a specific service.
- Pick a short time window.
- Query metrics by canonical service/environment.
- Query Loki using the same service/environment.
- Extract a Trace ID from logs.
- Open the trace in Tempo.
- Compare Resource values with log labels.
- Verify metric exemplars if available.
- Confirm links pass accurate variables and time range.

If a step fails, fix mapping at the closest upstream layer instead of adding regex/aliases to every panel.

### 14.4. Coverage Testing

Do not test only one pod. Repeat across:
- At least two instances of the same service.
- Two distinct services.
- Production and staging.
- An older version and a newer version during migration.
- A successful request and a controlled error request.

This catches pipelines assigning static Resources or wrong environments to certain targets.

### 14.5. Monitor Missing Data and Unknown Aliases

Build reports/queries counting:
- `service.name` missing/unknown.
- Environment missing.
- Service aliases outside vocabulary.
- Unstandardized versions.
- Logs missing `trace_id` when context should exist.
- Metric series with invalid label values.

Set thresholds and remediation owners. Never auto-convert missing values to `production` just to make panels look complete.

---

## 15. Migration Runbook: Changing Naming Conventions Safely

### 15.1. Before Migration

1. Finalize canonical names and aliases.
2. Identify owners for each service.
3. Inventory queries/dashboards/alerts using old keys.
4. Assess cardinality and storage impact.
5. Designate the authoritative emitter (SDK/deployment/collector).
6. Prepare test dashboards and rollback plans.

### 15.2. During Migration

1. Deploy canonical Resources/labels in staging.
2. Generate test traces, logs, and metrics.
3. Verify all three sources emit identical values.
4. Update Grafana variables and correlations.
5. Keep queries compatible with both old aliases and canonical names during transition.
6. Monitor metrics on remaining old aliases and query errors.
7. Roll out gradually by service/environment.
8. Retain raw values under control for traceability.

### 15.3. After Migration

- Confirm emitters no longer send old aliases.
- Remove compatibility queries after the scheduled sunset.
- Update runbooks and service catalogs.
- Record migration cutover timestamps.
- Verify dashboards/alerts and saved links.
- Monitor cardinality, index size, and query latency.
- Remove old mappings only when historical/retention needs no longer require them.

### 15.4. Rollback

If canonical mappings break panels or misroute tenants:

1. Restore previous pipeline mappings.
2. Keep dashboard queries compatible with both naming sets.
3. Identify affected services/tenants.
4. Verify new telemetry after rollback.
5. Document timestamps and which aliases apply to which intervals.

Do not delete data or bulk-edit all dashboards before isolating the scope of failure.


---

## 16. Case Study 1 — Metrics Dashboard Has Data While Logs Panel Is Blank

### Context

Prometheus has series `service_name=checkout-api`. The Logs panel queries `service_name=checkout-api`, yet Loki only has label `service=checkout-api`.

### Investigation

- Inspect actual labels in Loki.
- Check log pipeline mapping.
- Verify service and environment were not misparsed from container names.
- Inspect queries after interpolation.

### Remediation

Standardize the Loki label per contract or fix the panel mapping explicitly. Do not scatter ad-hoc aliases across dashboards without a migration plan.

---

## 17. Case Study 2 — Production and Staging Merged Together

### Context

A dashboard uses `service.name` to group metrics without an `environment` dimension. Production and staging share the same service name.

### Consequence

Request rates, error ratios, and logs merge together; on-call engineers cannot tell which environment is failing.

### Remediation

Add canonical `environment` to Resources/labels, update variables and panels, and verify both environments appear separately. Never append `-prod`/`-staging` suffixes to `service.name`.

---

## 18. Case Study 3 — Trace-to-Logs Generates Broken Queries

### Context

Tempo Resource uses `deployment.environment.name=production`. Loki uses `env=prod`. Trace-to-logs mapping passes `environment=production`, so Loki finds no logs.

### Resolution

- Check Resource → Loki label mapping.
- Confirm alias mapping at ingestion.
- Adopt one consistent canonical environment value.
- Re-test with a known trace ID.

### Lesson

Datasource field names may differ, but mappings and value semantics must be unambiguous.

---

## 19. Case Study 4 — Cardinality Spikes After Adding trace_id Label

### Context

A pipeline placed `trace_id` into Loki index labels for fast log lookup.

### Symptom

Stream count surged, indexes grew rapidly, and ingestion and query paths came under strain.

### Remediation

Move `trace_id` to structured metadata or log bodies, using derived fields/trace-to-logs to open Tempo. Metrics use exemplars instead of `trace_id` labels.

---

## 20. Case Study 5 — service.name Changes on Every Deployment

### Context

A team embedded version inside service name: `checkout-api-v2.13`, `checkout-api-v2.14`.

### Consequence

Dashboards treat every release as a separate service, fragmenting variables and alerts.

### Remediation

Keep `service.name=checkout-api` and put version into `service.version`. Use a version variable when comparing rollouts.

---

## 21. Case Study 6 — Request ID Used in Place of Trace ID

### Context

Logs contain `request_id`, and Grafana derived fields treat it as Trace ID. Links open Tempo with no results.

### Investigation

- Inspect ID format.
- Compare against span Trace IDs.
- Determine whether request ID is 1:1 or 1:many.
- Check whether the logger reads active trace context.

### Remediation

Log accurate `trace_id`/`span_id` from tracing context; keep `request_id` as a separate application identifier.

---

## 22. Case Study 7 — Some Pods Lack Environment

### Context

Metrics and traces from most pods carry `production`, while a few pods lack `environment`.

### Cause

Inconsistent deployment manifests or Resource detector failing to run in one node pool.

### Remediation

Inspect rollout configs, collector enrichment, and individual instances. Report missing data separately; never default unknown data to `production`.

---

## 23. Case Study 8 — Historical Dashboard Blank After Migration

### Context

The pipeline switched `prod` to `production`. Old dashboards query `prod` across time ranges that now include new data.

### Remediation

During the transition window, make queries compatible with both old aliases and canonical names; remove compatibility once retention/history no longer needs old aliases. Document the migration timestamp in dashboards/runbooks.

---

## 24. Lab Procedure A — Drafting a Canonical Contract

**Objective:** Define consistent service/environment/instance/trace identifiers.

1. Pick a pilot service.
2. Record `service.name`, `service.namespace`, and `service.version`.
3. Select the environment vocabulary.
4. Specify `service.instance.id`, cluster, namespace, and pod.
5. Distinguish `trace_id`, `span_id`, and `request_id`.
6. Create a mapping table for Prometheus, Loki, and Tempo.
7. Specify which fields are labels, Resource attributes, structured metadata, or exemplars.
8. Record contract owner and version.
9. Review with service owner and observability owner.
10. Store the contract in a managed repository.

**Pass criteria:** Each field has a defined meaning, scope, type, owner, and mapping.

---

## 25. Lab Procedure B — Verifying Three-Source Mapping

**Objective:** Confirm one service shares identical identity across metrics, logs, and traces.

1. Send a test request through the service.
2. Query Prometheus by canonical `service_name`/`environment`.
3. Query Loki by `service_name`/`environment`.
4. Extract `trace_id` from logs.
5. Open the trace in Tempo.
6. Compare Resource `service.name` and `environment`.
7. Compare version/instance if needed.
8. Test trace-to-logs and logs-to-traces.
9. Record query/field mismatches.
10. Fix mappings at the source/pipeline and re-run.

**Pass criteria:** A request can be followed across all three sources using the same service/environment context and trace ID.

---

## 26. Lab Procedure C — Designing Grafana Variables and Links

**Objective:** Build dashboards with shared filters and context-preserving drill-downs.

1. Create `service` and `environment` variables.
2. Confirm values pull from the canonical set.
3. Use variables in Prometheus queries.
4. Use the same variables in Loki queries.
5. Configure Tempo trace search/links per mappings.
6. Create a data link from log rows to traces.
7. Create dashboard links preserving service/environment/time range.
8. Test single-value, multi-value, and All.
9. Verify URL encoding and datasource permissions.
10. Test across two services and two environments.

**Pass criteria:** Changing variables does not misinterpret dimensions across panels or query the wrong tenant.

---

## 27. Lab Procedure D — Alias Migration

**Objective:** Change service/environment naming without disrupting dashboards.

1. Inventory current aliases.
2. Confirm which aliases refer to the same entity.
3. Finalize canonical vocabulary.
4. Add normalization at ingestion.
5. Build queries compatible with both old and new values.
6. Update dashboard variables/alerts/correlations.
7. Monitor the volume of data still using old aliases.
8. Roll out per service.
9. Test rollback.
10. Remove compatibility once migration and retention windows permit.

**Pass criteria:** No accidental service merges, no lost history, and mappings can roll back cleanly.




---

## 28. Self-Check Questions

### Question 1 — Service Identity

Should `service.name` identify a logical service or a specific pod?

### Question 2 — Service Namespace

Does `service.namespace` always equal the Kubernetes namespace?

### Question 3 — Version

Why shouldn't `service.version` be put into `service.name`?

### Question 4 — Environment

How should `prod`, `prd`, and `production` be handled if they all refer to one environment?

### Question 5 — Unknown Environment

Should a missing environment default to `production`?

### Question 6 — Instance ID

What does `service.instance.id` identify?

### Question 7 — Resource Mapping

Can Tempo's Resource `service.name` be mapped to Prometheus label `service_name`?

### Question 8 — Label Names

Why might Prometheus/Loki label names differ from OTel attribute names?

### Question 9 — Resource Metrics

Do Resource attributes always become Prometheus labels automatically?

### Question 10 — Loki Labels

Why shouldn't `trace_id` usually be a Loki index label?

### Question 11 — Trace ID

What does Trace ID connect?

### Question 12 — Span ID

How does Span ID differ from Trace ID?

### Question 13 — Request ID

Is Request ID always the same as Trace ID?

### Question 14 — Exemplars

How do exemplars link metrics and traces?

### Question 15 — Variables

Why must the Grafana `service` variable use canonical values?

### Question 16 — Multi-Value

When a variable has multiple values, why must query interpolation be checked?

### Question 17 — Trace-to-Logs

What mappings does Trace-to-logs need to find the right logs?

### Question 18 — Logs-to-Traces

What do derived fields in Loki do?

### Question 19 — Time Range

Why might trace-to-logs miss logs even with a valid Trace ID?

### Question 20 — Cardinality

How does high cardinality affect Prometheus and Loki?

### Question 21 — Normalization

Should aliases be standardized at the source/pipeline or via custom regexes inside each dashboard?

### Question 22 — Rename vs. Merge

How does renaming differ from merging service identities?

### Question 23 — Historical Data

Does changing the pipeline today automatically fix historical metrics/logs/traces?

### Question 24 — Instance Label

Should pod/instance ID be placed on every metric?

### Question 25 — Service Display Name

Should a friendly display name be used as a query identifier?

### Question 26 — Missing Service

How should missing `service.name` be handled?

### Question 27 — Mapping Mismatch

Metrics have data while the logs panel is empty. What should be checked first?

### Question 28 — Tenant

Can traces and logs in two different tenants break correlation?

### Question 29 — Baggage

Does OpenTelemetry Baggage replace Resource attributes or Trace ID?

### Question 30 — Contract

What minimum information should an identity contract specify?

---

## 29. Reference Answers

1. Logical service stable across deployments; pod is an instance.
2. No. Kubernetes namespace is infrastructure; `service.namespace` groups logical services.
3. Because new releases remain the same service; version is a separate dimension.
4. Map to one canonical value per contract while retaining controlled raw aliases during migration.
5. No. Flag missing/unknown per policy and fix the data source.
6. A specific instance of a service over that instance's lifecycle.
7. Yes, provided pipeline mappings are clear and preserve semantics.
8. Backend label syntax/exporter mappings may differ; OTel keys often use dots.
9. No. Promoting/copying depends on exporter/receiver configuration.
10. Very high cardinality can create excessive streams/index entries.
11. Spans within the same trace, plus linking logs/exemplars to traces.
12. Span ID identifies a single span; Trace ID identifies the trace containing those spans.
13. No. Request ID belongs to the app/gateway and has its own semantics.
14. Exemplars carry a Trace ID reference for a metric sample when supported by the backend.
15. So a single filter choice works consistently across all datasources.
16. Because All/multi-value require suitable formatting; values with regex special characters can alter semantics.
17. Trace/resource fields to Loki labels, Trace ID field, time range, datasource, and permissions.
18. Extract Trace IDs from logs and create links to open Tempo.
19. Time range, ingestion delay, timestamp mismatch, tenant, or permissions may be wrong.
20. Increases time series in Prometheus and streams/indexes in Loki.
21. Prefer normalizing at source/pipeline; dashboards only maintain time-bounded compatibility.
22. Rename changes one entity's name; merge consolidates multiple aliases confirmed to be one entity.
23. No. Historical data normally retains old values unless reprocessed.
24. Only when needed for queries and cardinality/storage have been evaluated.
25. No. Use canonical machine identifiers; display names are for UI only.
26. Track missing separately and fix SDK/collector; do not default to `production`.
27. Compare actual labels, canonical values, interpolated queries, and environment mappings.
28. Yes. Tenant routing/permissions can cause link queries to return empty.
29. No. Baggage propagates context key/values; Resources and Trace IDs have separate roles.
30. Name, meaning/scope, type, canonical values, source/owner, backend mapping, alias/migration rules, and validation.

---

## 30. Standardization and Correlation Checklist

### Canonical Identity

- [ ] `service.name` is stable and identifies the logical service.
- [ ] `service.namespace` has clear meaning and is not confused with Kubernetes namespace.
- [ ] `service.version` is separated from `service.name`.
- [ ] `service.instance.id` identifies an instance, not the service.
- [ ] Environment vocabulary is finalized.
- [ ] Aliases `prod`/`prd`/`production` are explicitly mapped.
- [ ] Missing/unknown values do not default to `production`.
- [ ] Cluster, namespace, pod, host, and region have dedicated scopes.

### Prometheus

- [ ] `service`/`environment` labels carry canonical values.
- [ ] Resource attributes are promoted deliberately via configuration.
- [ ] `trace_id`/`span_id`/`request_id` are excluded from metric labels.
- [ ] Instance/version label cardinality is evaluated.
- [ ] Exemplars are tested if trace drill-down is needed.

### Loki

- [ ] `service_name`/`environment` labels are consistent.
- [ ] Label sets have appropriate cardinality.
- [ ] Trace ID/Span ID reside in appropriate fields/structured metadata.
- [ ] Structured metadata is used for high-cardinality identifiers when supported.
- [ ] Trace-to-logs and derived fields are tested.
- [ ] Query selectors use canonical values.

### Tempo / OpenTelemetry

- [ ] Resource `service.name`/`version`/`environment` are accurate.
- [ ] Resource and Span attributes do not swap scopes.
- [ ] Trace ID/Span ID retain accurate formatting.
- [ ] Span links and parent-child relationships are properly understood.
- [ ] TraceQL queries target exact scope/type.
- [ ] Sampling/retention/propagation are checked when traces are missing.

### Grafana

- [ ] `service`/`environment` variables share the same vocabulary.
- [ ] Multi-value/All interpolation is tested.
- [ ] Dashboard links pass accurate context.
- [ ] Trace-to-logs mappings match Loki labels.
- [ ] Logs-to-traces derived fields open the right Tempo datasource.
- [ ] Datasource UIDs and tenant permissions are accurate.
- [ ] Data links pass no secrets/PII.
- [ ] Dashboard panels share consistent semantics.

### Migration and Operations

- [ ] Alias inventory and canonical contract are stored.
- [ ] Service identity owners are identified.
- [ ] Old/new query compatibility has a sunset date.
- [ ] Staging verification and rollback plans exist.
- [ ] Missing/old-alias telemetry is monitored.
- [ ] Historical data is not rewritten outside plan.
- [ ] Cardinality and query latency are monitored.
- [ ] Runbooks are updated post-migration.

---

## 31. Summary and References

Standardizing service names, environment labels, and identifiers across sources is the foundation for correlating metrics, logs, and traces in Grafana:

- **Service identity** must stay stable and independent of environment, version, pod, or host.
- **Environment** needs a canonical vocabulary; legacy aliases must be mapped under control.
- **Resource attributes** identify producers in OpenTelemetry/Tempo; Prometheus and Loki may use different label names while preserving identical semantics.
- **Trace ID/Span ID** link logs and traces; **exemplars** link metric samples to traces when supported.
- **Cardinality** dictates storage location: avoid turning every ID into Prometheus labels or Loki index labels.
- **Grafana variables, correlations, and data links** only work reliably when values, field scopes, datasource UIDs, tenants, and time ranges are mapped accurately.
- **Migrations** require inventories, compatibility windows, validation, rollbacks, and clear timelines.

Recommended implementation workflow:

**Finalize canonical contract → standardize SDKs/collectors/agents → map per backend → configure Grafana variables/correlations → test one request across three signals → roll out and monitor aliases/cardinality.**

References:

- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/)
- [OpenTelemetry — Service resource attributes](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [OpenTelemetry — Trace context](https://opentelemetry.io/docs/specs/otel/trace/api/#spancontext)
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Collector — Processors](https://opentelemetry.io/docs/collector/components/processor/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Exposition formats and labels](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus — Exemplars](https://prometheus.io/docs/prometheus/latest/feature_flags/#exemplars-storage)
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Configure trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)
- [Grafana — Loki derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure-loki-data-source/)
- [Grafana — Correlations](https://grafana.com/docs/grafana/latest/administration/correlations/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)


---
