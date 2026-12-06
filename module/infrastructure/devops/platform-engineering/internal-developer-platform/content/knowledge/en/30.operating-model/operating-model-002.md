# Defining Product, Capability, and Integration Owners

> **Chapter:** Operating Model  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy through standard paths; integrating a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement.  
> **Focus:** Defining ownership across three interconnected levels: the platform product, the capabilities the product provides, and the integrations connecting capabilities to other systems/consumers. Designing a product charter, capability map, integration contract, owner registry, decision rights, lifecycle, and coordination mechanisms.  
> **Convention:** Team names, roles, services, APIs, SLOs, and examples in this lesson are hypothetical models for learning. Organizations must adjust them according to their actual scale, domains, authorities, and operational contracts.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **product ownership**, **capability ownership**, and **integration ownership**.
2. Explain why a product can contain multiple capabilities and multiple integrations, each requiring its own owner and contract.
3. Write a product charter with customers, outcomes, scope, non-goals, roadmap, and decision rights.
4. Build a capability map from the developer journey and service lifecycle.
5. Designate a capability owner responsible for quality, lifecycle, SLOs, documentation, and consumer experience.
6. Identify integration owners for each boundary connecting APIs, events, identity, network, data, CI/CD, and providers.
7. Design an ownership registry/catalog with `product -> capability -> integration -> consumer` relationships.
8. Define decision rights when multiple teams co-develop or operate a capability.
9. Write product, capability, and integration contracts with versions, support models, and compatibility expectations.
10. Establish a lifecycle from discovery, design, build, publish, operate, evolve to deprecate/retire.
11. Manage shared capabilities, platform dependencies, domain ownership, and federated contributions.
12. Define responsibilities for funding, capacity, reliability, security, changes, incidents, and support.
13. Measure product outcomes, capability health, and integration quality.
14. Apply the model to a case study covering developer portal, provisioning, identity, and CI/CD.
15. Build a checklist to operationalize the ownership model and keep metadata accurate.

## 1. Three Ownership Levels to Distinguish

An Internal Developer Platform can be viewed as an internal product. That product provides capabilities such as a service catalog, templates, provisioning, deployment, identity binding, and policy checks. These capabilities connect to many systems: cloud providers, source control, CI/CD, Kubernetes, secrets, observability, and ITSM.

If only a single owner field is recorded for the entire IDP, it is impossible to know who decides the portal roadmap, who maintains the provisioning capability, who fixes the Git provider integration, or who takes an incident when event webhooks are dropped.

Three ownership levels answer three different questions:

| Level | Key question | Accountable party |
| --- | --- | --- |
| Product ownership | Whom does the product serve and what outcomes does it create? | Product owner/team |
| Capability ownership | What must a specific capability do and what quality must it meet? | Capability owner/team |
| Integration ownership | How is the boundary connecting two systems designed, changed, and supported? | Integration owner/team |

### 1.1. Product Ownership

The product owner is responsible for the value, direction, and outcomes of the product. For an IDP, primary customers are developers, application teams, and sometimes platform/infrastructure operators.

The product owner decides:
- Product vision and goals.
- Priority personas and developer journeys.
- Product scope and non-goals.
- Roadmap, investment, and priorities.
- Product-level success metrics.
- Product-level lifecycle and deprecation policies.
- Trade-offs between usability, standardization, security, and cost.

The product owner does not need to write code directly or operate every component. They are responsible for ensuring the product solves the right problems and that every capability has ownership.

### 1.2. Capability Ownership

The capability owner is responsible for a capability consumable through a clear interface. For example:
- Service catalog.
- Software templates.
- Database provisioning.
- Kubernetes namespace provisioning.
- Secrets binding.
- Deployment orchestration.
- Policy evaluation.
- Developer documentation/search.
- Platform telemetry.

The capability owner decides how the capability operates within the product-approved contract, maintaining quality, lifecycle, documentation, support, and consumer feedback.

### 1.3. Integration Ownership

The integration owner is responsible for the connection between a capability and another system. For example:
- Service catalog ↔ source control.
- Provisioning API ↔ cloud provider.
- Deployment workflow ↔ Kubernetes API.
- Workload identity ↔ IAM federation.
- Secrets binding ↔ secret manager.
- Pipeline ↔ artifact registry.
- Telemetry ↔ observability backend.
- Policy engine ↔ identity/resource metadata.

The integration owner understands both sides of the boundary, manages protocol/schema/auth/error handling/retries/versioning, and coordinates with the owners of connected systems.

### 1.4. The Three Levels Are Related but Not Interchangeable

A product owner cannot substitute for every capability owner. A capability owner cannot unilaterally change an external integration's contract without agreement from the system owner. An integration owner may own the adapter, but does not automatically own the upstream provider or downstream application.

~~~mermaid
flowchart TD
    PRODUCT["IDP product owner<br/>Vision, outcomes, roadmap"]
    CAP1["Service catalog capability"]
    CAP2["Provisioning capability"]
    CAP3["Deployment capability"]
    INT1["Source-control integration"]
    INT2["Cloud-provider integration"]
    INT3["Kubernetes integration"]
    INT4["Observability integration"]
    PRODUCT --> CAP1
    PRODUCT --> CAP2
    PRODUCT --> CAP3
    CAP1 --> INT1
    CAP2 --> INT2
    CAP3 --> INT3
    CAP3 --> INT4
~~~

## 2. Product Ownership: Owning Value and Direction

### 2.1. A Product Is More Than Software

A product boundary may include:
- Portal and APIs.
- Provided capabilities.
- Documentation and onboarding.
- Support and escalation.
- Service contracts.
- Roadmap and lifecycle.
- Consumer community.
- Funding/capacity.
- Metrics and feedback loops.

If the portal is one UI while the provisioning API, docs, and support sit in separate groups with no shared contract, developers still experience fragmented products. Product ownership must look across the end-to-end journey.

### 2.2. Product Charter

A minimum product charter should record:

