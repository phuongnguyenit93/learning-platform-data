# Defining Responsibilities Across Platform, Infrastructure, and Application Teams

> **Chapter:** Operating Model  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy through standard paths; combining a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement.  
> **Focus:** Defining decision rights, execution responsibilities, service boundaries, and coordination mechanisms between the platform team, infrastructure team, and application team across the entire product, infrastructure, and workload lifecycle.  
> **Convention:** Team names, SLAs/SLOs, RACI, organizational structures, and examples in this lesson are reference models. Each organization needs to adjust them according to its actual scale, capabilities, regulations, and operational contracts.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of the **platform team**, **infrastructure team**, and **application team** in an Internal Developer Platform.
2. Explain the differences between platform engineering, infrastructure engineering, application/service ownership, and operations.
3. Identify who is ultimately accountable, who executes, who is consulted, and who needs to be informed for each type of decision.
4. Design a verifiable service ownership model, RACI/decision matrix, and responsibility boundaries.
5. Define responsibilities for the service catalog, templates, self-service APIs, cloud accounts, clusters, networks, databases, secrets, and deployments.
6. Build paved roads/golden paths so developers can self-serve within agreed guardrails.
7. Establish service contracts, support tiers, SLOs, OLAs, escalation, and handoffs between teams.
8. Organize incident response, change management, capacity planning, security, vulnerability remediation, and disaster recovery with clear responsibilities.
9. Avoid ownership gaps and overlaps that cause work to bounce back and forth.
10. Choose a suitable organizational model: centralized platform, federated/platform-as-product, embedded enablement, or hybrid.
11. Design governance so the platform does not become a ticket queue and infrastructure does not become a bottleneck.
12. Measure developer experience, platform adoption, reliability, operational toil, ownership coverage, and collaboration effectiveness.
13. Apply the model to a case study with multiple teams, shared services, and production workloads.
14. Create a checklist to establish or improve an operating model for an IDP.

## 1. Why Must Responsibilities Be Defined?

A developer creates a service through the portal. The template generates a repository, pipeline, and deployment. The self-service API provisions a database, secret, and network binding. The application is deployed successfully. However, when a production incident occurs, questions begin to arise:

- Is the platform team responsible for fixing application code bugs?
- Is the infrastructure team responsible for restoring a database created by the app team?
- Does the app team have to patch Kubernetes nodes or the managed database engine themselves?
- Who handles an expired certificate?
- Who decides quotas, budgets, and capacity?
- Who is responsible when a template generates an insecure configuration?
- Who is on-call for the service catalog or provisioning API?
- Who notifies consumers when a provider changes an API or deprecates a version?
- Who verifies that a backup can be restored and that business data is correct?
- Who has the authority to approve a production deployment or emergency change?

Without a clear operating model, organizations typically face three problems:

1. **Ownership gap:** a critical task has no owner.
2. **Ownership overlap:** multiple teams assume another team is responsible.
3. **Coordination bottleneck:** every change requires asking a central team, even for actions developers could safely perform themselves.

An operating model defines how an organization turns technical capabilities into services with designated owners, interfaces, standards, and support mechanisms.

### 1.1. Responsibility Is More Than a Task List

A responsibility boundary must answer:

- Who is **accountable** for the outcome?
- Who has the authority to **decide**?
- Who **implements/operates**?
- Who provides data or expertise?
- Who receives notifications?
- When a failure crosses boundaries, who coordinates?
- What evidence confirms the work is complete?

For example, the platform team may own the database creation workflow, the infrastructure team operates the managed database control plane, and the application team owns the schema and business data. All three teams participate, but they are responsible for three different layers.

### 1.2. An IDP Is an Internal Product with Customers

The platform team has developers and product teams as its customers. Therefore, the platform team needs to:
- Understand needs and friction in the developer journey.
- Publish capabilities, support models, and roadmaps.
- Provide documented self-service workflows.
- Measure adoption, lead time, and satisfaction.
- Maintain backward compatibility and deprecation policies.
- Support migration, onboarding, and incidents.
- Manage the operational cost of the platform itself.

The infrastructure team provides foundational capabilities for the platform and applications to run. The application team is responsible for service behavior and business outcomes. The operating model must connect these three groups as a service chain, not three silos.

## 2. Three Teams and Three Core Scopes of Responsibility

### 2.1. Platform Team: Owning the Developer Platform Experience and Capabilities

The platform team builds and operates the Internal Developer Platform as an internal product.

The scope typically includes:
- Developer portal and service catalog.
- Software templates and golden paths.
- Self-service APIs/workflows.
- Provisioning orchestration and resource abstractions.
- Developer identity/bindings integration.
- Policy guardrails and policy feedback.
- Documentation, onboarding, and migration paths.
- Platform observability, SLOs, and support.
- Product discovery, roadmap, and developer experience.
- Platform lifecycle/versioning and integration contracts.

The platform team decides how developers interact with capabilities, how workflows are standardized, and which guardrails are surfaced in the product experience. The platform team does not automatically own every workload or every piece of infrastructure that the portal can create.

### 2.2. Infrastructure Team: Owning Foundational Infrastructure and Shared Capabilities

The infrastructure team builds and operates shared foundational infrastructure.

The scope may include:
- Cloud accounts/projects/subscriptions and landing zones.
- Network, routing, DNS, firewalls, and private connectivity.
- Kubernetes clusters, compute, storage, and foundational runtime.
- Identity federation, IAM primitives, and key management.
- Base images, node pools, patching, and host lifecycle.
- Shared database/broker/cache/storage platforms if assigned.
- Infrastructure monitoring, capacity, and resilience.
- Provider contracts, quotas, and foundational cost controls.
- Backup/DR of the infrastructure layers owned by the team.
- Infrastructure standards, automation, and IaC modules.

The infrastructure team is responsible for the reliability and security of components within its ownership boundary. The team may provide managed capabilities to the platform team, but does not automatically take responsibility for the code, schema, or business data of every application.

### 2.3. Application Team: Owning Services and Business Outcomes

The application team owns the applications it develops and operates.

The scope typically includes:
- Source code, APIs, and business logic.
- Service architecture and dependency choices.
- Application configuration and feature flags.
- Schema, data model, migrations, and data correctness.
- Application-level authentication/authorization behavior.
- Unit, integration, contract, and end-to-end tests.
- Runtime configuration within the assigned scope.
- Service dashboards, alerts, and SLOs.
- Release, deployment readiness, and rollback strategy.
- Incident triage, remediation, and customer communication.
- Dependency/library updates and vulnerability fixes.
- Business continuity and data recovery validation.

The application team uses platform and infrastructure capabilities according to contracts. They do not need to operate every infrastructure layer themselves, but they must still understand the behavior, limits, and failure modes of the dependencies their service uses.

