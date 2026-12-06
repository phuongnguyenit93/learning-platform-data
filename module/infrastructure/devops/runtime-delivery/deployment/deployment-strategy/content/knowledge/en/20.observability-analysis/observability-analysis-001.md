# Tagging Version, Environment, Region, and Experiment Variant in Observability Data

> **Lesson scope:** Observability Analysis in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides you on attaching consistent metadata to logs, metrics, and traces to analyze a release by service version, environment, region, and experiment variant. The goal is to compare behavior across versions in Rolling Update, Blue-Green, Canary, and multi-region deployments while controlling cardinality, privacy, and data reliability.

## 1. Why Is Tagging Necessary When Deploying Multiple Versions?

During a release, the same service may run multiple versions across multiple environments and regions. If a dashboard only displays total requests, error rate, or latency for the entire service, errors occurring in only one version or one region can be masked by the rest.

This is also useful for Recreate: even though the old version is stopped before the new version receives traffic, you need to record the downtime gap, the time when v2 becomes Ready, and errors/timeouts around the switchover. For Rolling Update, Blue-Green, and Canary, version labels help separate signals from versions that coexist or receive traffic concurrently.

For example, checkout v2 is deployed in Region A, while Region B still runs v1. Canary v2 receives only 5% of traffic, and treatment is enabled for an experiment group:

~~~text
                         Global Traffic
                               |
                    +----------+----------+
                    |                     |
                 Region A              Region B
                 production            production
                    |                     |
               checkout v2            checkout v1
               canary 5%               stable 100%
                    |                     |
              variant control       variant control
              variant treatment
                    |
             logs / metrics / traces
                    |
              Observability
                    |
       Filter: version, environment, region,
              experiment variant
~~~

Without labels, the dashboard might show that average latency is still good because most requests go to v1. However, v2's p95 could spike, or only Region A could fail due to configuration differences.

Proper tagging helps answer operational questions:

- Which version is generating 5xx errors or timeouts?
- Does the error occur only in production or also in staging?
- Which region has abnormal latency or replication lag?
- Does Canary v2 have a higher error rate than stable v1?
- Does treatment change conversion, checkout failure, or latency?
- Did an error start after shifting traffic or after enabling a feature flag?
- After a rollback, are any requests still hitting the old artifact or config?

Metadata must be consistent across logs, metrics, and traces. If logs record `version=2.4.1`, metrics record `release=v2`, and traces have no version, operators struggle to correlate evidence into a single timeline.

## 2. Distinguishing the Four Core Label Dimensions

The four required dimensions have distinct meanings:

| Dimension | Question answered | Examples | Stability |
| --- | --- | --- | --- |
| **Version** | Which code/artifact is handling the request? | `2.4.1`, image digest, release ID | Stable across the artifact lifecycle |
| **Environment** | Which environment is the workload running in? | `dev`, `staging`, `production` | Typically stable per deployment |
| **Region** | Which region does the workload or request belong to? | `ap-southeast-1`, `us-east-1` | Stable per cluster/region |
| **Experiment variant** | Which experiment branch is the request assigned to? | `control`, `treatment` | Varies per request/user assignment |

Do not concatenate the four dimensions into a single string such as `checkout-prod-ap-southeast-1-v2-treatment`. Combined strings are hard to filter, hard to aggregate, and generate many label values whenever one dimension changes.

Keep each dimension separate so you can group by version, environment, region, or variant. A query can filter for production, then compare v1/v2, and then break down by region or variant.

### 2.1. Service Version and Release Version

Distinguish between:

- **Service version:** artifact/build version, e.g., 2.4.1.
- **Image digest:** immutable identifier of the container image.
- **Release ID:** a specific deployment instance, which may use the same artifact with different config.
- **Deployment revision:** the revision of the Deployment/controller in the platform.

Two Pods can run the same service version yet belong to different releases due to different feature flags or configurations. For deep investigation, store both `service.version` and the release ID, but only put dimensions with bounded values into metric labels.

### 2.2. Environment Is Not Region

`production` is an environment; `ap-southeast-1` is a region. One production environment can span multiple regions. Do not put the region into the environment or create separate environment names like `production-singapore` if you need to analyze the two dimensions independently.

### 2.3. Experiment Variant Is Not Service Version

A single v2 version can serve both control and treatment. If you attach the variant to Pod metadata, all requests hitting that Pod will be assigned the same variant even though actual assignment may be per user or per request. Variant is usually a property of the request/trace or exposure event, not a fixed property of the process.

