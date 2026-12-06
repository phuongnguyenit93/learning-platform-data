# Separating Shared Observability Platform Responsibilities from Business Monitoring

An organization runs hundreds of internal services, multiple development teams, and a Platform Team operating a shared observability platform. The Platform Team provides OpenTelemetry Collectors, metrics/logs/traces backends, dashboard templates, alert routing, service catalog integration, and access policies. One day, dashboards show successful payment transactions climbing sharply, while the finance team discovers recorded revenue is far lower. The telemetry platform looks green: Collectors are healthy, queries run fast, and no infra alerts fired. The flaw lies in how `billing-api` emits business events: a new code branch logs accepted operations instead of committed transactions.

If the Platform Team is tasked with “monitoring everything,” they end up guessing the semantics of hundreds of business workflows without owning the code or source data. If each service team builds its own pipeline, every team runs a separate metrics, logging, and alerting stack, multiplying cost and risk. A clear boundary is essential: **the platform provides shared observability capabilities and guardrails; product teams own the semantics, outcomes, and business risks of their services**. Both sides share responsibility for telemetry contracts, diagnosability, and incident response.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is built as an internal product enabling developers to create services, provision resources, and deploy via paved paths. The service catalog manages identities, owners, and dependencies; templates/golden paths provide instrumentation; self-service APIs and policies govern actions; the Platform Team operates shared capabilities. The **Application Observability** chapter must clarify who provides the road, who defines “good service,” who goes on call during incidents, and who owns improving user outcomes.

This lesson defines an operating model between the Platform Team and product/service teams: ownership boundaries, RACI, service catalog, telemetry contracts, business observability, SLIs/SLOs, dashboards, alerts, runbooks, incident handoffs, data governance, cost attribution, exception management, and effectiveness metrics. Roles and configurations serve as a reference model to adapt to your organization's scale, on-call structure, service management tools, and internal obligations.

## 1. Why Separate Responsibilities?

Observability spans a chain of capabilities from code emitting signals to accountable humans acting on evidence. Part of that chain is shared; part is specific to each product.

A **shared observability platform** typically includes:
- Collectors, gateways, ingestion, storage, querying, indexing, and alert evaluation.
- SDK/instrumentation defaults, telemetry schemas, service identity, and resource metadata.
- Dashboard/alert templates, service catalog integration, and discovery.
- RBAC/ABAC, tenant isolation, redaction, retention, query limits, and audits.
- Pipeline SLOs, capacity, upgrades, backup/restore, and platform on-call.
- Documentation, golden paths, APIs/CLIs, and developer support.

**Service-level business monitoring** typically includes:
- Defining meaningful user journeys and business transactions.
- Defining good/bad outcomes, business events, correctness, and freshness.
- Selecting SLIs/SLOs aligned with service and user contracts.
- Instrumenting code paths, dependencies, and asynchronous workflows.
- Product dashboards, user-impact alerts, and domain-specific runbooks.
- Impact analysis, mitigation, and post-incident improvements.

| Question | Shared Observability Platform | Product / Service Team |
|---|---|---|
| Who operates Collectors and backends? | Primary owner | Consumer; supplies requirements |
| Who defines business success? | Provides framework | Primary owner |
| Who maintains default SDKs/schemas? | Primary owner | Adopts, gives feedback, upgrades |
| Who sets payment SLOs? | Provides tooling/guidance | Primary owner with stakeholders |
| Who detects Collector outages? | Primary owner | Reports impact and uses fallbacks |
| Who detects broken transactions? | Provides telemetry capability | Primary owner |
| Who routes alerts to on-call? | Operates routing engine | Registers owners and schedules |
| Who fixes service code bugs? | Supports capabilities/shared dependencies | Primary owner |
| Who fixes backend query issues? | Primary owner | Provides evidence/impact |
| Who owns sensitive telemetry emitted by apps? | Guardrails and pipeline controls | Source data minimization, semantics, domain compliance |

**Owning a capability does not mean owning every outcome measured by that capability.** The Platform Team ensures the telemetry platform ingests, stores, queries, and protects data per contract. Product teams ensure their business signals carry accurate meaning and reflect real user outcomes.

## 2. Two-Domain Ownership Model and Shared Contracts

A clear way to structure this is into three domains:

1. **Platform-owned capabilities:** shared infrastructure and platform operations.
2. **Service-owned observability:** instrumentation and behavioral interpretation of individual services.
3. **Joint contracts:** shared rules both sides agree upon for integration and operation.

~~~mermaid
flowchart TB
    subgraph SERVICE["Product / Service Team Ownership Domain"]
      A["Business events and domain semantics"]
      B["Service instrumentation and dependency context"]
      C["Service SLI/SLO and business dashboards"]
      D["Service alerts, runbooks and on-call"]
      A --> B --> C --> D
    end
    subgraph SHARED["Shared Contracts and Joint Responsibilities"]
      E["Service catalog identity and ownership"]
      F["Telemetry schema / profile / version"]
      G["Access, data classification and retention"]
      H["Incident handoff and dependency map"]
    end
    subgraph PLATFORM["Platform Team Ownership Domain"]
      I["SDK defaults / collectors / gateways"]
      J["Storage / query / alert infrastructure"]
      K["Golden paths / portal / API / CLI"]
      L["Platform SLO / capacity / upgrades"]
      I --> J
      K --> I
    end
    B <--> F
    C <--> E
    D <--> H
    G <--> J
    F <--> I
~~~

Boundaries need not mirror org charts identically. Some organizations run a dedicated Observability Platform Team; others house SRE Enablement inside Developer Platform. What matters is that **every capability has one ultimately accountable owner**, clear consumers, and defined collaboration workflows.

