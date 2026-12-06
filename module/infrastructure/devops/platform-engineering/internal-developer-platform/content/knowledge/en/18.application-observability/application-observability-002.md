# Correlating Observability Signals with Service, Owner, and Environment

An Internal Developer Platform (IDP) scaffolds the `billing-api` service from a standard template, deploys it to `staging`, and automatically enables logs, metrics, and distributed traces. The development team opens the dashboard to inspect rising latency, only to uncover a problem: both `dev` and `production` instances of `billing-api` appear on the same chart; alerts do not know which team to notify; logs only carry ephemeral pod names, while the service catalog stores ownership under a different identifier. Observability data **exists**, yet it is not properly tied to **service, owner, and environment**.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, the IDP is designed as **an internal product** enabling developers to create services, provision resources, and deploy via **golden paths**. The service catalog tracks services, owners, and resources; templates provide default configurations; self-service APIs and policies govern actions; and the observability layer must help users **find the right signals belonging to the right service in the right context**. Therefore, this lesson in the **Application Observability** chapter focuses on a correlation contract: **runtime-emitted telemetry → managed service identity → deployment environment → accountable owner → dashboards, alerts, triage, and cost**.

The schemas, commands, internal labels, and addresses in this lesson are **design illustrations**. They must be adapted to your actual OpenTelemetry stack, Kubernetes setup, backends, and catalog rather than treated as ready-to-deploy configurations.

## 1. The Core Problem: Telemetry Without Context Is Hard to Act On

Logs show what events occurred; metrics show scale and trends; traces show the path and latency of a request. Yet when signals lack a unified identity, operators cannot reliably answer:

- **Which service is affected?** Is it `billing-api` or a similarly named background worker?
- **Which environment?** Is production failing, or just a pull request preview environment?
- **Who owns remediation?** The Platform Team, Payments Team, or a team that recently took over the service?
- **What is the user impact?** Which workload, namespace, or cluster is experiencing latency, errors, and saturation?
- **How do we open related data?** Can you jump from the service catalog straight to the service's dashboards, logs, and traces?
- **Can the metadata be trusted?** Is the owner in logs sourced from the catalog, or self-reported by the app where it could be spoofed?
- **What happens after ownership changes?** How should historical data be interpreted?

| Without Correlation | With Contract-Driven Correlation |
|---|---|
| Charts merge `dev` and `production` | Queries filter to the exact environment and service |
| Logs only record pod name, lost on pod replacement | Logs carry durable service identity and workload context |
| Tracing backend shows `unknown_service` | Traces have accurate `service.name`/namespace from the golden path |
| Alerts go to a shared channel with unclear on-call | Alerts resolve to the current owner/on-call |
| Service rename causes dashboards to vanish | Stable catalog ID with rename/alias transition process |
| Someone can read another tenant's logs | Backend enforces tenant/object authz instead of trusting self-declared labels |
| Cannot attribute ingest costs | Telemetry maps to trusted service/team sources or joins via catalog |

**Principle:** the service catalog manages **who owns and operates** a service; telemetry describes **what happened**; the correlation contract bridges both without treating self-reported log/metric attributes as proof of authorization.

## 2. Choosing a Canonical Service Identity

Display names are helpful but mutable: `billing-api` might be renamed to `invoice-api`, or the same name may appear in two namespaces. Therefore, distinguish **immutable identity** from **human-readable technical names**.

| Attribute | Example | Purpose |
|---|---|---|
| `catalogEntityId` | `svc_02ac9` | Stable catalog service ID; does not rely purely on name |
| `service.name` | `billing-api` | Display/technical name used in OTel resources and queries |
| `service.namespace` | `payments` | Logical namespace grouping to reduce naming collisions |
| `deployment.environment.name` | `staging` | Environment emitting the telemetry |
| `service.version` | `2.4.1` | Correlate releases with quality changes |
| `clusterId` / `cluster.name` | `cluster-east-2` | Distinguish clusters/regions when needed |
| `tenantId` / `organizationId` | `org-retail-01` | Governance boundary and multi-tenant authorization |
| `ownerTeamId` | `team-payments` | Accountable team; authoritative source lives in catalog/directory |
| `workloadId` | `deployment/billing-api` | Distinguish deployment, worker, or CronJob within a service |

The fields `catalogEntityId`, `ownerTeamId`, and `tenantId` are **illustrative internal business attributes**. If placed in OpenTelemetry, define non-conflicting custom names (e.g., `internal.catalog.entity.id`) and publish the schema. Do not present them as standard OpenTelemetry semantic conventions.

### 2.1. Why Not Use `service.name` as the Sole Key?

You might have `payments/billing-api` in both `staging` and `production`, or multiple teams naming a component `worker`. An observability key must be scoped, for instance:

~~~text
tenantId + catalogEntityId + environmentId + deploymentId
                    |
                    +-> Resource/OTel attributes
                    +-> backend query scope
                    +-> service catalog links
                    +-> owner/on-call resolution
~~~

A **stable catalog ID** bridges renames and multiple deployments; **environment** and **deployment/cluster** distinguish where signals originate. Depending on the platform, `service.namespace + service.name + environment` can serve as a search key, while catalog ID and tenant scope remain necessary to eliminate ambiguity and protect access.

Do not concatenate all attributes into a single string like `production-payments-billing-api-v2-pod123` and call it `service.name`. Names that change per pod or version fragment dashboards and obscure history.

### 2.2. Services, Components, and Deployments Differ

One catalog entity `billing-api` may comprise an HTTP API and a background worker. Two reasonable models exist:

1. **One logical service with a component attribute**: fits when API and worker share lifecycle/SLOs/ownership, while offering a component filter.
2. **Two separate telemetry services linked to one system/catalog parent**: fits when API and worker have distinct operations, scaling, and on-call rotations.

There is no universal choice for every organization; **the relationship must be explicitly defined**. If both workloads use `service.name=billing-api` with incompatible metrics, dashboards may aggregate incorrectly. If split into `billing-api` and `billing-worker`, the catalog must track which product/service system owns both.

## 3. The Service Catalog Is the Governance Source, Not a Log Replica

The catalog should store enough information to answer: “Which team owns this service, where is it running, and who should be contacted when something breaks?”

An illustrative record:

~~~yaml
# Example internal catalog data, not a specific product's schema.
entity:
  id: svc_02ac9
  kind: service
  name: billing-api
  namespace: payments
  system: revenue
  lifecycle: production
  ownerTeamId: team-payments
  onCallPolicyRef: oncall://teams/payments-primary
  sourceRepoRef: repo://payments/billing-api
  runtimeProfiles:
    - type: http-api
      environment: staging
      clusterId: cluster-east-2
      workloadRef: k8s://payments-staging/deployment/billing-api
    - type: http-api
      environment: production
      clusterId: cluster-east-1
      workloadRef: k8s://payments-prod/deployment/billing-api
  observability:
    telemetryProfile: http-service-v2
    dashboardRef: dashboard://svc_02ac9
    logSearchRef: logs://svc_02ac9
    traceSearchRef: traces://svc_02ac9
~~~

These `Ref` strings are illustrative logical references. A dashboard link generated from the catalog **is not proof that the viewer is authorized to read the data**. The observability backend must still enforce access permissions by team, tenant, environment, and sensitivity.

### 3.1. Catalog Relationships Should Be Explicit

| Relationship | Example | Value |
|---|---|---|
| `ownedBy` | `svc_02ac9 → team-payments` | Alert routing and governance permissions |
| `runsIn` | `svc_02ac9 → staging/production` | Generate environment-specific views |
| `deployedAs` | Service → Deployment/StatefulSet/CronJob | Connect runtime workloads to the service |
| `dependsOn` | `billing-api → PostgreSQL/queue` | Dependency investigation and blast radius |
| `providesApi` / `consumesApi` | Service → other API | Trace dependencies |
| `hasTelemetryProfile` | `svc_02ac9 → http-service-v2` | Verify application of defaults |
| `hasRunbook` | Service → incident guide | On-call knows which actions to take |

If the catalog supports multiple owners (business, operational, security), clarify **each owner's role**. The budget approver is not automatically the person on-call for production latency.

## 4. What Metadata Must Be Present in Logs, Metrics, and Traces?

OpenTelemetry attaches **resource attributes** to the entity emitting telemetry. A useful baseline for most services includes:

| OTel or Custom Attribute | Recommended Source | Characteristics |
|---|---|---|
| `service.name` | Template/deployment verified against catalog | Consistent service name |
| `service.namespace` | Catalog/tenant namespace | Logical grouping |
| `service.version` | Verified build/release metadata | Supports deployment comparisons |
| `deployment.environment.name` | Platform-issued deployment target | Separates staging/production |
| `k8s.namespace.name` | Trusted Kubernetes metadata | Runtime context |
| `k8s.deployment.name` / `k8s.pod.name` | Attached by Collector/agent from cluster | Workload-level drill-down |
| `internal.catalog.entity.id` | Platform-issued catalog ID | Durable metadata join |
| `internal.platform.tenant.id` | Authenticated boundary | Authz/routing; never trust client claims |
| `internal.platform.component` | Workload registry | Distinguish API/worker |
| `internal.platform.owner.team.id` | Catalog resolution (when needed) | Display/routing; can change over time |

**This list does not require copying every attribute into every metric label.** Metadata in resources, log bodies, span attributes, and metric labels carry different uses and costs. Backends may translate OTel attribute names into other label formats; verify your exporter/storage mappings.

### 4.1. Trusted Fields vs. Application-Provided Fields

- **More trustworthy for governance decisions:** gateway/identity-issued tenant IDs, deployment-pipeline-attested catalog IDs, orchestrator-known namespaces/clusters, controlled catalog ownership.
- **Informational reference data:** service names or owners self-reported by apps in OTLP, developer-editable annotations/labels, HTTP baggage received from the Internet.

Do not use `owner.team=payments` sent inside telemetry as justification to **grant log read permissions** to a user. Relying on self-reported labels for security decisions lets a misconfigured or compromised app push data to another tenant.

### 4.2. Environment Mapping Must Be Consistent

Many organizations have `dev`, `staging`, `production`, preview, and sandbox environments. Maintain a **managed list of environment IDs** rather than letting teams send `prod`, `production`, or `prd` arbitrarily.

Example mapping:

~~~yaml
environments:
  - id: dev
    displayName: Development
    tier: non-production
  - id: staging
    displayName: Staging
    tier: non-production
  - id: production
    displayName: Production
    tier: production
  - id: preview
    displayName: Preview
    tier: ephemeral
~~~

If previews must distinguish individual pull requests, keep `environment=preview` as **an environment tier**, while keeping `previewInstanceId` or `deploymentId` as a separate attribute. Do not turn every preview ID into a new environment value if it breaks queries, costs, or cardinality.

## 5. Correlation Flow: From Service Catalog Through Runtime to Observability

