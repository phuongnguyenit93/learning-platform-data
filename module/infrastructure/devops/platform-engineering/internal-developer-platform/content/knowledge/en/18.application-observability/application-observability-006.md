# Accessing Logs and Diagnostic Data by Authorization and Resource Scope

A developer scaffolds the `billing-api` service through a golden path in the **Internal Developer Platform (IDP)**, deploys it to `staging`, and opens its dashboard from the service catalog. When the API returns errors, they need to inspect logs containing `trace_id`, open the trace to PostgreSQL, and pinpoint the cause. That workflow should be fast, involve few steps, and never require asking the Platform Team to send screenshots of logs.

Yet the same query URL could expose `production` events, customer personal data, another team's records, or traces from a service owned by a different tenant. An engineer permitted to deploy to `staging` **does not automatically have permission to read raw production logs**, let alone download heap dumps or run `kubectl exec`. Conversely, blocking all log access out of fear of sensitive data prevents the platform from truly being self-service.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the IDP is **an internal product** helping developers create services, provision resources, and deploy via templates/golden paths, backed by a **service catalog**, **self-service APIs**, and **guardrail policies**. The **Application Observability** layer therefore requires a clear capability: **users reach the exact diagnostic data needed for their work—for the right service, environment, resource, and time range—with permissions verified at the backend**.

This lesson focuses on authentication and authorization for accessing **logs, distributed traces, runtime profiles, and other diagnostic data**, rather than simply handing out a link to a monitoring tool. Policies, APIs, attribute names, and commands below are **educational architecture examples** that must be adapted to your observability backend, IAM system, Kubernetes tooling, and organizational regulations.

## 1. Goals of a Proper Access Model

After applying this topic, the platform team should be able to answer five questions:

1. **Who is viewing?** Which authenticated human or workload principal; which tenant/team do they belong to, what duty do they hold, and are their permissions still valid?
2. **Which data?** Aggregated metrics, application logs, raw logs, traces, incident notes, profiler output, heap dumps, or command output?
3. **Within what scope?** Specific service/catalog entity, tenant, environment, workload, resource, region, and time window.
4. **For what purpose?** Routine operations, incident support, auditing, security investigation, or temporary authorized debugging.
5. **What actions and constraints apply?** Viewing filtered records, searching, exporting, sharing links, running active diagnostics, or requesting elevated access.

**The goal is not an organization-wide boolean “can read logs?” flag.** The exact question must be: *“Is principal A allowed to perform operation B on data class C of resource D, in environment E, right now, subject to which protective obligations?”*

### 1.1. Four Minimum Quality Outcomes

| Outcome | Practical Criterion |
|---|---|
| **Self-service** | Developers can view logs/traces for their service without operators copying them manually |
| **Least privilege** | Staging read access never turns into production access or access to another team's data |
| **Traceability** | Every sensitive read/export and privilege elevation has an appropriate audit trail |
| **No secret leaks** | Tokens, passwords, and PII are never exposed via logs, links, caches, or unauthorized responses |

Opening a dashboard does not prove all four. Test across the portal, CLI, and direct API calls.

## 2. Classify Observability Data Before Granting Access

Not every signal carries the same sensitivity. **Data class, actual content, and purpose** drive policy; you cannot generalize that “metrics are always public” or “logs are always secret.”

| Data | Examples | Risk and Suggested Access Model |
|---|---|---|
| **Service health summary** | Error rate, p95 latency, SLO status | Shareable more broadly, while still checking tenant and sensitive fields |
| **Aggregated metrics** | Requests/s, queue depth, CPU | Low per-entity detail, though labels can leak tenants, workloads, or internals |
| **Structured application logs** | Error codes, route patterns, trace IDs | Scope by service/env; bodies and contexts can still contain PII |
| **Raw access logs** | Remote addresses, headers, request paths | Usually more sensitive; never return raw headers/cookies by default |
| **Distributed traces** | Spans across API → DB → worker | Can cross services/tenants and hold sensitive attributes |
| **Database/query diagnostics** | Query plans, slow queries, connection details | May reveal schemas, table names, bind values, access patterns |
| **Security/audit events** | Login failures, privilege changes | Security/audit domain, not general developer logs |
| **Runtime profiles / thread dumps** | CPU profiles, thread names, stack traces | Can expose paths, code, queries, or sensitive contexts |
| **Heap dumps / core dumps** | Process memory | **Highly sensitive**; may contain tokens, customer data, key material |
| **Live diagnostics** | `kubectl logs`, `exec`, port-forward, ephemeral debug | Interactive runtime/side-effect permissions, not equivalent to historical log reads |
| **Support bundles / exports** | Collections of logs, configs, diagnostics | Large data volume, easy to spread externally; needs separate controls |

**Principle:** protection levels must match actual data sensitivity, not just API names. Heap dumps require controls equivalent to a secret-bearing artifact, never bundled under a broad `logs.read` role.

### 2.1. Separate Read Permissions from Execution Permissions

An actor may be authorized to:

- View health dashboards without reading raw logs.
- Search redacted logs without bulk-exporting them.
- View a trace for their own service while spans from other tenants are masked.
- View scrubbed runtime profiles without generating fresh heap dumps.
- Read runbooks without running rollbacks or restarts.

**Reading** diagnostic data and **acting upon** workloads must be separate authorization checks. Never imply `exec` privileges simply because someone holds `logs.read`.

## 3. Access Scope Is a Vector, Not Just a Team Name

A practical model represents access scope across multiple dimensions:

| Dimension | Example | What to Verify |
|---|---|---|
| **Tenant/organization** | `org-retail-01` | Mandatory data isolation boundary |
| **Catalog entity** | `svc_billing_01` | Service/resource the actor may inspect |
| **Environment** | `dev`, `staging`, `production` | Production permissions may be stricter than staging |
| **Component/workload** | `http-api`, `invoice-worker` | Separate app and worker breakdowns |
| **Runtime resource** | Pod, namespace, DB instance, job | Do not lump all resources in a shared namespace together |
| **Signal/data class** | Metrics, logs, traces, heap dumps | Authorize separately by sensitivity |
| **Operation** | `search`, `read`, `export`, `profile.create` | Exports/live debugging are distinct capabilities |
| **Time window** | 30 minutes around an incident | Limits scan blast radius and exposure |
| **Purpose/incident** | `inc_1042` | Supports temporary grants and auditable investigations |
| **Fields/content** | Error code, route, actor ID, headers | Policy-driven projection/field masking |

Example minimum request scope for a developer:

~~~text
principal = idp-user-204
tenant = org-retail-01
catalogEntityId = svc_billing_01
environment = staging
dataClass = structured-application-log
operation = search
timeRange = last-24h
projection = safe-troubleshooting-fields
~~~

This permission **does not extend** to reading production, the whole namespace, raw security events, heap dumps, or exporting files to a personal machine.

### 3.1. Resource Identifiers Must Be Stable

The name `billing-api` can change, pod names change every deploy, and `api` can collide across tenants. Maintain a **durable catalog entity ID** mapped to real deployments and resources.

A service catalog entry might link:

