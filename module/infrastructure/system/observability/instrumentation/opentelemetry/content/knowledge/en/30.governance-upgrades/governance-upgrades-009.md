# Configuration Ownership, Resource Standards, and Data Policy

OpenTelemetry generates telemetry from multiple components: instrumentation inside Java/Spring Boot applications, the Java Agent or SDK, the OpenTelemetry Collector, and storage backends. When each component invents its own service name, adds Resource attributes ad hoc, or decides independently what data gets shipped, a single trace can carry inconsistent metadata and telemetry can capture data beyond operational intent.

Governance must establish who owns each configuration group, where the authoritative source resides, which Resource attributes are standardized, and what data is permitted in traces, metrics, logs, or baggage. These rules should be managed as operational contracts with versioning, reviews, testing, and upgrade schedules.

## 1. Three Pillars of Telemetry Governance

A strong governance model combines three parts:

1. **Configuration ownership:** defines who manages instrumentation, SDK, deployment, and Collector; specifies authoritative config sources and change processes.
2. **Resource standards:** unifies service, version, environment, instance, and infrastructure identifiers for cross-service telemetry queries.
3. **Data policy:** defines what data is collected, processed, transmitted, stored, accessed, and deleted; prevents secrets or personal data from leaking into telemetry.

~~~mermaid
flowchart TD
    A[Governance policy] --> B[Config ownership]
    A --> C[Resource schema]
    A --> D[Data classification]
    B --> E[Java Agent / SDK / Spring Boot]
    B --> F[OpenTelemetry Collector]
    C --> E
    C --> F
    D --> G[Instrumentation and redaction]
    D --> H[Collector and backend controls]
    E --> I[Traces / Metrics / Logs]
    F --> I
    G --> I
    H --> I
~~~

All three pillars should be reviewed together whenever onboarding a service, changing instrumentation, upgrading the Java Agent, or modifying a Collector pipeline. Standardizing service names without governing attribute data can still leak sensitive information; filtering data only at the backend means sensitive data already crossed the network and intermediate hops.

## 2. Identifying Authoritative Configuration Sources

An application can receive OpenTelemetry configuration from multiple places:

- Java Agent: system properties, environment variables, and supported agent configuration.
- OpenTelemetry SDK: programmatic configuration in code or autoconfiguration.
- Spring Boot starter/integration: configuration via application properties, environment variables, and starter bean wiring.
- Deployment platform: Kubernetes manifests, Helm values, secrets, and runtime environment.
- Collector: receivers, processors, exporters, extensions, pipelines, and internal telemetry.
- Backend: tenants, retention, access control, indexes, quotas, and alerting.

Without designating an authoritative source, a single value can be set in multiple places. For example, service name might be set in Java code, Java Agent environment variables, and a Collector Resource processor; during a rename, those places can easily fall out of sync.

Build a configuration inventory and assign a single accountable owner per group. Environment-specific overrides are fine, provided overrides are explicitly declared within the same governance model.

## 3. Ownership Matrix

| Configuration group | Primary owner | Responsibilities |
|---|---|---|
| Business instrumentation | Service development team | Span/metric names, attributes, and measurement semantics |
| Java Agent/SDK version | Application platform team | Version pinning, runtime compatibility, and lifecycle |
| Resource identity | Service team alongside runtime platform | Service name/version and instance identity |
| Deployment environment | Platform operations team | Environment, cluster, namespace, and deployment metadata |
| OTLP endpoints and credentials | Observability platform team | Receiver addresses, TLS, authentication, and secret rotation |
| Collector receivers/processors/exporters | Observability platform team | Pipelines, routing, batching, filtering, and export reliability |
| Data classification and redaction | Security/privacy team alongside data owners | Permitted data collection, masking, and retention |
| Backend access/retention | Backend operations and data governance | RBAC, tenant isolation, storage, and data deletion |
| Schemas and semantic conventions | Telemetry platform council/owners | Naming conventions, data types, and migration plans |