## 3. Tagging in the Right Place: Resource, Span, and Metric

A key principle of OpenTelemetry is distinguishing **resource** metadata from attributes of an individual **span** or **metric datapoint**.

### 3.1. Resource Attributes

A resource describes the entity producing telemetry: service, process, container, Pod, or host. Values are typically stable over the instance lifecycle:

- `service.name`: service name.
- `service.version`: artifact version.
- `deployment.environment.name`: deployment environment.
- `cloud.region`: cloud region.
- `k8s.cluster.name`: Kubernetes cluster.
- `k8s.namespace.name`: namespace.
- `k8s.deployment.name`: Deployment.
- `service.instance.id`: instance identifier.

Example resource of a checkout Pod:

~~~text
service.name = checkout
service.version = 2.4.1
deployment.environment.name = production
cloud.region = ap-southeast-1
k8s.cluster.name = prod-sg-01
k8s.namespace.name = production
k8s.deployment.name = checkout
service.instance.id = checkout-7c9d8f6b7d-x4p2m
~~~

These attributes should be created in the application/SDK or enriched by the Kubernetes metadata processor in the OpenTelemetry Collector. Values must accurately reflect the workload emitting the telemetry.

### 3.2. Span Attributes

A span describes a specific operation or request. Attributes may include:

- HTTP route and method.
- Feature flag evaluation result for the request.
- Experiment name and variant.
- Dependency or database operation.
- Release/config revision if needed to diagnose a specific request.

Example:

~~~text
span.name = POST /checkout
experiment.name = checkout-new-pricing
experiment.variant = treatment
feature_flag.key = checkout.newPricing
deployment.release_id = rel-2026-11-30-04
http.response.status_code = 200
~~~

In this example, `experiment.name`, `experiment.variant`, and `deployment.release_id` are application-defined attributes for this lesson; do not assume every OpenTelemetry system automatically generates them. The application or instrumentation must attach values from actual assignment/config.

### 3.3. Metric Attributes

Metric attributes are used to group and filter aggregated metrics. You can use:

- service name/version.
- environment.
- region.
- bounded experiment variant when comparing results across branches.
- route template or status class with a controlled set of values.

Metrics should not carry every span attribute. Individual IDs such as request ID, trace ID, user ID, session ID, order ID, or raw URLs typically create very high cardinality and increase storage/query costs.

### 3.4. Placement Selection Table

| Attribute | Resource | Span/request | Metric label |
| --- | --- | --- | --- |
| service.version | Yes | Can be inherited from resource | Yes, if version count is controlled |
| deployment.environment.name | Yes | Can be inherited | Yes |
| cloud.region | Yes | Can be inherited | Yes |
| experiment.variant | No if Pod serves multiple variants | Yes | Only when variant is bounded and needed for analysis |
| request_id | No | Can appear in logs/traces per policy | No |
| user_id/session_id | No | Only when needed and protected; typically use a pseudonymous reference | No |
| trace_id | No | Present in trace/log correlation | No |
| image digest | Resource or deployment metadata | Can be inherited | Consider carefully since value is long and changes every build |

## 4. Standardizing Metadata Names and Values

If each team uses different names, the same dimension becomes fragmented:

~~~text
version, app_version, build, release_version
env, environment, deployment_env
region, aws_region, zone
variant, ab_group, experiment_bucket
~~~

Agree on a shared taxonomy and document the authoritative data source.

### 4.1. Suggested Taxonomy Based on OpenTelemetry

| Meaning | Suggested attribute name | Source |
| --- | --- | --- |
| Service | `service.name` | Service config/SDK |
| Artifact version | `service.version` | Build metadata |
| Environment | `deployment.environment.name` | Deployment config |
| Cloud region | `cloud.region` | Cloud/cluster config |
| Cluster | `k8s.cluster.name` | Kubernetes metadata |
| Namespace | `k8s.namespace.name` | Kubernetes metadata |
| Deployment | `k8s.deployment.name` | Kubernetes metadata |
| Pod | `k8s.pod.name` | Kubernetes metadata |
| Release ID | `deployment.release_id` | Pipeline/deployment system |
| Experiment | `experiment.name` | Experiment assignment |
| Variant | `experiment.variant` | Assignment result |