### 2.4. Quick Comparison

| Dimension | Platform team | Infrastructure team | Application team |
| --- | --- | --- | --- |
| Primary customer | Developers/product teams | Platform and application consumers | End users/business |
| Product | Developer platform capabilities | Foundational infrastructure services | Business application |
| Main outcome | Developer flow, safe self-service | Reliable, secure, scalable infrastructure | Correct business behavior |
| Typical artifacts | Portal, catalog, templates, APIs | Accounts, clusters, network, IaC modules | Code, schemas, service configs |
| Main SLO | Platform workflow availability/latency | Infrastructure service availability/capacity | Application SLO/user journey |
| Main on-call | Portal/provisioning/control plane | Infrastructure services | Application/service behavior |
| Decision scope | Platform UX/contracts/guardrails | Infrastructure standards and operations | App design/release/data behavior |
| Typical customer signal | Developer feedback and adoption | Capacity, reliability, and support demand | User/customer outcomes |

This is a typical division. A small organization may combine platform and infrastructure; a large organization may split database operations, network, security platform, runtime, and developer experience into dedicated teams.

## 3. Distinguishing Platform Engineering, Infrastructure Engineering, and DevOps

These terms are often used interchangeably, but they describe different perspectives.

| Concept | Focus | Key question |
| --- | --- | --- |
| Infrastructure engineering | Compute/network/storage/identity foundations | Is infrastructure secure, resilient, and sufficiently provisioned for capacity? |
| Platform engineering | Self-service capabilities and developer workflows | Can developers complete their work through a paved road? |
| Application engineering | Software and business behavior | Does the service meet user requirements? |
| DevOps | How delivery and operations collaborate | Does the team have fast feedback and end-to-end lifecycle ownership? |
| SRE | Reliability engineering and service operations | How are SLOs, risk, toil, and incidents managed? |
| Security engineering | Security controls and assurance | How are risks prevented, detected, and remediated? |

### 3.1. A Platform Is Not Just a Kubernetes Cluster

Kubernetes may be part of infrastructure or a runtime platform. However, an IDP also includes:
- Catalog and discoverability.
- Templates and bootstrapping.
- Service lifecycle.
- Provisioning APIs.
- Identity/binding.
- Policy feedback.
- Documentation and support.
- Developer analytics.

If the platform team only provisions clusters while developers still have to hunt for docs, build pipelines from scratch, request permissions manually, and wire services together themselves, the platform experience still involves many manual steps.

### 3.2. Infrastructure Is Not Just Ticket Fulfillment

The infrastructure team needs to productize its capabilities:
- Provide a service catalog for network/database/compute.
- Maintain SLOs and support contracts.
- Automate provisioning and patching.
- Maintain capacity forecasts.
- Maintain version/deprecation policies.
- Provide incident communication.
- Provide APIs or workflows for platform integration.

The infrastructure team operates foundational services; the platform team integrates and presents those services as a self-service experience.

### 3.3. DevOps Does Not Mean Every Team Does Everything

DevOps promotes ownership across development and operations, feedback loops, and automation. That does not eliminate specialization or responsibility boundaries. The application team can own the service SLO while the infrastructure team owns the cluster SLO and the platform team owns the provisioning SLO.

SLOs must align so developers see an end-to-end experience and each team knows what lies within its control.

## 4. Responsibility Boundaries Across IDP Layers

A useful way to define boundaries is to look at layers and service boundaries.

~~~mermaid
flowchart TB
    DEV["Developer / Product team"]
    APP["Application team<br/>Service code, data, API, SLO"]
    IDP["Platform team<br/>Portal, catalog, templates, workflows, guardrails"]
    INF["Infrastructure team<br/>Cloud, network, clusters, storage, identity"]
    EXT["Provider / external services"]
    DEV --> APP
    APP --> IDP
    IDP --> INF
    INF --> EXT
~~~

Developers interact with the application team and the platform experience. The platform team orchestrates provisioning and policy. The infrastructure team provides the foundations used by workflows. External providers may operate part of the backend under contract.

### 4.1. Application Layer

The application team owns:
- Code and runtime behavior.
- API contracts.
- Data schemas and business validation.
- App-level secrets/configuration usage.
- Release readiness.
- Application SLOs and user-facing incidents.

The platform team provides:
- Templates, CI/CD integration, and deployment workflows.
- Standard health check/telemetry patterns.
- Policy validation.
- Service catalog metadata.

The infrastructure team provides:
- Runtime capacity and network primitives.
- Cluster/node availability.
- Base platform patching and foundational observability.

### 4.2. Platform/Control Plane Layer

The platform team owns:
- Portal/API availability.
- Catalog metadata contract.
- Workflow state machine.
- Provisioning orchestration.
- Template lifecycle.
- Policy UX and developer-facing error messages.
- Audit correlation and operation status.

The infrastructure team owns:
- Assigned underlying control plane dependencies.
- Cluster/network/identity availability.
- Provider quota/capacity interfaces.
- Shared infrastructure APIs/automation.

The application team:
- Declares workload requirements.
- Supplies accurate owner, criticality, data class, and configuration.
- Confirms application-specific constraints.
- Fixes defects in app config or code.

### 4.3. Infrastructure/Data Layer

The infrastructure team may own the backend database cluster, object storage account, network, and key service. The platform team owns the self-service abstraction and integration. The application team owns the data semantics, schema, access patterns, and recovery validation of business data.

For example:
- The infrastructure team patches the engine or cluster under contract.
- The platform team provides the database offering, provisioning API, and binding.
- The application team manages migrations of the orders table and validates data after a restore.

### 4.4. Every Task Must Have One Accountable Owner

Multiple teams may participate, but every critical decision needs one accountable owner. If all three teams are "jointly responsible" with no final decision authority, incidents easily stall.

## 5. Decision Rights: Who Has Authority to Decide What?

RACI is useful, but not sufficient on its own. An operating model must explicitly state decision rights and authority boundaries.

### 5.1. Decision Domains

| Domain | Default decision owner | Required input |
| --- | --- | --- |
| Portal UX and developer journey | Platform product owner | Developer research, app teams |
| Service catalog schema | Platform service owner | Infrastructure providers, app consumers |
| Template defaults | Platform team | App architecture/security |
| Golden path lifecycle | Platform product owner | Application teams, security |
| Cloud landing zone | Infrastructure/cloud owner | Security, platform |
| Network architecture | Network owner | Platform/app architecture |
| Cluster lifecycle | Runtime/infrastructure owner | Platform, workload owners |
| Database engine offering | Data infrastructure owner | Platform, data/app owners |
| Application schema | Application/data owner | DBA/platform guidance |
| Application release | Application owner | Change/reliability policy |
| Platform release | Platform owner | Infrastructure dependencies |
| Infrastructure maintenance | Infrastructure owner | Impacted consumers |
| Security baseline | Security authority | Platform, infrastructure, app owners |
| Exception/risk acceptance | Designated risk owner | Security, service owner |
| Business data retention | Data owner/governance | Application, legal/compliance |
| Service SLO | Service owner | Customers/dependencies |
| Shared platform SLO | Platform owner | Infrastructure and consumers |