This matrix is a sample assignment. Organizations can consolidate roles into fewer teams, but every decision needs one ultimately accountable person or group. Avoid situations where any team can alter the same configuration without owner review.

## 4. Boundaries Between Application, Deployment, and Collector

Applications should own telemetry semantics because only business code knows which activity a span or metric represents. Deployment owns environment metadata and runtime connectivity. The Collector owns infrastructure-level processing and routing policies.

For example:

- The application names a span `order.authorize` and records `payment.method` if allowed by the approved schema.
- Deployment supplies `service.version`, `deployment.environment.name`, and Kubernetes metadata.
- The Collector authenticates OTLP clients, strips prohibited attributes, batches data, and exports to the right backend tenant.
- The backend enforces retention, access controls, and quotas per policy.

Never rely on the Collector to guess business span semantics from URLs or exception messages. Never let applications choose production credentials or backend endpoints outside the platform's trust boundary.

## 5. Choosing One SDK Owner Per JVM

In Java/Spring Boot, OpenTelemetry can be initialized by the Java Agent, a Spring Boot starter, SDK autoconfiguration, or programmatic code. Multiple mechanisms may coexist on the classpath, so you must define which one owns the runtime SDK and exporter.

Governance rules:

- If the Java Agent owns instrumentation and the SDK runtime, manage configuration per agent version and agent-supported properties.
- If the application initializes its own SDK, manage providers, exporters, Resources, samplers, and shutdown within application code/configuration.
- If a Spring Boot starter manages the SDK, use the starter's properties/bean lifecycle.
- If the Micrometer Observation bridge is used, clearly define the relationship between `MeterRegistry`, `ObservationHandler`, and the OpenTelemetry SDK.
- Never initialize a second global provider just to override settings managed by the agent/starter.

Two independent SDKs can produce duplicate telemetry, diverging Resources, separate exporters, or unsynchronized shutdowns. Inspect startup logs and telemetry output to confirm only the intended instrumentation path is active.

## 6. Managing Configuration as Code Under Version Control

Production-impacting configurations should live in a repository or audited configuration management system. Every change needs:

1. Owner and purpose of the change.
2. Reviewable before/after values or diff.
3. Relevant Java Agent, SDK, starter, and Collector versions.
4. Target environments and rollout scope.
5. Configuration and data policy tests.
6. Rollback plan.
7. Execution timestamp and approver per organizational process.

Never leave production configs solely as manual edits on running Pods. Ad-hoc live edits get overwritten by GitOps or Operators, or vanish when Pods are replaced.

Illustrative repository layout:

~~~text
observability/
  java-agent/
    versions.yaml
    defaults.env
  collector/
    base/
      receivers.yaml
      processors.yaml
      exporters.yaml
      service.yaml
    environments/
      staging/
      production/
  resource-schema/
    attributes.yaml
  data-policy/
    classification.yaml
    redaction.yaml
  tests/
    resource-contract/
    telemetry-policy/
~~~

This layout is illustrative. What matters is linking policies, runtime configs, and tests via versioned reviews—not the specific folder structure.

## 7. Resource Identifies the Telemetry Source

Resource describes the entity emitting telemetry—typically a service, process, container, or host. Resources attach to traces, metrics, and logs so operators know where data originated.

Common attributes:

| Attribute | Meaning | Governance rule |
|---|---|---|
| `service.name` | Logical service name | Mandatory, consistent across replicas |
| `service.namespace` | Logical group or namespace of the service | Use a unified taxonomy |
| `service.version` | Running version | Sourced from release/build metadata |
| `service.instance.id` | Specific instance identifier | Unique within the scope needing distinction |
| `deployment.environment.name` | Deployment environment | Use a standardized value set |
| `cloud.region` | Cloud region | Use platform-standard region codes |
| `k8s.cluster.name` | Kubernetes cluster name | Provided by platform |
| `k8s.namespace.name` | Kubernetes namespace | Do not substitute for `service.namespace` |
| `k8s.pod.name` | Pod name | Collect when infrastructure investigation requires it |