| Element | Question |
| --- | --- |
| Product mission | What problem does the product exist to solve? |
| Customers/personas | Who uses it and who makes decisions? |
| Jobs to be done | What tasks do users need to accomplish? |
| Outcomes | What value needs to improve? |
| Scope | Which capabilities belong to the product? |
| Non-goals | What lies outside the product? |
| Interfaces | Which teams/systems does the product connect with? |
| Decision rights | What is the product owner authorized to decide? |
| Funding/capacity | Who provides resources and through what mechanism? |
| Success metrics | How do we know the product is useful? |
| Lifecycle | How is it reviewed, evolved, and deprecated? |

### 2.3. Example Charter for an IDP

**Mission:** Enable developers to create, configure, deploy, and operate services through paved roads with guardrails.

**Customers:** Application teams, engineering teams, internal service owners.

**Outcomes:**
- Reduce time from idea to running service.
- Reduce manual provisioning steps.
- Increase percentage of compliant deployments.
- Reduce policy violations and configuration drift.
- Improve ability to find owners, dependencies, and support.

**Scope:** Catalog, templates, self-service APIs, provisioning workflows, deployment integrations, policy feedback, and developer documentation.

**Non-goals:** Owning business logic of individual applications; replacing all database/network/security expertise; acting as a store for all business data.

**Decision rights:** The product owner decides roadmap, UX, and capability priorities within approved budgets/guardrails.

### 2.4. Product Owner and Product Manager

In a small organization, one person may hold both roles. In a large organization:
- The product manager researches needs, strategy, outcomes, and roadmap.
- The product owner manages the backlog and decision flow close to the delivery team.
- The engineering lead is responsible for technical design and engineering quality.
- The service owner is responsible for operating the product/capability post-release.

Titles may vary. What matters is that authority and accountability are published.

### 2.5. Product Boundaries and Non-Goals

Without non-goals, the platform team easily accepts every custom request:
- Writing business-specific workflows for a single team.
- Fixing application code.
- Managing every database schema.
- Taking on-call in place of application teams.
- Deciding retention for all data unilaterally.

The product owner needs criteria for when a need can become a shared capability: recurrence frequency, number of consumers, shared value, standardizability, maintenance cost, and alignment with the product mission.

## 3. Capability Ownership: Owning a Consumable Capability

### 3.1. What Is a Capability?

A capability is an organization's ability to deliver a stable outcome through processes, people, technology, and contracts. In an IDP, a capability does not necessarily map 1:1 to a single microservice or repository.

For example, the **Database self-service** capability may include:
- Portal form and catalog entry.
- Policy validation.
- Provisioning workflow.
- Cloud/provider adapter.
- Secret/binding creation.
- Monitoring/backup integration.
- Documentation/runbook.
- Support route.

Multiple components may contribute to one capability; one component may also support multiple capabilities.

### 3.2. What Is the Capability Owner Responsible For?

- Capability purpose and supported use cases.
- Consumer journey and usability.
- Functional/technical contract.
- Reliability, latency, and success metrics.
- Security controls within the capability boundary.
- Documentation, examples, and runbooks.
- Versioning, compatibility, and deprecation.
- Capacity, cost, and operational toil.
- Consumer feedback and roadmap input.
- Incident triage and corrective actions.

The capability owner does not necessarily operate every backend dependency directly. They must identify dependency owners and ensure the service contract works end-to-end.

### 3.3. Capability Map

A capability map groups capabilities by the developer journey, not by repository layout or current org chart.

| Capability domain | Capability example | Outcome for developers |
| --- | --- | --- |
| Discover | Service catalog, search, ownership lookup | Find services, owners, and dependencies |
| Bootstrap | Templates, repository creation | Start services to standard |
| Provision | Database, queue, cache, storage | Self-provision resources |
| Configure | Secrets, identity, network binding | Connect workloads securely |
| Build | CI pipeline, artifact creation | Build and test consistently |
| Deploy | Environment promotion, rollout | Release via paved road |
| Operate | Logs, metrics, traces, alerts | Observe and troubleshoot services |
| Govern | Policy, audit, approval | Understand guardrails and evidence |
| Evolve | Upgrade, migration, deprecation | Maintain lifecycle |
| Retire | Dependency check, decommission | Decommission safely |

### 3.4. Capability Owner Differs from Component Owner

Example of a deployment capability:
- Portal component owner manages the UI.
- Workflow engine owner manages orchestration.
- Kubernetes adapter owner manages API integration.
- Runtime infrastructure owner manages clusters.
- Deployment capability owner is accountable for the complete deployment experience and coordinates the component owners.

Do not assume a component owner is accountable for the overall capability outcome.

### 3.5. Capability Boundaries Must Be Small Enough and Stable Enough

If a capability is too large, the owner struggles to control scope and metrics. If it is too small, the catalog fills with hundreds of technical capabilities developers do not understand.

A sensible capability:
- Has identifiable consumers/use cases.
- Has a clear contract and outcome.
- Has an owner and support route.
- Has its own lifecycle or defined lifecycle dependencies.
- Can have its health and adoption measured.
- Can swap implementations without forcing unnecessary consumer changes.

## 4. Integration Ownership: Owning Boundaries Between Systems

### 4.1. An Integration Is a Small Technical Product with a Contract

An integration can be:
- An API client/adapter.
- A webhook receiver.
- An event producer/consumer.
- A data synchronization pipeline.
- Identity federation.
- A network route/private connectivity.
- A provider plugin.
- A CI/CD action.
- An observability exporter.

An integration needs an owner because failures often live at the boundary: auth, timeouts, schema drift, retries, quotas, ordering, certificates, or version mismatches.

### 4.2. What Is the Integration Owner Responsible For?

- Identified owners for both endpoints/systems.
- Use case and data flow.
- Protocol/API/event/schema contract.
- Authentication, authorization, and secret lifecycle.
- Network route and trust boundary.
- Retries, timeouts, idempotency, and rate limits.
- Error mapping, dead-letter/reconciliation.
- Observability and alerting.
- Compatibility and version upgrades.
- Incident routing and support.
- Deprecation/retirement.
- Evidence/audit of data exchange.

The integration owner does not dictate policies for the system on the other side. They coordinate with upstream/downstream owners and own the adapter/contract within their scope.

### 4.3. Upstream, Downstream, and End-to-End Owners