The names `service.name`, `service.version`, `deployment.environment.name`, `cloud.region`, and `k8s.*` follow the relevant OpenTelemetry semantic conventions. `deployment.release_id`, `experiment.name`, and `experiment.variant` are custom attributes in this example; document their owner and internal schema clearly.

Do not invent multiple aliases for the same meaning. If a legacy system uses `deployment.environment`, plan a migration aligned with the semantic convention/version of your deployed SDK and Collector; avoid renaming everything at once without checking dashboards, alerts, and exporters.

### 4.2. Values Must Be Canonical

Choose a consistent spelling:

- Environment: `production`, `staging`, `development`.
- Variant: `control`, `treatment`, `holdout`.
- Region: official region code of the cloud/platform.
- Version: semantic version or build version per agreed convention.
- Service name: single canonical name without Pod suffixes.

Do not mix `prod`, `production`, and `prd` in the same system if they refer to the same environment. Do not use display names instead of stable region codes.

### 4.3. Do Not Guess Metadata from Requests

Workload region should come from cluster/node/cloud metadata or controlled deployment config. Experiment variant must come from the assignment engine or exposure event. Do not infer variant from IP, unverified cookies, or Pod names.

## 5. Attaching Metadata in the OpenTelemetry SDK

The application should create the Resource once during SDK initialization, and subsequent spans and metrics will attach to that Resource.

Example configuration via environment variables:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES="service.version=2.4.1,deployment.environment.name=production,cloud.region=ap-southeast-1,deployment.release_id=rel-2026-11-30-04"
~~~

These environment variables are an example for a production workload. In real systems, version and release ID should be injected by the build/deployment pipeline; environment and region should come from managed cluster configuration.

### 5.1. Attaching Experiment Info to Request Spans

Pseudocode example:

~~~text
handleCheckout(request):
    assignment = experimentClient.evaluate(
        name = "checkout-new-pricing",
        subject = request.subject
    )

    with tracer.startSpan("POST /checkout") as span:
        span.setAttribute("experiment.name", "checkout-new-pricing")
        span.setAttribute("experiment.variant", assignment.variant)
        span.setAttribute("feature_flag.key", "checkout.newPricing")

        return checkoutService.execute(
            request,
            pricingVariant = assignment.variant
        )
~~~

This is illustrative pseudocode. In practice, attach the variant only when the assignment is valid and traceable. If assignment is not yet determined, use a value like `unassigned` or omit the attribute per your agreed schema; do not default all requests to control.

### 5.2. Propagating Context Across Service Boundaries

When Checkout calls the Inventory or Order service, trace context must be propagated via HTTP/gRPC/message headers using standard instrumentation. If the experiment variant affects downstream behavior and requires cross-service analysis, pass a safe, controlled context:

- Use standard trace context to link spans.
- Pass experiment context via defined header/message fields.
- Validate values downstream before using them.
- Do not trust a header sent by a public client to decide permissions or bucketing.
- Do not let downstream services independently re-evaluate a different variant from the original assignment if the design requires stable assignment.

Do not put full user profiles or sensitive information into baggage/trace context. Baggage can propagate across many services and logging systems.

### 5.3. Recording Assignment and Exposure Explicitly

An assignment may be created without the user ever actually seeing the treatment. For experiment analysis, distinguish:

- Assignment: the user is bucketed into a variant.
- Exposure: the treatment behavior is actually displayed or executed.
- Outcome: the business result after exposure.

Do not treat an arbitrary request span as exposure if the feature was not executed. An exposure event should contain the experiment name, variant, protected subject reference, timestamp, and definition version compliant with data policy.

## 6. Kubernetes: Retrieving Version, Environment, Region, and Pod Metadata

Kubernetes can provide metadata via labels, annotations, and the Downward API. Choose a canonical source to prevent each application from attaching inconsistent values.

### 6.1. Adding Labels to the Pod Template

Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/version: "2.4.1"
    observability.example.com/environment: production
    observability.example.com/region: ap-southeast-1
    observability.example.com/release-id: rel-2026-11-30-04
spec:
  replicas: 4
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
        app.kubernetes.io/version: "2.4.1"
        observability.example.com/environment: production
        observability.example.com/region: ap-southeast-1
        observability.example.com/release-id: rel-2026-11-30-04
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
~~~

Labels in `spec.template.metadata.labels` are applied to Pods. Labels on Deployment metadata do not automatically appear on Pods unless placed in the Pod template.