~~~mermaid
flowchart TD
    A["Service catalog: ID, owner, environment policy"] --> B["Golden-path template + deployment pipeline"]
    B --> C["Inject verified resource attributes"]
    C --> D["Application emits logs / metrics / traces"]
    D --> E["Node agent / OpenTelemetry Collector"]
    E --> F["Normalize and enrich workload metadata"]
    F --> G["Logs / metrics / traces backends"]
    A --> H["Owner/on-call resolver and access policy"]
    G --> I["Catalog observability links / dashboards"]
    H --> I
    G --> J["Alerts with stable service identity"]
    H --> K["Route alert to current owner/on-call"]
    J --> K
    L["Reconciliation job"] --> A
    L --> G
    L --> F
~~~

An operational solution needs at least three planes:

1. **Control plane:** catalog, IAM, service registry, deployment records, ownership/on-call, and telemetry profiles.
2. **Data plane:** application logs/metrics/traces, agents, Collectors, exporters, and backends.
3. **Query/operation plane:** dashboards, search, SLOs, alert routing, runbooks, and metadata quality checks.

**Do not put the catalog API in the hot path of individual application requests** just to look up owners. Mapping should be delivered via deployment metadata, TTL-bounded caches, or resilient ingest/query enrichment. If the catalog is temporarily unavailable, services must still emit telemetry using their assigned identity; owner/alert attachment can retry or raise missing-metadata warnings.

### 5.1. A Reasonable Self-Service Architecture

When a user creates a service from a template:

1. The API creates `catalogEntityId`, determines `ownerTeamId`, and assigns namespace.
2. The template receives the assigned service identity; the repo includes default instrumentation/bootstrap.
3. The build pipeline attaches `service.version`; the deploy pipeline attaches environment and runtime mapping.
4. Workloads receive valid OTel config; agents/Collectors extract Kubernetes metadata and forward telemetry.
5. Backends support filtering by `catalogEntityId` or standardized composite keys.
6. The Portal reads owners/links from the catalog and generates dashboards scoped to service/environment.
7. Alerts carry a **stable service identity** so the resolver routes to the active on-call.
8. A reconciler detects mismatches between catalog, deployments, and actual telemetry.

The hardest part is **ensuring metadata at every step shares a single source of authority**, not adding an owner column to a dashboard.

## 6. Generating Configuration via Golden Paths and Deployment

Templates can inject environment variables for the OTel SDK/agent. Example for a service verified by the catalog and pipeline:

~~~yaml
# Illustrative Kubernetes Deployment snippet; not a complete manifest.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    env:
      - name: OTEL_SERVICE_NAME
        value: "billing-api"
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: "service.namespace=payments,service.version=2.4.1,deployment.environment.name=staging,internal.catalog.entity.id=svc_02ac9,internal.platform.component=http-api"
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: "http/protobuf"
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: "http://127.0.0.1:4318"
      - name: OTEL_TRACES_EXPORTER
        value: "otlp"
      - name: OTEL_METRICS_EXPORTER
        value: "otlp"
~~~

`127.0.0.1:4318` is only valid when there is a **Collector sidecar in the same pod** or an equivalent local endpoint. If the runtime uses a cluster Collector service, configure the proper endpoint and authentication/routing. OTel variable names and SDK parsing depend on the pinned language/version; templates must include integration tests.

**Never place secrets or access tokens in `OTEL_RESOURCE_ATTRIBUTES`.** Never put `ownerTeamId` into an arbitrary environment variable and treat it as proof of authorization; if used for display, validate against the current catalog source.

### 6.1. Admission/Deployment Guardrails

Pipelines should verify:

- The Catalog ID exists, belongs to the right tenant/service, and the deployer has permission.
- The deployment environment is selected from the valid catalog list, never accepting `production` from an arbitrary client variable.
- Service name and namespace follow conventions and do not collide with registered services.
- Image/release versions tie back to a commit or artifact.
- The telemetry profile matches the workload type (HTTP, worker, batch, cron).
- Pod labels/annotations used for enrichment are **policy-controlled**, preventing workloads from spoofing another team's identity.
- All envs/namespaces have a secure path to the telemetry Collector without exposing backend tokens.

Preflight checks catch errors early; admission/deployment controllers and backends must still enforce guardrails.

## 7. Enriching Metadata with Kubernetes and the OpenTelemetry Collector

Applications do not necessarily know `k8s.pod.name`, node ID, or workload owner. Collectors/agents can attach this metadata from trusted orchestration sources.

Abbreviated configuration example using the `k8sattributes` processor and OTLP receiver:

~~~yaml
# Conceptual example for an OpenTelemetry Collector distribution with k8sattributes.
# Requires Kubernetes RBAC, version compatibility, network policies, and exporter auth.
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"
      http:
        endpoint: "0.0.0.0:4318"

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.deployment.name
        - k8s.node.name
  batch:
    timeout: 5s

exporters:
  otlp/central:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
~~~

This **is not a complete production configuration**: a Collector listening on `0.0.0.0` must be protected by network policies and appropriate authentication; `k8sattributes` RBAC requires scoped read permissions for pods/namespaces/metadata; the exporter needs a CA and gateway authentication. If the Collector receives data through a proxy/gateway, source-IP pod association may be inaccurate—design and test a reliable **pod association** strategy matching your deployment topology.

`k8sattributes` adds Kubernetes metadata; it **does not automatically know business ownership in the service catalog**. Ownership should be resolved at the governance layer or joined during queries/alert routing. If catalog metadata must be copied into telemetry, use mappings from a trusted source rather than arbitrarily reading pod labels as authoritative owners.

### 7.1. Stdout Logs Do Not Automatically Appear in OTLP Logs

A service writing JSON to `stdout/stderr` needs a **node log agent or container log receiver**. The `logs` pipeline in the example only receives OTLP logs; it **does not automatically tail stdout**. If an app sends OTLP logs directly while a node agent also collects stdout, prevent duplicate ingestion.

### 7.2. Precedence Rules When Metadata Conflicts