~~~yaml
# Service catalog pseudodata, not a fixed schema.
service:
  id: svc_billing_01
  name: billing-api
  namespace: payments
  tenantId: org-retail-01
  ownerTeamId: team-payments
  deployments:
    - environment: staging
      clusterId: cluster-east-2
      k8sNamespace: payments-staging
      workloadRef: deployment/billing-api
    - environment: production
      clusterId: cluster-east-1
      k8sNamespace: payments-prod
      workloadRef: deployment/billing-api
  observability:
    logsRef: logs://svc_billing_01
    tracesRef: traces://svc_billing_01
    dashboardRef: dashboard://svc_billing_01
~~~

These `Ref` strings are illustrative logical identifiers. **Knowing a ref does not grant access**; the observability system must enforce authorization on the underlying data once resolved.

## 4. Permission Model: RBAC Combined with ABAC and Ownership

**Role-Based Access Control (RBAC)** manages permissions via roles. **Attribute-Based Access Control (ABAC)** evaluates actor, resource, environment, purpose, and contextual attributes. In an IDP, you typically combine both with catalog relationships.

| Illustrative Role | Baseline Permissions | Conditions That Cannot Be Skipped |
|---|---|---|
| **Service developer** | View metrics and safe logs for their service | Service in scope, matching tenant/env, permitted data class |
| **Service on-call** | Production triage, view necessary data | Active on-call assignment, incident purpose, sensitivity limits |
| **Platform operator** | Debug pipelines/clusters and service mappings | Specific duty; never automatically reads all customer logs |
| **Security investigator** | Read authorized security events | Dedicated investigation role, audited queries, time limits |
| **Auditor** | Query compliance evidence | Documented scope, minimal data, controlled exports |
| **CI workload** | Read pipeline test/synthetic results | Workload identity and branch/service/environment scope |
| **External/support partner** | Access filtered fields per support case | Explicit authorization, TTL, export limits, access audits |

An **on-call label** in chat is not itself authorization. The backend must verify the actor is on active duty/in an authorized group at read time, or holds a valid temporary organizational grant.

### 4.1. Conditional Decision Matrix

Suppose an actor belongs to `team-payments`:

| Operation | Staging `billing-api` | Production `billing-api` | Another Production Service |
|---|---|---|---|
| View health metrics | Allowed per policy | May be allowed | Only if dashboard is shared |
| Search filtered structured logs | Allowed | May require on-call role/production grant | Denied by default |
| View intra-service traces | Allowed | Per production trace permissions | Denied or partial view |
| Download raw logs / bulk export | Separate permission | Elevated permission/approval if policy requires | Denied |
| Create heap dump or debug session | Not by default | **Special workflow** | Denied |
| Read security audit events | Not by default | Not by default | Not by default |

This table shows **designable policy choices**, not a universal role model for all organizations. When service ownership transfers, read access updates under current policy; past ownership does not grant permanent access.

## 5. Trust Boundary: App-Submitted Telemetry Is Untrusted for Authorization

OpenTelemetry commonly includes resource attributes like `service.name`, `service.namespace`, and `deployment.environment.name`. A golden path may add `internal.catalog.entity.id` and `internal.platform.tenant.id`; `internal.*` names are **internal attributes**, not standard semantic conventions.

A misconfigured or compromised application or SDK could emit:

~~~json
{
  "resource": {
    "service.name": "billing-api",
    "deployment.environment.name": "production",
    "internal.platform.tenant.id": "other-tenant",
    "internal.catalog.entity.id": "svc_other_01"
  },
  "body": "request_failed"
}
~~~

If the gateway assigns log tenancy **solely from self-reported fields**, a workload can steer logs into another tenant's index, corrupting records or leaking data during queries.

### 5.1. Ordered Sources of Trust

1. **Workload/transport identity:** mTLS, service accounts, workload federation, or managed authentication.
2. **Deployment/admission mapping:** workload identity → cluster/namespace/workload → tenant/catalog entity/environment.
3. **Verified Kubernetes/container metadata:** enriches pod/namespace/node for drill-down.
4. **Application-provided resource attributes:** helpful for display/tracing, yet must be cross-checked.
5. **Client headers/baggage/log bodies:** untrusted data, never used as authorization context.

When conflicts arise, the gateway must **quarantine, reject, or normalize via trusted sources** per policy and emit a finding—never silently trust self-reported claims.

### 5.2. Data and Access Flow Diagram

~~~mermaid
flowchart TD
    A["Application / worker"] --> B["Collector / agent"]
    B --> C["Telemetry gateway: authenticate workload"]
    C --> D["Verify tenant/service/environment mapping"]
    D --> E["Sensitive-field controls + routing"]
    E --> F["Tenant-isolated logs / traces / metrics storage"]
    G["Portal / CLI / API"] --> H["Identity Provider: authenticated actor"]
    H --> I["Query API / Policy Enforcement Point"]
    J["Catalog + IAM + incident grants"] --> K["Policy Decision Point"]
    I <--> K
    I --> L["Server-enforced scoped query"]
    L --> F
    F --> M["Field-level projection + result controls"]
    M --> N["Authorized viewer"]
    I --> O["Access audit"]
    C --> P["Ingest integrity monitoring"]
~~~

**Ingest isolation and query isolation are two distinct layers.** Client-side query filtering alone is insufficient, and splitting storage by tenant alone does not govern access across services, environments, or fields within the same tenant.

## 6. Choosing the Policy Enforcement Point (PEP)

An IDP may expose a portal, CLI, SDK, and multiple observability backends. If each client builds its own filters and queries storage using one shared admin token, access control cannot be guaranteed.

The **Policy Enforcement Point (PEP)** enforces access control on every request. The **Policy Decision Point (PDP)** evaluates actor, action, resource, and context, returning decisions and obligations.

### 6.1. Where Can the PEP Live?

| Architecture | Strengths | Requirements |
|---|---|---|
| **Shared gateway/query proxy** | Consistent scoping and projection across portal/CLI/API | Do not expose direct backend admin APIs |
| **Observability backend native RBAC/tenancy** | Leverages storage-level enforcement | Must test exact granularity the backend actually supports |
| **Hybrid proxy + backend** | Defense in depth, flexible for catalog/ABAC | Keep caches, tenant routing, and filters aligned |
| **Separate storage/indices per tenant or sensitivity** | Shrinks blast radius | Still needs per-service/env and export controls |

A system may rely primarily on backend native RBAC without building a separate proxy if native enforcement meets all needs. However, **never advertise field-level authz if the backend only enforces dashboard-level roles**.

### 6.2. Mandatory Invariants

- Clients cannot authoritatively pick a tenant via query strings.
- No “raw backend proxy” endpoint bypasses policy when `?debug=true` is appended.
- All searches, pagination, autocomplete, facets, exports, and share links enforce policy.
- Access is checked **before querying**, and field-level protection applies before returning results.
- Caches must never serve actor A's representation to actor B.
- Query results may be capped or masked, while **conveying limits safely**.
- PDP/IdP outages must never degrade into default allow for sensitive diagnostic data.

## 7. Authorization Contract: Identity, Action, Resource, Context

An authorization check request might look like:

~~~json
{
  "principal": {
    "id": "idp-user-204",
    "kind": "human",
    "tenantId": "org-retail-01",
    "roles": ["service-developer"]
  },
  "action": "logs.search",
  "resource": {
    "catalogEntityId": "svc_billing_01",
    "environment": "production",
    "dataClass": "structured-application-log"
  },
  "context": {
    "purpose": "incident-triage",
    "incidentId": "inc_1042",
    "timeWindow": {
      "from": "2026-12-01T09:00:00Z",
      "to": "2026-12-01T10:00:00Z"
    },
    "authnAssuranceRef": "idp-session-verified"
  }
}
~~~

**Never allow clients to supply `principal.roles` or `principal.tenantId` as authoritative claims.** This envelope illustrates input *authenticated and assembled by the backend* from IdP/IAM/catalog/incident services. Client-claimed fields like `purpose` or `incidentId` must be verified against active grants/incidents server-side.

### 7.1. Decisions with Obligations

Instead of a bare `allow=true`:

~~~json
{
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyVersion": "diag-access-v3",
  "scope": {
    "tenantId": "org-retail-01",
    "catalogEntityIds": ["svc_billing_01"],
    "environments": ["production"],
    "maxLookbackHours": 2,
    "maxRows": 1000
  },
  "projection": "safe-production-log-v2",
  "restrictions": {
    "allowRawBody": false,
    "allowExport": false,
    "requireAudit": true
  },
  "expiresAt": "2026-12-01T11:00:00Z"
}
~~~

A real policy might return `ALLOW` with a separate obligations object. **Decision names here are conceptual**. The PEP must actively enforce limits, scope, projection, and expiry; receiving JSON and ignoring `restrictions` is a security flaw.

### 7.2. Do Not Expand Permissions from “Already Known” Identifiers

Knowing a `traceId`, `requestId`, `jobId`, or alert URL does not grant permission to read logs from all related services. IDs are **lookup keys**, not capability tokens. Validate object and query permissions at every endpoint.

## 8. Safe Query APIs: Filters Must Be Server-Enforced

A developer-friendly API might expose queries scoped by service and time:

~~~http
GET /v1/observability/logs?serviceId=svc_billing_01&environment=staging&from=2026-12-01T08%3A00%3A00Z&to=2026-12-01T09%3A00%3A00Z&limit=100
Authorization: Bearer <access-token>
Accept: application/json
~~~

The backend authenticates the actor, resolves catalog ID/tenant, authorizes environment and data class, and constructs a backend query **using selectors the client cannot override**.

A filtered response:

~~~json
{
  "scope": {
    "serviceId": "svc_billing_01",
    "environment": "staging"
  },
  "projection": "safe-troubleshooting-v2",
  "entries": [
    {
      "timestamp": "2026-12-01T08:55:03Z",
      "severity": "ERROR",
      "message": "database_query_failed",
      "errorCode": "DB_TIMEOUT",
      "httpRoute": "/invoices/{invoiceId}/pay",
      "traceId": "4c7a1d94a71b4b3097157ca6d946aa31"
    }
  ],
  "nextCursor": null
}
~~~

This illustrative payload **omits** raw `Authorization` headers, SQL bind values, customer identifiers, and secrets. A `safe projection` does not guarantee every message string is harmless; enforce validation/redaction and content policies.

### 8.1. Distinguishing API Error Conditions

| Condition | Suggested Behavior |
|---|---|
| Unauthenticated actor | `401 Unauthorized` |
| Actor lacks permission on service/log class | `403 Forbidden` or `404 Not Found` per existence-concealment policy |
| Query exceeds lookback/row/budget limits | `400`/`422` or policy-specific code; never silently widen limits |
| Query too expensive / rate limited | `429 Too Many Requests` with retry guidance |
| PDP or IAM temporarily unavailable | `503`/transient error, **never default allow** |
| Expired/invalid cursor | Cursor error, prompt re-query |
| Data exists but projection masks fields | Return permitted fields only; never claim “complete data” |
| No data within authorized scope | Empty array, distinct from insufficient permissions |
| Backend ingest lagging or degraded | Surface freshness/status metadata rather than claiming “service healthy” |

Choosing `403` vs. `404` depends on your security model; ensure secondary endpoints or error messages do not leak the existence of services outside a user's tenant.

### 8.2. Projection Must Never Rely on the Frontend

Wrong:

~~~text
Raw Log API returns:
  { "message": "...", "password": "...", "actorEmail": "..." }

Portal hides password with CSS.
CLI/SDK still receives all fields.
~~~

Right: the backend authorizes, applies server-side field policies, and serializes only permitted fields. The UI may collapse extra fields to reduce clutter, yet **UI hiding never replaces authorization**.

## 9. Query Engines: Preventing Scope Escape, Bulk Export, and Query Injection

Some backends support free-form query languages, regexes, aggregations, or joins. A query proxy must constrain **query expressiveness**, not just prepend a selector string.

### 9.1. PEP Pseudocode

~~~text
function searchLogs(authenticatedSession, userQuery):
    actor = validateIdentity(authenticatedSession)

    requestedResource = parseAndResolveResource(userQuery.serviceId)
    requireTrustedCatalogMapping(requestedResource)
    validateTimeRangeAndLimit(userQuery)

    decision = policyDecisionPoint.evaluate(
        actor = actor,
        action = "logs.search",
        resource = requestedResource,
        environment = userQuery.environment,
        dataClass = "structured-application-log",
        incidentContext = validatedIncidentContext(userQuery.incidentId)
    )

    if decision != ALLOW_WITH_OBLIGATIONS:
        auditAccessAttempt(actor, requestedResource, "DENY", decision.reason)
        return forbiddenOrConcealedResponse()

    safeQuery = buildBackendQueryFromAllowlistedAST(
        requestedFilters = userQuery.filters,
        enforcedTenant = decision.scope.tenantId,
        enforcedServiceIds = decision.scope.catalogEntityIds,
        enforcedEnvironments = decision.scope.environments,
        maxLookback = decision.scope.maxLookbackHours,
        maxRows = decision.scope.maxRows
    )

    rawResults = queryAuthorizedBackend(safeQuery)
    allowedResults = applyServerSideProjection(
        rawResults,
        decision.projection,
        decision.restrictions
    )

    auditAccessAttempt(actor, requestedResource, "ALLOW", decision.policyVersion)
    return allowedResults
~~~

This is **pseudocode**, not production implementation. `buildBackendQueryFromAllowlistedAST` requires a strict parser and safe compositional rules instead of concatenating user-controlled query fragments into a privileged query hoping a trailing filter wins.

### 9.2. When Backends Cannot Enforce Scope on Arbitrary Queries

Do not expose “advanced raw query” to all users and hope a policy proxy catches escapes downstream. Options include:

- A structured query builder with allowlisted filters, groupings, and fields.
- Trusted backend-native tenant isolation/RBAC bound to verified identities.
- Splitting indices/data sources by tenant and sensitivity tier where needed.
- Issuing **read-only scoped tokens** with short TTLs when supported by the backend.
- Restricting advanced queries to specially authorized operators with strict auditing and limits.

Even `count()` or `topk()` queries can leak resource existence, traffic volume, or behavior outside scope; **aggregation does not automatically sanitize unauthorized data**.

### 9.3. Illustrative SQL for an IDP-Owned Log Store

If logs reside in PostgreSQL, tenant/service/env boundaries can use **row-level security (RLS)** alongside parameterized queries:

~~~sql
CREATE TABLE diagnostic_log_entries (
    entry_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id         text NOT NULL,
    catalog_entity_id text NOT NULL,
    environment       text NOT NULL,
    event_time        timestamptz NOT NULL,
    severity          text NOT NULL,
    safe_message      text,
    safe_fields       jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_diag_scope_time
ON diagnostic_log_entries (
    tenant_id, catalog_entity_id, environment, event_time DESC
);

ALTER TABLE diagnostic_log_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnostic_log_entries FORCE ROW LEVEL SECURITY;

-- Illustrates an extra tenant-isolation layer only; does not replace service/env authz.
CREATE POLICY diag_tenant_isolation
ON diagnostic_log_entries
USING (
    tenant_id = current_setting('app.verified_tenant_id', true)
);
~~~

**Warning:** PostgreSQL RLS does not establish a trusted principal on its own. The app must set `app.verified_tenant_id` from authenticated context **inside a managed transaction/connection**, never allowing users to execute arbitrary SQL under the same role and call `SET` themselves. Table owners, superusers, and `BYPASSRLS` roles must be locked down; `FORCE ROW LEVEL SECURITY` does not override every privileged role capable of bypassing RLS. Service/env/field filtering still requires explicit enforcement, permissions, and testing; the snippet above **is not a production-complete RLS policy**.

Application-layer queries must also bind authorized scope predicates:

~~~sql
SELECT entry_id, event_time, severity, safe_message, safe_fields
FROM diagnostic_log_entries
WHERE tenant_id = :verified_tenant_id
  AND catalog_entity_id = :authorized_service_id
  AND environment = :authorized_environment
  AND event_time >= :authorized_from
  AND event_time < :authorized_to
ORDER BY event_time DESC, entry_id DESC
LIMIT :authorized_limit;
~~~

All `:authorized_*` values must come from policy-bound variables and parameterized queries—never string interpolation of raw user input.

## 10. OpenTelemetry Collector: Enriches Metadata, Not an Authorization Engine

The OpenTelemetry Collector receives OTLP, enriches Kubernetes metadata, batches, and exports signals. It standardizes telemetry, yet **an attribute-attaching processor does not enforce catalog-based RBAC/ABAC**.

~~~yaml
# Illustrative skeleton for a Collector running in a controlled environment.
# Requires actual ingest authentication, service account RBAC, and TLS configuration.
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
    spike_limit_mib: 64
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.deployment.name
  batch:
    timeout: 5s

exporters:
  otlp/telemetry_gateway:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/telemetry_gateway]
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/telemetry_gateway]
~~~

**This is not a complete production configuration.** Listening on `0.0.0.0` requires network policies/authentication; mTLS/workload identity and trusted tenant mappings must be enforced appropriately. `tls.insecure=false` **does not imply** full mutual authentication. Pairing `k8sattributes` with proxies/gateways can break IP-based **pod association**; test against your exact deployment architecture.

**Important:** the `logs` pipeline ingests OTLP logs; **it does not automatically read container stdout**. If applications write JSON to stdout, a separate node agent/receiver must collect and enrich them. Do not ship the same log via both a stdout agent and direct OTLP without a deduplication plan.

### 10.1. Isolating Data at the Gateway

A managed gateway should:

1. Authenticate sending workloads and derive tenant/service/environment from trusted mappings.
2. Compare reported resource attributes against trusted mappings; block, quarantine, or alert on mismatches.
3. Apply payload size, quota, and rate limits per service/tenant.
4. Minimize sensitive data via allowlists/sanitization at source and pipeline.
5. Route into the appropriate tenant and sensitivity-class backend.
6. Monitor dropped/rejected records to catch data loss or misconfigurations.

A log carrying `internal.platform.tenant.id=other-team` **must never be routed to `other-team`** solely because the application wrote that value.

## 11. Field-Level and Content-Level Protection: Not Every Log Line Is Safe

Even an actor allowed to view a service's logs should not necessarily read **every field**. A raw access log might accidentally capture `Authorization` headers, cookies, emails, or request bodies.

### 11.1. Layered Protection

| Layer | Controls | Why Needed |
|---|---|---|
| **Inside app** | Structured logging, field allowlists, no secrets/PII | Prevents risky data at the source |
| **Instrumentation** | Avoid raw URLs, SQL bind values, sensitive baggage | Prevents leaks in traces and attributes |
| **Collector/ingest** | Drop/mask forbidden fields per policy, detect anomalies | Defense in depth; cannot fix every bad app log |
| **Storage** | Separate sensitivity/tenants, encryption, retention | Limits blast radius on queries or breaches |
| **Query response** | Role/data-class projections, row limits | Delivers only necessary fields to viewers |
| **UI/export** | Never copy secrets, avoid shared caches | Prevents leaks via browsers/tickets |
| **Audit/governance** | Track access, detect leaks, containment procedures | Enables investigation and remediation |

**Regex redaction cannot guarantee catching every secret.** Tokens vary in format, or credentials appear inside stack traces and free-form messages. Sound design prioritizes **not emitting** unnecessary data, backed by schema checks and leak tests.

### 11.2. Exposed Data Is Hard to Recall Completely

Once a token lands in logs, fixing the application log line **does not erase the token** from backends, replicas, exports, alert annotations, or filed tickets. Response procedures should include:

- Revoke/rotate the exposed credential and audit what access it held.
- Locate copies across indices, replicas, caches, exports, alerts, tickets, backups, and downstream tools as supported.
- Restrict access to affected data during response.
- Delete or redact per policy and verifiable technical capabilities.
- Document the data incident without pasting the secret value into investigation tickets.

Retention and deletion promises must align with legal/internal obligations and real technical capabilities; never claim all backups are purged if immutable snapshots or backup rotations keep copies temporarily.

### 11.3. Redacted View vs. Raw Scope

Comparing views of the same event:

~~~json
{
  "safeView": {
    "timestamp": "2026-12-01T09:12:10Z",
    "severity": "WARN",
    "message": "request_authentication_failed",
    "errorCode": "AUTH_REJECTED",
    "httpRoute": "/payments/{paymentId}",
    "traceId": "4c7a1d94a71b4b3097157ca6d946aa31"
  },
  "restrictedFields": {
    "clientAddress": "restricted",
    "requestHeaders": "not collected",
    "authContext": "restricted"
  }
}
~~~

This **illustrates two categories of fields**, not a recommendation to bundle `restrictedFields` in every API response. In practice, even revealing **whether a sensitive field exists** may need concealment; `not collected` should only appear when the backend can verify non-collection.

## 12. Multi-Service Traces: Sharing a Trace ID Does Not Grant Access to All Spans

A distributed trace can traverse services A, B, C, and D owned by different teams or tenants:

~~~mermaid
flowchart LR
    A["billing-api / payments / production"] --> B["auth-service / identity / production"]
    A --> C["payments-db client span"]
    A --> D["notification-worker / messaging"]
    D --> E["external API or tenant boundary"]
~~~

A `billing-api` developer may need to see the call path and **dependency timings** to debug, without necessarily seeing raw attributes, exception stacks, or internal data from `auth-service` or another tenant.