The `observability.example.com/*` labels are illustrative organization-defined conventions. Use the same keys/values across Deployments, Collectors, and dashboards. Do not use labels with continuously changing values such as request ID or user ID.

### 6.2. Retrieving Runtime Metadata via Downward API

~~~yaml
env:
  - name: K8S_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: K8S_POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: K8S_POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: DEPLOYMENT_ENVIRONMENT
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['observability.example.com/environment']
  - name: CLOUD_REGION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['observability.example.com/region']
~~~

The Downward API reads metadata of the current Pod. If a label does not exist, the value may be empty or the Pod spec may fail expectations; pipelines should validate configurations before rollout.

Self-assigned region labels must be verified against the actual cluster. Never let a Pod in Region B carry a Region A label due to an incorrect values file.

### 6.3. Do Not Use Pod Name as Service Version

Pod names change whenever replicas are recreated. Version should reflect the artifact; Pod name/UID is only for identifying a specific instance in logs/traces or resource metadata. Do not group dashboards by Pod name when the goal is release comparison, as that creates too many series.

## 7. Enriching Kubernetes Metadata in OpenTelemetry Collector

OpenTelemetry Collector can enrich telemetry with Kubernetes metadata. Sample configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection

  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: cloud.region
        value: ap-southeast-1
        action: upsert

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, resource]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, resource]
      exporters: [debug]
~~~

This is a minimal example illustrating the processors; production configurations require exporters, authentication, batching, memory limiters, TLS, and observability backend endpoints.

### 7.1. RBAC and Pod Association

The Collector's service account needs read permissions for the corresponding Pod/namespace/ReplicaSet/Deployment metadata. Grant only the minimum required permissions. If the Collector cannot associate telemetry with a Pod, Kubernetes resource attributes may be missing.

Prefer matching via `k8s.pod.uid` or reliable metadata association. Connection-based association may not work if the Collector receives telemetry through a gateway/proxy where the connection peer is no longer the original Pod.

### 7.2. Metadata Enrichment Does Not Replace Application Attributes

The Collector can know the Pod, namespace, and Deployment, but it cannot automatically know which experiment variant a request belongs to. Variant must be attached by the application/request or exposure pipeline. Do not try to infer variant from Pod labels if one Pod serves multiple branches.

### 7.3. Configuring per Region/Environment

If each cluster runs its own Collector, environment/region values can be configured via deployment values or appropriate resource detection. Verify that configurations are not mistakenly copied between clusters. Do not hardcode a single region into a shared Collector used across multiple regions if it processes telemetry from both.

## 8. Tagging in Logs

Logs should be structured JSON rather than unstructured plain text sentences without standard fields.

Example:

~~~json
{
  "timestamp": "2026-11-30T10:15:22.410Z",
  "severity": "ERROR",
  "message": "inventory reservation timed out",
  "service.name": "checkout",
  "service.version": "2.4.1",
  "deployment.environment.name": "production",
  "cloud.region": "ap-southeast-1",
  "k8s.namespace.name": "production",
  "deployment.release_id": "rel-2026-11-30-04",
  "experiment.name": "checkout-new-pricing",
  "experiment.variant": "treatment",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This example illustrates structure only. Production logs should use consistent field names following your organization's log schema; dots in JSON keys are not mandatory if your backend does not handle them well.

### 8.1. Log Correlation

The `trace_id`/`span_id` fields allow jumping from a log entry to the related trace. When a request traverses multiple services, each service should log the same trace ID along with its own version/resource metadata. This makes it possible to see that a request was handled by Checkout v2, Inventory v1, and Order v2.

### 8.2. Do Not Log Sensitive Payloads

Do not log:

- Access tokens, refresh tokens, cookies, or session secrets.
- Card numbers, CVVs, payment credentials.
- Raw emails, phone numbers, or addresses without clear purpose and authorization.
- Full request bodies merely for debugging convenience.
- Raw user IDs in every log when a pseudonymous reference can be used.

If subject correlation is needed, use a pseudonymized/tokenized ID per policy and restrict access. Tagging an experiment variant does not require exposing user identity.

## 9. Tagging in Metrics and Controlling Cardinality

Metrics help compare trends and trigger alerts. However, each label combination creates a time series. Uncontrolled tagging can rapidly multiply series counts, increasing RAM, disk, network, and query latency costs.

### 9.1. Suitable Bounded Labels

You can typically use dimensions with finite, managed value sets:

- service name.
- service version within retained releases.
- environment.
- region.
- HTTP method.
- route template.
- status class.
- experiment variant with a small, fixed set of branches.

Metric example:

~~~text
http_server_requests_total{
  service_name="checkout",
  service_version="2.4.1",
  environment="production",
  region="ap-southeast-1",
  experiment_variant="treatment",
  route="/checkout",
  status_class="2xx"
}
~~~

Label names in the example follow illustrative Prometheus style. When exporting OpenTelemetry metrics to Prometheus, attribute-to-label conversion rules depend on the exporter/backend; verify the actual schema in your system.

### 9.2. Labels to Exclude from Metrics

Avoid labels with nearly unique values per request:

- request_id, trace_id, span_id.
- user_id, session_id, order_id.
- raw URLs containing path parameters.
- email, full IP, or device identifier.
- free-form exception messages.
- SQL queries or payload fragments.
- exact release timestamps if every deploy creates a new value and series are retained long-term.

Instead of a raw URL `/orders/12345`, use a route template `/orders/{orderId}`. Instead of an exception message, use an exception type or error category from a bounded list.

### 9.3. Version Labels Also Need Retention

Version is a useful dimension, but each release creates a new value. If metric series are kept indefinitely under continuous deployment, cardinality grows over time. You can:

- Retain version detail for the required investigation window.
- Use bounded release channel/ring labels for overview dashboards.
- Store image digests/release IDs in logs/traces/deployment events.
- Keep release history in a metadata system instead of stuffing every detail into metric labels.
- Expire old series according to backend retention.

Do not drop version from all metrics solely due to cardinality; select key metrics and set reasonable retention/label scopes.

### 9.4. Bounded Experiment Variants

`control` and `treatment` are bounded labels. However, `experiment.name` or experiment ID grows with each experiment. If many experiments run concurrently, putting every experiment ID into metric labels can cause high cardinality. Use traces/exposure events or an analytics store for detailed analysis, and only add experiment labels to metrics when there is a clear operational need.

### 9.5. Estimating Cardinality

The number of series is approximately the product of the number of distinct values per label:

\[
N \approx |service| \times |version| \times |environment| \times |region| \times |variant| \times |route| \times |status|
\]

For example, 8 services × 4 retained versions × 3 environments × 3 regions × 2 variants × 30 routes × 5 status classes produce up to 259,200 combinations before accounting for other dimensions. Not every combination occurs in practice, but multiplying helps catch overly broad label designs.

## 10. PromQL Examples for Analyzing by Version, Environment, and Region

Assume Prometheus receives the labels `service_version`, `deployment_environment_name`, and `cloud_region`.

### 10.1. Request Rate by Version and Region

~~~promql
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

This query compares request volume across versions and regions. If one version receives unusually low traffic, check traffic routing/Canary weights.

### 10.2. Error Ratio by Version

~~~promql
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production",
    status_class=~"5xx"
  }[5m])
)
/
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

In production systems, metric/label names must match the exporter. Handle zero denominators and avoid comparing ratios when traffic is too low.

### 10.3. p95 Latency by Version and Region

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version, cloud_region) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="checkout",
      deployment_environment_name="production"
    }[5m])
  )
)
~~~

Histograms require identical bucket boundaries for accurate comparison. Do not compute p95 by averaging per-Pod p95 values; aggregate the buckets first and then compute the quantile.

### 10.4. Comparing Canary vs. Stable

~~~promql
sum by (service_version, experiment_variant) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

If variant is properly attached to metric datapoints, this query shows request distribution across control/treatment per version. If variant only exists in traces, use trace/exposure analytics instead of assuming Prometheus has that label.

### 10.5. Do Not Confuse Correlation with Causation

If treatment has higher latency, check whether cohort, route, region, payload size, and traffic mix are comparable. Labels segment the data; they do not by themselves prove the variant is the cause. Use experiment design and an analysis plan to conclude impact.

## 11. Dashboards and Alerts for Releases

Release dashboards should support drilling down from overview to individual dimensions.

### 11.1. Overview Row

- Request rate and traffic weight by version.
- Error rate and timeouts by version/region.
- p50/p95/p99 latency.
- CPU, memory, and connection pool saturation.
- Pod Ready/Unavailable counts and restarts.
- Queue lag, retries, and DLQ if the service has workers.
- Business metrics such as checkout success, payment failure, or order completion.

### 11.2. Dashboard Filters

Include filters for:

- Service.
- Environment.
- Region/cluster.
- Service version/release.
- Experiment name/variant if metrics support it.
- Route/operation.
- Time range and deployment markers.

Default filters should select production and a specific service while still allowing aggregated views across regions. Avoid dashboard variables that generate unbounded query cardinality or overly large scans.

### 11.3. Deployment Markers

Record deployment events in the dashboard or event store:

~~~json
{
  "event": "deployment.started",
  "service.name": "checkout",
  "service.version": "2.4.1",
  "deployment.release_id": "rel-2026-11-30-04",
  "deployment.environment.name": "production",
  "cloud.region": "ap-southeast-1",
  "timestamp": "2026-11-30T10:00:00Z"
}
~~~

Deployment markers help correlate spikes in errors/latency with rollout milestones. Distinguish started, traffic-shifted, completed, and rollback; logging "deployed" once may not be enough to understand Canary progression.

### 11.4. Clearly Scoped Alerts

Alerts should specify:

- Service and environment.
- Version/release if signal is sufficient.
- Region.
- Metric/threshold/window.
- Dashboard/trace links.
- Runbook and owner.

Example: checkout v2 error ratio in production Region A exceeds threshold for 5 minutes while v1 remains healthy. A service-wide alert might not fire because v1 carries most of the traffic.

## 12. Trace Sampling and Metric-Log-Trace Correlation

Not every trace is stored. Sampling reduces cost but must avoid dropping rare errors or Canary traffic.

### 12.1. Retaining Error Traces and New Release Traces

Configure tail sampling to prioritize traces with errors, high latency, or belonging to a Canary version. Ensure the processor has sufficient memory and decision wait time; otherwise traces may be dropped before sampling decisions are made.

Sampling is a trace retention policy, not a way to compute request rate or error ratio. Metrics should be recorded independently; do not infer total request count from sampled traces.

### 12.2. Exemplars

If the backend supports exemplars, histogram metrics can link a sample to a trace ID. When p95 rises, operators can open a representative trace to inspect dependencies, databases, and span durations.

Do not make trace ID a metric label. Exemplars provide linking without creating a time series per trace.

### 12.3. Cross-Service Correlation

A trace can traverse multiple services/versions:

~~~text
Gateway v3
  |
  +--> Checkout v2 (Region A, treatment)
          |
          +--> Inventory v1 (Region A)
          |
          +--> Pricing v2 (Region B)
          |
          +--> Order Consumer v2
~~~

Each span carries the resource metadata of the service executing it; request-level experiment context is propagated when needed. Do not overwrite downstream resource versions with the upstream version. This allows pinpointing exactly which service caused an error.

## 13. Security and Privacy of Metadata

Metadata can inadvertently become sensitive data if subject IDs or overly granular cohorts are attached.

### 13.1. Data Minimization

Only attach dimensions needed for operations and analysis. Typically, environment, region, service version, and bounded variant are sufficient for release dashboards. Do not attach user identities to all metrics.

### 13.2. Pseudonymization

If you need to join exposure with per-user outcomes, use a pseudonymous subject key in a controlled analytics system rather than placing raw identifiers in public telemetry. Hashing does not automatically anonymize data; if it can be re-linked, access control and retention remain required.

### 13.3. Avoiding Cardinality Leaks

A label like `experiment_group=user-12345` both explodes cardinality and leaks information. Variant should only be a group value such as control/treatment. If detailed cohorts are needed, use an assignment table with proper access control.

### 13.4. Retention and Access Control

- Restrict access to traces/logs containing request-level metadata.
- Set retention according to operational need and data policy.
- Mask sensitive fields at the source or Collector before export.
- Audit access and exports.
- Do not send telemetry containing PII to backends/regions not authorized to process that data.

## 14. Metadata Quality Checks Before Rollout

Missing or incorrect metadata can cause dashboards to drive wrong decisions. Add a quality gate:

| Check | Verification method | Pass criteria |
| --- | --- | --- |
| Version | Compare against build/image digest | Every Pod reports the right artifact |
| Environment | Compare against deployment target | No production Pod carries staging |
| Region | Compare against cluster/cloud metadata | Region label matches physical location |
| Service name | Compare against service catalog | No non-standard aliases |
| Release ID | Compare against pipeline record | Traceable to a single release |
| Experiment variant | Compare against assignment/exposure record | Only valid control/treatment values |
| Resource consistency | Compare logs/metrics/traces | All signals share the same resource identity |
| Cardinality | Estimate series and check backend | Within quota/limits |
| Missing attributes | Query missing rate by version | Does not exceed threshold |
| Privacy | Inspect payloads/labels | No secrets/PII outside policy |