Resource is not a place for request IDs, user IDs, order IDs, session IDs, or per-request data. Those change per request and inflate cardinality or leak data.

## 8. Standardizing Service Identity

`service.name` must identify the logical service, not a Pod name or hostname. Replicas of the same service share `service.name`, while each replica carries a distinct `service.instance.id`.

Example:

~~~text
service.namespace = commerce
service.name = order-service
service.version = 2.4.1
service.instance.id = order-service-7d8f9c6d5b-x2p4q
deployment.environment.name = production
k8s.cluster.name = prod-hcm-01
k8s.namespace.name = commerce
~~~

These illustrative values are not a mandatory taxonomy. Organizations should adopt consistent naming rules, prevent collisions across domains, and avoid changing service names per release.

Never set `service.name=order-service-v2.4.1` because the version belongs in `service.version`. Never set `service.name=pod-7d8f...` because a Pod is a runtime instance, not a logical service.

## 9. Rules for Choosing `service.instance.id`

`service.instance.id` distinguishes instances of the same service when investigating a misbehaving replica. Values should be unique within the service scope for as long as telemetry streams are compared.

Common choices:

- Kubernetes Pod UID or an instance identifier derived from Pod identity.
- Container/runtime instance ID when collection policies allow.
- A UUID generated at process startup.

Choose a value stable across the process lifetime. Never generate a new `service.instance.id` per request. Never put user IDs, session IDs, or hostnames containing personal info into Resource.

Resource attributes can become metric backend dimensions. If every rollout creates new instance IDs, series churn scales with replica count and retention. This operational dimension may be necessary, but evaluate its cost and backend limits.

## 10. Standardizing Deployment Environment

Pick a controlled set of environment values, such as:

- `development`
- `test`
- `staging`
- `production`

Do not let teams invent `prod`, `prd`, `live`, `production-eu`, or `prod01` for the same concept if dashboards aggregate by environment. If region or cluster distinction is needed, use dedicated attributes such as `cloud.region` or `k8s.cluster.name`.

Environment is a Resource attribute. Do not embed environment into `service.name`, or the same service will appear under multiple logical identities.

## 11. Setting Resource Attributes in the Java Agent

The Java Agent can accept service identity and Resource attributes from configuration. Example:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
~~~

`OTEL_SERVICE_NAME` supplies the service name. `OTEL_RESOURCE_ATTRIBUTES` passes other Resource attributes using key-value syntax supported by the Java Agent. Verify supported variables and precedence for your pinned agent version.

Do not declare the same key with differing values across agent, system properties, SDK code, and Collector without clear precedence rules. When `service.version` is injected from build metadata, avoid hardcoding a stale version in images or manifests.

## 12. Setting Resource Attributes in the Java SDK

For applications owning their SDK, create a Resource explicitly and attach it to providers:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;

Resource serviceResource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.4.1",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);

Resource resource = Resource.getDefault().merge(serviceResource);

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();
~~~

This example targets SDK-owning applications; real providers must configure readers/exporters and full lifecycles. `Resource.getDefault()` can include default attributes depending on the SDK and enabled detectors. Inspect final Resource values in emitted telemetry instead of assuming which detectors are enabled.

## 13. Standardizing Resources in the Collector

The Collector can enrich platform-owned metadata using the Resource processor. Example adding environment when senders omit it:

~~~yaml
processors:
  resource/platform_defaults:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
~~~

This example illustrates only the processor and pipelines; receivers/exporters must be declared in a complete config. `insert` adds the key only if absent. Using `upsert` causes the platform value to overwrite values from the application. Overwrite only fields the platform genuinely owns.

Never configure a generic Resource processor that overwrites every service's `service.name` with the Collector's or gateway's name. If service identity verification is needed, use dedicated identity/trust mechanisms and intentional mappings.

## 14. Resource, Span, Metric, and Log Attributes Differ

Metadata layers have distinct scopes:

| Metadata type | Scope | Examples |
|---|---|---|
| Resource attributes | Telemetry source | `service.name`, `service.version`, `k8s.namespace.name` |
| Instrumentation scope | Telemetry-creating library | Scope name/version/schema URL |
| Span attributes | A single operation/span | `http.route`, `db.system.name`, `error.type` |
| Metric data point attributes | A measurement group | `http.request.method`, `http.response.status_code` |
| Log record attributes | A single log event | `event.name`, `error.type`, permitted event codes |
| Baggage | Context propagated across services | Approved correlation keys |

Do not push every attribute up onto Resource. Values true only for one request belong on the appropriate span/log, while metric attributes must maintain controlled cardinality. Baggage propagates across service boundaries and therefore needs its own policy.

## 15. Standardizing Schemas and Semantic Conventions

Semantic conventions provide consistent names and meanings for common domains such as HTTP, databases, messaging, RPC, processes, and deployments. Shared conventions allow queries and dashboards to work across services.

Schema rules:

- Prefer accepted semantic conventions for the relevant domain.
- Never invent keys nearly identical to standard keys when the meaning is the same.
- Specify data types explicitly: string, integer, boolean, or array per convention.
- Use route templates instead of raw URLs.
- Use standardized value sets for error types.
- Document custom attributes and their owners.
- Track schema URL/semantic convention versions as supported by the ecosystem.

When conventions rename fields or stabilize, avoid switching every service simultaneously before backend queries are ready. Plan a migration with a compatibility window and update dashboards/alerts.

## 16. Distinguishing Resource Schema from Data Schema

Resource schema answers "where did the telemetry come from?". Data schema answers "what does this operation, measurement, or event mean?".

Example:

~~~text
Resource:
  service.name = order-service
  service.version = 2.4.1
  deployment.environment.name = production

Span:
  name = order.authorize
  payment.method = card
  error.type = payment_declined

Metric:
  name = app.payment.authorization.duration
  unit = s
  outcome = failure

Log:
  event.name = payment.authorization.failed
  trace_id = ...
  span_id = ...
~~~

`payment.method` and `outcome` are merely illustrative application schema examples; verify they are on your allowlist with bounded values. Never store per-request `payment.method` on Resource.

## 17. Telemetry Data Classification

Before instrumenting, classify data by sensitivity and purpose. Reference model:

| Classification | Examples | Telemetry policy |
|---|---|---|
| Public/technical | HTTP method, route template, service version | May collect per standard schema |
| Internal operational | Cluster, namespace, queue name, error category | Collect under operational access controls |
| Confidential business | Order reference, tenant identifier, payment metadata | Collect only with clear justification, minimize, and restrict access |
| Restricted/secret | Passwords, tokens, cookies, API keys, private keys, payment credentials | Never record in telemetry |
| Personal data | Email, phone, IP, user identity, request payloads with personal data | Avoid collecting, or pseudonymize/redact per approved policy |

Exact classification labels and legal requirements vary by organization. Data owners and security teams must determine which fields fall into which class, who may access them, how long they are retained, and how deletion requests are handled.

## 18. Data Minimization Principle

Collect only the data needed for operations, diagnostics, or approved goals. Before adding an attribute, ask:

1. Which operational question does this attribute answer?
2. Can a category/group be used instead of a unique identifier?
3. Could the attribute contain client-controlled input?
4. Could the value inflate cardinality or expose personal information?
5. Can stricter-access traces/logs hold this instead of metrics?
6. How long does this field need to be retained?

Never log entire request/response bodies, HTTP headers, SQL parameters, exception messages, or baggage simply because instrumentation can read them. Choose explicit allowlisted fields with documented intent.

## 19. Data Prohibited from Telemetry

By default, do not record:

- Passwords, access tokens, refresh tokens, API keys, or session cookies.
- Private keys, certificate private material, or secret manager values.
- `Authorization` headers and `Cookie` headers.
- Payment card details or financial credentials.
- Request/response bodies containing personal data or trade secrets.
- SQL queries containing sensitive literals or parameter values.
- Exception messages that may embed secrets, emails, or payloads.
- Arbitrary client-supplied baggage that has not passed an allowlist.