An integration typically has:
- **Producer/source owner:** owns the data or action sent.
- **Consumer/target owner:** owns the receiver and post-receipt behavior.
- **Integration owner:** owns the connection/adapter/pipeline.
- **Data owner:** decides purpose, classification, retention, and permitted use.
- **Platform/capability owner:** responsible for the consumer experience of the integrated capability.

If an event is published successfully but downstream fails to process it, tracing by contract and operation ID is required to identify which boundary failed.

### 4.4. Integration Map

~~~mermaid
flowchart LR
    DEV["Developer"]
    PORTAL["IDP portal"]
    GIT["Source control"]
    CI["CI/CD"]
    CLOUD["Cloud provider"]
    K8S["Kubernetes"]
    IAM["Identity / IAM"]
    OBS["Observability"]
    DEV --> PORTAL
    PORTAL --> GIT
    PORTAL --> CLOUD
    PORTAL --> IAM
    GIT --> CI
    CI --> K8S
    K8S --> IAM
    K8S --> OBS
~~~

Every arrow is an integration boundary requiring a contract, owner, telemetry, and lifecycle. A diagram showing only components without owners or direction is insufficient for operations.

## 5. Product, Capability, and Integration: Ownership Relationships

| Level | Owns | Does not automatically own |
| --- | --- | --- |
| Product | Mission, customer outcomes, scope, roadmap, funding priorities | Every implementation and backend resource |
| Capability | Use cases, capability contract, quality, support, lifecycle | Every consumer application or external provider |
| Integration | Adapter/connection contract, data flow, reliability, compatibility | Upstream/downstream product policy and business data purpose |
| Consumer | Usage, configuration, and workload outcomes | Shared platform backend |
| Provider/system owner | System/backend operation within boundary | Consumer's business correctness |

### 5.1. Ownership Chain

A healthy ownership chain:

1. Product owner defines outcomes and prioritizes capabilities.
2. Capability owner defines use cases, contracts, and quality.
3. Integration owner designs and operates required boundaries.
4. Provider/system owner supplies the backend per contract.
5. Consumer/application owner uses it and validates business behavior.
6. Product owner measures outcomes and adjusts the roadmap.

### 5.2. One Team Can Hold Multiple Levels

A small team can act as product owner, capability owner, and integration owner. This works as long as:
- Roles are recorded separately.
- Authorities do not conflict.
- Operational capacity is sufficient.
- Conflicts of interest have controls.
- Consumers know the escalation route.

### 5.3. Multiple Teams Can Co-Build One Capability

Example of database provisioning:
- Platform team owns the request workflow and developer-facing contract.
- Infrastructure data team owns the database provider integration.
- Security team owns policy decisions.
- Network team owns private connectivity.
- Application team provides metadata and tests connectivity.

The capability still needs one accountable owner to coordinate the outcome.

## 6. Choosing Product Boundaries and Capability Boundaries

### 6.1. Start from the Customer Journey

Ask what developers want to accomplish:
- Find a similar service and its owner.
- Create a repository and skeleton.
- Provision a database.
- Bind secrets/identity.
- Build an artifact.
- Deploy to an environment.
- View logs/metrics.
- Request an exception.
- Upgrade a dependency.
- Retire a resource.

Group steps with related outcomes into a capability. Group capabilities sharing the same customers, mission, and roadmap into a product.

### 6.2. Avoid Splitting Solely by Technology

For example, "Terraform team", "Kubernetes team", and "Portal team" reflect technology silos. A capability like **Create a production-ready service** spans all three teams.

Technology ownership remains important, but product/capability boundaries must reflect how consumers use them.

### 6.3. Capability Boundary Canvas

| Field | What to record |
| --- | --- |
| Capability name | Consumer-friendly name |
| Consumer/persona | Who uses it? |
| Job/outcome | What do they need to accomplish? |
| Inputs | Required metadata/configuration |
| Outputs | Resource, operation, evidence, or outcome |
| Dependencies | Products, capabilities, integrations |
| Owner | Accountable capability owner |
| SLO/SLI | Health/quality metrics |
| Support | On-call, ticket, escalation |
| Lifecycle | Version, deprecation, retirement |
| Security | Data, identity, policy boundaries |
| Cost | Funding and usage attribution |

### 6.4. When to Split a Capability

Split when:
- Consumers differ significantly.
- Contracts/lifecycles differ.
- Owners or decision rights differ.
- Failure isolation must be independent.
- SLOs/support tiers differ.
- It can be consumed independently.

Do not split simply because code lives in separate repositories.

## 7. Capability Portfolio and Capability Maturity

### 7.1. Capability Portfolio

The product owner needs visibility across the entire portfolio:
- New capabilities needing discovery.
- Capabilities being built.
- Published and supported capabilities.
- Capabilities needing improvement.
- Deprecated capabilities.
- Capabilities needing retirement.

### 7.2. Maturity Stages

| Stage | Characteristics | Evidence |
| --- | --- | --- |
| Idea | Need identified | Problem statement |
| Discovery | Consumers and use cases validated | Interviews, journey evidence |
| Prototype | Feasibility tested | Pilot feedback |
| Preview | Preliminary contract, clear limits | Preview docs, known issues |
| Supported | Owner, SLO, docs, support in place | Operational readiness |
| Mature | Stable adoption and reliability | Metrics, runbooks, capacity |
| Deprecated | Discouraged, migration path exists | Notice, deadline |
| Retired | No longer offered | Consumer migration and audit |

### 7.3. Do Not Publish a Capability Before It Has an Owner

An API running in a test environment is not yet a production-ready capability. Before publishing, ensure:
- Accountable owner.
- Contract.
- Security review.
- Reliability/support model.
- Documentation.
- Known limitations.
- Version/lifecycle.
- Consumer feedback path.

## 8. Product Charter and Capability Contract

### 8.1. Sample Product Charter

~~~yaml
apiVersion: platform.example.org/v1
kind: ProductCharter
metadata:
  productId: internal-developer-platform