Suppose an application emits `service.name=payment-api`, while deployment mapping indicates catalog `svc_02ac9=billing-api`.

A safe strategy is:

1. Retain the **raw reported value** in a controlled diagnostic area if needed for investigation.
2. Attach the **verified service identity** from admission/deployment sources for indexing/authorization.
3. Emit a `TELEMETRY_IDENTITY_MISMATCH` event and alert the template/deployment owner.
4. Do not mix data into `payment-api` just because the application sent that label.
5. Avoid automatically dropping all telemetry if you can **quarantine/route under the trusted identity**, while preventing cross-tenant data leakage.

Exact mechanics depend on the backend model, but **the trust hierarchy** must be published and tested. No single OTel processor solves the entire identity and authorization problem on its own.

## 8. Correlating Logs: From an Event to Owner and Environment

An enriched structured log might look like:

~~~json
{
  "timestamp": "2026-12-01T09:25:30.100Z",
  "severity": "ERROR",
  "message": "database_query_timed_out",
  "error": {
    "code": "DB_TIMEOUT",
    "type": "TimeoutError"
  },
  "resource": {
    "service.name": "billing-api",
    "service.namespace": "payments",
    "deployment.environment.name": "staging",
    "service.version": "2.4.1",
    "internal.catalog.entity.id": "svc_02ac9",
    "k8s.namespace.name": "payments-staging",
    "k8s.pod.name": "billing-api-7d9f-abc"
  },
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "span_id": "e44f1dc403a1b2d3"
}
~~~

This schema illustrates **data normalized by the backend/Collector**; native OpenTelemetry log records do not necessarily have a JSON `resource` object in this exact shape.

### 8.1. Queries That Must Be Supported

A user opens the service catalog and selects `billing-api` and `staging`. Log search should filter at least by:

~~~text
tenant = org-retail-01          # if the backend uses an explicit tenant scope
catalog.entity.id = svc_02ac9
deployment.environment.name = staging
timestamp in [start, end]
severity >= WARN
~~~

The field names and query syntax are **conceptual**, not tied to a specific log backend. The critical step is **server-verified** scoping by tenant/object, not merely a URL with easily modified query parameters.

### 8.2. Trace Correlation Without Leaking Sensitive Data

- Add `trace_id`/`span_id` to logs when an active context exists to jump to the corresponding trace.
- Do not add `userId` or `fullRequestBody` just to make logs “easier to search”; create safe error codes and correlation IDs instead.
- Do not use `trace_id` as a metric label.
- External Internet clients can send arbitrary `traceparent` headers; trace headers **do not grant permission** to view logs/traces.
- Debug logs and detailed traces must have separate retention, redaction, and access controls.

When a log lacks a trace ID (e.g., startup tasks), it must still carry service/environment; never treat such logs as “ownerless.”

## 9. Correlating Metrics: Querying the Right Service Without Cardinality Explosions

Metrics are typically queried in aggregate. For reliable dashboards, standardize service identity and environment in resources/labels with clear cardinality rules.

| Label or Attribute | Use as Default Dimension? | Reason |
|---|---|---|
| `service.name`, `service.namespace` | Yes | Group by service |
| `deployment.environment.name` | Yes | Separate staging/production |
| `http.request.method`, route template, status class | Yes, via allowlist | Compare traffic/errors/latency |
| `internal.catalog.entity.id` | Optionally, if backend/cost allows | Tie to stable catalog identity |
| `ownerTeamId` | Consider joining at query/alert time | Owners change; labels duplicate or cause churn |
| `service.version` | Selectively | Rollout analysis; increases series per release |
| `pod.name` / pod UID | Only on workload-level dashboards where needed | Pod churn and cardinality |
| `requestId` / `traceId` / `userId` | **No** as default metric labels | High cardinality and data exposure risk |
| Full URL, raw SQL, raw error message | **No** | Unbounded values and often sensitive |

### 9.1. Example Queries for a Service Dashboard

After an exporter maps OpenTelemetry HTTP duration histograms to a Prometheus-compatible schema, you might have an illustrative series `http_server_request_duration_seconds_bucket` with labels `service_name` and `deployment_environment_name`. Actual names **depend on semantic conventions, exporters, and backends**, and are not guaranteed to exist identically across clusters.

Example 5-minute p95 query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, deployment_environment_name) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="billing-api",
      deployment_environment_name="staging"
    }[5m])
  )
)
~~~

Example request rate query:

~~~promql
sum(
  rate(http_server_request_duration_seconds_count{
    service_name="billing-api",
    deployment_environment_name="staging"
  }[5m])
)
~~~

These expressions assume classic histograms with `_bucket` and `_count` under the chosen schema. If the backend uses native histograms or different names/labels, adjust queries accordingly. In particular, a service name is not unique across tenants/namespaces: in real systems, **queries must include backend-verified scope**, such as catalog entity ID/tenant or another trusted selector.

### 9.2. Querying the Current Owner vs. Owner at Event Time

Two different questions:

- “**Who is responsible for handling this alert right now?**” → use the **current** owner/on-call from the catalog.
- “**Which team owned the service when last month's incident happened?**” → requires ownership history over time, not just the current owner.

Putting `ownerTeamId` into metrics splits metric series across old and new teams when ownership changes. That may suit certain historical reports, but disrupts continuous service dashboards. A cleaner approach keeps **stable `catalogEntityId`** on metrics and **joins with owner history** in queries, alerts, or cost analytics as needed.

## 10. Correlating Distributed Traces and Dependency Graphs

Distributed tracing introduces another challenge: a request traverses **multiple services and environments**. Each span must reflect the actual entity creating it; never copy the entry service's `service.name` onto all downstream spans.