If a field is mandatory for investigations, design a pseudonymous reference or standardized error code with an owner and access controls. Do not assume hashing an ID automatically anonymizes it: hashed values can still have high cardinality and remain linkable against other sources.

## 20. Redaction Should Start at the Source

The best redaction happens before sensitive data enters telemetry or leaves the process. When an application emits a span/log, it should know which fields are allowed. The Collector can add a second defense layer, but should never be the sole safeguard.

A layered defense model:

1. **Instrumentation:** emit only approved attributes; never write secrets into spans/logs.
2. **SDK/agent:** apply supported limits, filtering, and export settings.
3. **Collector:** strip or transform prohibited fields before routing/exporting.
4. **Backend:** enforce access controls, retention, tenants, and auditing.
5. **CI/policy tests:** send synthetic marker data and verify it never appears in unauthorized outputs.

Once sensitive data leaves the application for the Collector, Collector-side deletion cannot prevent that data from traversing the network or appearing in debug logs prior to the redaction processor.

## 21. Example Attribute Deletion in the Collector

Example using the attributes processor to delete known keys:

~~~yaml
processors:
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
~~~

This illustrates sample key names; use only when actual schemas contain those keys and your processor/version supports the configuration. Never record the `Authorization` header in telemetry expecting the Collector to strip it later. Prevent instrumentation from emitting it in the first place.

For data inside bodies, nested maps, span events, or log bodies, pick appropriate processors/transforms and test exact data paths. Deleting a top-level attribute does not automatically strip the same value if copied into another field.

## 22. Baggage and Context Propagation Policy

Baggage is key-value context propagated across services. It helps carry shared correlation or metadata, yet crosses trust boundaries and enlarges headers.

Baggage policy should:

- Permit only keys with explicit purpose and ownership.
- Never place passwords, tokens, emails, or personal data in baggage.
- Bound key count, key/value length, and total size.
- Define which services may write or read each key.
- Strip or replace baggage when crossing untrusted boundaries.
- Never automatically copy all baggage into metric attributes.

Never use baggage to carry authorization claims or secrets. W3C Trace Context propagates trace/span context; baggage is supplementary data requiring its own policy.

## 23. Cardinality Is a Governance Requirement

Metric attributes and Resource attributes can generate time series or dimensions in backends. Fields with near-unique values—such as request ID, trace ID, user ID, or order ID—do not belong as metric dimensions.

Governance should define:

- An allowlist of metric attribute keys.
- Bounded value sets for attributes like environment, outcome, and error type.
- Route templates instead of raw URLs.
- Cardinality budgets per service/metric where backends support them.
- Review steps when adding new attributes.
- Alerts when active series or dropped points spike abnormally.

Resource attributes such as `service.instance.id`, `k8s.pod.name`, and `host.id` scale series with instance count. Operational necessity may justify them, yet replica counts, churn, and retention must be evaluated. Never add request-specific IDs to Resource to debug individual requests.

## 24. Access Control and Tenant Isolation

Telemetry can contain internal topology and business data. Backends must enforce role- and scope-based access control:

- Developers view telemetry for services they own.
- SRE/operations view operational data needed for incident response.
- Security teams gain investigative access under audit workflows.
- Data owners approve access to sensitive fields.
- Platform administrators manage tenants, retention, and access policies.

If multiple tenants or business domains share a Collector/backend, ensure routing and isolation never trust unverified client-supplied attributes. Never trust a `tenant.id` from request headers to pick a backend tenant without authenticating identity and authorization.

A Collector gateway can authenticate workloads, attach trusted metadata, and route by identity. The backend must still enforce access and tenant boundaries. A single attribute is never an authorization mechanism.

## 25. Retention by Signal and Purpose

Traces, metrics, and logs have distinct storage profiles:

| Signal | Common purpose | Retention considerations |
|---|---|---|
| Metrics | Trends, SLOs, capacity, and alerting | Can be kept longer via rollups/downsampling |
| Traces | Debugging specific requests and latency | Usually shorter than logs/metrics due to volume and detail |
| Logs | Events, errors, and operational audits | Depends on sensitivity, investigative needs, and compliance obligations |

No single retention period fits every organization. Data owners, security, legal/compliance, and operations must agree on retention windows, storage regions, backups, deletion, and legal holds where applicable.

Sampling does not replace retention policy. Sampling decides which traces are kept; retention decides how long ingested data is stored. Never use sampling to justify collecting prohibited fields.

## 26. Managing Configuration Across Environments

Keep one shared schema with controlled per-environment overrides. Example:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| `service.name` | Same logical name | Same logical name | Same logical name |
| `service.version` | Build version | Release candidate | Release version |
| `deployment.environment.name` | `development` | `staging` | `production` |
| OTLP endpoint | Dev Collector | Staging Collector | Production gateway |
| Sampling | Suited for debugging | Production-like | Per SLO/volume policy |
| Data redaction | Synthetic data and prod-like policy | Mandatory | Mandatory |
| Debug exporter | May enable locally | Time-bounded | Controlled incident use only |

Never vary `service.name` by environment. Never use real production data in development without approval and adequate safeguards.

## 27. Controlling Collector Pipeline Changes

Collector config is part of policy enforcement. Every change to receivers, processors, exporters, or pipelines requires impact review:

- Which signals are accepted or dropped?
- Does it alter Resource or attribute schemas?
- Does it change redaction ordering?
- Could it strip trace context, exemplars, or required metadata?
- Does it alter routing/tenants?
- Does it impact queues, memory, retries, or export throughput?
- Does it alter TLS/auth or widen network exposure?
- Does rollback restore the prior policy cleanly?

Place redaction processors before exporters and before any debug branches that might log payloads. With multiple pipelines or fan-out exporters, clearly document which branch receives raw data and which receives processed data.

## 28. Managing Versions and Compatibility Matrices

The Java Agent, OpenTelemetry API/SDK, Spring Boot starters, Collector, and backends can upgrade independently. Governance must track tested compatible versions:

| Component | Details to pin |
|---|---|
| Java runtime | JDK vendor/version and support window |
| Java Agent | Release version and checksum/image source |
| OpenTelemetry API/SDK | Unified BOM/version |
| Spring Boot starter/bridge | Version and SDK ownership configuration |
| Collector | Distribution, version, and component set |
| Semantic conventions | Active version/schema migration |
| Backend exporter | Version/protocol compatibility |

Avoid mutable image tags like `latest` for production Collectors or agents. Pinning versions makes builds reproducible and simplifies post-rollout discrepancy analysis.

## 29. Safe Upgrade Procedure

An instrumentation/Collector upgrade should follow these steps:

1. Read release notes and breaking changes for each component.
2. Check deprecated/removed APIs, exporters, processors, and extensions.
3. Diff current configs against the target version's schema.
4. Check whether semantic conventions and Resource schemas rename or alter meanings.
5. Run unit tests for instrumentation, Views, and data policies.
6. Run integration tests with target Java Agent/Spring Boot and Collector versions.
7. Send synthetic telemetry to compare traces, metrics, and logs before/after.
8. Canary one service or workload group.
9. Monitor dropped data, export errors, cardinality, CPU, memory, and latency.
10. Expand rollout once criteria pass.
11. Retain prior artifacts/configs for rollback.
12. Record the new versions and accountable owner.

Never upgrade every service simultaneously if the change could alter schemas or dashboards. Canaries surface discrepancies while blast radius remains small.

## 30. Schema Migration and Backward Compatibility

When changing a Resource key, metric name, span attribute, or log field, downstream queries may break. Classify the change:

- **Additive:** adds a new field without breaking existing ones; usually easier to keep compatible, though cardinality and privacy still need review.
- **Rename:** changes key/name; requires a transition window or synchronized consumer updates.
- **Semantic change:** keeps the name while changing meaning/unit/value set; riskier than renames because dashboards still render yet misinterpret values.
- **Removal:** deletes a field; requires verifying no consumers still rely on it.

During migration, both old and new fields may be emitted concurrently for a bounded period if policy permits. Never keep dual schemas indefinitely. Set a deprecation date, owner, and exit criteria.

## 31. Testing Policies Before Release

Policies should be tested automatically using synthetic data with recognizable markers. For example:

1. Create a span containing a marker attribute representing prohibited data.
2. Create a log record whose body contains a similar marker.
3. Create a metric with valid dimensions and one disallowed dimension.
4. Send baggage carrying one permitted key and one prohibited key.
5. Run a Collector pipeline matching deployment config.
6. Assert the post-redaction output contains zero prohibited markers.
7. Assert valid fields remain intact so operational data is not lost.

Use synthetic data; never put real secrets into tests. Tests should fail if sensitive markers appear on any unauthorized exporter branch or debug output.

## 32. Testing the Resource Contract

A Resource contract test can verify:

- `service.name` is non-empty and belongs to the managed service catalog.
- `service.version` matches build/release metadata.
- `deployment.environment.name` belongs to the approved value set.
- `service.instance.id` is unique per instance and constant across requests.
- Kubernetes/cloud attributes match expected sources and types.
- The same service uses a consistent Resource schema across traces, metrics, and logs.
- No request IDs, user IDs, emails, or secrets appear in Resource.

When the Java Agent, SDK, and Collector can all attach Resource attributes, end-to-end tests must inspect the final merged/processed Resource—not merely declared environment variables.

## 33. Detecting Configuration Drift

Configuration drift occurs when runtime state diverges from reviewed configs. Causes include manual edits, out-of-sync Secret updates, un-restarted Pods, or Operators reconciling from another source.

Controls:

- Record config version or commit SHA in deployment metadata.
- Track running image digests and Collector/agent versions.
- Compare runtime configs against desired configs where platforms support it.
- Audit changes to Secrets, ConfigMaps, Helm values, and custom resources.
- Alert when service Resource schemas or exporter endpoints deviate from standards.
- Periodically confirm certificate/token rotations have been picked up.

Never log secrets or entire sensitive configs into telemetry just to detect drift. Rely on audit logs and non-sensitive version metadata.

## 34. Sampling Policies Must Align with Data Governance

Sampling controls trace retention volume and cost, yet is not a redaction tool. If a span contains tokens, emails, or prohibited payloads, sampling only a percentage does not make collecting that data compliant.

Sampling governance must define:

- Owner of the sampling policy.
- Ratios/conditions per environment and service.
- Whether error traces or latency outliers must be retained.
- Coordination between head sampling and tail sampling.
- Tail sampler memory and `decision_wait` limits.
- Impact on trace completeness and exemplars.
- How to test multi-service trace decision consistency.

Redact data before sampling or exporting at appropriate points. Never use user ID, tenant ID, or request payloads as sampling keys if they are sensitive or add unnecessary cardinality/CPU.

## 35. Auditing and Incident Response

When telemetry is found containing prohibited data or credentials:

1. Identify affected signals, services, timeframes, Collectors, and backends.
2. Stop new ingestion by fixing instrumentation/configuration or blocking the offending route.
3. Revoke/rotate credentials if secrets were recorded.
4. Restrict access to affected datasets and logs.
5. Identify retention, replicas, backups, and downstream copies.
6. Execute deletion/containment workflows per organizational policy.
7. Preserve necessary audit trails and incident records without re-copying the secret.
8. Add regression tests to prevent recurrence.

Deleting an attribute in the live Collector does not retroactively erase data already stored in backends, indexes, backups, or downstream archives. Coordinate with backend/data owners to remediate ingested data.

## 36. Common Governance Failures