### 14.1. Checking for Missing Metadata

Track the percentage of telemetry missing version/environment/region. If v2 forgets to attach `service.version`, dashboards may lump v2 into an unknown bucket and skew release comparisons.

Do not automatically assign a default value like `version=unknown` and treat the quality gate as passed. Record missing metadata, alert the owner, and block traffic expansion if this data is a release requirement.

### 14.2. Checking Consistency Across Signals

Send a synthetic request through the service and verify:

- The log contains the matching trace ID.
- The trace has the right resource version/environment/region.
- The metric increments under the right service/version/region.
- The experiment variant matches assignment.
- The deployment marker has the matching release ID.

## 15. Incident Analysis Runbook by Version/Environment/Region/Variant

When an alert fires:

1. **Scope:** filter by the right service and environment; identify affected regions/versions.
2. **Traffic:** compare request volume and traffic weight; verify sufficient label coverage.
3. **Symptoms:** inspect error rate, latency, saturation, and business metrics.
4. **Trace:** open error/slow traces to identify dependencies and operations.
5. **Variant:** if experiment-related, compare control/treatment on valid cohorts.
6. **Change timeline:** correlate deployment markers, config revisions, and feature flags.
7. **Containment:** pause traffic shift, disable flag, or rollback per runbook.
8. **Verify:** confirm metrics recover per version/region and no requests hit the faulty release.
9. **Record:** log release ID, queries, trace references, timestamps, and decisions.

### 15.1. Diagnostic Example

The dashboard shows:

- Checkout v1 in Region A: error ratio 0.2%.
- Checkout v2 in Region A: error ratio 4.8%.
- Checkout v1 in Region B: error ratio 0.3%.
- Treatment v2: checkout p95 latency higher than control.

Steps:

- Check whether v2 is actually receiving 5% of traffic.
- Compare route and payload mix between control/treatment.
- Open v2 error traces to find downstream timeouts.
- Check release/config markers.
- If errors relate to treatment, disable the flag; if the bug is in artifact v2, halt Canary/rollback.
- Verify error rate drops and new requests no longer hit the failing path.

Do not conclude solely from p95 if the sample is too small or variant assignment is inaccurate. Check request counts, confidence intervals, and data quality per the experiment plan.

## 16. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Putting version only in dashboard titles | Logs/traces/metrics cannot be joined | Attach resource attributes at source/Collector |
| Attaching experiment variant to Pods | One Pod may serve multiple variants | Attach to request/span/exposure events |
| Using region instead of environment | Cannot distinguish staging and production in the same region | Keep both dimensions independent |
| Using Pod name as version | Each replica creates a separate group | Use service.version; Pod name only identifies instance |
| Putting request ID/user ID in metric labels | Cardinality explodes and data may leak | Keep IDs in controlled traces/logs |
| Not standardizing label names | Dashboards fragment across alias groups | Enforce taxonomy and canonical values |
| Assigning default version when missing | Masks instrumentation bugs | Alert on missing attributes and fix at source |
| Overwriting resource version with upstream | Traces fail to reflect executing service | Each service attaches its own resource |
| Using sampled traces to compute request rate | Numbers skewed by sampling | Use counter/histogram metrics |
| Missing deployment markers | Hard to link changes to incidents | Emit release lifecycle events |
| Putting every experiment ID into metrics | Series count grows per experiment | Use bounded variant only or analytics store |
| Not validating region labels | Risk of misdiagnosing wrong region | Cross-check with cluster/cloud metadata |
| Not protecting request-level metadata | PII/secrets leak into telemetry | Data minimization, masking, and RBAC |

## 17. Lab: Comparing Canary by Version, Region, and Experiment Variant

### Objectives

- Attach service version, environment, and region to resources.
- Properly attach experiment variant to requests/spans.
- Emit correlated logs, metrics, and traces.
- Build a dashboard comparing stable/canary.
- Verify cardinality and privacy.
- Use labels to decide whether to continue, pause, or rollback.

### Lab Prerequisites

- Test Kubernetes cluster with two namespaces or two clusters simulating two regions.
- Checkout v1 and v2.
- OpenTelemetry SDK/Collector or equivalent telemetry agent.
- Prometheus/Grafana and trace/log backends depending on environment.
- Simulated experiment assignment with control/treatment.
- Synthetic requests containing no real personal data.