spec:
  mission: "Enable teams to build and operate services through paved roads"
  customers:
    - application-teams
    - service-owners
  outcomes:
    - reduce-time-to-first-service
    - improve-safe-self-service
  scope:
    - service-catalog
    - provisioning
    - deployment-workflows
    - developer-observability
  nonGoals:
    - own-application-business-logic
    - replace-all-domain-platforms
  productOwner:
    team: platform-product
  reviewCadence: quarterly
~~~

### 8.2. Sample Capability Contract

~~~yaml
apiVersion: platform.example.org/v1
kind: Capability
metadata:
  capabilityId: postgres-self-service
spec:
  productId: internal-developer-platform
  owner:
    team: data-platform-capability
  consumer: application-teams
  inputs:
    - service-owner
    - environment
    - data-classification
    - capacity-tier
  outputs:
    - database-resource
    - workload-binding
    - backup-policy-reference
  dependencies:
    - cloud-database-provider
    - workload-identity
    - private-network
  support:
    tier: production
    route: data-platform-oncall
  lifecycle:
    state: supported
    reviewDate: "2027-03-01"
~~~

### 8.3. Contracts Must Include Non-Functional Behavior

Do not describe only inputs/outputs. Specify:
- Latency/availability expectations.
- Quotas and limits.
- Idempotency semantics.
- Retry/timeout behavior.
- Security and audit.
- Data retention.
- Failure states.
- Support hours.
- Version compatibility.
- Consumer obligations.

## 9. Integration Contracts and Boundary Ownership

### 9.1. Integration Contract Fields

| Field | Content |
| --- | --- |
| Integration ID | Unique identifier |
| Source/producer | Sending system |
| Target/consumer | Receiving system |
| Purpose | Reason for exchange |
| Owner | Integration owner |
| System owners | Upstream/downstream owners |
| Protocol | HTTP, gRPC, event, file, identity federation |
| Schema/version | Payload/API contract |
| AuthN/AuthZ | Identity and permission model |
| Network | Route, endpoint, trust boundary |
| Reliability | Timeout, retry, idempotency, ordering |
| Observability | Logs, metrics, traces, correlation ID |
| Data governance | Classification, retention, residency |
| Lifecycle | Version, deprecation, expiry |
| Support | On-call/escalation |

### 9.2. API Integration

An API integration requires:
- OpenAPI/contract definition.
- Authentication scopes/roles.
- Timeout and retry policies.
- Rate limits/quotas.
- Idempotency keys for mutations.
- Error codes and error mapping.
- Pagination/filter semantics.
- Versioning/backward compatibility.
- Deprecation notices.
- Correlation IDs and audits.

The integration owner owns the client/adapter and boundary tests; the API provider owner owns the server contract. The consumer owner owns proper usage and handling business errors.

### 9.3. Event Integration

An event integration requires:
- Producer/consumer ownership.
- Event schema and version.
- Delivery semantics.
- Ordering key/partition.
- Retry/DLQ/replay policy.
- Idempotency/deduplication.
- Retention.
- Schema compatibility.
- Consumer lag and failure alerts.

Do not assume a successful event publish means the downstream business transaction is complete.

### 9.4. Data Integration

A data integration requires:
- Source of truth.
- Purpose and permitted use.
- Data classification.
- Mapping/transformation owner.
- Freshness/latency.
- Completeness and reconciliation.
- Retention/deletion.
- Access model.
- Incident and correction process.

### 9.5. Identity/Network Integration

An identity/network boundary requires:
- Trust relationship.
- Principal/service account.
- Token/certificate lifecycle.
- Scope and least privilege.
- DNS/private endpoint.
- Firewall/route owner.
- Rotation and revocation.
- Audit and failure monitoring.

## 10. Ownership Registry and Service Catalog

### 10.1. Why a Registry Is Needed

Ownership scattered across documents quickly goes stale. A registry/catalog helps:
- Look up product/capability/integration owners.
- Find support routes.
- View dependencies and consumers.
- Display lifecycle/versions.
- Attach SLOs and dashboards.
- Coordinate approvals and change notifications.
- Detect orphaned ownership.

### 10.2. Registry Relationships

~~~mermaid
erDiagram
    PRODUCT ||--o{ CAPABILITY : contains
    CAPABILITY ||--o{ INTEGRATION : uses
    INTEGRATION }o--|| EXTERNAL_SYSTEM : connects_to
    CAPABILITY }o--o{ CONSUMER : consumed_by
    PRODUCT }o--|| PRODUCT_OWNER : owned_by
    CAPABILITY }o--|| CAPABILITY_OWNER : owned_by
    INTEGRATION }o--|| INTEGRATION_OWNER : owned_by
~~~

### 10.3. Sample Registry Metadata

~~~yaml
apiVersion: platform.example.org/v1
kind: OwnershipRecord
metadata:
  id: integration-cloud-postgres
spec:
  product:
    id: internal-developer-platform
    ownerTeam: platform-product
  capability:
    id: postgres-self-service
    ownerTeam: data-platform-capability
  integration:
    id: cloud-postgres-provider
    ownerTeam: cloud-integrations
  systems:
    source: idp-provisioning
    target: cloud-database-api
  consumers:
    - postgres-self-service
  support:
    primary: cloud-integrations-oncall
    escalation: platform-oncall
  lifecycle:
    state: supported
    reviewDate: "2027-03-01"
~~~

This is an illustrative structure. A real registry must validate team IDs, owner existence, lifecycle values, and references. Do not allow clients to write arbitrary owners without authorization.

### 10.4. The Registry Must Be Actionable

Do not store only team names. Include:
- Team/group reference.
- On-call/support route.
- Decision authority.
- SLO/dashboard link.
- Contract/documentation reference.
- Dependency links.
- Lifecycle/review date.
- Escalation owner.
- Cost/funding reference.

### 10.5. Ownership Freshness

- Owners attest on a cadence.
- Team changes update from an authoritative directory.
- Stale records generate review tasks.
- Integration deployment metadata syncs automatically where possible.
- Orphaned records are escalated.
- Critical capabilities must never remain in an `owner unknown` state.

## 11. Decision Rights and Governance Across Three Levels

### 11.1. Product-Level Decisions

The product owner decides:
- Product mission and outcomes.
- Customer priorities.
- Roadmap/backlog.
- Product scope and non-goals.
- Product-level release strategy.
- Funding priorities within allocated budget.
- Capability portfolio and lifecycle priorities.