### 12.1. Trace Access Strategies

| Strategy | When Appropriate | What Must Be Checked |
|---|---|---|
| **Full trace when actor has permission for all spans** | Clear org sharing boundaries | Verify permissions on every service/tenant |
| **Partial trace / redacted spans** | Actor authorized for a subset | Never leak sensitive span attributes, names, or resources |
| **Dependency summary** | Latency/status needed without payload details | Aggregations must not leak out-of-scope data |
| **Deny whole trace** | Backend cannot safely slice spans | Provide escalation path to authorized team |
| **Sanitized cross-service context** | Inter-team diagnostic contract exists | Define allowed metadata, sources, and audits |

A backend lacking safe partial-trace support **must never return the full trace and hide spans with CSS**.

### 12.2. Baggage and Trace Context Are Not Authorization

The `traceparent` header can be forged by external clients; `baggage` can carry arbitrary values. They assist correlation and propagation, yet **never establish tenancy, ownership, or read rights**.

- Validate trace context format and length.
- Never put tokens, emails, or sensitive customer IDs in baggage.
- Enforce propagation policies at trust boundaries.
- When opening a trace from a log, re-check service and span permissions per backend support.
- Never use `traceId` as a default metric label due to extreme cardinality.

## 13. Kubernetes and Runtime Diagnostics Need Separate Authorization

`kubectl logs`, `kubectl describe`, `exec`, `port-forward`, ephemeral containers, and heap profiling carry very different risk profiles. Kubernetes RBAC defines granular resource/subresource verbs; seemingly read-only actions can grant broad privileges if containers hold credentials.

### 13.1. Runtime Capability Matrix

| Capability | Relative Risk | Suggested Guardrails |
|---|---|---|
| View deployment/pod health metadata | Low to moderate | Scope namespace/resource, filter fields |
| Read filtered container logs via gateway | Moderate | Service/env/time scope and query RBAC |
| Read raw pod logs directly | Higher | Separate resource/subresource permissions; restrict production |
| Read env vars or describe with secret refs | Higher depending on data | Hide fields, block raw credential exposure |
| Port-forward into runtime/service | High | Can bypass network policies |
| `exec` into container | Very high | Can read secrets, alter runtime, create side effects |
| Create ephemeral debug container | Very high | Image allowlists, admission, TTLs, audits |
| Capture heap/core dump | Very high | Separate authorization, encryption, strict retention/export |

Never equate `kubectl logs` with `kubectl exec`. **Authorization on an observability portal does not protect direct Kubernetes API endpoints**; align cluster RBAC, admission policies, network access, and identity permissions.

### 13.2. Self-Service Diagnostic Sessions

An IDP can expose a `diagnostic.session.create` action:

1. User selects service, environment, resource, and diagnostic type in the portal.
2. Self-service API authenticates the actor and validates resource policies.
3. For production or sensitive scopes, require approval or a Just-in-Time (JIT) grant per policy.
4. Sessions receive a TTL, command/tool allowlist, and CPU/memory/network caps where needed.
5. Workers/agents execute under an appropriate technical identity without handing long-lived admin tokens to users.
6. Output is classified/filtered, stored temporarily encrypted, logged on access, and scheduled for deletion.
7. Record session ID, actor, target, executor, outcome, and cleanup actions in audits.

This workflow **differs from reading existing logs**: it runs active operations in production and can introduce side effects, requiring guardrails across **both the request workflow and runtime**.

## 14. Temporary Incident Access: Just-in-Time, Escalation, and Break-Glass

During an incident, a developer who normally holds only staging access may need production diagnostics. Granting permanent admin roles for a brief incident violates least privilege.

### 14.1. Just-in-Time Access

A temporary grant should specify:

| Field | Example | Meaning |
|---|---|---|
| `grantId` | `grant_4201` | Tracking and revocation ID |
| `principalId` | `idp-user-204` | Exact recipient |
| `operation` | `logs.search` | Specific capability |
| `resourceScope` | `svc_billing_01/production` | Does not cover all services |
| `dataClass` | `safe-production-logs` | Does not unlock raw heap dumps |
| `purposeRef` | `incident/inc_1042` | Justification and target incident |
| `approvedBy` / `policyDecision` | Approval record or rule | Authorization proof |
| `issuedAt`, `expiresAt` | UTC timestamps | Automatic expiration |
| `revokedAt` | On early revocation | Prevents continued reliance on stale grants |
| `restrictions` | No export, last 2h, max rows | Risk constraints |

For short-lived grants, the backend must **verify grant validity at query time**, not merely when the portal builds a link. Short-TTL tokens can remain valid until expiry; designs needing instant revocation require introspection, revocation lists, or backend state checks.

### 14.2. Illustrative JIT Workflow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as IDP Access API
    participant IAM as IAM/Policy/Approval
    participant Log as Authorized Log Query
    participant Audit as Access Audit

    Dev->>API: Request production log access for incident
    API->>IAM: Verify actor, tenant, service, role, purpose
    IAM-->>API: Require approval or constrained allow
    API-->>Dev: Pending/approved grantId + expiry
    Dev->>Log: Search logs with authenticated session
    Log->>IAM: Revalidate scope and active grant
    IAM-->>Log: Allow projection + time/row limits
    Log->>Audit: Record access and effective scope
    Log-->>Dev: Authorized log entries
~~~

Not every JIT request requires human approval; policies may allow verified on-call responders to self-activate **narrow, TTL-bounded, audited access**, while reading raw security events or heap dumps requires independent approval.

### 14.3. Break-Glass

**Break-glass** handles emergencies where normal workflows cannot respond. It requires clear justification, strong actor authentication, narrow scope/short duration, live monitoring, tamper-evident auditing, and post-use review.

Never turn break-glass into a “Bypass all policy” button visible to every developer. If IAM becomes unavailable, pre-designed and rehearsed contingency procedures apply—never drop guardrails automatically on `PDP unavailable`.

## 15. Exports, Downloads, and Support Bundles Differ from Screen Viewing

Permission to **search 100 lines** does not equal permission to **export 20 million lines**. A downloaded file leaves backend retention, authorization, and audit controls.

### 15.1. Separate Operations

| Operation | Risk | Controls Needed |
|---|---|---|
| `logs.search` | Bounded reading | Scope, projection, query budget |
| `logs.export` | Creates shareable copy | Separate permission, max bytes, expiry, encryption, audit |
| `traces.read` | Reads single trace | Per-service/span visibility |
| `traces.bulk-export` | Copies many request flows | Elevated permission and sensitive-data controls |
| `diagnostic.bundle.create` | Collects logs/configs/profiles | Content manifest, policy scan, approval/TTL |
| `diagnostic.dump.download` | Can contain process memory | Tightly restricted access, secure storage, short retention |

### 15.2. Responsible Exports

An export job should record: requester, justification, data classes, service/tenant/env, time range, filters, projection, policy version, approver if any, checksum/artifact ID, TTL, and download audits.

- Store artifacts in encrypted, access-controlled storage rather than posting files in broad chat channels.
- Download links, if used, must be **protected**, short-lived, and kept out of logs/referrers; signed URLs remain **sensitive capabilities**.
- Never let export jobs run with broader privileges than the approved grant.
- Enforce max rows/bytes/time; pagination must not bypass export caps.
- Audit both **export creation** and **artifact downloads** where technically feasible.
- Support revocation/expiration and leak-response procedures.