### 5.2. Decision Authority Does Not Mean Doing Everything Yourself

The platform owner may decide the offering contract while the infrastructure team implements backend changes. The application owner may decide schema migrations while DBA/infrastructure supports engine constraints. Security may set the baseline while each service owner is responsible for applying controls to their workload.

### 5.3. Decision Record

For decisions affecting multiple teams, record:
- Problem/context.
- Options considered.
- Decision owner.
- Consulted teams.
- Chosen option and rationale.
- Consequences/trade-offs.
- Effective date and review date.
- Exceptions and expiry.
- Affected services/contracts.

Decision records reduce the risk of decisions existing only in meetings or chat.

## 6. RACI: Operational Responsibility Assignment

### 6.1. What Is RACI?

- **R — Responsible:** the person/team that executes the work.
- **A — Accountable:** the person/team ultimately accountable and holding final decision authority for the outcome.
- **C — Consulted:** consulted prior to making the decision.
- **I — Informed:** kept informed.

Each row should have one clear A. There can be multiple R/C/I entries. Avoid assigning every team to every row, or the matrix loses its value.

### 6.2. Reference RACI

| Activity | Platform | Infrastructure | Application | Security |
| --- | --- | --- | --- | --- |
| Developer portal | A/R | C | C | I |
| Service catalog UX/schema | A/R | C | C | C |
| Golden path/template | A/R | C | R/C | C |
| Cloud landing zone | C | A/R | I | C |
| Cluster/node lifecycle | C | A/R | I | C |
| Network primitives | C | A/R | C | C |
| Self-service provisioning workflow | A/R | R/C | C | C |
| Provider API integration | A/R | R/C | I | C |
| Application code | I | I | A/R | C |
| Application schema/data model | C | C | A/R | C |
| Application deployment readiness | C | C | A/R | C |
| Runtime platform patching | C | A/R | I | C |
| Application dependency patching | I/C | I | A/R | C |
| Platform control-plane incident | A/R | R/C | I | C |
| Infrastructure incident | C | A/R | C | C |
| Application incident | C | C | A/R | C |
| Security baseline | C | C | R | A |
| Application data restore validation | C | R/C | A/R | I/C |
| Infrastructure backup platform | C | A/R | I | C |
| Platform SLO | A/R | C | C | I |
| Infrastructure SLO | C | A/R | I | C |
| Application SLO | C | C | A/R | I |
| Capacity planning | C | A/R | R/C | I |
| Cost allocation/showback | A/R for platform | A/R for infra | A/R for app spend | I |
| Decommission app-owned resource | C | R/C | A | C |

This table is a starting template. Team names should be replaced according to the actual operating model, especially for database operations, SRE, FinOps, and security engineering.

### 6.3. RACI Does Not Resolve All Ambiguity

If a row has multiple A's, split it into smaller decisions. For example, "Database reliability" is too broad:
- Cluster availability: infrastructure/database platform owner.
- Provisioning workflow: platform owner.
- Schema correctness: application/data owner.
- Backup execution: owner of the backup service.
- Restore request authorization: data owner.
- Application validation after restore: application owner.

## 7. Ownership Across the Service Lifecycle

Responsibilities shift across phases, but handoffs must be explicit.

~~~mermaid
flowchart LR
    DISC["Discover need"] --> DESIGN["Design contract"]
    DESIGN --> BUILD["Build offering"]
    BUILD --> ONBOARD["Onboard consumers"]
    ONBOARD --> OPERATE["Operate and support"]
    OPERATE --> IMPROVE["Measure and improve"]
    IMPROVE --> RETIRE["Deprecate / retire"]
    RETIRE --> DISC
~~~

### 7.1. Discover

- The platform team researches developer journeys and recurring needs.
- The infrastructure team confirms capabilities, constraints, and capacity.
- The application team describes use cases, criticality, and service requirements.
- Security participates early with controls and threat models.

### 7.2. Design

- The platform team designs the offering contract, UX, and workflow.
- The infrastructure team designs the backend architecture and operational model.
- The application team confirms workload/data/runtime needs.
- Security defines policy gates and required evidence.
- A service owner is designated before building begins.

### 7.3. Build and Validate

- The platform team implements the portal/API/template.
- The infrastructure team implements or exposes backend capabilities.
- The application team tests the golden path with a representative workload.
- Security tests controls.
- All teams confirm support routes and failure behavior.

### 7.4. Onboard and Operate

- The platform team supports discovery, onboarding, and workflow issues.
- The infrastructure team supports backend availability/capacity.
- The application team operates the service and business behavior.
- An incident commander coordinates when an incident spans multiple layers.
- The service catalog records owners, SLOs, dependencies, and escalation.

### 7.5. Improve and Retire

- The platform team uses feedback/metrics to improve the product.
- The infrastructure team updates lifecycle and capacity.
- The application team upgrades workloads/dependencies according to the deprecation plan.
- The owner notifies and works with consumers before retirement.
- Do not retire an offering without a migration path and an accountable owner.

## 8. Service Ownership: Every Service Has an End-to-End Lifecycle Owner

### 8.1. Who Is the Service Owner?

The service owner is responsible for:
- Outcomes and service contract.
- Roadmap/lifecycle.
- SLOs and support model.
- Risk/exception decisions within authority.
- Dependency inventory.
- Incident coordination.
- Documentation and operational readiness.
- Handover/deprecation.

The service owner does not necessarily write every line of code or directly manage every piece of infrastructure. They ensure responsibilities are assigned to the right people and outcomes are verifiable.

### 8.2. A Service Can Have Multiple Layer Owners

Example of a PostgreSQL offering:
- Product owner: platform team.
- Provisioning workflow owner: platform engineering.
- Database backend owner: infrastructure/data platform.
- Backup service owner: backup platform team.
- Application schema/data owner: application team.
- Security/key owner: security/KMS team.
- Cost owner: consuming team or cost center.

The catalog should represent these roles separately rather than having only a single `teamOwner` field.

### 8.3. Sample Ownership Metadata

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceOwnership
metadata:
  serviceId: orders-api
spec:
  applicationOwner:
    team: team-orders
    contact: orders-oncall
  platformDependencies:
    - serviceId: developer-portal
      ownerTeam: platform-engineering
  infrastructureDependencies:
    - serviceId: postgres-production
      ownerTeam: data-infrastructure
  security:
    policyOwner: security-engineering
  serviceSlo:
    availabilityTarget: "99.9%"
  support:
    tier: production
    escalation: orders-oncall
  lifecycle:
    reviewDate: "2027-03-01"