### 11.2. Capability-Level Decisions

The capability owner decides within the contract:
- Internal design/implementation.
- Operational runbooks.
- Quality gates and tests.
- Capability SLO/SLI.
- Consumer onboarding.
- Supported configurations.
- Proposed capacity/limits.
- Capability versioning and deprecation proposals.

Changes affecting product scope, security policy, or shared integrations require consultation/approval per governance.

### 11.3. Integration-Level Decisions

The integration owner decides:
- Adapter implementation.
- Retry/timeout defaults within the contract.
- Mapping/error handling.
- Integration tests and telemetry.
- Release sequencing.
- Technical remediation within the boundary.

The following decisions require coordination with system owners:
- Breaking API/schema changes.
- IAM trust/permissions.
- Network exposure.
- Data purpose/retention.
- Provider quotas/contracts.
- Incidents/changes affecting multiple consumers.

### 11.4. Decision Matrix

| Decision | Accountable owner | Consulted |
| --- | --- | --- |
| Product vision/roadmap | Product owner | Capability owners, consumers |
| Add/retire capability | Product owner | Capability owner, architecture/security |
| Capability SLO | Capability owner | Product owner, dependencies |
| Capability implementation | Capability owner | Integration/system owners |
| Integration API/schema contract | System owners per boundary; integration owner coordinates | Consumers, security |
| Integration adapter release | Integration owner | Capability owner |
| Data purpose/retention | Data owner | Integration/capability/security |
| Identity trust policy | Identity/security authority | Integration and system owners |
| Shared network change | Network owner | Impacted capability/integration owners |
| Consumer application behavior | Application owner | Capability/integration owners |
| Exception/risk acceptance | Designated risk authority | Relevant owners |

## 12. Funding, Capacity, and Prioritization

### 12.1. Funding by Product/Capability

Product funding should tie to outcomes and the capability portfolio. A capability may incur costs for:
- Engineering build/maintenance.
- Infrastructure capacity.
- Provider usage.
- Support/on-call.
- Security/compliance.
- Documentation/onboarding.
- Migration/deprecation.

Do not fund only the portal UI while neglecting backend operations or integration maintenance.

### 12.2. Cost Attribution

Costs can be divided into:
- Product-level fixed costs.
- Capability-level shared costs.
- Integration-specific costs.
- Consumer usage costs.
- One-off migration/deprecation costs.

The cost model must avoid double-counting a single backend charge across multiple capabilities. Choose a clear showback/chargeback method.

### 12.3. Prioritization Framework

Evaluate:
- Customer impact.
- Number of consumers.
- Strategic fit.
- Risk/security reduction.
- Reliability improvement.
- Reuse potential.
- Implementation effort.
- Ongoing operational cost.
- Dependency readiness.
- Opportunity cost.

An integration with few consumers that serves as a critical security boundary may rank higher than a portal feature with many requests.

### 12.4. Capacity Planning

- Product owner manages portfolio demand.
- Capability owner forecasts engineering/operations work.
- Integration owner forecasts provider/API changes and maintenance.
- Infrastructure owner forecasts backend capacity.
- Consumer teams forecast workload demand.
- Engineering leadership resolves staffing trade-offs.

## 13. Lifecycle: Product, Capability, and Integration

~~~mermaid
flowchart LR
    DISC["Discovery"] --> CHARTER["Charter / ownership"]
    CHARTER --> DESIGN["Contract and design"]
    DESIGN --> BUILD["Build and test"]
    BUILD --> PUBLISH["Publish / onboard"]
    PUBLISH --> OPERATE["Operate and measure"]
    OPERATE --> EVOLVE["Evolve / version"]
    EVOLVE --> DEPRECATE["Deprecate"]
    DEPRECATE --> RETIRE["Retire / transfer"]
~~~

### 13.1. Discovery

- Product owner validates problem/customers.
- Capability owner defines outcomes and boundaries.
- Integration owner checks feasibility and external contracts.
- Security/data/network owners participate when boundaries need review.
- Consumer pilot confirms usability.

### 13.2. Design

- Product charter and scope.
- Capability contract.
- Integration contract.
- Ownership registry entries.
- SLO/support model.
- Security/data flow review.
- Failure modes and recovery.
- Funding/capacity.

### 13.3. Build and Publish

Before publishing:
- Tests and contract validation pass.
- Owners/on-call are registered.
- Documentation and examples are complete.
- Observability/alerts are ready.
- Support/escalation is clear.
- Version/lifecycle is published.
- Consumer acceptance/pilot evidence exists.
- Known limitations are displayed.

### 13.4. Operate and Evolve

- Monitor product outcomes.
- Monitor capability SLOs.
- Monitor integration errors/latency/lag.
- Review consumer feedback.
- Manage incidents and corrective actions.
- Update contracts and compatibility.
- Forecast capacity/cost.
- Review the ownership registry.

### 13.5. Deprecate and Retire

- Identify affected consumers.
- Notify and provide migration guides.
- Transition consumers to replacements.
- Revoke credentials/networks/routes per plan.
- Verify no remaining dependencies.
- Transfer data/ownership if needed.
- Retain audits and close funding/cost.
- Update the registry/catalog.

## 14. Handoffs Between Product, Capability, and Integration Owners

### 14.1. Creating a New Capability

1. Product owner confirms need and scope.
2. Capability owner is assigned.
3. Integration dependencies are listed.
4. Integration owners are assigned or contracts are approved.
5. Infrastructure/system owners confirm backend readiness.
6. Security/data owners review boundaries.
7. Consumer pilot tests the journey.
8. Product owner approves publishing.
9. Capability owner assumes operational ownership.
10. Registry and support routes are updated.

### 14.2. Changing an Integration

- Integration owner creates a change proposal.
- Capability owner assesses impact on the capability contract.
- Product owner assesses customer/roadmap impact if significant.
- Upstream/downstream owners confirm compatibility.
- Security/data/network reviews per change.
- Run contract/integration tests.
- Publish release/notice.
- Monitor canary and rollback/forward plan.

### 14.3. When Ownership Transfers Teams