| Symptom | Cause | Remediation |
|---|---|---|
| Same service has multiple `service.name` values | Agent, SDK, and Collector set different values | Designate an authoritative source and test final Resource |
| Dashboards fragment one service into groups | Service name varies by Pod/version/environment | Standardize `service.name`; use separate instance/version/environment fields |
| Metric series spike after rollout | Resource instance churn or high-cardinality new attribute | Review dimensions and retention |
| Traces contain emails/tokens | Instrumentation captures raw headers/payloads | Block at source, redact at Collector, and remediate stored data |
| One signal has a different Resource | Inconsistent pipeline/SDK ownership | Check Resource config per signal |
| Baggage leaks outside trust boundary | Missing allowlist/propagation policy | Filter baggage and define boundaries |
| Upgrades leave dashboards blank | Semantic conventions or metric names changed | Migrate schemas and update queries |
| Runtime config diverges from Git | Manual edits or out-of-sync reconciliation | Drift detection, auditing, and Git-driven rollouts |
| Secrets exposed in Collector logs | Debug/detailed logging enabled before redaction | Disable debug, rotate secrets, and purge affected logs |
| Multiple SDKs/exporters emit duplicate data | Agent and starter both claim telemetry ownership | Choose one SDK owner and remove overlapping instrumentation |

## 37. Governance Checklist for New Services

- [ ] Technical owner and data owner assigned.
- [ ] Runtime telemetry owner designated (Java Agent, SDK, or starter).
- [ ] Java Agent/SDK/starter versions pinned.
- [ ] `service.name`, `service.namespace`, `service.version`, and environment standardized.
- [ ] `service.instance.id` lifecycle and uniqueness defined.
- [ ] Resources consistent across traces, metrics, and logs.
- [ ] Span/metric/log attributes have documented schemas and owners.
- [ ] Metric dimensions follow an allowlist with controlled cardinality.
- [ ] No secrets, tokens, cookies, or sensitive payloads recorded.
- [ ] Baggage has an allowlist and propagation bounds.
- [ ] OTLP endpoint, TLS, authentication, and secret lifecycle have an owner.
- [ ] Collector routing/redaction reviewed.
- [ ] Backend access, tenant isolation, and retention configured.
- [ ] Unit, integration, and policy tests pass.
- [ ] Dashboards/alerts and incident response procedures exist.

## 38. Change and Upgrade Checklist

- [ ] Change has an owner, purpose, scope, and reviewer.
- [ ] Version matrix updated across Java runtime, agent, SDK, starter, and Collector.
- [ ] Breaking changes and deprecations reviewed.
- [ ] Resource/schema migrations have backward compatibility plans.
- [ ] Data classification, redaction, and retention remain intact.
- [ ] Synthetic policy tests detect zero sensitive markers in outputs.
- [ ] Collector config validated with exact target distribution/version.
- [ ] Canary verifies telemetry and cost.
- [ ] Tested rollback artifacts/configs ready.
- [ ] Runtime versions/configs audited post-rollout.

## 39. Design Principles

OpenTelemetry governance requires one authoritative configuration source per group: applications own instrumentation semantics, deployments own runtime metadata and connectivity, the Collector platform owns pipelines, and data/security owners define classification, redaction, access, and retention. Within each JVM, clearly designate the Java Agent, starter, or SDK code as the runtime owner to avoid duplicate configs and telemetry.

Resource standards start from stable service identity: `service.name`, `service.namespace`, `service.version`, `service.instance.id`, and `deployment.environment.name`, augmented with cloud/Kubernetes metadata per shared schemas. Keep Resource distinct from span, metric, log attributes, and baggage. Never use Resource or metric dimensions to store per-request data.

Data policies must be enforced starting at instrumentation, guarded at the Collector and backend, verified with synthetic data, and audited. Manage configurations as code, pin versions, review changes, detect drift, and upgrade via canaries with rollback. When applied consistently, traces, metrics, and logs remain correlated across services while preserving identity, quality, and governance boundaries.

## References

- [OpenTelemetry Resource concepts](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
