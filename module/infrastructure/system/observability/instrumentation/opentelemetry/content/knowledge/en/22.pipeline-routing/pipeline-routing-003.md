# Routing by Resource, Attribute, or Tenant

The OpenTelemetry Collector can receive telemetry from multiple services, environments, and customers, and route each group of data to the appropriate pipeline or backend. Routing is typically based on metadata attached to telemetry, such as Resource attributes, span/log attributes, or a tenant identifier. This separates data by environment, region, service, customer group, or retention policy without forcing applications to know final backend details.

For accurate routing, you must select the right data level. Resource attributes describe the emitting source—such as service, instance, cluster, or region; they are generally stable across many records emitted by the same process. Attributes on a span, log record, or metric data point describe a specific operation and can vary per request. In multi-tenant systems, per-request tenant identity is usually a record-level attribute; only place tenant on Resource when a process or workload is truly isolated to a single tenant.

This lesson covers routing by Resource, attributes, and tenant using the OpenTelemetry Collector routing connector and OTTL; preparing attributes before routing; configuring destination pipelines and default routes; per-signal considerations; controlling security, cardinality, and fan-out; and a testing procedure to verify data reaches the right backend.

## Where does routing happen?

The Collector receives telemetry via receivers, runs processors, and forwards to exporters. A routing connector is a connector that can receive data from an input pipeline and route data to destination pipelines based on conditions:

~~~mermaid
flowchart LR
    A["Java / Spring Boot services"] --> B["OTLP receiver"]
    B --> C["Enrich / normalize attributes"]
    C --> D["Routing connector"]
    D --> E["Group A pipeline"]
    D --> F["Group B pipeline"]
    D --> G["Default pipeline"]
    E --> H["Exporter / backend A"]
    F --> I["Exporter / backend B"]
    G --> J["Exporter / default backend"]
~~~

The routing connector does not create backends or store telemetry itself. It only selects among destination pipelines already declared in the configuration. Each destination pipeline continues using its own processors and exporters to process and send data.

Concepts to distinguish:

| Component | Role in routing |
|---|---|
| Receiver | Receives telemetry from applications or agents |
| Resource attributes | Describe service, instance, cluster, region, or workload |
| Record attributes | Describe a specific span, log record, or metric data point |
| Routing connector | Evaluates conditions and routes records to destination pipelines |
| OTTL | Expression language used to read attributes and define routing conditions |
| Destination pipeline | Applies processors/exporters per data group |
| Default pipeline | Receives data that matches no specific route if configured |

For new configurations, prefer checking whether the routing connector is available in your Collector distribution. Some versions still carry the older routing processor; support status and migration depend on the version. Do not mix configuration syntax from the legacy processor with the new connector, as their declaration and pipeline placement differ.

## Choosing the right attribute level

Routing is only accurate when conditions read from where the data actually lives. OpenTelemetry organizes data by Resource, instrumentation scope, and record:

~~~mermaid
flowchart TD
    A["Telemetry signal"] --> B["Resource"]
    B --> C["Instrumentation scope"]
    C --> D["Span / LogRecord / Metric data point"]
    B --> E["Resource attributes"]
    C --> F["Scope name and version"]
    D --> G["Record attributes"]
~~~

| Level | Examples | Characteristics | When to use |
|---|---|---|---|
| Resource | service.name, service.instance.id, cloud.region | Shared across records from the same emitting source | Route by service, instance, cluster, region, or environment |
| Instrumentation scope | Instrumentation library name and version | Identifies the component producing telemetry | Split streams by instrumentation source when clearly needed |
| Span attributes | http.request.method, tenant.id, order.type | Can change per operation | Route traces by request or business context |
| Log record attributes | tenant.id, event.category, severity | Can change per log | Route logs by tenant or event category |
| Metric data point attributes | region, operation, result | Dimensions on individual data points | Route metrics by dimension when the connector/version supports that context |

Names such as **service.name**, **service.instance.id**, **cloud.region**, and **deployment.environment.name** are common Resource attributes in semantic conventions. **tenant.id** is typically an organization-specific attribute; its key name, data type, and assignment source must be standardized.

Do not place tenant.id on Resource if a single JVM handles requests for multiple tenants. Resource is shared across the process's telemetry; doing so can accidentally attach tenant A to spans/logs belonging to tenant B. Place tenant on the corresponding span or log record instead, or isolate workloads per tenant before using Resource-level routing.

## Routing connector and OTTL

The routing connector uses a table of conditions. Each condition is an OTTL statement; when the condition evaluates to true, the connector sends data to the declared pipelines. A default pipeline can be configured to handle records that match no condition.

Example routing traces by Resource service.name and cloud.region:

~~~yaml
connectors:
  routing/traces:
    table:
      - statement: route() where resource.attributes["service.name"] == "orders-service"
        pipelines: [traces/orders]
      - statement: route() where resource.attributes["cloud.region"] == "ap-southeast-1"
        pipelines: [traces/apac]
    default_pipelines: [traces/default]

processors:
  batch:

exporters:
  otlp/orders:
    endpoint: orders-traces:4317
    tls:
      insecure: true
  otlp/apac:
    endpoint: apac-traces:4317
    tls:
      insecure: true
  otlp/default:
    endpoint: shared-traces:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      exporters: [routing/traces]

    traces/orders:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/orders]

    traces/apac:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/apac]

    traces/default:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/default]
~~~

This is a structural example; replace endpoints and TLS settings for your environment. The routing connector is declared under connectors, used as an exporter in the input pipeline, and used as a receiver in the destination pipelines. Pipeline names must match the names listed in pipelines inside the routing table exactly.

route() is the OTTL function marking a routing condition. resource.attributes[...] reads a Resource attribute, while attributes[...] in a span or log context reads an attribute from the respective record. Choose the right signal context; do not copy an attributes expression from traces to metrics without verifying which OTTL context your connector version supports.

If no condition matches and default_pipelines is not declared, data may have no destination pipeline. For production telemetry, explicitly define a default route or an observable rejection policy so records are not silently dropped.

## Routing by Resource attributes

Resource is suited for stable workload attributes. Examples:

- service.name to send critical services to a dedicated trace backend.
- deployment.environment.name to separate production and non-production data.
- cloud.region or cluster identity to choose nearby storage regions or satisfy residency requirements.
- service.namespace to separate domains or business units.

Example routing production and staging traces:

~~~yaml
connectors:
  routing/environment:
    table:
      - statement: route() where resource.attributes["deployment.environment.name"] == "production"
        pipelines: [traces/production]
      - statement: route() where resource.attributes["deployment.environment.name"] == "staging"
        pipelines: [traces/staging]
    default_pipelines: [traces/other]
~~~

Resource attributes can come from the Java Agent/SDK, resource detectors, or Collector processors. If the application does not supply deployment.environment.name, it can be added via Resource configuration or a processor before routing. Routing conditions must run after that enrichment step.

Do not use service.name to represent a tenant if a service serves multiple tenants. service.name describes the logical service, whereas tenant is request or data context.

## Routing by span or log attributes

Record-level attributes are suited for data that varies per request, such as tenant.id, event.category, order.type, or data.classification. When routing on these attributes, each record can be routed to its appropriate pipeline even if the same JVM emits multiple groups of data.

Example routing traces by tenant:

~~~yaml
connectors:
  routing/tenant-traces:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [traces/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [traces/tenant_b]
    default_pipelines: [traces/shared]
~~~

Here attributes refers to span attributes in the trace routing context. If tenant is only present on log records, create a separate routing connector for logs and use an expression in the log context:

~~~yaml
connectors:
  routing/tenant-logs:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [logs/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [logs/tenant_b]
    default_pipelines: [logs/shared]
~~~

Do not assume an attribute on a span automatically appears on a log record. For logs and traces to be routed identically, ensure both signals carry the same tenant identity at the appropriate level. Trace correlation via Trace ID/Span ID does not automatically copy all span attributes onto logs.

## Routing by tenant

In a multi-tenant system, a tenant may be a customer, an enterprise account, an internal team, or a unit sharing the platform. Tenant-based routing can serve to:

- Separate backends or data streams according to storage contracts.
- Separate storage locations by region or residency requirements.
- Apply different retention periods and access controls.
- Isolate customer data in the observability environment.
- Direct a pilot tenant group to a canary backend.

Before routing, establish a trusted source of tenant identity:

1. Authenticate the request or message at the gateway/service.
2. Map the principal or credential to a tenant ID from a trusted source.
3. Normalize the tenant ID into a standardized format.
4. Attach the tenant ID to the span/log record, or to Resource if the workload is truly tenant-isolated.
5. Have the Collector check the existing attribute before routing.

Never blindly trust an arbitrary client-supplied X-Tenant-ID header. Clients can spoof headers to divert data into another tenant's pipeline or backend. The gateway must verify identity and overwrite/strip untrusted headers before creating the attribute used for routing.

Example attribute conventions:

| Attribute | Recommended source | Purpose |
|---|---|---|
| tenant.id | Identity/authentication layer | Routing and querying by tenant |
| tenant.region | Trusted tenant registry or configuration | Selecting processing/storage region |
| data.classification | Business policy or gateway | Selecting a pipeline with matching data policy |
| service.name | Resource SDK/Agent or deployment config | Identifying the telemetry-emitting service |

Do not write personally identifiable information or secrets into tenant attributes. Use internal non-sensitive identifiers and grant access only to the appropriate operations teams.

## Preparing attributes before routing

Routing conditions only evaluate data present at the moment the connector receives the record. If an attribute has not been created yet or uses inconsistent naming, the route will not match.

Preparation steps:

- Identify the attribute source: Java SDK, Java Agent, Spring Observation, gateway, or Collector processor.
- Choose Resource level or record level based on scope.
- Standardize keys and values; avoid having TenantID, tenantId, and tenant.id coexist.
- Convert data types to a consistent format, typically string for tenant IDs.
- Use a transform/resource processor before routing if attributes need to be added or renamed.
- Inspect records at the Collector before enabling production routes.

For example, if a Java service sets tenant.id on spans, the traces pipeline can route on span attributes. If the Collector only receives tenant.id in Resource, the condition must read resource.attributes["tenant.id"]. These two paths are not equivalent.

Do not extract attributes from raw payloads or unauthenticated headers just to satisfy routing conditions. Routing metadata is part of the security boundary and requires the same level of control as authorization.

## Routing for metrics

Metrics can be routed by Resource attributes such as service, cluster, environment, or region. For dimensions at the data point level, verify the routing connector and OTTL metric context in your exact Collector version. Metric data point attributes differ from span attributes; access paths and aggregation handling may differ.

When routing metrics, consider:

- Route by Resource to separate emitting sources or environments.
- Route by stable dimensions such as region or business unit if the connector supports that context.
- Avoid creating a dedicated pipeline per high-cardinality value.
- Check histograms, temporality, exemplars, and Resource attributes after pipeline routing.
- Do not unintentionally route the same metric stream to the same backend via multiple branches.

If the goal is merely adding a tenant dimension for querying, you can share a common metrics backend and use controlled labels/attributes rather than creating a dedicated pipeline/exporter per tenant. Splitting pipelines must be weighed against time series count, cost, and isolation policies.

## Default routes and missing attributes

A production routing table should define clear behavior for all cases:

- Attribute exists and matches a route.
- Attribute does not exist.
- Attribute is empty or malformed.
- Value is not in the allowed list.
- Multiple conditions match simultaneously.

default_pipelines is where records go when they match no specific condition. The default can be a shared pipeline, a quarantine pipeline for investigation, or a rejection pipeline per policy. Unidentified tenant data should not be routed into a specific tenant's pipeline.

If multiple conditions can match simultaneously, make conditions mutually exclusive or configure matching behavior per your connector version. Read the match_once documentation and semantics for the deployed routing connector; do not assume table order always creates fan-out as desired.

When tenant ID is mandatory, consider routing records missing an ID to a quarantine pipeline and emitting an alert metric/log. Avoid letting missing tenant IDs silently fall into a default backend with broad access.

## Dedicated pipelines per tenant or data group

Dedicated pipelines for a few large tenants or data groups with distinct requirements can clarify retention, credentials, and access controls:

~~~yaml
connectors:
  routing/tenant:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [logs/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [logs/tenant_b]
    default_pipelines: [logs/quarantine]

processors:
  batch:

exporters:
  otlphttp/tenant_a:
    endpoint: https://tenant-a-logs.example.net
  otlphttp/tenant_b:
    endpoint: https://tenant-b-logs.example.net
  otlphttp/quarantine:
    endpoint: https://quarantine-logs.example.net

service:
  pipelines:
    logs/in:
      receivers: [otlp]
      exporters: [routing/tenant]
    logs/tenant_a:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/tenant_a]
    logs/tenant_b:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/tenant_b]
    logs/quarantine:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/quarantine]
~~~

This example illustrates routing logs by record attribute. You must add TLS, authentication, retry/queue settings, and verify component availability in your Collector distribution. Do not use a quarantine endpoint to store sensitive data if its access policy is inappropriate.

Routing tables are static configurations. They route to declared pipelines; they do not dynamically generate new pipelines when a new tenant arrives. With thousands or millions of tenants, you should not create a separate pipeline/exporter for each tenant. Instead, use a small set of stable routing groups such as region, tier, or classification, keep tenant ID as an attribute in a multi-tenant backend, or use a tenant-aware gateway designed for that scale.

## How does routing differ from fan-out?

Routing and fan-out serve different purposes:

| Mechanism | Behavior | Purpose |
|---|---|---|
| Routing | Selects pipelines based on conditions | Directs data streams to the right destination |
| Fan-out | Sends the same data to multiple exporters | Backup, migration, or multiple consuming systems |

A route can be configured to target multiple pipelines depending on connector/version and need, but routing should not be used to implicitly create duplicates. If copies are required, document the reason, control what data is sent to each destination, and account for ingest/retention costs.