A support bundle can accidentally sweep up Kubernetes Secrets, environment variables, and sensitive configs. Enforce **allowlist manifests** rather than defaulting to “zip the entire namespace.”

## 16. Catalog Deep Links Must Preserve Scope Without Granting Access

The catalog should guide users to the right log search or trace view after deploy, yet **links are navigation pointers**, not access credentials.

Example:

~~~text
https://idp.example.internal/services/svc_billing_01/observability
  ?environment=staging
  &view=logs
  &from=2026-12-01T08%3A30%3A00Z
  &to=2026-12-01T09%3A00%3A00Z
~~~

The server authenticates the viewer, resolves catalog ID/tenant, verifies permission for the data class and timeframe, and then renders the protected view.

### 16.1. Portal, CLI, and API Must Share the Same Policy

| Channel | Proper Usage | Never Do |
|---|---|---|
| **Portal** | “View logs” button, timelines, trace deep links | Fetch raw logs and hide fields with CSS |
| **CLI** | `idp logs search --service ... --environment ...` | Implicitly use a shared platform admin token |
| **API/SDK** | `GET /v1/observability/logs` with actor/workload auth | Trust client-supplied roles or tenants |
| **Chat/on-call notification** | Scoped dashboard/log/runbook links | Attach raw logs, tokens, or credentials |
| **CI job** | Query test logs for assigned run/service | Read all of production via a broad service account |

A user allowed to inspect staging from the CLI must receive the exact same authorization decision via direct API calls when **actor, action, scope, and context match**. Legitimate differences may still exist between workload identities and human users due to distinct roles.

### 16.2. Cache and Redirect Risks

- `Cache-Control: no-store` typically fits raw or sensitive diagnostics.
- If caching, key by principal/tenant/resource/authorization/projection and revalidate policy; avoid cross-user shared caches.
- With ETag/`304 Not Modified`, verify authorization before answering.
- Prevent open redirects, query tokens, and URLs carrying emails, user IDs, or data payloads.
- Portal browser telemetry/session replay must never record sensitive log contents.
- Clipboard/“Copy JSON” features must copy server-filtered data only.

## 17. Auditing Data Access: Who Accessed What, Where, and When?

When a leak occurs, the organization needs to trace who read or exported data. Yet **access audits themselves must never become a full replica of sensitive data**.

An audit event might contain:

~~~json
{
  "eventId": "audit_diag_5201",
  "eventType": "DIAGNOSTIC_ACCESS",
  "occurredAt": "2026-12-01T09:42:00Z",
  "actor": {
    "principalId": "idp-user-204",
    "kind": "human",
    "identitySource": "corporate-idp"
  },
  "action": "logs.search",
  "resource": {
    "tenantId": "org-retail-01",
    "catalogEntityId": "svc_billing_01",
    "environment": "production",
    "dataClass": "structured-application-log"
  },
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyVersion": "diag-access-v3",
  "purposeRef": "incident/inc_1042",
  "grantId": "grant_4201",
  "queryScope": {
    "lookbackMinutes": 60,
    "maxRows": 500,
    "projection": "safe-production-log-v2"
  },
  "resultCount": 74,
  "correlationId": "corr_diag_5201"
}
~~~

IDs are illustrative; `resultCount` may be omitted or bounded if counts themselves are sensitive. Never store raw queries containing PII or returned log values inside audit events.

### 17.1. What Needs to Be Tracked

- Access granted/denied with actor, scope, data class, operation, and reason code.
- JIT grants requested, approved, revoked, and expired.
- Exports created, downloaded, expired, and artifact locations.
- Live diagnostic sessions started/ended and notable commands.
- Policy evaluation errors, volume spikes, overly broad searches.
- Role changes, catalog ownership transfers, resource mappings, and policy versions.

**Do not claim complete visibility over all reads** if users retain direct storage access or shared credentials. Eliminate backdoors or track them as separately monitored exceptions.

### 17.2. Durability and Retention

Sensitive access audits may require longer retention than ordinary telemetry under internal rules and tamper-resistant controls. Debug logs/traces can expire sooner; **never apply trace sampling to access audits**.

Do not publish investigator-level audit details on org-wide dashboards if doing so exposes personal activity or compromises active investigations.

## 18. Incident Scenario: A Developer Needs Scoped Production Logs

Suppose production `billing-api` suffers rising p95 latency; the team's on-call needs the cause. They are the rightful owner, yet policy withholds `logs.export` or `heap.dump.create` by default.

### 18.1. Illustrative Handling Flow

~~~text
09:00 Production latency SLO burn alert -> Payments on-call.
09:01 On-call opens service catalog; confirms right service/env/version.
09:02 Portal requests GET logs for serviceId + production + last 30m.
09:02 Backend verifies actor, owner/on-call scope, and data class.
09:02 Policy allows filtered structured logs, max 500 rows.
09:03 Developer filters errorCode=DB_TIMEOUT, opens matching traceId.
09:03 Trace viewer shows only spans/attributes within permitted scope.
09:04 Developer spots rising DB pool wait; treats as hypothesis, not root cause.
09:05 Needs raw DB diagnostics: submits JIT request referencing incidentId.
09:06 Narrow, short-TTL approval/grant issued; access audited.
09:08 Authorized team inspects DB/worker and picks safe mitigation.
09:12 User-facing SLI/synthetic recovers; evidence recorded in incident.
09:15 JIT grant expires or is revoked after work finishes.
~~~

The access at `09:02` does not automatically unlock heap dumps. If the trace includes spans from `auth-service` owned by another team, the viewer protects that team's data per policy while still letting the developer inspect **permitted dependency timing/status** for triage.

### 18.2. Comparing Actors

| Actor | Request | Sensible Outcome |
|---|---|---|
| `billing-api` developer with staging rights | View staging structured logs | Allowed with safe projection |
| Same developer not currently on-call | Search production raw logs | Denied or requires grant per policy |
| Verified on-call with production grant | Search production logs for 1 hour | Bounded allow, audited |
| User from another tenant holding a trace ID | View production trace | Denied without disclosing resource |
| Platform operator without service investigation purpose | Download `billing-api` heap dump | Not allowed by default |

Decisions are **context-dependent**, never blanket rules like “on-call sees everything” or “same company means same tenant.”

## 19. Cross-Tenant, Support, and Shared-Service Data

In organizations with shared services, a trace may cross `billing-api`, `auth-service`, the gateway, and a shared notification platform. The question is not just which team **owns the logs**, but which team **can see which slice to debug dependencies**.

### 19.1. Safe Sharing Principles

1. Shared services publish a **diagnostic contract**: which latencies, error classes, and correlation refs are shareable.
2. Sensitive raw logs/attributes remain under the respective owner/tenant's control.
3. Caller developers see filtered summaries/span data when policy permits.
4. Deeper inspection requires a scoped, TTL-bounded, purpose-bound grant.
5. Never pass cross-tenant data through dashboard screenshots or pasted raw logs.
6. Audit both data sharing and temporary investigation grants.

Alternatively, the Platform Team can publish **shared dependency health dashboards**, avoiding the need for every team to hold full log access to every neighbor.