### 2.1. The Platform Team Is Not a NOC for Every Service

If every product alert lands on the Platform Team, service owners lose operational ownership. The Platform Team becomes a bottleneck forced to interpret domains without deep context.

Conversely, service teams should not manage their own Collector clusters or storage backends just to get custom dashboards. Shared capabilities should run as internal products with SLAs/SLOs, roadmaps, support channels, and stable interfaces.

### 2.2. No Absolute Silos

A shared dependency like a managed database, identity service, or event broker may belong to a separate platform or domain team. The product team still owns caller experience; the dependency owner owns capability reliability; the Observability Platform provides telemetry plumbing. Incidents require clear coordinators and handoff rules instead of arguing “whose team owns the bug.”

## 3. Defining Roles and Accountable Owners

A minimal operating model might include these roles:

| Role | Primary Responsibilities | Decisions Owned |
|---|---|---|
| **Observability Platform Team** | Operates telemetry control/data planes and access experience | Backends, Collectors, SDK defaults, query services, platform SLOs |
| **Developer Platform Team** | Service catalog, templates, self-service workflows, paved roads | Golden paths, lifecycles, service onboarding, policy integration |
| **Product/Service Team** | Code, domain semantics, business outcomes, service reliability | Business events, service SLIs/SLOs, alerts, runbooks |
| **Service owner** | Accountable for a catalog service | Owner metadata, operational readiness, risk acceptance |
| **On-call engineer** | Triages and mitigates within shift/scope | Operational decisions during incidents |
| **Domain/data owner** | Business data meaning and quality | Event correctness, data freshness/completeness |
| **Security/privacy/data governance** | Data, access, and retention policies | Data classification, access bounds, retention obligations |
| **Incident commander/coordinator** | Coordinates multi-team incidents | Severity, communications, action coordination |
| **Platform consumer/developer** | Uses capabilities, reports usability/integration issues | Requirements, feedback, contract compliance |

One person may wear multiple hats in smaller organizations without blurring accountability. The service catalog must reflect the **operational owner**, not merely whoever initialized the repository or their manager.

### 3.1. The Platform Team Owns the Observability Product

The platform needs:
- Product vision and roadmap.
- Supported telemetry profiles and compatibility policies.
- Ingestion/query/availability SLOs.
- On-call rotation and incident response for the shared platform.
- Documentation, onboarding, and support.
- Cost models, quotas, and capacity planning.
- Security controls, retention, and lifecycles.
- Deprecation/migration paths for SDKs, schemas, and APIs.

The Platform Team should also track developer experience like an internal customer product: integration time, step counts, configuration errors, self-service rates, and dashboard trustworthiness.

### 3.2. Service Teams Own Business Questions

Service teams must answer:
- Why do users call this service?
- What constitutes an accurate, failed, slow, or missing result?
- Which requests/jobs enter the SLI denominator?
- Which dependencies affect user outcomes?
- Which alerts truly warrant waking an on-call?
- Which runbook steps mitigate impact safely?
- What data may be logged and who may view it?

None of these answers can be derived generically from CPU, pod readiness, or HTTP status codes.

## 4. The Service Catalog Connects Both Domains

The service catalog should serve as the managed source of truth for service identity and accountability. It enables the Platform Team to automate telemetry while helping service teams preserve accurate context.

A minimal catalog entry:

~~~yaml
# Service catalog pseudoconfiguration.
service:
  id: svc_billing_01
  name: billing-api
  description: API handling payments and invoicing
  lifecycle: production
  owner:
    teamId: team-payments
    operationalOwner: payments-oncall
    escalationPolicy: oncall://payments-primary
  repository: repo://payments/billing-api
  environments:
    - staging
    - production
  workloadProfiles:
    - http-service
    - async-worker
  dependencies:
    - serviceId: svc-auth_01
      relationship: synchronous
    - resourceId: db-payments-prod
      relationship: datastore
  observability:
    profile: http-service-v2
    dashboard: dashboard://svc_billing_01
    runbook: runbook://billing-api/production
    sloRef: slo://svc_billing_01/production
~~~

URIs are illustrative logical identifiers. Catalogs require validation, owner reviews, and lifecycle events; an unvalidated YAML file in a repo cannot guarantee accurate routing.

### 4.1. Who Owns Which Catalog Fields?

| Catalog Field | Primary Owner | Contributor |
|---|---|---|
| Service ID/name/repository | Developer Platform / Catalog owner | Service team confirms |
| Operational owner/on-call | Service team | Platform integrates resolver |
| Workload profile | Service team selects | Platform defines profiles |
| Telemetry profile version | Platform publishes | Service team upgrades |
| Business SLI/SLO references | Service team | Platform provides engine |
| Shared dependency map | Both service owners | Catalog automation |
| Data classification | Data owner / service team | Security/privacy review |
| Dashboard/runbook links | Service team for domain content | Platform supplies templates |
| Lifecycle/retirement | Service team declares | Platform automates cleanup |

### 4.2. Owner Resolution Must Have a Fallback

If an owner is invalid or an on-call rotation is unregistered, alerts must never vanish. The catalog needs explicit fallback triage, metadata quality findings, and remediation prompts. The Platform Team owns the resolver and delivery mechanics; service teams must keep ownership data accurate.

## 5. Platform Observability Contracts vs. Service Observability Contracts

Both sides need a versioned integration contract instead of an untested wish list.

### 5.1. Platform Contract