Handoff package:
- Mission/scope and consumers.
- Contracts and versions.
- Dependencies/architecture.
- SLO/SLI and dashboards.
- Runbooks and open incidents.
- Known limitations/technical debt.
- Security/data responsibilities.
- Capacity/cost/funding.
- Roadmap/commitments.
- Lifecycle/deprecation dates.
- On-call/support routes.
- Access and approval authorities.

The receiving owner must explicitly accept. Updating an owner field in the catalog alone is not a completed handoff.

~~~mermaid
sequenceDiagram
    participant P as Product owner
    participant C as Capability owner
    participant I as Integration owner
    participant S as System owner
    participant R as Receiving owner
    P->>C: Confirm product scope and capability outcome
    C->>I: Assign integration boundary and contract
    I->>S: Agree protocol, access and support interface
    S-->>I: Confirm system contract and operational limits
    I-->>C: Publish integration readiness and evidence
    C-->>P: Confirm capability readiness and support
    P->>R: Accept product/capability ownership handoff
    R-->>P: Confirm authority, capacity and support route
~~~

## 15. Reliability and Support by Ownership Layer

### 15.1. Three Types of Health Signals

| Layer | SLI example | Owner |
| --- | --- | --- |
| Product | Developer journey completion, time to first service | Product owner |
| Capability | Provisioning success, workflow latency, catalog freshness | Capability owner |
| Integration | API error rate, webhook delivery, CDC lag, auth failure | Integration owner |

### 15.2. Failure Ownership

If database provisioning fails:
- Product owner cares about the journey and customer impact.
- Capability owner coordinates the capability incident.
- Integration owner checks the provider adapter.
- Infrastructure/provider owner checks the backend.
- Consumer owner confirms workload requirements.

An incident commander or primary service owner is needed for the end-to-end incident. Layer owners retain responsibility for investigation and remediation within their boundaries.

### 15.3. Support Contract

Each capability/integration requires:
- Primary support route.
- Escalation route.
- Support hours.
- Severity/priority definitions.
- SLO/OLA.
- Known failure modes.
- Consumer obligations.
- Provider dependencies.
- Maintenance window.
- Status communication.

Do not publish a production capability without an incident responder and mitigation permissions.

## 16. Security and Data Governance by Boundary

### 16.1. Product Owner

- Include security/privacy requirements in the product roadmap.
- Prioritize product-level risk remediation.
- Ensure developer UX surfaces policy outcomes.
- Manage product-level exception governance.

### 16.2. Capability Owner

- Enforce controls within workflows.
- Validate metadata and authorization.
- Protect logs/outputs.
- Manage the lifecycle of capability credentials.
- Record audits and evidence.
- Define consumer responsibilities.

### 16.3. Integration Owner

- Verify peer identity.
- Manage scopes/roles.
- TLS/certificate lifecycle.
- Network allowlists/private connectivity.
- Data minimization/mapping.
- Ensure retries/DLQs do not leak data.
- Secret rotation and revocation.
- Audit data flows.

### 16.4. Data/System Owners

- Data owner decides purpose/classification/retention.
- System owner is responsible for endpoint security and availability.
- Consumer owner protects how the workload uses data.
- Security authority defines standards and risk acceptance.

## 17. Versioning and Contract Compatibility

### 17.1. Product Version

A product version may span portal releases, public API versions, template catalog versions, and platform release trains. Components do not all have to share one version number.

### 17.2. Capability Version

A capability version changes when:
- Input/output contracts change.
- Supported configurations change.
- SLO/support tiers change.
- Policy behavior changes.
- Lifecycle or limits change.

An internal implementation refactor does not necessarily change the public capability version if the contract remains unchanged.

### 17.3. Integration Version

An integration version needs to track:
- Upstream API/schema.
- Adapter/client version.
- Auth protocol/scopes.
- Event schema.
- Provider API/SDK.
- Network/TLS requirements.

An integration can break even if the capability contract has not changed, because a provider changed behavior.

### 17.4. Compatibility Matrix

| Consumer | Capability version | Integration version | Provider/API version | Status |
| --- | --- | --- | --- | --- |
| App team A | v2 | adapter v3 | provider API v1 | Supported |
| App team B | v1 | adapter v2 | provider API v1 | Deprecated |
| Internal pilot | v3-preview | adapter v4-beta | provider API v2-preview | Preview |

This is an example. The registry must derive status from actual evidence and policy, rather than marking something Supported just because a compilation test passed.

### 17.5. Deprecation

- Product owner publishes rationale and timeline.
- Capability owner provides a migration guide.
- Integration owner handles endpoint/schema transitions.
- Consumer owners migrate and confirm.
- Security/data owners review retention/access.
- Platform catalog displays affected consumers.
- Retirement only occurs after dependency verification.

## 18. Change Governance and Architecture Decisions

### 18.1. When Is a Review Needed?

- Adding a capability using shared infrastructure.
- Changing an API/event/data contract.
- Opening a network boundary.
- Changing identity trust/permissions.
- Changing data purpose/retention.
- Changing provider or region.
- Changing SLO/support commitments.
- Changing ownership/funding.
- Deprecating a capability/integration.

### 18.2. Decision Record

A decision record should include:
- ID/date/status.
- Context/problem.
- Affected product/capability/integration.
- Decision owner.
- Options and trade-offs.
- Security/data/reliability impact.
- Consulted teams.
- Chosen decision.
- Effective version/date.
- Review/expiry.
- Follow-up owner.

### 18.3. Governance Should Not Require Approvals for Every Small Change

Use guardrails:
- Low-risk implementation change within capability boundary: capability owner decides.
- Adapter bug fix without contract change: integration owner decides.
- Breaking public contract: system owners and capability/product governance review.
- Shared security/network/data boundary: relevant authority approves.
- Product scope/funding change: product governance.

Process should scale with blast radius and risk, not the number of teams involved.

## 19. Shared and Federated Ownership

### 19.1. Shared Capability

A capability used by multiple products can have:
- One accountable owner.
- Consumer representatives.
- Published contract.
- Capacity/funding model.
- Change/deprecation policy.
- Support model.