~~~

This is example metadata. Do not include personal emails, secrets, or personal data in the catalog unless necessary; contacts can be group/on-call aliases per policy.

## 9. Platform Team: Product and Operational Responsibilities

### 9.1. Product Management

The platform team needs to:
- Define personas and developer journeys.
- Prioritize friction based on evidence.
- Manage the roadmap and service lifecycle.
- Collect feedback and adoption metrics.
- Publish changelogs, deprecations, and migration guides.
- Manage backward compatibility of the portal/APIs/templates.
- Measure time-to-first-service and time-to-change.
- Balance self-service, guardrails, and assisted support.

### 9.2. Engineering

- Portal, catalog, and search.
- API gateway/workflow orchestration.
- Template generation and repository integration.
- Identity/binding automation.
- Policy integration and feedback.
- Audit trail and operation status.
- Platform telemetry and SLOs.
- Integration with cloud/providers/CI/CD.
- Upgrade paths and compatibility tests.

### 9.3. Operations

The platform team directly operates the control plane:
- Availability of the portal/API.
- Queue/workflow health.
- Provisioning success and latency.
- Failed operation reconciliation.
- Catalog freshness.
- Template release health.
- Rate limits and tenant isolation.
- Incident communication.
- Backup/recovery of platform state under contract.

If the portal is down while workloads continue running normally, that is a platform incident. If the portal generates an invalid configuration causing workloads to fail, platform and application/infrastructure owners must triage together by layer.

### 9.4. The Platform Team Does Not Become the Operations Team for Every Application

The platform team provides paved roads, tooling, policy, and enablement. The app team remains responsible for service behavior, application SLOs, and data correctness. The platform team may assist during incidents, but does not automatically take ownership of a workload just because it was created through the portal.

## 10. Infrastructure Team: Foundational and Shared Service Responsibilities

### 10.1. Foundational Services

The infrastructure team typically owns:
- Cloud landing zones/accounts/projects.
- Network, DNS, routing, and private connectivity.
- Compute, clusters, node pools, and storage.
- Base OS/container images/runtime foundations.
- IAM federation, KMS, and foundational secrets.
- Shared database, cache, broker, or object platforms if assigned.
- Infrastructure observability and capacity.
- Provider lifecycle, quotas, and support relationships.

### 10.2. Operational Contract

Each infrastructure offering needs to specify:
- Scope and supported configurations.
- Availability/maintenance expectations.
- Provisioning/update/delete semantics.
- Capacity/quotas/limits.
- Backup/restore responsibilities.
- Security baseline.
- Version lifecycle.
- Incident/support route.
- Change notification.
- Consumer obligations.

### 10.3. The Infrastructure Team Is Not Responsible for Business Correctness

For example, the database team can ensure:
- The cluster has HA per tier.
- The engine is patched per policy.
- Backup jobs run.
- Metrics/alerts function.
- Restore operations complete per runbook.

The application/data owner must verify:
- Tables and schemas are correct.
- Transactions/business invariants hold.
- Restored data is fit for purpose.
- The app can connect and serve business flows.

## 11. Application Team: Service Ownership and Production Readiness

### 11.1. Technical Responsibilities

The application team is responsible for:
- Source code and architecture.
- API/data contracts.
- Dependencies and libraries.
- Configuration/feature flags.
- Schema migrations.
- Application-level security.
- Tests and releases.
- Telemetry and service SLOs.
- Runbooks and incident response.
- Backup/restore validation for business data.

### 11.2. Responsibilities When Using Managed Services

Managed services reduce infrastructure operational burden, but do not eliminate application responsibilities:
- Selecting the appropriate tier/capacity.
- Using connection pools/retries safely.
- Managing schemas and indexes.
- Designing idempotency for async operations.
- Understanding quotas and failure modes.
- Defining retention/data classification.
- Testing failover and restore behavior.
- Upgrading clients/drivers according to the compatibility matrix.

### 11.3. Application Teams Must Declare Metadata Honestly

Self-service only works if consumers provide:
- Owner/on-call.
- Environment and criticality.
- Data classification.
- Expected load/capacity.
- Dependencies.
- Backup/retention requirements.
- SLO and support tier.
- Deployment/runtime configuration.

The platform cannot infer business criticality or data purpose solely from a repository name.

## 12. Shared Responsibility: Where All Three Teams Must Coordinate

Some domains cannot be assigned entirely to a single team.

| Domain | Platform | Infrastructure | Application |
| --- | --- | --- | --- |
| Provisioning | Own workflow/API | Own backend capability | Supply valid request/metadata |
| Security | Encode guardrails/UX | Secure infrastructure | Secure code/data/config |
| Reliability | Control-plane SLO | Infrastructure SLO | Application SLO |
| Observability | Platform telemetry standards | Infrastructure metrics | App logs/traces/business metrics |
| Capacity | Aggregate demand/product quotas | Backend capacity | Forecast workload |
| Backup/restore | Workflow/integration | Backup platform execution | Data owner authorization and validation |
| Incident | Coordinate platform failures | Restore infra layer | Restore business behavior |
| Change | Platform release/contract | Infrastructure maintenance | App release/schema |
| Cost | Platform cost visibility | Shared infrastructure cost | Workload consumption and optimization |
| Lifecycle | Offering deprecation | Backend/version retirement | Consumer migration |

### 12.1. Shared Responsibility Does Not Mean Ambiguous Responsibility

Each domain needs:
- One final owner per decision.
- Interfaces between teams.
- Handoff conditions.
- Escalation routes.
- Evidence/telemetry.
- Service contracts.
- Review cadence.

### 12.2. Example: Database Restore

1. Application owner requests the restore, specifying scope and business purpose.
2. Data owner approves point-in-time and data handling.
3. Platform workflow validates the request and orchestrates the operation.
4. Infrastructure/database team executes the restore per runbook.
5. Security verifies access/keys if needed.
6. Application team verifies schema, records, and business behavior.
7. Platform updates operation state/catalog.
8. Service owner decides when to open traffic.

A successful provider restore step does not mean the business service has recovered.

## 13. Service Contracts, OLAs, and Support Boundaries

### 13.1. Service Contract

A service contract between platform/infrastructure and consumers should state:
- Provided capabilities.
- Supported use cases and exclusions.
- Request/response and lifecycle semantics.
- Limits, quotas, and rate limits.
- SLO/availability.
- Maintenance/deprecation.
- Security responsibilities.
- Consumer obligations.
- Support hours/severity/escalation.
- Data/backup/retention responsibilities.

### 13.2. SLA, SLO, and OLA