### 19.2. Data Residency and Storage Location

If the organization enforces residency rules by jurisdiction, tenant, or environment, log backend routing must keep data in permitted regions. Cross-region queries or exports may be restricted even for technically privileged actors.

Never assume monitoring data can be shipped arbitrarily to any SaaS tool. Verify internal rules, vendor contracts, and data policies before integrating.

## 20. Threat Model: Common Privilege Escalation Paths

| Scenario | Risk Mechanism | Prevention and Testing |
|---|---|---|
| **IDOR/BOLA**: tamper with `serviceId` in URL | Reading out-of-scope logs | Backend object authorization on every endpoint |
| **Tenant spoofing at ingest** | Workload self-reports another tenant ID | Workload auth and trusted identity mapping |
| **Label-based scope bypass** | Query uses OR/regex to break out of selector | AST/query builders and native backend isolation |
| **Raw query endpoint bypassing PEP** | Client calls backend with shared token | Block direct endpoints, enforce backend authz |
| **Facet/count leak** | Actor reads stats on unauthorized data | Enforce scope before aggregation/autocomplete |
| **Cross-service trace leak** | Trace ID joins multi-tenant spans | Partial/redacted traces or deny whole trace |
| **Field leak in free-text message** | Logs embed tokens/PII inside strings | Data minimization, structured logs, leak detection |
| **Cache confusion** | Identical query across different actors/roles | Private caches or `no-store`, reauthorization |
| **Cursor reuse** | Sharing page token across users | Bind cursors to scope/actor/policy/version, TTL |
| **Stale JIT grant** | Grant expires while cache keeps allowing | Short TTLs, revocation/revalidation |
| **Export escalation** | Small search limit, unbounded export | Separate export permission, size/TTL/approval |
| **Support bundle contains secrets** | Zipping entire pod/env/config | Artifact allowlists, content scans, RBAC |
| **Notification contains raw logs** | Broad chat/email audience | Summaries and authenticated links |
| **Over-privileged runtime diagnostics** | `exec`/port-forward reads secrets | Kubernetes RBAC, admission, session audits |
| **Error messages reveal existence** | Differing 403/404 or autocomplete leaks | Consistent concealment per policy |
| **PDP unavailable** | Service temporarily allows all queries | Fail closed; cached decisions only per safe policy |
| **Owner transfers while old access persists** | Former owner keeps reading prod | Refresh catalog/IAM, separate owner history |
| **RUM/baggage contains personal data** | Putting user IDs in tracing context | Consent/minimization, field allowlists |

**No single control stops every vector.** Ingest isolation, identity verification, query authorization, field filtering, auditing, and governance lifecycles must work together.

## 21. Measuring Access Quality: Security Without Blocking Legitimate Debugging

An IDP must measure both **correct enforcement** and **developer experience**. If 90% of on-call responders cannot open logs during an incident, guardrails may be miscalibrated; if every developer can pull production heap dumps, access control has failed elsewhere.

| Metric | Question |
|---|---|
| % log/trace queries with valid PEP/PDP decisions and audits | Are all read paths guarded? |
| % ingested data with verified tenant/service/env mapping | Is telemetry mislabeled? |
| Denied queries from cross-tenant/IDOR attempts | Are boundary probes or UX scope bugs occurring? |
| Mismatches between app attrs and trusted deployments | Is spoofing or misconfiguration happening? |
| Rate of fake test tokens appearing in ingest or responses | Do redaction/minimization controls work? |
| Time from alert to first authorized log read | Can on-calls self-diagnose quickly? |
| % JIT grants revoked/expired on time | Are temporary privileges disciplined? |
| % runbooks requiring ungranted permissions | Are escalation paths realistic? |
| Query timeout, 429, and backend overload rates | Is access reliable and cost-bounded? |
| % exports with owner, TTL, audit, and artifact policies | Are data copies governed? |
| % partial/redacted traces understood accurately | Do users recognize investigation limits? |
| Task completion time to find error codes/traces | Is self-service DX improving? |

**Never judge individuals on raw denied-query counts alone.** Denials can stem from UI bugs, changing permissions, or risky behavior; investigate with context while respecting privacy.

## 22. End-to-End Security and Functional Testing

Checking that the portal hides a log button is not enough. Exercise **direct APIs, CLI, protected backends, exports, and incident JIT flows** across multiple actors, tenants, and environments.

### 22.1. Test Matrix

| Test Case | Expected Result | Verification Point |
|---|---|---|
| Developer on owner team reads staging logs | Allowed, matching service/env data | Server-side authz and projection |
| Non-team developer opens same URL | Denied or existence concealed | No log metadata leaked |
| Two tenants share `billing-api` name | Records stay isolated | Verified tenant + catalog ID |
| User alters `environment=production` in query | Cannot escalate rights | Decision evaluated on new target object |
| User alters `serviceId` to another service | No data exposed | BOLA/IDOR test |
| Injects OR/regex into raw query | Cannot escape scope | Query parser/backend isolation |
| Queries `count` or autocomplete out of scope | Resource existence concealed | Scope before aggregation |
| Pagination cursor reused by another actor | Rejected | Cursor binding/TTL |
| Appends `?debug=true` for raw body | Still blocked by policy | No bypass paths |
| App self-reports another tenant at OTLP ingest | Blocked/quarantined/safely normalized | Trusted identity mapping |
| Collector lacks K8s association | Metadata drift alerted; never misattributes owner | Pipeline monitoring |
| Viewer opens cross-team trace | Sees only allowed spans/summaries | Per-resource trace policy |
| Viewer opens another tenant's trace | Blocked | Trace ID never acts as capability |
| Log contains fake test token | Absent from unauthorized responses; leak detected | Pre/post-ingest data tests |
| Message field contains fake PII | Content policy applied properly | Does not rely solely on regex |
| Export attempted with search-only role | Denied | Separate permission |
| Authorized export exceeds byte/time limit | Bounded/warned | Max scope and audits |
| Export download link expired | Access denied | Artifact TTL/revocation |
| Portal/CLI/API with identical actor/scope | Equivalent decisions | Policy parity |
| Role revoked while portal session open | Next GET denied | Server-side reauthorization |
| Owner changes post-grant | Permissions update per policy and active grant rules | Owner history vs. current authz |
| JIT grant expires past TTL | Cannot keep reading production | Revocation/expiry |
| Incident JIT grant revoked early | New queries blocked | Server grant validation |
| PDP temporarily unavailable | Never fails open to allow | Fail-closed test |
| Shared cache between two actors | Never serves actor A's data to B | Cache keys/`no-store` |
| `304 Not Modified` after losing access | Cannot bypass authz | Check prior to conditional response |
| Verbose/debug CLI mode | Never prints bearer tokens/raw secrets | Output sanitization |
| Alert notification to broad chat | Safe summary/links only | No raw logs/PII |
| Direct `kubectl logs` by low-privilege user | Cannot bypass gateway | K8s RBAC and API access |
| `exec`/heap dump with only `logs.read` | Denied | Distinct privileged operations |
| Security audit logs queried by service developer | Denied | Separate data class |
| Synthetic smoke test under trace sampling | Does not misdiagnose missing trace | Test profile/collector checks |
| Data retention expires | Records gone per policy with lifecycle state | Storage/backup/export checks |