Shared does not mean "everyone owns it." A single owner with decision authority must be designated.

### 19.2. Federated Capability

Domain teams can own their own capabilities while complying with platform-wide contracts:
- Core platform defines identity/catalog/audit interfaces.
- Data platform provides database/stream capabilities.
- Runtime platform provides deployment/runtime.
- Network team provides connectivity.
- Product teams provide application-specific extensions.

### 19.3. Contribution Model

Consumer teams can contribute:
- Templates/plugins.
- Provider adapters.
- Documentation.
- Integration tests.
- Capability extensions.

Define:
- Maintainer/approver.
- Security review.
- Test/compatibility requirements.
- Post-merge support responsibility.
- Versioning.
- License/ownership if applicable.
- Deprecation/maintenance commitment.

Do not merge a contribution into platform core and leave no one responsible for maintaining it.

## 20. Metrics: Measuring Product, Capability, and Integration Separately

### 20.1. Product Metrics

- Time to first service.
- Developer journey completion.
- Platform adoption.
- Developer satisfaction.
- Time saved/manual steps removed.
- Roadmap outcome attainment.
- Product support demand.
- Cost per active developer/service.

### 20.2. Capability Metrics

- Provisioning success rate.
- Capability availability/latency.
- Consumer adoption and retention.
- Documentation success.
- Policy rejection/actionable feedback.
- Workflow retry/manual intervention rate.
- Capability cost per operation.
- SLO attainment.

### 20.3. Integration Metrics

- API success/error rate.
- p95/p99 latency.
- Webhook delivery success.
- Event lag/DLQ/replay count.
- Auth/TLS failure rate.
- Schema compatibility failures.
- Provider throttling.
- Reconciliation/manual recovery.
- Integration change failure rate.

### 20.4. Ownership Health Metrics

- Products/capabilities/integrations with valid owners.
- Owner review freshness.
- Support route coverage.
- Dependencies with system owners.
- Contracts with version/status.
- Overdue exceptions.
- Orphaned integrations.
- Incidents without an accountable owner.

### 20.5. Do Not Collapse Everything into One Platform Score

The product journey can look good while a critical integration is unstable. A capability with low adoption might suffer from poor discoverability or a poor use-case fit rather than technical failure. Analyze by layer, then connect via end-to-end outcomes.

## 21. Anti-Patterns in Product/Capability/Integration Ownership

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Single owner for the entire IDP | Unclear who handles capabilities/integrations | Layered ownership |
| Product owner dictates every implementation | Bottleneck and weak technical accountability | Capability owners with decision rights |
| Every component has an owner, nobody owns outcome | Consumer journey breaks | Designate a capability owner |
| Integration has no owner | Auth/schema/retry failures bounce around | Integration registry and support route |
| Adapter owner treated as provider owner | Authority disputes | Distinguish integration vs system owner |
| Capability map mirrors repositories | Fails to reflect consumer outcomes | Map by developer journey |
| Product roadmap is just a feature list | Value goes unmeasured | Outcome-based roadmap |
| Capability lacks a contract | Consumers depend on implementation details | Published contract |
| API lacks versioning/deprecation | Unexpected breaking changes | Version policy and migration guide |
| Integration only tests the happy path | Timeouts/retries/auth failures go undetected | Contract/failure tests |
| Shared capability "owned by everyone" | No one is accountable | One A, consumer council |
| Owner metadata is plain text | No real support/authority | Group/on-call/decision links |
| Contribution lacks a maintainer | Plugins/templates go stale | Maintainer commitment |
| No funding for maintenance | Capability degrades | Lifecycle and cost model |
| SLOs only at the product level | Unable to pinpoint failing layer | Product/capability/integration SLIs |
| Deprecation without consumer inventory | Consumers break | Dependency registry |
| Incident without an incident commander | Multi-team triage drags out | Primary owner and command model |
| Stale registry | Escalations reach wrong people | Automated sync and periodic attestation |
| Approvals for every minor change | Slow delivery | Risk-based governance |
| No non-goals | Platform team takes infinite custom work | Product charter |

## 22. Case Study: Ownership for a Database Self-Service Capability

**Hypothetical context:** An organization has an IDP with a product owner in the platform product group. Developers need to self-provision production PostgreSQL databases, along with identity, networking, backup policies, and observability.

Components:
- Portal and catalog.
- Provisioning workflow.
- Cloud database provider API.
- Private network integration.
- Workload identity.
- Secrets manager.
- Backup service.
- Monitoring/alerting.
- Application consumer.

### 22.1. Assigning Owners

| Level | Owner | Responsibility |
| --- | --- | --- |
| Product | Platform product owner | Outcomes, roadmap, UX, funding priorities |
| Capability | Database self-service owner | Contract, workflow quality, SLO, docs, support |
| Integration | Cloud DB adapter owner | Provider API, retries, errors, versioning |
| Integration | Network binding owner | Private route, DNS, firewall |
| Integration | Identity/secrets owner | Workload identity, grants, secret references |
| Integration | Backup integration owner | Policy binding and restore workflow |
| System | Infrastructure data owner | DB backend, capacity, engine operations |
| System | Network owner | Network service and availability |
| System | Security/IAM owner | Trust and security policy |
| Consumer | Application owner | Schema, data, connection usage, business validation |

### 22.2. A Provisioning Request

1. Developer selects the PostgreSQL offering.
2. Product experience displays tiers, limits, and support.
3. Capability workflow validates owner, environment, data class, and quota.
4. Cloud DB integration calls the provider API.
5. Network integration creates private connectivity.
6. Identity integration issues workload identity/grants.
7. Backup integration binds the policy.
8. Observability integration registers metrics/alerts.
9. Capability verifies the database and binding are usable.
10. Catalog records the resource, owners, dependencies, and operation evidence.
11. Application team validates schema/client/business behavior.

### 22.3. Incident: Provider API Succeeds but App Cannot Connect

- Capability owner coordinates because the provisioning journey has not achieved its outcome.
- Cloud DB adapter owner verifies resource and provider state.
- Network integration owner checks route/DNS.
- Identity integration owner checks principal/grants.
- Infrastructure data owner verifies the backend.
- Application owner verifies client/config.
- Product owner assesses developer impact and roadmap remediation.