~~~mermaid
flowchart LR
    A["billing-api / staging"] --> B["auth-service / staging"]
    A --> C["PostgreSQL / staging"]
    A --> D["billing-worker / staging"]
    D --> E["notification-api / staging"]
~~~

Each service/worker carries **its own** `service.name`, namespace, and deployment environment; the trace ID links the operations. The catalog dependency graph can be augmented with topology observed from traces, but a dependency observed in traffic **does not automatically prove ownership or a formal contract**.

### 10.1. Async Traces and Stable Identity

When an HTTP request enqueues a job that a worker processes minutes later:

~~~text
trace A (request handling)
  requestId = req_02ac9
  billing-api server span
  queue producer span
          |
          v message + trusted context
trace B (worker execution)
  span link / propagated context
  billing-worker consumer span
  database/client spans
~~~

There is no need to hold a root span open for hours. Link the new trace using **span links** or library/queue propagation, accompanied by `requestId`/`jobId` in logs and audits to trace back after older traces expire.

**Trace context is not authorization context.** Downstream services must not use client-sent baggage or `traceparent` to choose tenant, owner, or access rights.

### 10.2. From Trace to Catalog

When a user opens a trace:

1. Which service/resource owns each span?
2. Which services belong to the viewer's tenant and environment?
3. Who is the current owner for the slow service?
4. Were there recent deployments or config changes around the problem window?
5. Can the user open the catalog/runbook page from the span under proper permissions?

For traces spanning multiple tenants, a user **does not automatically have permission to read all spans**. The backend must enforce cross-tenant visibility policies via redaction/partial traces or access denial; sharing a trace ID is never permission to share data.

## 11. Ownership Transfers, Service Renames, and Environment Changes

Metadata has a lifecycle. Treating owner and name as permanent attributes quickly breaks dashboards and alerts as the organization evolves.

### 11.1. Ownership Transfer: Preserve History, Route to Current Owner

Example:

~~~text
2026-11-01 to 2026-11-30:
    svc_02ac9 ownedBy team-payments

From 2026-12-01:
    svc_02ac9 ownedBy team-revenue-platform
~~~

Keep `catalogEntityId=svc_02ac9` across the handoff. Alert resolution on Dec 1 uses the **current owner/on-call**; an incident report for Nov 20 queries `ownedBy` history to see who was responsible then.

Do not rewrite all old logs/traces to the new team; doing so corrupts historical audits. If the backend stores an owner snapshot as a telemetry attribute, distinguish `ownerAtEventTime` from `currentOwner` in views, and never use historical snapshots to grant current access permissions.

### 11.2. Service Renames

If `billing-api` is renamed to `invoice-api`:

- Keep the Catalog ID intact, recording the new name and alias if policy allows.
- New releases emit `service.name=invoice-api`; older data retains `billing-api`.
- Dashboards keyed by **catalog ID** can continue querying both names via mapping/aliases.
- Alerts/SLOs and runbook lookups require controlled migration so they do not suddenly drop to `No Data`.
- Never assign the same alias to two unrelated services simultaneously.

Backends without native catalog ID support can use versioned mappings and multi-name query selectors; test carefully to avoid merging telemetry from other services.

### 11.3. Moving Workloads Between Clusters/Namespaces

When an app moves from `cluster-east-1` to `cluster-east-2` with the same service and environment, the service-level dashboard should remain continuous while workload-level drill-down reflects old/new clusters. Avoid treating a Kubernetes namespace as the **sole business identifier**, since a service may span multiple clusters or namespace names may be reused.

### 11.4. Services Without Owners or with Deleted Owners

Do not automatically assign `owner=platform` just to make dashboards look “complete.” Mark them **UNOWNED/OWNER_UNRESOLVED** or raise metadata error findings with clear remediation owners, block certain production deployments per policy, and alert catalog governance. A fallback escalation path can be operated by the Platform Team, without hiding that the original owner is invalid.

## 12. Authorization: Owner Labels Are Not Permission to View Telemetry

Connecting owners to services is essential for alerts and the catalog, but **authorization must remain separate from self-reported telemetry attributes**.

### 12.1. Access Control Rules

- Authenticate users accessing log/metric/trace backends or APIs through the IdP.
- Check tenant and read permissions against service/catalog entity, environment, and data class.
- Distinguish **administering a service** from **viewing logs containing sensitive data**; production traces may be more restricted than metrics dashboards.
- Bind service ID and tenant at ingest using trusted sources, never trusting `team`/`tenantId` inside SDK payloads.
- The Portal only constructs appropriately scoped links; the backend enforces permissions on open or query.
- Alert routing uses catalog owner/on-call; emitters cannot arbitrarily choose recipients for secret-bearing alerts.
- Audit access/exports of sensitive observability data, limit retention, and apply appropriate redaction.

### 12.2. Example Permission Matrix

| Principal | Metrics Dashboards | Application Logs | Detailed Traces | Modify Alert Routing |
|---|---|---|---|---|
| Developer on service team | Usually allowed per policy | By environment and sensitivity | By role/environment | Not by default |
| Service on-call | Allowed for triage | Allowed as needed | Allowed as needed | Per operational permissions |
| Other team in same org | May view shared dashboards | Not by default | Not by default | No |
| Platform operator | View per duty, audited | Not automatically allowed all sensitive data | Separate authorization | Per management role |
| External-tenant actor | No | No | No | No |

**A user who had access yesterday does not automatically retain access today** after a service changes ownership. At the same time, policies may grant incident investigators temporary time-bounded access to historical data. These rules must live in the access control layer, not be inferred from metric labels.

## 13. Dashboards, Alerts, and Runbooks Should Align with Accountability