### 22.2. Fake Secret Leak Test

Create a **fake** marker string such as `FAKE_TOKEN_FOR_TEST_ONLY_9B2E`, send it in a test request, and verify that:

1. Structured loggers omit sensitive fields at the source.
2. Tracing instrumentation does not copy raw headers/payloads onto spans.
3. The ingest pipeline does not leak the value into lower-trust backends.
4. Low-role queries never return the value, even inside `message`.
5. Alert annotations, CLI debug output, browser analytics, and exports are checked.
6. Any detected leak generates a security finding/incident per workflow.

**Never use real tokens as test fixtures.** If testing a raw-log quarantine path, generate test data inside isolated environments and purge per policy.

## 23. Common Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Hiding log links only in the portal UI | API/curl still retrieves data | PEP at backend and storage |
| `developer` role reads all tenant logs | Cross-team data leaks | Tenant + catalog + env scoping |
| Using `service.name` as sole authz key | Collisions or renames | Stable catalog ID, trusted mappings |
| Trusting `tenantId` from OTLP resources | Tenant spoofing | Authenticated workload mappings |
| Granting raw logs via dashboard permissions | Over-privileged sensitive access | Data-class-level authorization |
| Granting bulk export via `logs.search` | Mass exfiltration | Separate permissions, artifact controls |
| Relying solely on regex for secrets | Misses non-standard secrets | Data minimization and defense in depth |
| Returning full trace and hiding spans in frontend | Unauthorized data still transmitted | Server-side partial/redacted traces |
| Treating trace/correlation IDs as tokens | BOLA/leaks | Object/scope authorization |
| Caching results without viewer context | Cross-tenant leaks | `no-store` or auth-aware cache keys |
| Leaving JIT tokens valid endlessly post-incident | Privilege persistence | TTLs, revocation, rechecks |
| Skipping access audits for “read-only” logs | Unauditable reads/exports | Dedicated audits for sensitive reads |
| Storing raw PII queries inside audits | Audits become leak vectors | Minimal metadata/query fingerprints |
| Equating `kubectl exec` with `kubectl logs` | Reading memory/secrets, side effects | Separate runtime permissions |
| Accepting `team=payments` filter from clients | Clients alter filters to bypass scope | Server-bound enforced predicates |
| Running facet/count queries before authz | Information disclosure | Scope before all aggregations |
| Allowing queries on `PDP` outage for convenience | Fail open | Fail closed; controlled emergency grant path |
| Not reviewing access after owner transfers | Former owners read prod | Revalidation and grant lifecycles |
| Embedding tokens in incident log links | Capability leaks via chat/referrers | Authenticated URLs without secrets |
| Zipping entire namespaces in support bundles | Copies secrets and configs | Bundle manifest allowlists and reviews |

## 24. Access Policy Design Checklist for Golden Paths

Before publishing “Create HTTP service,” “Create worker,” “Provision database,” or “Create preview environment” actions, Platform Engineering should confirm:

1. **Data classes:** are metrics, safe logs, raw logs, traces, security events, profiles, heap/core dumps, and live diagnostics separated?
2. **Resource scope:** do tenant, catalog ID, environment, component, cluster, and runtime mappings come from trusted sources?
3. **Principal:** are human/workload identities verified via IdP/IAM, blocking client-asserted roles/tenants?
4. **Authorization:** are RBAC + ABAC/ownership, operation, and expiry enforced at the backend?
5. **Trusted ingest:** do Collectors/gateways map workload → tenant/service/env and handle conflicting metadata?
6. **Backend enforcement:** do query/search/facet/export/autocomplete/trace viewers share the same boundaries?
7. **Field protection:** do logs/spans enforce allowlists, secret minimization, projections, and leak tests?
8. **Deep links:** do catalog/alert URLs preserve scope without credentials and re-authenticate on open?
9. **Production:** are JIT workflows, approvals where needed, TTLs, revocations, and audited break-glass paths in place?
10. **Live diagnostics:** do `exec`, port-forwarding, and heap dumps require distinct operations/roles/sessions rather than inheriting log-read access?
11. **Query budget:** are row/time/byte limits, rate limits, freshness indicators, and cache policies defined?
12. **Exports:** are separate permissions, secured artifact stores, retention, and download audits enforced?
13. **Cross-service traces:** are partial/redacted views or safe denials enforced when spans cannot be safely separated?
14. **Audit:** are granted/denied reads, exports, and temporary grants logged without storing raw secrets?
15. **Lifecycle:** do owner transfers, renames, tenant moves, and policy updates trigger revalidation/reconciliation?
16. **Developer experience:** can developers quickly find logs for their staging service and understand how to request production access when genuinely needed?
17. **Tests:** are multi-tenancy, IDOR, query escapes, leaks, stale grants, cross-tenant traces, caches, and PDP outages tested?

### Hands-On Exercise: Debugging an Incident Across Multiple Teams

The IDP hosts three services:

- `billing-api` owned by `team-payments`, running in `staging` and `production`.
- `auth-service` owned by `team-identity`, shared across teams.
- `invoice-worker` owned by `team-payments`, running async jobs and calling a service in another tenant.

A `team-payments` developer holds routine staging access. When production `billing-api` errors out, the on-call opens incident `inc_1042` and needs logs/traces. Build a matrix **actor × operation × data class × service × environment × purpose × decision × obligations** for these scenarios:

**A.** The developer reads structured staging logs of `billing-api` via portal and CLI. Read access must match when actor/context are equivalent, without returning raw credentials.

**B.** An off-duty developer alters the URL to `production` and queries. The backend must deny or require temporary authorization rather than relying on a hidden portal button.

**C.** An on-call responder holds a 1-hour incident JIT grant to read production safe logs of `billing-api`. Opening a trace containing `auth-service` spans only returns permitted data—never treating the trace ID as blanket permission.

**D.** A workload spoofs another team's `internal.platform.tenant.id` and `service.name` over OTLP. The telemetry gateway checks workload-identity mappings and blocks, quarantines, or safely normalizes.

**E.** A platform operator wants a production heap dump. This requires a **separate diagnostic operation**, preconditions, narrow scope, TTL, artifact security, approval per policy, and auditing—never `logs.read`.

**F.** A user holds an old log export link whose grant was revoked. The download endpoint must deny access or expire the artifact rather than relying on URL obscurity.

**G.** The Collector stops shipping logs during an incident. The portal must show `telemetry unavailable/stale` rather than interpreting empty search results as a bug-free app.

Exercise deliverables should include **ingest and query enforcement architecture**, **policy JSON/YAML** for staging and production, a **JIT grant workflow**, an example **safe log API response**, and at least ten tests covering **IDOR, multi-tenancy, redaction, partial trace views, exports, revocation, role changes, backend outages, and access audits**.

**Scoped access to logs and diagnostic data is what keeps an IDP both genuinely self-service and secure.** When the platform combines trusted resource identities, operation- and data-aware RBAC/ABAC, field-level protection, auditable temporary grants, and backend enforcement across all query paths, developers can debug rapidly within their boundaries without exposing neighboring teams' data or opening unnecessary runtime privileges.