The platform publishes:
- Supported SDKs/export protocols and versions.
- Required resource attributes and service identities.
- Collector endpoints, auth, and network requirements.
- Metric/log/trace schema constraints.
- Quotas, payload/attribute limits, and cardinality guidance.
- Ingestion/query freshness expectations.
- Retention, access models, and data classifications.
- Dashboard/alert APIs, links, status, and error semantics.
- Deprecation, compatibility, and support windows.

### 5.2. Service Contract

The service team publishes:
- Service identity and workload profiles.
- Business events/outcomes and definitions.
- Meaningful service metrics, logs, and spans.
- SLIs/SLOs, eligible populations, and exclusions.
- Owners/on-call rotations, alerts, and runbooks.
- Data minimization and classifications.
- Expected cadences, freshness/completeness, and business deadlines.
- Dependency maps and impact propagation.

### 5.3. Illustrative Integration Contract

~~~yaml
observabilityContract:
  version: 2
  service:
    catalogEntityId: svc_billing_01
    ownerTeamId: team-payments
    workloadProfile: http-service
  platformRequirements:
    telemetryProtocol: otlp
    requiredResourceAttributes:
      - service.name
      - service.namespace
      - deployment.environment.name
    maxAttributeBytes: 4096
    metricsLabelPolicy: bounded-labels-v2
    accessPolicy: service-scope-v3
    retentionProfile: production-operational-v2
  serviceResponsibilities:
    businessOutcomeMetric: billing_payment_operations_total
    sliDefinitionRef: sli://billing/payment-completion-v1
    sloDefinitionRef: slo://billing/payment-completion-v1
    runbookRef: runbook://billing/payment-failure/v2
    onCallPolicyRef: oncall://payments-primary
  validation:
    - catalogIdentityVerified
    - telemetrySchemaValid
    - ownerResolvable
    - businessSliDefined
    - runbookAccessible
~~~

This is a pseudo-schema. The platform must implement validators and clear error messages—for instance, missing a business SLI may block production promotion per policy, whereas missing optional dashboards may warn during onboarding.

## 6. Shared Signals vs. Business Signals

Not all metrics share the same domain of meaning.

| Signal | Examples | Content Owner | Platform Support |
|---|---|---|---|
| **Infrastructure health** | Node CPU, memory, disk, Collector queues | Platform/infra owner per resource | Ingest, dashboards, alerting |
| **Runtime health** | GC pauses, thread pools, pod restarts | Service/runtime owner; platform supplies agents | SDKs/exporters/schemas |
| **Service behavior** | Request rate, errors, latency | Service team | RED templates, storage, queries |
| **Business outcome** | Payment committed, invoice issued, order fulfilled | Domain/product team | Event pipelines, metric APIs, dashboards |
| **Data quality/freshness** | Ledger completeness, output age | Data/domain owner | Pipeline health capabilities |
| **Platform health** | Ingest success, query latency, rule evaluation lag | Observability Platform Team | Backends and SLO tooling |
| **Security/audit** | Access decisions, policy violations | Security/data owner | Protected storage, access audits |

### 6.1. Shared Infrastructure Signals Never Replace Business Outcomes

For instance:
- Successful Collector exports do not prove payments committed.
- Available database connection pools do not prove account balances are right.
- HTTP 200 does not prove an invoice was issued.
- Low queue depth does not prove producers are sending all events.
- Fast dashboard queries do not prove data is complete.

The platform supplies the machinery to collect business metrics, while **domain owners define meaning and authoritative sources**.

### 6.2. Do Not Force Business Signals into Generic Labels

A payment has domain-specific states, a shipment has deadlines, and a data pipeline has completeness. Never cram every domain into arbitrary labels on one generic metric. Maintain bounded schemas, event taxonomies, and versioned ownership.

## 7. Separate Observability Platform SLOs from Service SLOs

A common mistake is applying one SLO across both the telemetry platform and monitored services. They measure different targets.

| SLO | Target | Example |
|---|---|---|
| **Platform ingestion SLO** | Telemetry acceptance | 99.9% of valid contract records accepted |
| **Platform query SLO** | Query responsiveness | 99.9% of bounded queries finish under threshold |
| **Platform freshness SLO** | Telemetry latency | 99% of profile signals searchable within budget |
| **Service availability SLO** | Behavior to callers | 99.9% of eligible requests succeed |
| **Business completion SLO** | Domain outcome | 99% of valid payments commit on time |
| **Data freshness SLO** | Output recency | 99% of batch outputs fresh before deadline |

For example, the platform query SLO can pass while `billing-api` stops emitting business events. Conversely, the payment service can run smoothly while the telemetry backend fails. Dashboards must display **service impact** separately from **confidence/data availability**.

### 7.1. Platform SLOs Do Not Guarantee Catching Every App Bug

The observability platform can guarantee accepting and storing valid records under contract, yet cannot guarantee a service emits accurate business events if code lacks instrumentation. State this boundary clearly in onboarding docs.

### 7.2. Service SLOs Should Not Silently Fail Due to Platform Telemetry Loss

If an SLI depends on the telemetry platform and the pipeline drops data, service SLOs lack sufficient evidence. Define missing-data semantics, independent sources, or reconciliation—never treat sampleless windows as 100% good or quietly drop them from denominators undocumented.

## 8. Who Defines SLIs/SLOs and Who Operates the Tooling?

An effective division:

- The Platform Team provides the SLO engine, recording-rule framework, dashboard templates, query semantics, and error-budget visualizations.
- Service teams define user journeys, eligible requests, good/bad events, objectives, and exclusions.
- Product/domain stakeholders validate that quality targets match user expectations.
- Service owners maintain definitions as contracts or workflows evolve.
- The Platform Team ensures calculation engines follow contracts and flag insufficient pipeline data.

Example business SLI:

~~~text
Eligible payment:
  Valid payment request passing validation with a unique payment intent.

Good outcome:
  Ledger commit succeeds exactly once within 30 seconds,
  excluding requests rejected for invalid input data.

SLI:
  Good eligible payment intents / all eligible payment intents.

SLO:
  99.95% over a rolling 28-day window (illustrative).
~~~

This definition belongs to the service/domain owner. The platform merely supplies counting, querying, and reporting tools. Finance/product teams confirm the ledger event as source of truth; never let the Observability Platform decide on its own that HTTP 202 counts as a settled payment.

## 9. Instrumentation: Platform Provides Defaults, Service Teams Provide Semantics

Instrumentation must standardize enough for platform operations without forcing one business model onto every service.

### 9.1. Platform-Provided Defaults

- Supported SDKs and auto-instrumentation.
- Resource attributes and service identities.
- HTTP/RPC/database/queue instrumentation baselines.
- Structured logging formats and correlation.
- Propagation policies and exporter configurations.
- Sampling defaults, payload/attribute caps.
- Health endpoints and telemetry self-checks.
- Base dashboard profiles and runbook skeletons.

### 9.2. Service-Owned Instrumentation

- Business transaction boundaries.
- Domain event names and outcomes.
- Correctness, idempotency, and terminal job states.
- Domain-specific dependency semantics.
- SLI numerators and denominators.
- Business dashboards and actionable alerts.
- Domain-safe logging and data classifications.
- Custom runbook mitigations.

### 9.3. Example Business Event

~~~json
{
  "event.name": "billing.payment.completed",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "payment.outcome": "committed",
  "payment.channel": "card",
  "duration_ms": 842,
  "operation_ref": "op_8b42f0",
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31"
}
~~~

This event is illustrative. Keep payment/customer identifiers out of metric labels and logs unless genuinely needed and permitted. Domain owners define “completed,” authoritative sources, and retry deduplication.

## 10. Dashboards: Platform Provides the Frame, Service Teams Tell the Story

A strong dashboard has two layers:

**Platform-generated overview**:
- Service identity, owner, environment, and profile.
- Baseline traffic/error/latency panels.
- Resource/runtime health.
- Pipeline freshness and telemetry status.
- Deployment markers and links to logs/traces/runbooks.
- Data quality and access status.

**Service-owned domain view**:
- Business outcomes and funnels.
- Transaction correctness, completion, and freshness.
- Domain-specific dependencies.
- Key workflows and terminal states.
- Breakdowns required for product/operations.

| Panel | Owner | Question Answered |
|---|---|---|
| Collector export lag | Platform | Is telemetry reaching backends on time? |
| Query latency | Platform | Are dashboards queryable? |
| CPU/memory/pod health | Runtime/infra owner | Are workloads saturating? |
| HTTP RED | Service team, platform template | Is the API serving callers? |
| Payment completion | Product/domain team | Are payments committing accurately? |
| Invoice freshness | Data/service owner | Is recent data meeting deadlines? |
| Dependency latency | Dependency owner + caller | Are dependencies slowing down? |
| SLO/error budget | Service owner | Are user-facing objectives met? |

### 10.1. Avoid Bloated Central Dashboards

The Platform Team should provide base dashboards and extension slots rather than cramming every domain metric onto one company-wide dashboard. Service teams own business views while the catalog provides unified navigation and context.

### 10.2. Dashboards Have Contracts

Every panel requires an owner, unit, query scope, freshness semantics, labels, no-data behavior, and clear purpose. When metrics rename or SLI versions change, manage dashboard migrations explicitly rather than letting blank panels turn green.

## 11. Alerting: Separate Platform Alerts from Service/Business Alerts

| Alert Family | Examples | Primary Owner | Routing |
|---|---|---|---|
| Telemetry ingestion | Collector queues, exporter failures | Observability Platform | Platform on-call |
| Backend availability | Storage/query outages | Observability Platform | Platform on-call |
| Alert engine | Rule evaluation lag | Observability Platform | Platform on-call |
| Service SLO burn | API errors/latency | Service team | Service on-call |
| Business outcome | Payment completion drops | Product/service team | Domain on-call |
| Data freshness | Invoice outputs overdue | Data/service owner | Data pipeline on-call |
| Shared dependency | Database/broker degradation | Dependency owner | Dependency on-call + affected services |
| Data contract violation | Missing/invalid event schemas | Producer/service owner | Service team, with platform pipeline support |

### 11.1. Operating the Alert Engine Does Not Mean Owning Every Alert

The Platform Team owns alert evaluation/routing infrastructure, delivery, and deduplication. They are not automatically responsible for fixing every alert emitted by that engine. **Rule owners and rule-engine operators are distinct roles.**

### 11.2. Service Teams Must Own Actionable Alerts

Service teams should never route a “business transaction failed” alert to the Platform Team simply because the platform hosts dashboards. Every rule needs a domain owner, runbook, severity, SLI, and evidence.

### 11.3. Shared Dependency Alerts Need Impact Context

Database owners may receive storage saturation alerts while callers receive user-facing SLO alerts. Incident coordinators connect symptoms without absolving individual services from protecting their users.

## 12. Runbooks: Platform Runbooks and Service Runbooks

The two complement one another.

| Type | Contents | Owner |
|---|---|---|
| Platform runbook | Collector down, ingestion lag, storage full, query unavailable, alert engine failures | Observability Platform |
| Service runbook | Payment failures, API latency, business event mismatches, queue backlogs | Service/product team |
| Dependency runbook | DB failovers, broker lag, identity outages | Dependency owner |
| Cross-team incident guide | Escalations, coordinators, communications, evidence handoffs | Incident management / participating teams |