A dashboard keyed by pod name is only briefly useful. A dashboard opened from a service page should have **default filters bound to catalog entity, environment, and workload profile**.

### 13.1. Minimum Dashboard for an HTTP Service

| Panel | Suggested Filter / Aggregation | Action |
|---|---|---|
| Request rate | Service/environment, optionally by route | View traffic volume |
| Error rate | HTTP 5xx/status class and route template | Identify failing endpoints |
| p50/p95/p99 latency | Histogram with proper units, selected time window | Find slow requests |
| Saturation | CPU, memory, connection pool by workload | Investigate capacity |
| Dependency duration/errors | Client spans/metrics by standardized dependency | Identify failing upstream/downstream |
| Deployment annotations | Release/version and deploy timestamp | Correlate regressions |
| Logs/traces links | Matching service/environment/time range | Drill down from symptoms |
| SLO/error budget | SLI approved by service team | Assess user impact |

For workers/batch jobs, include queue age, job failures, retries, backlog, processing duration, and freshness. **Do not force HTTP latency SLOs onto background jobs** if users actually care about task completion time.

### 13.2. Catalog-Driven Alert Routing

An alert should carry **stable, verified labels** such as:

~~~yaml
# Illustrative internal alert object, not a complete Alertmanager rule.
alert:
  name: HighServerErrorRate
  serviceId: svc_02ac9
  environment: production
  severity: page
  symptom: http_5xx_error_budget_burn
  ownerResolution: current-catalog-oncall
  runbookRef: docs://services/billing-api/operations
  dashboardRef: dashboard://svc_02ac9/production
~~~

The resolver uses `serviceId + environment` to find the appropriate on-call. If the service changes owner, the metric query itself does not need rewriting just for a new on-call rotation. When owner resolution fails, provide an explicit **fallback/escalation** rather than silently dropping alerts or spamming every team.

### 13.3. Do Not Attach “Owner” to Every Series Just for Alert Routing

Embedding `ownerTeamId` in every time series increases ingest/cardinality and splits series when teams change. Instead, **alert rules can carry service ID**, and the routing layer joins catalog ownership. If a backend requires an owner label, constrain its values, define a trusted source, and plan for ownership transitions.

## 14. Telemetry Costs Must Also Map to the Right Entity

When multiple teams share an observability backend, **ingestion and retention costs** can cause friction. Catalog identity enables measuring consumption per service/team rather than lumping everything under a single Platform Team bill.

| Data | Illustrative Measurement Unit | How to Attribute Accountability? |
|---|---|---|
| Logs ingest | Bytes/day, events/second | By tenant + service ID/environment |
| Metrics | Active series, samples/second, storage | By service/profile, with cardinality budgets |
| Traces | Spans/second, sampled bytes, retention | By service/cluster and sampling policy |
| Heavy queries | Query count/CPU or backend units | By actor/tenant, based on trusted audits |
| Collector resources | CPU/memory/egress | By pool, cluster, or shared allocation model |

Do not use self-reported `ownerTeam` from apps to determine billback. Calculations should rely on verified routing/identity and effective ownership history.

### 14.1. Budgets and Growth Controls

- Catalog or telemetry profiles publish default data budgets per workload.
- Detect services inflating cardinality by adding `customerId`, `requestId`, or raw URLs as labels.
- Tune trace sampling, log levels, and metric aggregation by environment/SLO.
- Warn before throttling/dropping; do not let telemetry costs crash applications.
- When limiting telemetry, still alert on **loss of observability** and never treat sampling/drops as substitutes for mandatory audits.

**Cost optimization must not strip service/env metadata**: losing identity makes data cheaper but virtually unusable.

## 15. Detecting Drift Between Catalog, Deployments, and Telemetry

Even a well-designed contract can break when services are renamed, jobs run in new clusters, or outdated templates remain in use. The IDP should run periodic **reconciliation** and post-deploy checks.

### 15.1. Core Reconciliation Checks

| Source | What to Compare Against Catalog | Action on Mismatch |
|---|---|---|
| Deployment metadata | Catalog ID, tenant, `service.name`, environment, version | Block deploy or alert per policy |
| OTLP resource attributes | Service ID/name/namespace/env | Normalize/quarantine; never trust spoofed identity |
| Kubernetes metadata | Actual pod/namespace/deployment | Detect unregistered workloads |
| Logs index | Expected signals and metadata after deploy | Investigate collector/agent or emitter |
| Metrics series | Expected traffic/latency or telemetry health | Distinguish missing traffic from missing ingest |
| Traces | Correct `service.name`, connected context | Check bootstrap/propagation |
| Alert rules | Valid service IDs, environments, owner/on-call resolution | Fix routing before an incident occurs |
| Catalog links | Deep links open right data under authz | Fix mapping/query/permissions |

### 15.2. A Practical Reconciliation Loop

~~~text
for each active catalog service:
    expected = catalogIdentityAndDeploymentMap(service)
    actualDeployments = discoverTrustedRuntimeWorkloads(expected)
    actualTelemetry = queryAuthorizedTelemetryIndex(expected)

    if missingTrustedDeploymentIdentity:
        raiseFinding("UNREGISTERED_OR_UNMAPPED_WORKLOAD")

    if actualTelemetry.serviceId conflicts with expected.serviceId:
        quarantineOrCorrectThroughTrustedMapping()
        raiseFinding("TELEMETRY_IDENTITY_MISMATCH")

    if deployedRecently and syntheticProbeEmitted:
        verifyLogMetricTraceWithinDefinedWindow()

    currentOwner = resolveOwnerWithHistory(service)
    if currentOwner is missing or oncallRouteInvalid:
        raiseFinding("OWNER_OR_ONCALL_UNRESOLVED")

    publishFindingsToServiceCatalogAndPlatformDashboard()