## Security and data isolation

Tenant-based routing does not automatically create a security boundary. Ensure:

- Tenant identity is authenticated and not arbitrarily controlled by clients.
- Destination pipelines use endpoints and credentials matching the tenant or trust zone.
- Tenant A data is never sent to an exporter authorized to read tenant B data.
- Default routes do not leak unidentified data into a shared backend with broad access.
- Sensitive attributes are filtered/redacted before export.
- The Collector does not expose receivers to untrusted networks without authentication and network policies.
- Backend access permissions are tested using actual principals from each operations group.

When a single Collector processes multiple tenants, routing misconfigurations can cause cross-tenant data leaks. Treat routing config as security-critical configuration, review changes, and test negative cases before rollout.

## Testing routing

Create a test dataset with varying Resource and record attributes:

| Record | Resource attributes | Record attributes | Expected outcome |
|---|---|---|---|
| Trace A | service.name=orders-service | tenant.id=tenant-a | Orders or tenant A pipeline per chosen rule |
| Trace B | cloud.region=ap-southeast-1 | tenant.id=tenant-b | APAC pipeline if Resource rule takes precedence |
| Log A | service.name=orders-service | tenant.id=tenant-a | Tenant A logs pipeline |
| Log missing tenant | service.name=unknown | Missing tenant.id | Default/quarantine pipeline |
| Record invalid tenant | service.name=unknown | tenant.id not in table | Default/quarantine pipeline |

Testing steps:

1. Validate the configuration using the exact Collector binary/version.
2. Use a debug exporter or dedicated test backend for each destination pipeline.
3. Send records with matching and non-matching Resource attributes.
4. Send records with matching, missing, and invalid span/log attributes.
5. Verify the right pipeline receives the record and other pipelines do not receive it unintentionally.
6. Verify Resource, Trace ID, Span ID, and tenant attributes remain intact after routing.
7. Test spoofed or unauthenticated attributes at ingress.
8. Test metric routing if using OTTL metric context.
9. Check queues, exporter errors, dropped data, and behavior when a destination backend fails.

Do not rely solely on "export succeeded" logs. Query each destination backend and confirm marker records appear in the right place and count.

## Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Records always go to default | Missing attribute, wrong key, or wrong Resource/record level | Inspect records at the Collector before routing |
| Traces route correctly but logs route wrong | Tenant attribute exists only on spans, not LogRecords | Check log context and logging bridge |
| All tenants go to one pipeline | Tenant set on shared process Resource or rule reads wrong context | Resolve tenant per request and move to record attribute |
| Destination pipeline receives no data | Wrong pipeline ID or connector not wired to receiver/exporter | Check connectors and service.pipelines |
| Collector fails to start | Routing connector/component missing in distribution or invalid OTTL | Check component list and validate for your version |
| One record reaches multiple backends | Multiple rules match or route targets multiple pipelines | Check matching semantics and target pipelines |
| Records missing tenant sent to wrong destination | Unsafe default pipeline | Switch to quarantine or rejection policy |
| Metric routing rules do not match | Wrong OTTL metric context or attribute is on data point | Check context and connector version |
| New tenant is not routed | Routing table is static without a rule for it | Update route table or use multi-tenant backend model |
| Cross-tenant data | Untrusted identity or wrong rule/default | Test negative cases, auth, and exporter permissions |

## Implementation checklist

- Choose a routing connector available in your Collector distribution and version.
- Determine whether to route by Resource, instrumentation scope, or record attributes.
- Standardize keys/values and ensure attributes exist before routing.
- Place tenant ID at the record level if a service handles multiple tenants in one process.
- Only use Resource-level tenant when workloads are truly isolated by tenant.
- Authenticate tenant identity at the gateway/service; never trust client-supplied headers.
- Write OTTL statements in the correct context for traces, logs, or metrics.
- Explicitly declare destination pipelines and a default pipeline.
- Route missing/invalid tenant records to quarantine or a safe policy.
- Do not create static per-tenant pipelines when tenant count is large.
- Separate exporters/credentials by trust boundary and enforce TLS.
- Test matching routes, non-matching routes, missing attributes, and spoofed values.
- Monitor exporter errors, queues, dropped data, and backend ingestion.
- Review routing changes as security changes before rollout.

Routing by Resource suits services, instances, environments, and deployment regions; routing by record attributes suits operations or tenants that vary per request. The routing connector uses OTTL to direct telemetry to declared pipelines, while the default route handles unmatched data. By authenticating tenant identity, selecting the right attribute level, controlling matching, and testing failure cases, the Collector can route traces, metrics, and logs to the right backends while preserving traceability and data isolation.