A service runbook may say “check Collector health” and link to the platform runbook, while still documenting user impact, safe mitigations, and recovery criteria.

### 12.1. Handoffs Require Evidence

When suspecting a platform issue, service teams should supply:
- Service ID/environment and timeframe.
- Signal type and expected cadence.
- Last event/observed/ingest timestamps.
- Shareable trace/log correlation refs.
- User-facing impact and synthetic results.
- Deployment/collector versions.
- Query errors or pipeline findings.

The Platform Team responds with ingest/query/collector health and blast radius. Never force service teams to paste raw customer payloads into shared tickets.

## 13. Incident Response: Impact Owners and Dependency Owners

Multi-team incidents still require one clear coordinator and decision-maker.

~~~mermaid
sequenceDiagram
    participant User as User
    participant Svc as Service On-call
    participant Plat as Observability Platform
    participant Dep as Dependency Owner
    participant IC as Incident Coordinator

    User->>Svc: Report payment failures
    Svc->>Svc: Verify business SLI and impact
    Svc->>Plat: Share telemetry freshness/query evidence
    Plat-->>Svc: Confirm ingest and query paths healthy
    Svc->>Dep: Escalate database latency evidence
    Dep-->>Svc: Investigate dependency
    Svc->>IC: Open coordinated incident across teams
    IC->>Svc: Coordinate mitigation and communications
    IC->>Plat: Monitor telemetry integrity
    IC->>Dep: Track dependency recovery
    Svc-->>User: Verify business outcome recovery
~~~

### 13.1. Coordination Principles

- **Service owners** confirm user impact and protect callers.
- **Platform owners** fix telemetry platform faults and communicate blind spots.
- **Dependency owners** maintain reliability of shared dependencies.
- **Incident coordinators** drive severity, communications, timelines, and action ownership.
- Each team confirms “our piece is resolved” with evidence; never close an entire incident merely because one subsystem turned green.

### 13.2. Concurrent Incidents

If `billing-api` fails while the telemetry backend also fails, rely on multiple evidence sources: synthetic checks, client reports, dependency metrics, or business reconciliation. The Platform Team cannot claim a service is healthy simply because their backend is unavailable. Service teams use pre-designed fallback evidence and record confidence levels.

## 14. RACI for Observability Activities

RACI distinguishes Responsible (executes), Accountable (ultimately owns), Consulted, and Informed. Every activity should have one clear Accountable owner under your governance model.

| Activity | Observability Platform | Developer Platform | Service Team | Domain/Data Owner | Security |
|---|---|---|---|---|---|
| Collector/backend operations | A/R | C | I | I | C |
| SDK/telemetry schema defaults | A/R | R/C | C | I | C |
| Service catalog lifecycle | C | A/R | R | I | I |
| Service identity mapping | R | A | R | I | C |
| Business event semantics | I | I | R | A | C |
| Service SLIs/SLOs | C | I | A/R | C/A per domain | I |
| Platform SLOs | A/R | C | I | I | C |
| Service dashboards/runbooks | C | I | A/R | C | I |
| Platform dashboards/runbooks | A/R | C | I | I | C |
| Alert routing engine | A/R | R/C | C | I | I |
| Business alert rules | C | I | A/R | C | I |
| Access/retention guardrails | R | C | R | C | A/C |
| Cost allocation model | R | A/C | C | I | I |
| Service cost remediation | C | I | A/R | I | I |
| Shared dependency incidents | C | I | R | I | I |
| Platform incidents | A/R | C | I | I | C |
| Service incidents | C | I | A/R | C | I |
| Telemetry data leaks | R | C | R | C | A |

This table is a starting point. Accountability for data governance, service catalogs, and chargeback may sit elsewhere depending on your org. **Never use RACI to dodge real-time incident responsibility**; pair it with concrete escalation paths and per-system owners.

## 15. Self-Service APIs: Platform Provides Capabilities, Service Teams Declare Intent

The IDP can expose APIs to register observability profiles, dashboards, and alert configurations. APIs must enforce permissions and policies rather than letting consumers write unbounded queries or route alerts to arbitrary teams.

### 15.1. Registering a Telemetry Contract

~~~http
POST /v1/services/svc_billing_01/observability-contracts
Authorization: Bearer <service-owner-token>
Content-Type: application/json

{
  "environment": "production",
  "workloadProfile": "http-service-v2",
  "businessSignals": [
    {
      "metric": "billing_payment_operations_total",
      "purpose": "payment-completion-sli",
      "ownerTeamId": "team-payments"
    }
  ],
  "sloRef": "slo://svc_billing_01/production/payment-completion-v1",
  "runbookRef": "runbook://billing-api/production"
}
~~~

The server must verify:
- Is the actor authorized to manage this service's observability contract?
- Are the service and environment active and valid?
- Do metric schemas comply with label and data policies?
- Do SLO references have definitions and owners?
- Are runbooks accessible with required baseline sections?
- Are quotas, retention, and sampling valid?
- Do changes require review or approval?

### 15.2. Consumer Status API

~~~http
GET /v1/services/svc_billing_01/observability/status?environment=production
Authorization: Bearer <access-token>
~~~

~~~json
{
  "serviceId": "svc_billing_01",
  "environment": "production",
  "platformTelemetry": {
    "ingestion": "FRESH",
    "query": "AVAILABLE",
    "lastSuccessfulExport": "2026-12-01T09:15:00Z"
  },
  "serviceObservability": {
    "instrumentationContract": "VALID",
    "businessSli": "DEFINED",
    "slo": "ACTIVE",
    "runbook": "AVAILABLE"
  },
  "ownership": {
    "teamId": "team-payments",
    "onCall": "RESOLVABLE"
  }
}
~~~