### Lab A — Attaching Resource Metadata

1. Deploy checkout v1 in staging Region A.
2. Attach service.name, service.version, environment, region, and cluster.
3. Inspect resource attributes in traces and logs.
4. Deploy checkout v2 with a different release ID.
5. Confirm dashboards distinguish v1/v2 without grouping by Pod name.
6. Intentionally omit service.version and confirm the metadata quality alert detects it.

### Lab B — Attaching Experiment Variant per Request

1. Configure an experiment with control/treatment.
2. Send requests through the assignment engine.
3. Attach experiment.name and experiment.variant to spans/exposure events.
4. Send multiple requests through the same Pod belonging to different variants.
5. Confirm variant changes per request while Pod resource version remains unchanged.
6. Verify downstream traces receive the required context.

### Lab C — Dashboards and PromQL

1. Create a request counter and latency histogram with bounded labels.
2. Query request rate by service_version and region.
3. Query error ratio by version.
4. Query p95 latency by version/region.
5. If metrics include experiment_variant, compare control/treatment.
6. Open trace exemplars or trace IDs from logs when supported by the backend.

### Lab D — Cardinality and Privacy

1. Temporarily add request_id as a metric label in the lab.
2. Observe series count growing with requests.
3. Remove the request_id label from metrics.
4. Retain trace_id in log/trace correlation per policy.
5. Attempt to put raw user ID into the variant label and confirm the privacy/cardinality gate blocks it.
6. Replace with bounded control/treatment values.

### Lab E — Release Decision

1. Run stable v1 and Canary v2.
2. Shift a portion of traffic to v2.
3. Monitor errors, latency, CPU, and business metrics by version/region.
4. Compare treatment vs. control on a sufficient sample cohort.
5. Simulate an error occurring only in v2 Region A.
6. Stop traffic expansion or rollback per the release gate.
7. Verify dashboards reflect the state accurately after the action.

### Lab Log

| Milestone | Version | Environment | Region | Variant | Outcome |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | staging | region-a | control | Complete metadata |
| Candidate | v2 | staging | region-a | control/treatment | Spans distinguish variant |
| Multi-region | v2 | staging | region-b | control/treatment | Accurate region |
| Cardinality test | v2 | staging | region-a | bounded | No personal IDs in metrics |
| Canary | v1/v2 | simulated production | A/B | control/treatment | Comparison dashboard |
| Incident drill | v2 error | simulated production | region-a | treatment | Pause/rollback verified |

Lab figures are for practice only. Record image digest, release ID, config revision, metric queries, and trace references for reproducibility.

## 18. Self-Check Questions

1. Why are service version, environment, and region usually suitable as resource attributes?
2. Why should experiment variant be attached per request/span rather than per Pod in a multi-variant system?
3. Distinguish between service.version and deployment.release_id.
4. Why should trace_id or user_id not be placed in Prometheus labels?
5. When can experiment variant be used as a metric label?
6. Why should a multi-service trace not use the upstream version as the resource version for all spans?
7. What mechanisms does the OpenTelemetry Collector Kubernetes attributes processor need to associate telemetry with a Pod?
8. Why are counter/histogram metrics better than sampled traces for calculating request rate and error ratio?
9. If service.version is missing on v2, how could a dashboard lead to the wrong decision?
10. Which checks must pass before using a dashboard as a release gate?

**Answer key:** (1) They describe the service instance/deployment and have controlled value sets; (2) the same Pod can process requests belonging to different variants; (3) service.version identifies the artifact while release ID identifies a specific deployment/configuration; (4) each ID creates a new series and may expose sensitive information; (5) when the number of variants is bounded, needed for operational analysis, and cardinality-controlled; (6) each service has its own artifact/version; (7) RBAC and pod association via appropriate resource attributes/connections; (8) sampling drops a portion of traces and does not represent full traffic; (9) v2 requests may be grouped into unknown or v1 and mask errors; (10) metadata completeness/consistency, cardinality, privacy, traffic coverage, query correctness, and deployment markers.

---

**Operational principle:** attach version, environment, and region at the resource level; attach experiment variant at the request/span or exposure event level; use metric labels with bounded value sets; keep request/trace/user IDs in controlled logs/traces. Standardize taxonomy, verify metadata against deployment/assignment sources, and check cardinality before using dashboards to decide whether to continue Canary or rollback.