Post-incident, the contract is updated so an operation is only `COMPLETE` once database, network, and identity bindings pass readiness checks.

### 22.4. Lesson Learned

The product owner owns outcomes; the capability owner owns the provisioning experience; integration owners own each boundary; infrastructure/system owners own backends; the application owner owns business usage. No single role replaces all the others.

## 23. Practical Exercise: Building an Ownership Registry for an IDP

**Hypothetical context:** An IDP has three products:
- Developer Platform Core.
- Data Platform.
- Runtime Platform.

Capabilities:
- Service catalog.
- Templates.
- PostgreSQL provisioning.
- Event streaming.
- Kubernetes deployment.
- Secrets binding.
- Observability onboarding.

Integrations:
- Git provider API.
- Cloud database API.
- Broker/schema registry.
- Kubernetes API.
- IAM federation.
- Secret manager.
- Metrics/logging backend.

Current situation:
- Product Core has a product owner but lacks capability owners.
- PostgreSQL capability has an owner, but the cloud adapter lacks a support route.
- Kubernetes integration is edited by two teams with no accountable owner.
- An event schema breaking change was not communicated to 7 consumers.
- 20% of owner records in the registry have not been reviewed in over 6 months.
- Developer feedback shows uncertainty about whom to contact when secrets binding fails.

### 23.1. Tasks

1. Write product charters for the three products.
2. Build a capability map aligned to the developer journey.
3. Assign product owners, capability owners, and integration owners.
4. Distinguish system/provider owners from integration owners.
5. Define decision rights for API/schema, identity, network, and capability SLOs.
6. Design an ownership registry schema.
7. Define service contracts for PostgreSQL provisioning and Kubernetes deployment.
8. Build integration contracts for Git provider, IAM, and secret manager.
9. Create a handoff checklist when a capability changes teams.
10. Define the support route for secrets binding failures.
11. Create a migration/deprecation plan for the breaking event schema change and its 7 consumers.
12. Design an owner metadata attestation cadence.
13. Allocate funding for product, capability, and integration maintenance.
14. Propose 10 metrics separated by product/capability/integration.
15. Build a 90-day rollout plan for the ownership registry.

### 23.2. Suggested Solution Direction

- Each product has one accountable product owner.
- Each capability has one accountable capability owner; multiple component owners may participate.
- Each integration has one integration owner linked to source/target system owners.
- Kubernetes integration needs a single A; the other team can be R/C.
- The event schema owner must inventory the 7 consumers, publish a compatibility window, and provide a migration guide.
- Secrets binding support needs one primary capability route and integration escalation.
- Registry owner reviews can trigger automated reminders and mark records stale; do not auto-delete records.
- Funding must include maintenance, on-call, provider changes, and deprecation.
- Metrics must distinguish journey outcomes, workflow health, and boundary reliability.

## 24. Checklist for Establishing Product, Capability, and Integration Ownership

| Question | Required evidence |
| --- | --- |
| Are product mission/customers clear? | Product charter/personas |
| Are product scope/non-goals clear? | Product boundary |
| Does the product owner have authority? | Named accountable role |
| Do product outcomes have metrics? | Outcome scorecard |
| Is the capability map journey-based? | Capability catalog |
| Does every capability have an owner? | Registry and support route |
| Does the capability contract define inputs/outputs? | Contract/docs |
| Are capability SLO and lifecycle clear? | SLI/SLO/version policy |
| Is the integration inventory complete? | Source-target map |
| Does every integration have an owner? | Integration registry |
| Are upstream/downstream system owners clear? | System owner references |
| Are API/event/data contracts versioned? | Schema/OpenAPI/contract docs |
| Are auth/network/data boundaries reviewed? | Security/data-flow evidence |
| Are timeout/retry/idempotency clear? | Failure semantics |
| Is integration observability ready? | Logs/metrics/traces/alerts |
| Do support/escalation routes work? | On-call/ticket route |
| Does a shared capability have an accountable owner? | Decision record |
| Does a contribution have a maintainer? | Review/maintenance commitment |
| Are product/capability/integration lifecycles aligned? | Deprecation/retirement plan |
| Does funding cover maintenance? | Budget/capacity plan |
| Do ownership handoffs have acceptance? | Handover record |
| Is registry metadata fresh? | Review timestamp/automation |
| Are decision rights published? | Decision matrix |
| Is governance risk-based? | Approval rules |
| Are consumers notified? | Changelog/migration notice |
| Do metrics separate the three layers? | Product/capability/integration scorecards |
| Does an incident have a primary owner? | Incident runbook |
| Are post-incident reviews conducted? | Corrective action owners |

## 25. Key Takeaways

- **Product ownership** owns mission, customers, outcomes, scope, roadmap, and funding priorities.
- **Capability ownership** owns a capability with clear consumers, contract, quality, SLOs, support, and lifecycle.
- **Integration ownership** owns boundaries between systems: protocols, schemas, identity, networking, retries, observability, compatibility, and support.
- A product contains multiple capabilities; a capability uses multiple integrations; integrations connect to system owners and consumers. The three levels are linked, not interchangeable.
- A capability is not necessarily a single microservice/repository; map it by developer journey and outcome.
- An integration owner does not automatically own upstream/downstream systems or business data purposes. Source/target owners and data authorities must exist.
- Each level needs one accountable owner, decision rights, contracts, and escalation routes.
- The ownership registry should link product, capability, integration, consumer, system, support, SLO, lifecycle, and review dates.
- Product/capability/integration require compatible versioning and deprecation policies; boundary changes can impact many consumers.
- Funding must include build, maintenance, operations, provider changes, support, and deprecation.
- Measure product outcomes, capability health, and integration reliability separately, then connect them into the end-to-end developer journey.
- A mature IDP makes clear **who owns product value, who guarantees capability operation, and who is responsible for each connection**.

**Self-check question:** A database self-service capability is well-rated by developers, but the cloud adapter frequently fails after provider API upgrades, secrets binding has no support owner, and the product owner remains the only known contact. How would you separate product/capability/integration ownership, determine contract change rights, and build the registry/support model?