This response separates platform telemetry status from service observability readiness. It does not assert payment business outcomes are green—that belongs to dedicated domain SLIs/dashboards.

## 16. Golden Paths: Building Accountability into Onboarding

A golden path should help developers complete their responsibilities while understanding what the platform supplies.

### 16.1. Onboarding Flow

~~~mermaid
flowchart TD
    A["Developer selects service template"] --> B["Catalog creates service ID and owner"]
    B --> C["Platform attaches SDK, Collector config, and base dashboard"]
    C --> D["Service team adds domain events and SLIs"]
    D --> E["Contract validation: schema, access, retention, labels"]
    E --> F{"Operational readiness passed?"}
    F -->|No| G["Portal pinpoints gaps and owners"]
    G --> D
    F -->|Yes| H["Deploy via pipeline"]
    H --> I["Synthetic + telemetry freshness checks"]
    I --> J["Service dashboard and on-call routes active"]
    J --> K["Developer self-operates and gives feedback"]
~~~

### 16.2. Do Not Force Identical Business SLIs on Every Service

HTTP APIs, scheduled batches, and preview environments have different needs. Golden paths supply workload-specific profiles while domain teams define outcomes. A preview needs no production payment SLO; a batch data product needs completeness/deadline SLIs instead of request availability.

### 16.3. Operational Readiness Checklist by Profile

- HTTP API: request RED, business outcomes, SLOs, synthetic probes, dependency map.
- Worker: terminal job outcomes, queue age, retries/dead-letter, completion deadlines.
- Batch: schedule, run start/complete, data freshness, completeness.
- Preview: provision time, smoke tests, TTL, cleanup, and ownership.
- Shared platform service: platform SLOs, capacity, multi-tenant isolation, escalation.

## 17. Data Governance: Platform Guardrails, Domain Ownership

The Observability Platform enforces redaction, retention, RBAC/ABAC, cardinality, and export controls. Yet service/domain owners must decide **which data is meaningful and permitted for emission** under org policy.

| Decision | Platform | Service / Domain Owner |
|---|---|---|
| Structured logging schema | Provides standard and validator | Picks safe required fields |
| Secret/PII minimization | SDK/Collector guardrails, detection | Prevents sensitive emission at source |
| Data classification | Enforces labels/policy engine | Declares domain sensitivity |
| Retention engine | Operates TTL/archive/deletion capabilities | Confirms purpose and data requirements |
| Access control | IAM integration, PEP/PDP, audits | Identifies required service/domain roles |
| Metrics cardinality | Limits/monitoring/budgets | Chooses bounded dimensions |
| Cross-service traces | Viewer capabilities and tenant isolation | Agrees diagnostic contracts with dependencies |
| Business event correctness | Ingest infrastructure/reconciliation tools | Owns semantics and sources of truth |

Never let the platform team guess PII rules inside payment payloads, nor let service teams bypass retention/access controls for quick debugging. Exceptions need owners, reasons, scopes, expiry dates, and audits.

## 18. Costs and Showback: Shared Platform Cost vs. Service Telemetry Cost

Observability spend breaks into four buckets:
- **Shared platform baseline:** control plane, HA backends, Collector fleet, alert engine, shared dashboards, platform on-call.
- **Service-attributed consumption:** ingest bytes, active series, spans, query compute, retention tiers, exports.
- **Domain-specific additions:** custom dashboards, extended retention, high-volume event telemetry, specialized profiles.
- **Unattributed/inefficient consumption:** missing service identities, duplicate exporters, high-cardinality labels.

### 18.1. Cost Management Roles

| Activity | Platform | Service Team |
|---|---|---|
| Measure and publish unit costs | A/R | I |
| Assign default budgets/profiles | A/R | C |
| Attribute usage to service IDs | R | A/R for accurate metadata |
| Detect cardinality/volume anomalies | A/R for detection | R for instrumentation fixes |
| Justify special domain needs | C | A/R |
| Allocate shared costs | R/C | I/C |
| Optimize noisy logs/custom labels | Supports | A/R |
| Fix platform inefficiencies | A/R | I |

### 18.2. Avoid Blind Chargeback

If default templates emit excessive spans, charging the entire bill to service teams is unfair. If a service emits customer IDs as metric labels, the service team must fix its instrumentation. If incidents drive temporary volume spikes during triage, cost reports need context. Transparent showback is usually a safer precursor to chargeback.

## 19. Change Management and Compatibility

Observability contracts evolve alongside code, SDKs, backends, business workflows, and policies. Version transitions explicitly.

### 19.1. Who Changes What?

- Platform versions SDKs, Collector configs, telemetry schemas, base dashboards, and query APIs.
- Service teams version business event taxonomies, SLIs/SLOs, alert rules, and runbooks.
- Both review breaking changes affecting field names, labels, retention, or access.
- Domain/data owners join whenever business semantics or data classifications change.
- Security/privacy reviews new data classes, recipients, or processing purposes.

### 19.2. Compatibility and Deprecation

1. Publish versions, changelogs, and affected profiles.
2. Check which catalog services/consumers run older versions.
3. Provide migration guides and transition windows.
4. Run contract tests in staging.
5. Roll out progressively and monitor failures.
6. Support rollbacks within defined windows.
7. Retire old versions once owners confirm migration or exceptions are handled.

Never rename metrics/labels and leave dashboards blank. Never alter SLI definitions without versioning history—reliability reports must show which definition applied at any historical date.

## 20. Exception Management: Deviations Must Be Time-Bounded