- **SLO:** reliability/quality target for a service.
- **SLA:** formal commitment with consequences or remedies if breached.
- **OLA:** internal agreement between teams to support a service-level outcome.

For example:
- Portal SLO: 99.9% request availability.
- Provisioning workflow OLA: 95% of standard database requests complete within 15 minutes, excluding provider outages.
- Infrastructure OLA: cluster API and network dependencies meet agreed availability levels.
- Application SLO: 99.9% successful order requests.

Do not mechanically add or multiply these numbers. End-to-end availability depends on topology, failure modes, and dependency behavior.

### 13.3. Support Tiers

| Tier | Workload example | Support model |
| --- | --- | --- |
| Development | Recreateable, no customer data | Business hours, best effort |
| Standard production | User traffic and backups | Team-based on-call, defined escalation |
| Critical production | Business-critical, strict recovery | 24x7/on-call, tested DR, change controls |
| Regulated/high sensitivity | High data/security obligations | Additional controls and approvals |

Tiers must match actual capability. Do not promise 24x7 if staffing, runbooks, and corresponding provider support are not in place.

## 14. Cross-Boundary Incident Management

### 14.1. Who Takes the Incident?

- Portal/provisioning/API failure: platform on-call.
- Cluster/network/storage outage: infrastructure on-call.
- Application error/business flow: application on-call.
- Identity/security incident: security owner with affected service owners.
- Multi-layer outage: incident commander coordinates, each team investigates its own layer.

### 14.2. Triage by Service Boundary

~~~mermaid
flowchart TD
    ALERT["Alert / developer report"] --> IMPACT["Identify affected service and scope"]
    IMPACT --> LAYER{"Primary failing layer?"}
    LAYER -->|Portal / workflow| PLATFORM["Platform on-call"]
    LAYER -->|Network / cluster / storage| INFRA["Infrastructure on-call"]
    LAYER -->|Code / schema / business flow| APP["Application on-call"]
    LAYER -->|Identity / policy| SEC["Security + relevant owner"]
    PLATFORM --> IC["Incident commander if multi-team"]
    INFRA --> IC
    APP --> IC
    SEC --> IC
    IC --> RESTORE["Mitigate, verify, communicate"]
    RESTORE --> REVIEW["Post-incident review and actions"]
~~~

### 14.3. Handoffs Must Not Delay Mitigation

If the root cause is not yet known:
- An incident commander coordinates.
- The team receiving the symptom first holds temporary incident ownership.
- Platform/infrastructure/application teams gather evidence together.
- Do not close an incident by transferring a ticket.
- Handoff is only complete when the receiving team confirms and has context/evidence.

### 14.4. Incident Communication

A multi-layer incident needs one unified status page/channel or update route:
- Customer impact.
- Affected services/regions.
- Current mitigation.
- Owners investigating.
- Next update time.
- Recovery verification.
- Follow-up actions.

Each team can post domain-specific updates, but internal users need one end-to-end picture.

## 15. Change Management and Release Coordination

### 15.1. Change Types

- Platform product release.
- Infrastructure maintenance/patching.
- Provider engine/API upgrade.
- Template/CI pipeline change.
- Policy/security baseline change.
- Application release/schema migration.
- Network/DNS/certificate rotation.
- Shared service deprecation.

Each change type has its own owner, blast radius, and approval model.

### 15.2. Responsibility Boundaries

| Change | Decision owner | Implementer | Consumer responsibility |
| --- | --- | --- | --- |
| Portal UX/API contract | Platform | Platform | App teams adopt changes |
| Template default | Platform | Platform | App owner reviews generated code |
| Cluster patch | Infrastructure | Infrastructure | App team validates workload behavior |
| DB engine upgrade | Database/infrastructure owner | Infrastructure/provider | App owners validate driver/schema/business |
| App schema migration | Application/data owner | Application | Platform/DBA advise |
| Security baseline | Security authority | Relevant platform/infra/app owners | App owner remediates workload |
| App release | Application owner | Application | Platform/infra support paved road |
| Offering deprecation | Platform product owner | Platform + infrastructure | Consumer teams migrate |

### 15.3. Change Calendar and Compatibility Windows

Platform/infrastructure should publish:
- Maintenance windows.
- Deprecation dates.
- Supported version ranges.
- Migration guides.
- Breaking changes.
- Emergency change process.
- Consumer action deadlines.
- Contact/escalation.

Application teams must register critical workloads and blackout periods if required by process.

### 15.4. Emergency Changes

Security incidents or provider emergencies may require shortened notice. In such cases:
- The authority decides the emergency scope.
- An incident/change record is opened.
- Impacted owners are notified as early as possible.
- Compensating controls are recorded.
- Validation and post-change review are mandatory.
- Any exception has an expiry.

## 16. Security Ownership Under Shared Responsibility

### 16.1. Platform Team

- Provide secure defaults in templates/workflows.
- Enforce policy-as-code at provisioning/deployment boundaries.
- Prevent secrets from leaking in logs/outputs.
- Provide identity/binding flows.
- Record audits and policy feedback.
- Manage security of the portal/control plane.

### 16.2. Infrastructure Team

- Protect cloud accounts, networks, clusters, base images, and foundational services.
- Patch nodes/hosts/runtimes per ownership.
- Manage KMS/identity primitives and security monitoring.
- Configure segmentation, encryption, and backup controls.
- Remediate infrastructure vulnerabilities.
- Ensure provider contracts/controls are understood.

### 16.3. Application Team

- Secure coding, dependency updates, and threat modeling.
- App authentication/authorization.
- Data classification and minimization.
- Proper secret usage.
- Input validation and business permissions.
- Fix application vulnerabilities.
- Protect logs and customer data.
- Execute incident response for the app.

### 16.4. Security Team

The security team sets standards, conducts threat/risk reviews, provides assurance, and handles escalation. It cannot become the operational owner of every application control. Application/platform/infrastructure owners must still implement controls within their scopes.

## 17. Reliability, Backup, and Disaster Recovery Ownership

### 17.1. Separating Reliability by Layer

| Layer | Primary owner | SLI example |
| --- | --- | --- |
| Developer portal | Platform | Request availability/latency |
| Provisioning workflow | Platform | Success rate/time to provision |
| Cloud/network/cluster | Infrastructure | API availability, node/network health |
| Managed database backend | Database/infrastructure owner | Availability, failover, backup job |
| Application | Application | Successful user transactions |
| Business workflow | Business/application owner | Orders processed correctly |

### 17.2. Backup Responsibility

Distinguish between:
- Backing up infrastructure/cluster configuration.
- Backing up the database engine/data.
- Application-consistent backups.
- Data retention and legal hold.
- Executing restore operations.
- Application/data validation.
- Business recovery sign-off.