~~~

This is **pseudocode**, not an executable script. It does not solve every sampling/retention nuance: missing a trace after one request is not necessarily a bug if traces are sampled; checks must match the test profile.

### 15.3. Handling Missing Telemetry Without Breaking the Service

- **No logs:** check stdout agent/OTLP logs pipeline, permissions, and service mappings.
- **No metrics:** determine whether the service has traffic; check synthetic requests and SDK export health.
- **No traces:** check sampling, exporter, context propagation, and attributes.
- **Wrong metadata:** compare catalog and deployment; do not just patch dashboard queries to mask the issue.
- **Owner not found:** mark for remediation, assign investigation owner, and trigger alert fallbacks.
- **Logs/traces in another tenant:** treat as a data/security configuration incident, not a cosmetic label error.

## 16. Metadata Correlation Contract as an Illustrative Configuration

A platform telemetry profile can publish required fields and authoritative sources per field. Example:

~~~yaml
# Conceptual learning schema, not a directly executable config.
telemetryIdentityProfile:
  id: service-identity-v2
  scope:
    catalogEntityKind: service
    allowedEnvironments: [dev, staging, production, preview]

  canonical:
    catalogEntityId:
      source: serviceCatalog
      immutable: true
      required: true
    tenantId:
      source: trustedAdmissionContext
      required: true
    serviceName:
      otelAttribute: service.name
      source: catalogName
      required: true
    serviceNamespace:
      otelAttribute: service.namespace
      source: catalogNamespace
      required: true
    environment:
      otelAttribute: deployment.environment.name
      source: deploymentTarget
      required: true
    serviceVersion:
      otelAttribute: service.version
      source: verifiedBuildArtifact
    ownerTeamId:
      source: serviceCatalog
      storage: queryTimeOwnerResolution
    clusterId:
      source: orchestrator

  validation:
    rejectCrossTenantSpoofing: true
    resourceIdentityConflict: quarantine-and-alert
    requireCatalogLink: true
    postDeployTelemetrySmokeTest: true
    metadataDriftDetection: true

  metrics:
    requiredDimensions:
      - verifiedServiceIdentity
      - environment
    allowedDimensions:
      - method
      - routeTemplate
      - statusClass
      - releaseVersion
    forbiddenDimensions:
      - userId
      - requestId
      - traceId
      - rawUrl

  ownership:
    alertRouting: currentOnCallFromCatalog
    historicalReporting: ownerHistoryAtEventTime
    unresolvedFallback: platformTriageQueue

  access:
    enforceTenantIsolationAtBackend: true
    useTrustedServiceMapping: true
    allowCrossTeamSharingOnlyByPolicy: true
~~~

This config separates **resource naming sources**, **authorization and owner sources**, **allowed metric labels**, and **mismatch handling**. It does not replace backend RBAC; `rejectCrossTenantSpoofing` only has effect if enforced at the gateway/Collector/ingest using trusted data.

### 16.1. Contract for Golden-Path Templates

Templates creating new services must ensure:

1. An assigned catalog entity ID, not an arbitrary user-chosen ID.
2. Service name/namespace/environment taken from verified deployment context.
3. Logs, metrics, and traces share consistent resource identity.
4. Runtime metadata enrichment through Collector/agent is secure.
5. Dashboards and search links are created with correct default scopes.
6. Owner/on-call resolution works, with fallback if missing.
7. Renames, ownership transfers, and cluster moves do not lose history or mix tenants.
8. Contract tests and post-deploy telemetry smoke tests exist.

## 17. End-to-End Signal Correlation Testing

A service having an OpenTelemetry SDK does not guarantee proper correlation. **Tests must query data after ingestion**, from both authorized and unauthorized actors.

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Create new service from template | Valid catalog ID, owner, and environment | Catalog record and manifests |
| Deploy service to staging | Accurate `service.name`, env, version | Query backend logs/metrics/traces |
| Deploy same service to production | Environments stay isolated | Accurate query filters |
| Generate error log and synthetic HTTP request | Log/metric/trace carry same service identity | Drill down via trace ID |
| Worker in same service with different workload | Distinguishes component/job properly | Dashboard matches profile |
| Two tenants use same `service.name` | No data mixing | Backend scoping and authorization |
| App spoofs another `tenantId` | Blocked/quarantined or normalized via trusted identity | Ingest trust boundary |
| Pod renamed after rollout | Service-level dashboard stays continuous | Invariant resource service ID |
| Service changes owner | New alerts route to current owner | Owner resolver and audit history |
| Service renamed | Dashboard/log search still finds historical data | Versioned catalog alias/mapping |
| Cluster migration | Service view shows both clusters per valid scope | Mapped cluster attributes |
| Kubernetes enrichment lacks RBAC | Pipeline errors/alerts emitted | Never silently misattribute pods |
| Collector behind proxy causes wrong pod association | Identity mismatch detected | Tested association method |
| Add `requestId` to metric label | Contract test rejects | Cardinality budget preserved |
| Trace dropped by sampling | Does not conclude service is down | Check SDK/exporter and sampling profile |
| Log contains fake credential | Does not appear in stored telemetry | Pipeline secret leak test |
| Non-team user opens dashboard link | Denied per scope policy | Backend authorization |
| Owner deleted from catalog | Finding raised and alert fallback fires | Never silently assign arbitrary owner |
| Alert binds wrong service ID | Blocked/config error and audit | Routing by verified service ID |
| Temporary catalog outage | Data plane continues emitting telemetry | Cache/retry/missing-owner warning |
| Metadata update event arrives late | Does not regress owner/alias version | Versioning and reconciliation |
| Preview environment hits TTL | Telemetry retention and resource TTL independent | Do not accidentally delete prod resources/logs |