Not every service fits default profiles. Custom sampling, retention, data sources, or dashboards may be justified. Valid exceptions require:
- Service/catalog ID and owner.
- Why default profiles cannot meet the need.
- Technical/business justification and evidence.
- Data classes and security/privacy impact.
- Cost estimates and budget owner.
- Expiry, review date, and rollback/exit plan.
- Policy-compliant approvers.
- Tests proving the exception preserves isolation and availability.

Exceptions must never become permanent backdoors around guardrails. The Platform Team should treat recurring exceptions as signals to enhance golden paths.

## 21. Responsibility Model Maturity

| Level | Characteristics | Remaining Risks |
|---|---|---|
| **1. Ad hoc** | Teams install dashboards/agents independently; unclear owners | Inconsistent costs and reliability |
| **2. Shared tooling** | Shared backend exists, yet alerts/runbooks/domain SLIs stay fragmented | Platform becomes a bottleneck |
| **3. Contract-based** | Catalog, profiles, identity, access, service SLIs, and runbooks follow contracts | Needs stronger ownership and feedback loops |
| **4. Self-service** | Golden paths auto-register telemetry, validate, build dashboards, and route | Needs exception/cost governance |
| **5. Product operating model** | Continuously measures DX, reliability, cost, data quality | Maintaining consistency at scale |

Never measure maturity solely by dashboard or metric counts. A platform with thousands of panels yet unclear owners or missing-data semantics remains immature.

## 22. Measuring Effectiveness Across Both Ownership Domains

### 22.1. Platform Metrics

- Platform ingestion/query availability and latency.
- Freshness, lag, drops, and rejected telemetry.
- Collector/backend capacity and unit costs.
- % services onboarded via supported profiles.
- % contracts passing validation.
- % alerts with resolvable owner and runbook links.
- Service onboarding time.
- Platform incident frequency and recovery time.
- SDK/profile adoption and deprecation progress.
- Support ticket rates and self-service completion.

### 22.2. Service / Domain Metrics

- User-facing SLIs/SLOs and error budgets.
- Business completion, correctness, and freshness.
- Time-to-detect and time-to-mitigate service incidents.
- Dependency failure impact.
- % actionable alerts and runbook usefulness.
- Instrumentation coverage across critical paths.
- Data quality and event reconciliation.
- Incident recurrence and post-incident follow-ups.
- Developer/product user-journey completion.

### 22.3. Joint Metrics

| Shared Metric | What It Evaluates |
|---|---|
| % production services with valid catalog owners and on-call | Is ownership complete? |
| % services with platform telemetry + business SLIs | Are both perspectives present? |
| Time from alert to first useful evidence | Are tooling and domain context connected? |
| % incidents routed to accurate service/dependency owners | Are catalog/alert contracts effective? |
| % missing telemetry caught accurately | Are platform failures separated from service failures? |
| % runbooks tested periodically | Do guides stay usable? |
| Developer time-to-diagnosis | Is the IDP cutting toil? |
| Cost per onboarded service / useful signal | Are shared capabilities sustainable? |
| % exceptions expired or graduated | Are guardrails governed cleanly? |

Use metrics to improve systems rather than turning them into out-of-context team or individual leaderboards.

## 23. Anti-Patterns in Ownership Separation

| Anti-Pattern | Consequence | Remedy |
|---|---|---|
| Platform Team owns every alert | Bottleneck; eroded domain ownership | Route alerts by catalog/service owners |
| Service teams run separate telemetry backends | Duplicate tooling, security/cost risks | Shared platform capabilities |
| Platform defines business success for products | Semantically wrong SLIs | Domain owners define outcomes |
| Service teams emit only HTTP metrics | Blind to correctness/workflows | Business event and outcome SLIs |
| Dashboard templates treated as complete monitoring | Lacks domain context | Base dashboards + service extensions |
| Owner metadata lacks lifecycle management | Misrouted or lost alerts | Catalog validation and fallbacks |
| Alert-engine operator mistaken for incident owner | Broken handoffs | Separate rule owners, engine operators, service on-call |
| One SLO covering platform and services | Masks failures in one domain | Separate platform and service SLOs |
| Shared dependency outages dumped on one team | Nobody protects callers | Dependency owner + affected service owners |
| Service teams bypass data policies to debug | Data leaks | JIT access and governed policy exceptions |
| Platform ships profiles without feedback loops | Golden paths miss domain needs | Product discovery and exception feedback |
| Chargeback without proper attribution | Disputes, perverse optimization | Showback, shared drivers, dispute paths |
| Unversioned breaking schema/metric changes | Silently broken dashboards/alerts | Contract tests and deprecations |
| Missing telemetry treated as healthy service | False confidence | Freshness/coverage states and independent proof |
| RACI on paper with no on-call coverage | Unanswered off-hours incidents | Operational readiness gates |
| Non-expiring exceptions | Guardrails eroded permanently | Owners, TTLs, reviews, exit plans |

## 24. Practical Scenario: Simultaneous Payment Outage and Telemetry Platform Lag

An organization operates three components:
- **billing-api** owned by `team-payments`, handling payment intents.
- **invoice-worker** owned by `team-payments`, processing async events.
- **observability platform** operated by `team-platform-observability`, running Collectors, storage, queries, and alerting.

At 09:00, customers report hanging payments. The business completion dashboard plunges, while production logs and traces begin turning stale due to growing Collector queues. A database dependency shows high latency. Service owners and the Platform Team must coordinate.

### 24.1. Event-by-Event Ownership