The platform team may provide the restore request workflow. The infrastructure team may run backend backups/restores. The application/data owner decides what data needs recovery and confirms business results.

### 17.3. DR Exercise

A DR drill requires:
- Scenario and scope.
- Incident/DR commander.
- Infrastructure recovery owner.
- Platform control-plane recovery owner.
- Application validation owner.
- Data owner.
- Communications.
- RTO/RPO measurement.
- Evidence and follow-up.

Restoring a cluster without deploying the app or verifying business flows does not prove end-to-end service recovery.

## 18. Capacity, Performance, and FinOps

### 18.1. Capacity Responsibilities

- The infrastructure team forecasts backend capacity and provider limits.
- The platform team forecasts aggregate demand across offerings and quotas.
- The application team forecasts traffic, storage growth, and workload patterns.
- FinOps coordinates cost allocation/optimization.
- Service owners manage capacity risks within SLOs.

### 18.2. Cost Ownership

| Cost | Typical owner |
| --- | --- |
| Portal/control plane | Platform |
| Shared clusters/network | Infrastructure |
| Dedicated workload resources | Application/cost center |
| Shared service base capacity | Infrastructure/service owner |
| Per-tenant usage | Consumer/application team |
| Logs/metrics/traces | Telemetry service owner and consumers per retention |
| Egress/transfer | Per source/destination cost contract |
| Idle/orphaned resources | Resource owner; platform supports discovery |

### 18.3. Quotas and Guardrails

The platform team surfaces quota and budget feedback in developer workflows. The infrastructure team manages hard limits/backend capacity. The application team selects appropriate sizing and is responsible when workloads grow beyond forecast.

Do not set quotas solely on technical capacity; factor in tier, criticality, fairness, and an exception path.

## 19. Service Catalog as a Queryable Ownership Source

### 19.1. Minimum Metadata

Each service/resource should have:
- Unique ID and type.
- Environment/tier/criticality.
- Product/service owner.
- Application/data owner if applicable.
- Infrastructure/platform owner.
- Support/on-call route.
- SLO/OLA.
- Dependencies and consumers.
- Data class/retention.
- Backup/restore responsibility.
- Cost center.
- Lifecycle state/version.
- Runbooks, dashboards, and escalation.
- Review date.

### 19.2. Separate Owner Roles

A service may have the following fields:
- `productOwner`
- `applicationOwner`
- `infrastructureOwner`
- `dataOwner`
- `securityContact`
- `supportGroup`
- `costCenter`

Do not force everything into a single `ownerTeam` field when decisions require different authorities.

### 19.3. Catalog Freshness

- Owners attest periodically.
- Binding/deployment metadata updates automatically.
- Dependency graph reconciles with telemetry.
- Stale owners are reminded/escalated.
- Orphaned services move to review status.
- Decommissioning only proceeds when owners/dependencies are clear or a governance decision exists.

## 20. Paved Roads and Self-Service Do Not Erase Ownership

### 20.1. Platform Owns the Paved Road

The platform team ensures:
- Templates have secure defaults.
- Workflows have validation and clear errors.
- Provisioning is idempotent and observable.
- Documentation and examples are up to date.
- Upgrade/migration paths have guidance.
- Consumers can view operation state.
- Support routes are clear.

### 20.2. Application Owns Proper Usage

The application team:
- Provides accurate metadata.
- Reviews code/config generated from templates.
- Selects appropriate tiers.
- Protects data and secrets.
- Verifies application readiness.
- Monitors SLOs and fixes app errors.
- Upgrades when an offering is deprecated.

### 20.3. Infrastructure Owns the Backend Contract

The infrastructure team:
- Publishes supported capabilities/limits.
- Operates backends and capacity.
- Updates versions/maintenance.
- Guarantees network/identity/storage contracts.
- Provides metrics and incident signals.
- Coordinates during provider/backend failures.

### 20.4. Exceptions Are Not Unlimited Bypasses

A workload needing custom networking, larger quotas, or a legacy engine must have:
- Business reason.
- Risk owner.
- Compensating controls.
- Expiry/review date.
- Migration path.
- Approval.
- Audit.

## 21. Escalation and Conflict Resolution

### 21.1. Escalation Path

1. Consumer/application owner describes impact and evidence.
2. Service owner identifies layer and priority.
3. Platform/infrastructure owner accepts actions within their boundary.
4. Incident/change commander coordinates if multiple teams are involved.
5. Domain owner/engineering manager resolves capacity/priority conflicts.
6. Risk authority decides exceptions/security trade-offs.
7. Product/technology leadership resolves long-term roadmap conflicts.

### 21.2. When Two Teams Disagree on Ownership

- Bring symptoms and service contracts as evidence.
- Identify the specific resource/decision, avoiding generic debates.
- Check RACI and decision records.
- Designate an interim owner so the incident is not left unattended.
- Escalate within a time limit.
- Update the contract/catalog after the decision.

### 21.3. Do Not Bounce Tickets Back and Forth

A ticket may only be transferred when:
- The receiving team confirms.
- Context/evidence is complete.
- Customer impact and mitigation are preserved.
- The new ownership is clear.
- The incident commander continues tracking end-to-end.

## 22. Organizational Models: Choosing the Right Structure

### 22.1. Centralized Platform Team

One central team owns the portal, templates, and workflows.

**Best suited when:**
- The organization is standardizing developer experience.
- There are many repetitive needs.
- Consistent guardrails are required.
- App teams lack capacity to build tooling.

**Risks:**
- Platform becomes a bottleneck.
- Roadmap drifts away from domain needs.
- Central team gets pulled into application support.

### 22.2. Federated/Platform-as-Product

A core platform team owns the core experience and contracts; domain platform teams provide specialized capabilities.

For example:
- Developer experience core.
- Data platform.
- Runtime platform.
- Network/connectivity platform.
- Security platform.

**Benefits:** deep expertise and domain-close ownership.  
**Risks:** fragmented portals/APIs/policies without standard contracts.

### 22.3. Embedded Enablement

Platform engineers work closely with application teams to build paved roads and improve workflows.

**Benefits:** understanding friction and domain constraints.  
**Risks:** dispersed knowledge, difficult to maintain reusable capabilities.

### 22.4. Hybrid

A core platform team owns UX/API/catalog, infrastructure/domain teams own backend capabilities, and application teams own workloads. This is often a pragmatic starting point for an IDP with many shared services.

### 22.5. Hybrid Model Diagram

~~~mermaid
flowchart TB
    CORE["Core platform product team"]
    DX["Developer experience / portal"]
    ORCH["Provisioning and policy orchestration"]
    INF["Infrastructure domain teams"]
    DATA["Data platform"]
    NET["Network / identity"]
    RUNTIME["Runtime / compute"]
    APP1["Application teams"]
    APP2["Product teams"]
    CORE --> DX
    CORE --> ORCH
    ORCH --> INF
    INF --> DATA
    INF --> NET
    INF --> RUNTIME
    APP1 --> DX
    APP2 --> DX