### 17.1. Keep Test Fixtures Safe

- Use test catalog services and workloads without real credentials.
- Emit synthetic requests/logs with **fake error codes** and zero PII.
- Verify exact tenant/service/env IDs in the backend after ingestion.
- When testing tracing, adjust test sampling profiles or verify reliable export paths; do not require every production request to produce a trace.
- When testing permissions, use at least two distinct actors/teams or tenants.
- For rename/ownership tests, create timestamped change events and test both current and historical queries.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only attaching `pod.name`, no service identity | Pod replacement breaks service history | Catalog ID + resource attributes |
| Merging all `billing-api` across environments | Wrong SLOs and dashboards | Filter by environment/tenant |
| Setting `ownerTeam` inside app and trusting it for authz | Spoofing/cross-tenant data leaks | Source owner/tenant from trusted systems |
| Using `service.name` as org-wide unique key | Collisions across namespaces/teams | Immutable ID + scope |
| Rewriting historical logs on owner change | Corrupts audits and incident reviews | Owner history and query-time joins |
| Renaming service breaks dashboards | Broken telemetry continuity | Aliases/migrations keyed by catalog ID |
| Putting pod UID, trace ID, user ID on every metric | High cardinality and cost | Signal-specific label allowlists |
| Accepting OTel attributes without enriching stdout logs | Log search cannot identify service | Node agent/Collector enrichment |
| Collector behind proxy misattributes pods | Wrong service metadata | Reliable pod association method |
| Treating dashboard links as permissions | Cross-team data leaks | Backend authz, no secret URLs |
| Routing alerts by self-reported team labels | Wrong recipients, easily manipulated | Join catalog owner/on-call |
| Auto-assigning unowned services to Platform Team | Hides governance debt | Findings + transparent fallback |
| Low trace sampling interpreted as zero requests | Misleading investigations | Combine metrics/logs, understand sampling |
| Letting any team query all tenant logs | PII/secret leaks | Field-/object-level authorization |
| Checking config files without checking ingest | Metadata on paper, missing data | Post-deploy E2E validation |
| Not tracking cost per service | Ingest grows with unclear ownership | Identity mapping + budgets |
| Updating catalog owner from self-reported telemetry | Governance easily hijacked | Catalog as authoritative source |
| Not alerting on metadata drift | Dashboards silently degrade over time | Reconciler and quality metrics |

## 19. Measuring Developer Experience and Metadata Quality

For an IDP to truly act as an internal product, measure whether correlation helps users **find signals and resolve incidents** faster.

| Metric | Question |
|---|---|
| % active services with valid catalog identity in telemetry | Are any services missing identity? |
| % services/environments with logs, metrics, and traces per profile | Do defaults work after deployment? |
| % telemetry records with trusted service/env mapping | How much “unknown service” data exists? |
| Number of mismatches between deployments and telemetry | Are templates/collectors drifting? |
| % alerts resolving to an owner/on-call | How many alerts are orphaned? |
| Time from alert to identifying owner | Is incident coordination getting faster? |
| % catalog dashboard links opening the right view with proper authz | Can users self-serve data discovery? |
| Number of data leakage/cross-tenant mapping incidents | Are trust boundaries secure? |
| Ingest cost/cardinality by service/profile | Are defaults within budget? |
| Time to locate logs/traces from service catalog | Is developer experience improving? |
| % service renames/owner transfers without breaking dashboards | Is metadata lifecycle stable? |

Do not use “100% have an owner label” as a substitute for substantive checks. A label may exist while having **the wrong source, wrong team, or expired validity**. Quality must cover **accuracy, provenance, freshness, and access control**.

### Hands-On Exercise: Correlating a Preview Environment with the Catalog

A golden path creates **pull-request preview environments** containing an HTTP API, background worker, and database with fake data. Each preview has a 48-hour TTL. The base service `billing-api` belongs to `team-payments` and runs in both `staging` and `preview`.

Solve five scenarios:

**A. Two pull requests create two previews:** both share `service.name=billing-api` and `environment=preview`. Add `previewInstanceId`/deployment identifier for drill-down, but **do not turn every preview ID into a mandatory metric label on all series**. Keep a shared catalog service ID if it is one logical service, or create separate instance catalog entities if product requirements demand independent ownership/lifecycles.

**B. Service changes owner while a preview is alive:** alert routing uses the current owner, while historical reporting uses the transfer timestamp. Do not rewrite old logs to the new team.

**C. Application sends `ownerTeam=other-team` in OTel resource:** do not update the catalog or read permissions from this field; cross-check deployment context and raise an identity mismatch finding.

**D. User outside the team has a URL to a trace:** the observability backend must deny or filter per tenant/service policy. A trace ID is not an access token.

**E. Collector fails to attach Kubernetes metadata to the worker:** worker logs must still carry logical service/environment from the template; the platform investigates enrichment failure (RBAC, association) without guessing an owner.

Create a mapping table **catalog field → runtime metadata → OTel attribute → backend query key → read permissions → owner resolution**, author a telemetry identity profile, and design at least ten tests proving that from the service catalog a user can open the right dashboard/logs/traces for the **right service, right environment, and right authorized principal**.

**Correlating logs, metrics, and traces with service, owner, and environment bridges the observability data plane and the IDP control plane.** With stable service identities, trusted metadata sources, decoupled authorization policies, ownership history, and automated reconciliation, developers find the exact data needed for self-diagnosis, while the Platform Team can route alerts, control costs, and operate golden paths consistently.