| Event | Primary Owner | Required Action |
|---|---|---|
| Payment completion drops | `team-payments` | Confirm impact from business source, open incident |
| Logs/traces turn stale | Observability Platform | Diagnose ingest/queue/export lag and scope |
| DB latency spikes | Database/dependency owner | Investigate storage/query/connection pressure |
| Alert routed to wrong owner | Catalog/Developer Platform | Fix mapping/fallback while keeping live incident moving |
| Dashboard queries time out | Observability Platform | Restore query path, warn of blind spots |
| Business events duplicated | `team-payments`/domain owner | Reconcile ledger and fix event semantics |
| Cross-team mitigation | Incident coordinator | Sequence actions, manage blast radius and comms |

### 24.2. Response Sequence

1. Service on-call confirms payment impact via business sources, synthetics, or independent reconciliation.
2. An incident coordinator is assigned once multiple teams or dependencies engage.
3. Observability Platform checks Collector queues, exporters, ingest/index health, and query status.
4. `team-payments` relies on trustworthy signals rather than drawing conclusions from stale dashboards.
5. Database owner verifies dependency health and supplies safe diagnostics.
6. Teams align on mitigation, authorization, and owner per action.
7. Post-recovery, service owner verifies business completion while Platform verifies telemetry freshness.
8. Post-incident review assigns follow-up actions by owner: instrumentation, backend capacity, DB tuning, catalog routing, or runbooks.

### 24.3. Closure Criteria

An incident must never close merely because Collector queues drained or database CPU cooled down. Confirm:
- Payment business outcomes returned to target and data reconciled.
- User-facing SLIs/synthetics pass across a verification window.
- Logs/traces/metrics are `FRESH` again with no missing partitions.
- Dashboards/queries work cleanly with accurate no-data semantics.
- Follow-up actions carry owners, deadlines, and evidence.

## 25. Checklist for Establishing an IDP Responsibility Model

Before opening self-service observability to production, verify:

1. **Product boundary:** which capabilities does the Platform Team supply, and which outcomes do service teams own?
2. **Service catalog:** are service IDs, owners, on-call rotations, lifecycles, environments, and dependencies trustworthy?
3. **Platform SLOs:** do ingestion, querying, freshness, and alert evaluation have operational targets?
4. **Service SLOs:** are business outcomes, denominators, correctness, freshness, and deadlines defined?
5. **Telemetry contracts:** are schemas, SDKs, attributes, sampling, limits, and versioning explicit?
6. **Business instrumentation:** are critical user journeys and terminal outcomes measured?
7. **Dashboards:** are platform base panels separated from domain-owned views?
8. **Alerting:** do platform alerts and service/business alerts have distinct owners, routing, and runbooks?
9. **Incident handoffs:** are evidence contracts, coordinators, and multi-dependency fallbacks defined?
10. **Access/data governance:** do platform guardrails and domain data ownership align?
11. **Cost:** are shared baselines, service usage, exceptions, and showback transparent?
12. **Golden paths:** does onboarding auto-register telemetry and check operational readiness?
13. **Lifecycle:** are SDK/profile/schema deprecations, ownership transfers, and retirements defined?
14. **Exceptions:** do they require reasons, approvals, budgets, expiries, and exit plans?
15. **Developer experience:** can new engineers easily see what they own, which dashboards are theirs, and when to engage the Platform Team?
16. **Continuous improvement:** are joint metrics, support feedback, and post-incident actions reviewed regularly?

### Hands-On Exercise: Designing RACI and an Observability Contract for a New Service

The IDP is introducing golden paths for **order-api**, **order-worker**, and **nightly-reconciliation**. The Platform Team already provides Collectors, base dashboards, query APIs, and an alert engine. Product teams own the ordering workflow; the Data Team owns reconciliation output; a Database Platform Team provides shared PostgreSQL.

Design:

**A — Boundary:** list platform-owned capabilities, Product/Data-owned business outcomes, and contracts requiring joint agreement.

**B — Catalog:** define service IDs, operational owners, on-call rotations, workload profiles, dependency maps, SLO refs, and runbook refs.

**C — Telemetry contract:** specify SDK/schema/resource attributes, data classifications, freshness cadences, labels, sampling, access, and retention.

**D — SLIs/SLOs:** define API success, order committed, worker terminal completion, and reconciliation freshness with explicit numerators/denominators, deadlines, and sources of truth.

**E — Dashboards/alerts:** design base platform dashboards, service dashboards, and data-product dashboards; route platform ingestion alerts, business impact alerts, and DB dependency alerts to the right owners.

**F — RACI:** assign roles across Observability Platform, Developer Platform, Product, Data, Database Platform, Security, and Incident Coordinator for at least ten activities.

**G — Incident drill:** simulate `order-api` returning 202 while the worker fails to commit and Collector ingest lag spikes. Specify evidence, owners, mitigations, and closure criteria.

**H — DX/cost:** pick metrics for onboarding, time-to-first-useful-dashboard, time-to-diagnosis, telemetry cost, and exception rates; propose fair showback.

Deliverables should include ownership diagrams, a RACI matrix, catalog records, a telemetry contract, SLI/SLO definitions, a routing matrix, runbook handoffs, and at least ten contract/E2E tests. Success means developers clearly understand that **the Platform Team keeps the observability pipeline running, while service/domain teams ensure business data and outcomes are accurately monitored**.

**Separating shared observability platform duties from business monitoring accountability lets an IDP scale without turning the Platform Team into a catch-all operations desk.** The Platform Team operates a reliable observability product with contracts, guardrails, and self-service tooling; product/service teams own business semantics, SLIs/SLOs, alerts, and runbooks. Service catalogs, telemetry contracts, and structured incident handoffs bind both domains into one cohesive operating system where every team knows its boundaries and holds the evidence to collaborate effectively.