~~~

## 23. How to Establish an Operating Model

### 23.1. Start from a Service Inventory

List:
- Platform products.
- Infrastructure offerings.
- Applications.
- Shared services.
- Critical dependencies.
- Owners/support groups.
- SLOs and contracts.
- Current operational gaps.

Do not start by drawing an org chart and forcing every service into its boxes.

### 23.2. Define Ownership Boundaries

For each service, identify:
- Product/service owner.
- Technical implementer.
- Operational owner.
- Data owner.
- Security authority.
- Consumer obligations.
- Escalation path.

### 23.3. Write Service Contracts

Describe capabilities, limits, lifecycle, SLOs, support, security, data responsibilities, and change notices.

### 23.4. Dry-Run with Incident/Change Scenarios

Test the model against:
- Portal down.
- Cluster outage.
- Database restore.
- Application vulnerability.
- Certificate expiry.
- Provider API deprecation.
- Quota exhaustion.
- Tenant decommission.
- Cross-team security incident.

If a scenario does not clearly show who decides and who acts, boundaries are not clear enough.

### 23.5. Review and Improve

- Measure handoff delays.
- Review incident root causes.
- Collect developer feedback.
- Review orphaned services/owners.
- Adjust RACI.
- Update contracts.
- Re-evaluate workload growth and team capacity.

## 24. Metrics for the Operating Model

### 24.1. Developer Experience

| Metric | Meaning |
| --- | --- |
| Time to first service | Time from request to a deployed service |
| Self-service completion | Rate of workflows completed without manual handoffs |
| Developer satisfaction | Assessment of experience and usability |
| Platform adoption | Percentage of teams/workloads using paved roads |
| Time waiting for ownership | Time spent waiting for a team to accept responsibility |
| Documentation success | Rate of tasks completed via docs/workflows |

### 24.2. Operational Effectiveness

- Incident MTTR by layer and end-to-end.
- Handoff count and handoff delay.
- Change failure rate.
- Provisioning success/latency.
- Infrastructure availability.
- Platform workflow availability.
- Application SLO attainment.
- Capacity forecast accuracy.
- Vulnerability remediation time.
- Backup restore test success.
- Ownership metadata completeness.
- Orphaned service/resource count.

### 24.3. Collaboration Quality

- Ticket reassignment rate.
- Incidents lacking an accountable owner.
- Time to identify an incident commander.
- Number of overdue exceptions.
- Number of dependencies without an owner.
- Percentage of changes with an impact assessment.
- Percentage of post-incident action items closed.
- Percentage of handovers accepted by the receiving team.

### 24.4. Do Not Optimize a Single Metric in Isolation

A drop in ticket count might just mean app teams do not know where to get help. A higher self-service rate might hide automated workflows creating misconfigured resources. Lower MTTR might result from closing incidents early before business flows are restored.

Combine speed, quality, reliability, security, and developer outcomes.

## 25. Anti-Patterns in Responsibility Definition

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Platform owns every application created by portal | Platform becomes a bottleneck | App team retains service ownership |
| Infrastructure only accepts tickets | Slow provisioning, lacking product contract | API/service catalog and automation |
| App team must manage all infrastructure | Toil and security drift | Managed capabilities with clear shared responsibility |
| No accountable owner | Incidents bounce around | One A per decision |
| Single ownerTeam for every layer | Unclear who restores, patches, validates | Separate product/app/infra/data/security roles |
| RACI has too many A's | No one makes the final call | Split decisions into specific activities |
| Platform is just a Kubernetes cluster | Ignores developer journey and workflows | Productize catalog, templates, APIs, docs |
| Disconnected SLOs | Every team is green while user journey is red | End-to-end SLIs and dependency contracts |
| Managed database means app needs no DBA thinking | Bad schemas/queries/recovery | App owner owns data correctness |
| Security belongs only to security team | App/platform fail to fix flaws | Shared responsibility by layer |
| DevOps means everyone does everything | Ambiguous ownership | Skill collaboration + explicit boundaries |
| Incident ticket transferred without handoff | MTTR increases | Incident commander and accepted handoff |
| Templates without owner/version | Generated projects go stale | Template lifecycle and compatibility |
| Unannounced platform releases | Many consumers break | Changelog/deprecation/migration path |
| Infrastructure changes without consumer inventory | Unexpected outages | Change impact and maintenance contract |
| No support tiers | Unrealistic expectations | Tiers by criticality and capability |
| Inaccurate app metadata | Wrong quotas/backups/security | Server validation and owner attestation |
| Exceptions without expiry | Legacy risks persist forever | Time-bound exceptions |
| Cost without an owner | Shared costs go unmanaged | Cost allocation and usage attribution |
| Handover only changes a tag | Alerts/permissions remain wrong | Operational acceptance |
| Central platform team accepts every custom request | Roadmap breaks | Product principles and exception governance |
| Not measuring developer friction | Platform builds unneeded features | Research, journey metrics, and feedback |

## 26. Case Study: Operating an IDP for Multiple Product Teams

**Hypothetical context:** May Bien Company has 35 application teams and an Internal Developer Platform. Current structure:

- Platform team: 8 engineers, owning the portal, service catalog, templates, and provisioning workflows.
- Infrastructure team: 10 engineers, owning cloud landing zones, Kubernetes, networking, IAM, and shared databases/brokers.
- Security team: 4 engineers, owning the baseline, policy authority, and incident escalation.
- Application teams: each team owns its services, code, schemas, releases, and SLOs.

An incident occurs: the portal creates a production database successfully, but the application cannot connect due to a new network policy. Developers open a ticket with the platform team. Platform argues provisioning succeeded; infrastructure argues the network policy is the correct default; the app team argues the golden path must work end-to-end.

### 26.1. Boundary Analysis

- The platform team owns the workflow and the contract must surface network requirements, binding state, and validation.
- The infrastructure team owns the network capability, policy implementation, and network telemetry.
- The application team owns declaring accurate workload identity/namespace/egress needs and verifying app connectivity.
- The security team owns the baseline and exception authority.
- The incident commander coordinates mitigation and communication.

### 26.2. Triage

1. Platform checks operation ID, provisioning state, and binding output.
2. Infrastructure checks network policies, routes, DNS, and flow logs.
3. Application checks runtime identity, connection config, and client errors.
4. Security verifies policy intent and grants an exception if needed.
5. Teams identify a mismatch between the template contract and the backend network capability.
6. Mitigate using an approved configuration.
7. Update template/workflow validation and infrastructure documentation.
8. Add an integration test from a representative workload to the database.
9. Record owners/actions/deadlines in the post-incident review.

### 26.3. Long-Term Decision

The platform team updates the service contract so provisioning completion includes binding/network readiness checks. The infrastructure team publishes network profiles and failure signals. Application teams update readiness checks and metadata. Security reviews the guardrail. Do not shift full responsibility onto one team simply because the incident surfaced through the portal.

## 27. Practical Exercise: Building a Responsibility Model for an IDP

**Hypothetical context:** An organization has 18 application teams. They are rolling out an IDP with:
- Developer portal and service catalog.
- Templates for Java/Node services.
- Self-service PostgreSQL, cache, and queue.
- Kubernetes runtime.
- Central IAM, secrets, and network.
- CI/CD and observability.
- Backup/restore workflows.

Three core groups:
- Platform team with 6 engineers.
- Infrastructure team with 9 engineers.
- Application teams with their own on-call rotations.
- Security as an advisory group and policy authority.

Current issues:
- App teams wait on platform to grant production permissions.
- Platform team directly fixes failed application deployments.
- Infrastructure team only takes tickets, with no published SLOs.
- Unclear who verifies database restores.
- An expired certificate disrupted 4 services.
- Shared broker has an unowned topic.
- Developer feedback says templates lack migration guides.

### 27.1. Tasks

1. Write short charters for platform, infrastructure, and application teams.
2. Define 10 decision domains and one accountable owner per domain.
3. Build a RACI for portal, cluster patching, DB restore, schema migration, secret rotation, app release, network change, and decommission.
4. Distinguish platform product SLO, infrastructure SLO, and application SLO.
5. Design service catalog metadata with product/app/infra/data/security/support owners.
6. Define self-service boundaries for dev/staging/production.
7. Build support tiers and escalation routes.
8. Design incident handoff when a failure involves portal, network, and application.
9. Propose an OLA between platform and infrastructure for provisioning.
10. Specify who executes and who verifies a database restore.
11. Design certificate lifecycle/rotation responsibilities.
12. Propose a process to find owners for orphaned shared broker topics.
13. Write deprecation/change communication for a template with a breaking update.
14. Recommend a centralized, federated, or hybrid organizational model and explain why.
15. Select 8 metrics to measure developer experience and collaboration.
16. Build a 90-day plan to improve the ownership model.

### 27.2. Suggested Solution Direction

- Platform team owns portal/workflows/templates and developer-facing contracts.
- Infrastructure team owns cluster/network/IAM primitives/shared backends per charter.
- Application team owns code, schemas, business data correctness, releases, and service SLOs.
- Security retains policy authority; each team implements controls in the layer it manages.
- Database restore: data owner authorizes, infrastructure/DBA executes backend restore, app team validates business data, platform workflow records operation state.
- Certificate: infrastructure/security owns issuance/rotation capability; service owner confirms hostname/consumers and rollout readiness.
- Unowned topic: block deletion/changes, discover producers/consumers, assign an accountable owner.
- Template breaking update: version, changelog, migration guide, deprecation window, compatibility tests.
- Provisioning OLA must measure from request accepted to usable resource and binding, not just provider create success.
- 90-day plan starts with service inventory, ownership metadata, RACI, support contracts, incident drills, and metric baselines.

## 28. Checklist for Establishing an Operating Model

| Question | Required evidence |
| --- | --- |
| Does the platform team have a product charter? | Mission, customers, scope, roadmap |
| Does the infrastructure team have a service catalog? | Capabilities, owners, SLOs, support |
| Do application teams have service owners? | Team/on-call/criticality |
| Are decision domains defined? | Decision matrix and decision records |
| Does every decision have an accountable owner? | RACI/authority |
| Is RACI free of ambiguous multiple A's? | Row-by-row review |
| Do platform/APIs/templates have owners/versions? | Catalog/changelog |
| Do infrastructure offerings have contracts? | Limits, SLOs, lifecycle |
| Is application metadata complete? | Owner, data class, dependencies |
| Is shared responsibility clear? | Layer boundaries and handoffs |
| Are incident commander/escalation clear? | Runbook and contact route |
| Are incident handoffs confirmed? | Accepted ownership/context |
| Are platform/infrastructure/app SLOs linked? | SLI map/dependency graph |
| Are backup/restore responsibilities clear? | Authorize/execute/validate |
| Are security responsibilities defined by layer? | Control ownership |
| Is there a change/deprecation communication process? | Calendar, notice, migration guide |
| Do capacity and quotas have owners? | Forecast, limits, exceptions |
| Do cost centers and showback have owners? | Billing tags/reports |
| Do support tiers match capability? | Hours/on-call/restore evidence |
| Do exceptions have expiry? | Risk owner and review date |
| Is service catalog freshness maintained? | Owner review automation |
| Is developer feedback collected? | Journey research/surveys |
| Do metrics balance speed and reliability? | Scorecard |
| Are cross-team drills conducted? | Incident/restore/decommission drills |
| Do post-incident actions have owners/deadlines? | Action tracking |
| Is the operating model reviewed periodically? | Governance cadence |

## 29. Key Takeaways

- **The platform team owns the developer platform as an internal product:** portal, catalog, templates, self-service APIs, workflows, guardrails, and developer experience.
- **The infrastructure team owns foundational infrastructure and shared capabilities within its charter:** cloud, network, clusters, storage, identity, capacity, and backend operations.
- **The application team owns services and business outcomes:** code, APIs, schemas, data correctness, releases, application SLOs, and incident remediation.
- A resource can have multiple layer owners; the catalog should separate product owner, application owner, infrastructure owner, data owner, security contact, and support group.
- Every decision needs one clear accountable owner. RACI aids assignment, but must be paired with decision rights, service contracts, and escalation.
- Self-service does not eliminate ownership: platform builds paved roads, infrastructure guarantees backend contracts, and applications declare and operate workloads properly.
- Security, reliability, backup, capacity, cost, and incidents are shared domains; divide them by layer and outcome.
- When an incident spans multiple teams, an incident commander coordinates end-to-end; do not bounce tickets to evade ownership.
- Platform/infrastructure/application SLOs must connect into developer and user journeys; one green layer does not guarantee a healthy overall system.
- An appropriate operating model can be centralized, federated, embedded, or hybrid; choose based on scale and needs, not an existing org chart.
- Measure developer experience, reliability, handoffs, ownership coverage, operational toil, and cost; do not optimize ticket count or self-service rate alone.
- A mature IDP makes clear **who decides, who executes, who operates, who validates, and who supports** at every stage of the service lifecycle.

**Self-check question:** A provisioning workflow creates a database successfully, but the application cannot connect due to a network policy; platform claims the resource is ready, infrastructure claims the policy is correct, and application claims the golden path is broken. How would you designate the incident commander, accountable owners, evidence to collect, and operating model changes to prevent recurrence?
