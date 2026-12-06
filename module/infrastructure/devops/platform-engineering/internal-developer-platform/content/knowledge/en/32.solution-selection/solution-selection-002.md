# Comparing Build, Buy, and Composing Multiple Components

## 1. Three paths for an Internal Developer Platform

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through standard pathways (*golden paths*). An IDP typically connects a service catalog, software templates, a self-service API, workflow orchestration, infrastructure provisioning, identity, secrets, policy, and observability. When an organization decides to implement an IDP, there are three common architectural and investment paths:

1. **Build:** the organization develops the experience layer and required underlying capabilities in-house.
2. **Buy/adopt:** purchase or deploy an existing product/solution, then configure and integrate it.
3. **Hybrid/compose:** use existing products or projects for certain capabilities, build others in-house, and connect them into a unified experience.

Neither path is universally better. The decision depends on how specialized the developer journeys are, existing capabilities, toolchain, scale, risk, operational capacity, and long-term investment ability. One organization might have a strong platform team yet still be better off buying a catalog; another might need to build a specialized workflow while continuing to use its existing managed identity, secret manager, and CI/CD.

The goal is not to own the most code or buy the fewest products. The goal is to deliver an IDP that developers can use, the platform team can operate, security can control, and the organization can evolve long-term at reasonable cost.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish build, buy/adopt, and hybrid/compose at the capability level.
2. Identify which parts create differentiating advantage and which should use specialized services.
3. Design ownership boundaries across platform core, connectors, and systems of record.
4. Compare cost, staffing, operations, security, lock-in, and deployment speed.
5. Select a reference architecture suited to the organization.
6. Build a TCO model and perform sensitivity analysis by scale.
7. Plan migration/coexistence and avoid big-bang replacements.
8. Design a PoC, decision record, and phased implementation roadmap.

## 2. Asking the right questions before choosing a model

A request like "we need a developer portal" is not enough to decide between build and buy. Clarify what problem the organization is trying to solve:

- Can developers not find templates and engineering standards?
- Does creating repositories, environments, and pipelines require too many tickets?
- Do resource provisioning systems lack APIs or stable integrations?
- Does the service catalog lack owners, dependencies, and lifecycle?
- Do golden paths vary across teams, making maintenance difficult?
- Does the platform team have to support too many repetitive operations?
- Does security want to control identity, secrets, and policy in one consistent flow?
- Does the organization want a bespoke internal product or simply to orchestrate its existing toolchain?

If the core problem is missing ownership and service data, buying an orchestration platform may not solve it. If the problem is repetitive workflows with clear APIs, building a workflow engine in-house may add unnecessary burden.

### 2.1. Distinguishing outcomes from implementation

| Desired outcome | Implementations to consider |
| --- | --- |
| Developers find services and owners | Off-the-shelf catalog or extended catalog |
| Initialize services to standard | Template/scaffolding engine |
| Provision resources per policy | IaC, provider controller, or cloud API |
| One unified status for workflows | Orchestration engine or service API |
| Secure identity and secrets | Identity provider, workload federation, secret manager |
| Portal tailored to internal journeys | Off-the-shelf portal, extensions, or custom UX |

Outcomes should remain stable across multiple technical options. Implementations can change when a PoC or economics show another option fits better.

### 2.2. Determining at which level the decision applies

Build/buy/hybrid can be applied separately to:

- The entire IDP product.
- Developer portal and catalog.
- Template/scaffolding.
- Workflow orchestration.
- Provisioning and infrastructure control plane.
- Policy engine.
- Integration framework.
- Analytics and developer experience measurement.

Do not force every capability to use the same ownership model. You can buy a portal, adopt an open-source catalog engine, build certain specialized connectors, and continue using existing CI/CD, IAM, and secrets.

## 3. Decomposing the IDP into capabilities before assigning ownership

To compare accurately, decompose the IDP into capabilities with distinct goals, data owners, and lifecycles. A single product may offer many capabilities, yet it does not necessarily need to be the system of record for all of them.

### 3.1. Capability map

| Capability | Role | Ownership question |
| --- | --- | --- |
| Developer experience | Portal, CLI, API, and journeys | What UX needs deep customization? |
| Service catalog | Metadata, owners, dependencies, lifecycle | Where is the authoritative data source? |
| Templates | Scaffolding and golden paths | Who creates, versions, and supports templates? |
| Self-service API | Request and orchestration entry point | Who enforces authorization? |
| Workflow engine | State, retries, compensation | Is a custom lifecycle needed? |
| Provisioning | Resource creation/update/delete | Where are the system of record and state? |
| Identity/access | User and workload identity | Should existing IdP/IAM be used? |
| Secrets/PKI | Credential and certificate lifecycle | Is there a standard secret manager/CA? |
| Policy/governance | Guardrails and exceptions | What is the policy source of truth? |
| Observability | Telemetry, SLO, audit | Use existing platform or build in-house? |
| Analytics | Adoption, journey metrics, cost | How are the event model and data ownership structured? |
| Support/lifecycle | Runbooks, upgrades, decommissioning | Which team holds long-term accountability? |

### 3.2. Classifying capabilities by nature

**Differentiating capabilities** are those that create a unique experience or advantage for the organization—for example, specialized approval workflows, service lifecycle models, complex policy integrations, or a unified experience across multiple internal systems.

**Commodity capabilities** are those with many mature, standardized solutions that do not create significant unique advantage—for example, identity federation, secret storage, metrics collection, source control hosting, or artifact registries.

**Context-specific capabilities** sit between the two groups. For example, a service catalog may be a commodity in a small organization, but become specialized when managing thousands of services, multiple data sources, and a complex ownership graph.

### 3.3. Ownership matrix

For each capability, assign one of the models:

- **Own:** the organization owns the code, roadmap, and operations.
- **Configure:** use an existing product, configure and administer it.
- **Integrate:** own adapters/connectors, without owning the system of record.
- **Consume:** use a specialized service via API.
- **Delegate:** hand operations to a vendor or another platform team.

A single capability can involve multiple roles: the platform team owns the integration layer, while consuming the identity service and delegating CA operations to the security team.

## 4. The Build approach

Building means the organization takes responsibility for designing, developing, testing, releasing, and operating the IDP software. This may apply only to the experience layer or include the catalog, API, and orchestration as well.

### 4.1. When building makes sense

- Journeys involve specialized processes unsupported by existing products.
- The organization requires a distinct data model or lifecycle.
- Deep internal integration requirements exist that external APIs cannot satisfy.
- Control over UX, API contracts, or deployment model is needed.
- A stable product/platform engineering team is in place.
- Multi-year maintenance funding exists, not just for a prototype.

### 4.2. Value of building

- Tailored to the organization's language and processes.
- Full control over roadmap and prioritization.
- Direct integration with specialized internal systems.
- Control over data model, APIs, and lifecycle.
- Potential avoidance of per-user or per-execution licensing if economics align.
- Ability to develop capabilities that create unique value.

### 4.3. Costs and risks

- Must build and operate auth, catalog, workflows, audit, and UI/API.
- Must handle retries, timeouts, concurrency, and provider failures.
- Must maintain connectors when system APIs change.
- Must manage vulnerabilities, dependencies, and upgrades.
- Must provide docs, support, on-call, and migrations.
- Risk of becoming a system understood by only a few individuals.
- Prototypes can be fast, while production readiness takes significant time.

### 4.4. Building does not mean writing every component yourself

A team can build the portal and domain orchestration in-house while using:

- An OIDC provider for user authentication.
- A secret manager for secret storage.
- KMS/HSM for key operations.
- Existing CI/CD for builds/deployments.
- An IaC engine for resource provisioning.
- An observability platform for metrics/logs/traces.

Building should focus on the domain model, workflows, and UX that create value; avoid re-implementing standard capabilities without a clear reason.

## 5. The Buy/Adopt approach

Buying usually means purchasing a subscription or license for a commercial product. Adopting can mean deploying an open-source project or an existing platform. Both reduce the amount of core capability that must be built in-house, but still require integration, configuration, governance, and operations.

### 5.1. When buy/adopt fits

- Journeys are relatively common and met by mature products.
- Short time-to-value is needed.
- The organization lacks capacity to build and maintain a core platform.
- The vendor/community has a strong roadmap, documentation, and support.
- The toolchain has suitable connectors.
- The organization accepts customization limits.

### 5.2. Value of off-the-shelf products

- Pre-built core features and UX patterns.
- Benefits from experience across many customers.
- Existing documentation, release processes, and ecosystem.
- Reduces development effort for common capabilities.
- May come with vendor SLAs, support, and security processes.
- Easy to trial quickly if the deployment model fits.

### 5.3. Costs and risks

- Licensing/subscription and scale-based pricing.
- Customization is limited or requires custom plugins.
- Roadmap and releases depend on the vendor/maintainers.
- Proprietary APIs/schemas increase lock-in.
- Vendor outages or deprecations affect journeys.
- Managed SaaS may create data residency/network constraints.
- Open-source requires internal accountability for patches, upgrades, and support.

### 5.4. Buying does not eliminate the need for a platform team

The platform team still needs:

- A product owner defining journeys and the roadmap.
- Integration engineers managing connectors.
- Security/IAM reviewing permissions and data handling.
- SRE operating availability and incidents.
- Owners managing templates, policies, and documentation.
- A support model for developers and vendor escalation.

Without internal ownership, a product may be deployed yet fail to evolve with organizational needs.

## 6. The Hybrid/Compose approach

Hybrid combines built, bought, adopted, and consumed capabilities. The goal is to set ownership boundaries based on value and capacity while delivering a consistent journey.

### 6.1. Hybrid architecture example

~~~mermaid
flowchart TD
    DEV[Developer] --> UX[Portal and CLI]
    UX --> CAT[Catalog product]
    UX --> API[Custom self-service API]
    API --> WF[Workflow orchestration]
    WF --> TPL[Template engine]
    WF --> SCM[Source control]
    WF --> CICD[Existing CI/CD]
    WF --> IAC[Provisioning and IaC]
    IAC --> CLOUD[Cloud and Kubernetes]
    WF --> IAM[Existing IAM]
    WF --> SEC[Secret manager and PKI]
    WF --> POL[Policy engine]
    CAT --> OBS[Observability and ownership data]
    API --> AUD[Audit and analytics]
~~~

This example uses a bought or adopted portal/catalog, a custom-built self-service API and orchestration, while IAM, CI/CD, secrets, and provisioning use existing specialized systems. This is just one allocation; integration contracts and operational ownership must be verified.

### 6.2. Benefits

- Choose the right tool for each capability.
- Leverage existing investments.
- Build specialized parts in-house.
- Replace individual components without rewriting everything.
- Enable phased implementation.

### 6.3. Risks

- Increases the number of boundaries and integration contracts.
- Hard to determine the source of truth if the data model is unclear.
- Cross-system debugging is complex.
- Each connector has its own versions, auth, and failure behavior.
- UX can become fragmented.
- Total operational cost may be high even when individual components are inexpensive.

### 6.4. Hybrid requires intentional architecture

Do not merely stitch existing tools together and call it an IDP. Define:

- Shared domain model and service identity.
- API/event contracts.
- System of record for each data type.
- Authorization context across components.
- Workflow state and correlation IDs.
- Error model and reconciliation.
- Ownership, on-call, and upgrade responsibilities.

## 7. Comparing the three paths across key criteria

| Criterion | Build | Buy/adopt | Hybrid/compose |
| --- | --- | --- | --- |
| Customization | Very high | Per extension points | High at the composition layer |
| Time to initial value | Usually longer | Usually faster | Depends on integration |
| Core engineering effort | High | Lower | Medium to high |
| Integration effort | Built in-house | Per available connectors | Can be high |
| Roadmap control | Internal | Vendor/maintainer | Split by component |
| Operational ownership | Internal | Shared or internal | Multiple owners |
| Vendor lock-in | Lower in core, dependencies remain | Can be high | Distributed but complex |
| TCO predictability | Depends on staffing | Depends on pricing | Depends on total integration |
| Security control | Flexible, internal accountability | Per product capabilities | Must unify boundaries |
| Upgrade burden | Internal | Vendor/maintainer and config | Multiple components |
| Exit/migration | Must maintain portability yourself | Depends on export contract | Depends on coupling |

Do not use this table as an absolute conclusion. Score against specific context, PoC evidence, and operating model.

## 8. Choosing ownership by capability instead of by product

A common mistake is choosing a product and handing entire IDP responsibility to a vendor or a single platform team. In practice, capabilities have different data owners, risks, and lifecycles. Assigning ownership by capability helps the organization see what to invest in, what to contract as a service, and what to integrate.

### 8.1. Ownership allocation example

| Capability | Possible model | Rationale |
| --- | --- | --- |
| Portal UX | Buy/adopt + customize | Common underlying UX, internal content needs customization |
| Service catalog | Adopt or buy | Common schema/relationships, needs data source integration |
| Golden paths | Own | Reflects organizational standards, architecture, and policy |
| Self-service API | Own or hybrid | Contains authorization and domain-specific workflows |
| Workflow engine | Consume/adopt | Durable execution is a specialized capability |
| Provisioning | Adopt/consume | Leverages provider ecosystem and state management |
| Identity | Consume | Uses authoritative identity provider |
| Secrets/PKI | Consume | Avoids storing/building core security systems in-house |
| Policy rules | Own | Organization owns risk appetite and policies |
| Connector adapters | Own/integrate | Needs mapping and lifecycle per internal systems |
| Observability | Consume/integrate | Uses existing telemetry platform |
| Analytics | Hybrid | Event data can flow into a shared data platform |

### 8.2. Distinguishing product ownership from technical ownership

The product owner is accountable for outcomes, user research, prioritization, and adoption. The technical owner is accountable for architecture, implementation, reliability, and security. Vendor management/procurement is accountable for commercial terms, renewals, and escalation. A capability can involve multiple roles, but accountability must never be ambiguous.

### 8.3. Contract boundaries between capabilities

For each boundary, define:

- API or event contract.
- Data schema and version.
- Identity and authorization context.
- Timeouts, retries, and error semantics.
- Idempotency and reconciliation.
- Ownership and support hours.
- SLOs and incident escalation.
- Upgrade/deprecation policy.

Clear boundaries allow replacing one component without rewriting the rest.

## 9. Reference architecture for the Build approach

Building fits when the organization wants control over the experience/domain layer. A good reference architecture should reuse specialized systems and avoid turning the IDP into a monolith with access to everything.

### 9.1. Architectural layers

1. **Experience layer:** portal, CLI, API, and documentation.
2. **Domain layer:** service model, ownership, environment, lifecycle, and policy context.
3. **Orchestration layer:** durable workflows, state, retries, compensation, and events.
4. **Integration layer:** adapters to SCM, CI/CD, cloud, IAM, secrets, and observability.
5. **Systems of record:** provider platforms and enterprise systems.
6. **Control/telemetry layer:** audit, metrics, logs, traces, and analytics.

### 9.2. Data boundaries

The IDP can store service metadata and operation state, but should not turn itself into the source of truth for every resource or credential. For example:

- Repository source of truth resides in SCM.
- Cloud resource state resides in the provider/IaC state backend.
- Secret values reside in the secret manager.
- User identities reside in the organization IdP.
- Certificate status resides in PKI.
- Deployment state resides in the CD/GitOps platform.
- Service ownership can reside in the catalog if the catalog is designated as the system of record.

### 9.3. Access permissions

Do not use a single admin credential for all connectors. Separate:

- User identity to authenticate and authorize requests.
- Platform service identity to operate the control plane.
- Per-connector identity with specific scopes.
- Workload identity for runtime.
- Break-glass identity for emergency operations.

Authorization must be checked at the self-service API and provider boundaries. The portal is only an interface; hiding an action in the UI does not replace server-side authorization checks.

### 9.4. Workflow state and event model

Workflows should record operation ID, target resource reference, generation, actor, state, and evidence reference. Do not store secret values or raw provider responses. The event model should enable:

- Tracking state across multiple connectors.
- Reconciling after timeouts.
- Detecting duplicate events.
- Controlled retries.
- Auditing by service/environment.
- Recovering after worker restarts.

### 9.5. Separating control plane from runtime

The developer portal or workflow engine may be temporarily unavailable while production workloads must continue running. Runtimes should obtain credentials and configurations via paths designed for workloads, without calling the portal on every business request.

## 10. Reference architecture for the Buy/Adopt approach

When using an off-the-shelf product, the architecture must clarify what the product owns, what the organization configures, and what remains the responsibility of other systems.

### 10.1. Checking the deployment model

- SaaS, self-hosted, or hybrid control plane?
- Does the data plane run inside the organization's network?
- What metadata or resources can the vendor access?
- Where do plugins/connectors run?
- Which boundaries do secrets/credentials cross or reside within?
- Are private connectivity and network egress controls supported?
- How are backups, retention, and regions configured?

### 10.2. Checking the extension model

- Are public APIs and SDKs available?
- Do plugins have a clear lifecycle and permission model?
- Can themes, forms, workflows, and catalog schemas be changed?
- Do customizations stay within supported extension points?
- Do upgrades break customizations?
- Can extensions be tested independently?

### 10.3. Checking product boundaries

Clarify whether the product owns:

- Catalog data and search indexes.
- Workflow definitions and execution history.
- Template sources/versions.
- Secrets or only secret references.
- Identity mappings and permissions.
- Audit records and analytics.

If a product both stores metadata and calls provider APIs, understand what credentials it holds and what resources it can access.

### 10.4. Managed services do not eliminate organizational responsibility

The organization still needs to manage:

- Tenant configuration and access.
- Data classification and retention.
- Vendor support/escalation.
- Integration secrets and scopes.
- Plugin security.
- Template/policy governance.
- Exit/export strategy.

### 10.5. Open-source adoption

For open-source projects, evaluate:

- Maintainer activity and governance.
- Release cadence and security advisories.
- License obligations.
- Dependency health.
- Extension ecosystem.
- Compatibility policy.
- Commercial support options.
- Ability to fork/upgrade if upstream changes.

Readable source code does not mean the organization has the capacity to maintain a long-term fork.

## 11. Reference architecture for the Hybrid/Compose approach

Hybrid requires an integration backbone and a domain model stable enough for multiple components to participate in one journey.

### 11.1. Composition patterns

**Portal + custom workflow**

An off-the-shelf portal/catalog provides discovery and UX; a custom service orchestrates internal processes. Fits when the catalog is standard while workflows have specialized policies.

**Custom portal + managed services**

The organization owns the UX and domain model, while consuming identity, secrets, CI/CD, provisioning, and observability. Fits when experience is the primary differentiator.

**Catalog federation**

Multiple systems retain their own sources of truth; the catalog aggregates service metadata and relationships. Fits multi-team/multi-cloud organizations, but requires data freshness and conflict rules.

**Workflow composition**

An orchestration layer coordinates existing workflow engines and provider controllers. Fits when avoiding replacement of provisioning/CI engines while needing a unified lifecycle.

### 11.2. Integration backbone

Can use an API gateway, event bus, or adapter layer. The choice depends on:

- Whether synchronous request/response or asynchronous events are needed.
- Event volume and ordering.
- Retry/replay requirements.
- Authentication and authorization propagation.
- Observability/correlation.
- Backpressure and failure isolation.

An event bus does not need to be forced into every architecture. A few synchronous APIs may suffice for a pilot; eventing becomes important when there are many producers/consumers and long-running workflows.

### 11.3. Canonical domain model

A minimal model might include:

- Service.
- Component.
- Team/owner.
- Environment.
- Resource.
- Dependency.
- Credential binding reference.
- Deployment.
- Workflow operation.
- Policy decision.

Do not force every source system to use the same schema. Adapters can map external schemas into the canonical model and retain source references.

### 11.4. Preventing cross-component coupling

- Do not let the portal call every provider API directly.
- Do not let the catalog own workflow execution state without a clear lifecycle.
- Do not let the workflow engine become a secret store.
- Do not let connectors write metadata to systems of record beyond granted permissions.
- Do not let components depend on another component's internal database schema.
- Use API/event contracts and compatibility tests.

## 12. Operating model and team capabilities

Build/buy/hybrid differ most visibly in operational responsibilities after go-live. Evaluation must account for existing capabilities and retention, not just initial engineer headcount.

### 12.1. Required roles

| Role | Responsibilities |
| --- | --- |
| Platform product manager | Research, roadmap, outcomes, and prioritization |
| Platform architect | Target architecture, standards, and integration boundaries |
| Platform engineers | Core, API, workflows, and runtime |
| Integration engineers | Connectors, adapters, contract tests |
| Developer experience engineer | Portal/CLI/docs/usability |
| Platform SRE | Availability, capacity, on-call, and DR |
| Security engineer | Threat model, IAM, secrets, policy, and audit |
| Template/golden path owner | Versioning, docs, support, and migration |
| Vendor/service manager | Contracts, support, renewals, and escalation |

A small team may wear multiple hats, but accountability for each capability must be assigned.

### 12.2. Staffing by model

**Build:** requires a sustainable product and engineering team covering core/API, integrations, UX, SRE, and security. Do not estimate solely based on the headcount needed to write a prototype.

**Buy/adopt:** requires fewer core developers, yet still requires a product owner, integration/extension owners, security review, SRE, and a vendor support owner.

**Hybrid:** requires capabilities in both platform core and integration lifecycle. Risks needing more people if boundaries are unclear or customizations proliferate.

### 12.3. Bus factor and continuity

Evaluate:

- How many people understand the core architecture?
- Do runbooks, ADRs, and integration contracts exist?
- Is there an onboarding process for new maintainers?
- Are there automated tests and reproducible environments?
- Does vendor escalation depend on a single contact?
- Do connectors/templates have backup owners?

A system where only one person knows how to deploy or debug is a risk regardless of build or buy.

### 12.4. Support model

Define:

- L1: docs, self-service help, and known issues.
- L2: platform support and connector troubleshooting.
- L3: product/vendor/provider engineering.
- On-call and escalation severity.
- Support hours and expected response.
- Incident communication and status page.

If a vendor provides an SLA for the product core, that SLA does not automatically cover bugs in internal connectors or downstream providers.

## 13. Calculating lifecycle TCO

IDP costs must be calculated over a sufficiently long horizon, typically multiple years. Lower initial build cost than licensing does not mean lower total cost.

### 13.1. Cost categories

| Category | Build | Buy/adopt | Hybrid |
| --- | --- | --- | --- |
| Product/core engineering | High | Lower | Medium |
| License/subscription | Low or none | Can be high | May apply |
| Infrastructure | Internal | SaaS or self-hosted | Combined |
| Integration | Developed in-house | Connectors/config | Multiple adapters |
| Upgrade/security patch | Internal | Vendor/maintainer + config | Multiple components |
| Support/on-call | Internal | Shared/vendor | Multiple owners |
| Migration/exit | Self-controlled yet still costly | Per export contract | Per boundary |
| Remaining developer effort | Depends on journey | Depends on fit | Depends on integration quality |

### 13.2. TCO formula

\[
\text{TCO}_{N\text{ years}} =
\text{Build/Implementation}+
\text{License}+
\text{Infrastructure}+
\text{Integration}+
\text{Operations}+
\text{Support}+
\text{Migration/Exit}
\]

Calculate over the same horizon and with identical assumptions regarding developer count, services, workflows, environments, connectors, and support level.

### 13.3. Build costs

Includes:

- Research/product design.
- Architecture and core implementation.
- Catalog/data model.
- Workflows/APIs.
- Connectors and tests.
- Security review and threat modeling.
- CI/CD, deployment, and observability.
- Docs, onboarding, and support.
- Maintenance, patching, upgrades, and migration.

A prototype is only a small fraction. Production TCO must include the cost of sustaining capabilities throughout the lifecycle.

### 13.4. Buy/adopt costs

Includes:

- License/subscription and pricing tiers.
- Self-hosted infrastructure if applicable.
- Implementation/consulting.
- Connector customization.
- Training and change management.
- Premium support.
- Upgrade compatibility.
- Data export and exit.

For open-source, zero license fees do not mean zero cost; platform operations, patching, and support must be counted.

### 13.5. Hybrid costs

Includes:

- Licenses for purchased components.
- Core integration/domain layer.
- Adapters and contract tests.
- Operating each component.
- Cross-system observability.
- Incident coordination.
- Upgrade sequencing and compatibility.
- Migrating multiple data models.

Sometimes the largest cost is debugging and changing across multiple boundaries, not licensing.

### 13.6. Cost of not solving

Include in the model:

- Manual tickets and platform team hours.
- Developer waiting time.
- Rework from inconsistent configurations.
- Idle or orphaned resources.
- Incident impact from missing owners/metadata.
- Audit/compliance effort.

Do not convert all waiting time into cash costs without basis. Use ranges and state assumptions transparently.

## 14. Economic modeling at scale

A model may work well at 50 services yet fail at 2,000 services. Conversely, a self-built platform may not be justified early on yet become cost-effective as scale and specialization grow.

### 14.1. Variables

- Active developer count.
- Team and service count.
- Environments/service.
- Workflow execution count.
- Connector and provider count.
- Template/golden path count.
- Self-service success rate.
- Operational and support effort.
- License tiers and unit pricing.

### 14.2. Costs scaling with users and executions

Some products charge per user, others per workflow execution, resource, or connector. Model multiple scenarios:

- Normal growth.
- Onboarding/migration bursts.
- Many preview environments.
- Increased workflow retries when providers fail.
- Adding clouds/regions/teams.

Execution-based pricing can spike unexpectedly when workflows enter retry loops or preview environments are spun up continuously.

### 14.3. Economies of scale and complexity

As service count grows, good templates and automation can lower marginal cost. However, the number of connectors, exceptions, data sources, and service archetypes can also increase complexity. Do not assume cost per service always decreases.

### 14.4. Break-even analysis

Compare:

- Initial fixed investment costs.
- Variable costs per user/service/workflow.
- Costs avoided from manual work.
- Integration and maintenance costs.
- Migration/exit costs.

Break-even points are only meaningful when assuming realistic adoption and usage. If developers do not use the platform, projected benefits will not materialize.

## 15. Risk and lock-in management

Build, buy, and hybrid all introduce dependencies. Building can lock into internal data models and code; buying can lock into a vendor; hybrid can lock into an integration graph.

### 15.1. Vendor lock-in

- Proprietary APIs/schemas.
- Pricing and renewal terms.
- Workflow definition formats.
- Plugin SDKs and extension runtimes.
- Identity/permission models.
- Export limitations.
- Data egress and support dependencies.

### 15.2. Internal lock-in

- Core has only one maintainer.
- Custom code lacks tests or docs.
- Domain model is tightly coupled to one provider.
- Workflow logic scattered across unversioned scripts.
- No migration path or API compatibility.
- Only one person has operational access.

### 15.3. Integration lock-in

- Components depend directly on each other's database schemas.
- Connectors use proprietary event formats.
- Shared credentials make replacing one provider very difficult.
- Workflow engine stores unexportable state.
- Catalog IDs lack mappings to source systems.

### 15.4. Portability strategy

- Keep service identities and resource references stable.
- Version canonical metadata schemas.
- Export catalog, relationships, and workflow definitions.
- Keep secrets outside the platform; store only binding references.
- Use API contracts and adapters.
- Keep IaC/source definitions in organization-controlled repositories.
- Test export/migration periodically.

### 15.5. Accepting lock-in intentionally

You do not need to eliminate every vendor-specific feature. Document:

- Value gained.
- Scope of dependency.
- Replacement cost.
- Exit conditions.
- Exportable data.
- Estimated migration time.
- Accountable owner.

## 16. Security and compliance by ownership model

Each model creates a different responsibility boundary. The organization must understand who operates components, who holds data, who has access, and who is accountable during incidents.

### 16.1. Build

The organization is responsible for designing and operating:

- Authentication/authorization.
- Secure development lifecycle.
- Dependency/vulnerability management.
- Secret handling and key management.
- Audit, retention, and data protection.
- Incident response and disaster recovery.

Building increases control but also increases responsibility.

### 16.2. Buy/managed service

Verify:

- Shared responsibility model.
- Vendor access and support access.
- Data processing/location/retention.
- Encryption and key ownership.
- Tenant isolation.
- Audit export.
- Incident notification and breach handling.
- Subprocessors and supply chain.

Do not assume a vendor certification automatically proves all organizational use cases are secure.

### 16.3. Open-source adoption

Verify:

- License and provenance.
- Dependency scanning.
- Release/security response.
- Image/build integrity.
- Maintainer access.
- Plugin trust.
- Patch turnaround and support.

### 16.4. Hybrid

Security boundaries may cross multiple teams/vendors. Requires:

- End-to-end identity propagation.
- Per-connector credentials.
- Data classification across events/logs.
- Central audit correlation.
- Shared incident runbooks.
- Clear ownership when failures fall between two providers.

### 16.5. Threat model by architecture

Ask:

- Which component has permission to provision/delete resources?
- Which component can read secret references or values?
- What can plugins access?
- If a catalog owner field is modified, is authorization affected?
- If a workflow is replayed, does it cause duplicates or privilege escalation?
- If a connector credential leaks, what is the blast radius?
- If a vendor/operator account is compromised, where is containment?

## 17. Migration, coexistence, and avoiding big-bang replacement

Build, buy, or hybrid all require transitioning from current practices to the target model. An IDP program can fail if it tries to replace portal, catalog, provisioning, CI/CD, and IAM in one shot.

### 17.1. Classifying existing assets

For each system/capability, decide:

- Keep as-is and integrate.
- Extend the existing system.
- Replace with a new product.
- Build adapters or supplementary capabilities in-house.
- Retire after consumers migrate.

Do not assume legacy systems must be replaced simply because an IDP was selected.

### 17.2. Coexistence model

During transition:

- The new catalog can ingest metadata from multiple sources.
- Existing teams continue using old pipelines.
- New golden paths apply only to supported service types.
- Workflows can call both old and new APIs.
- Legacy services are onboarded by maturity level.
- Manual paths can coexist in a controlled manner during migration.

### 17.3. Migration sequence

1. Standardize service identity, owners, and metadata.
2. Integrate catalog/discovery.
3. Choose one high-value journey to automate.
4. Integrate provisioning and CI/CD.
5. Add identity, secrets, policy, and observability.
6. Measure adoption, failures, and developer effort.
7. Expand to other service archetypes.
8. Retire manual paths once replacements are proven.

### 17.4. Conditions for retiring legacy systems

- Consumers have migrated or have an owner-approved exception.
- Data/resource ownership is established.
- Retained audit/history has been exported.
- Old credentials/integrations have been revoked.
- Rollback window has passed.
- New support and runbooks are operational.
- Old operational costs are actually eliminated.

If both old and new systems are maintained long-term, include coexistence costs in TCO.

## 18. Templates and golden paths in each model

Templates are often where build/buy/hybrid intersect. Regardless of which portal is used, the organization must still own standards and decide which templates are supported.

### 18.1. Template ownership

The organization should own:

- Supported service archetypes.
- Default security/reliability configurations.
- Versioning and deprecation.
- Documentation and examples.
- Owners and support routes.
- Migration guidance.

A vendor can provide a template engine or starter templates, yet should not unilaterally dictate internal standards.

### 18.2. Build

You can develop a template engine in-house if domain-specific generation or specialized workflows are needed. Manage template schemas, validation, version compatibility, secrets-safe output, and generated code lifecycles.

### 18.3. Buy/adopt

Evaluate capabilities for:

- Template parameters and conditional forms.
- Dynamic lookups from catalog/API.
- Validation and policy evaluation.
- Version pinning and updates.
- Generated repository lifecycle.
- Hook/extension security.
- Migration across template versions.

### 18.4. Hybrid

You can use a scaffolding product while storing templates in organization-managed repositories. Custom workflows can invoke the template engine and then provision resources via existing systems. Ensure templates do not depend on hard-to-replace private plugins.

### 18.5. Measuring golden path quality

- Developer journey completion rate.
- Percentage of generated services remaining compliant.
- Number of exceptions raised.
- Time to update templates.
- Percentage of services upgraded to supported versions.
- Support tickets per template.

## 19. Catalog and data model: buy, adopt, or build?

The service catalog is often the first capability considered when selecting an IDP, yet a catalog is only valuable if its data is trustworthy and tied to the lifecycle.

### 19.1. Use an off-the-shelf catalog when

- The entity model covers services, components, APIs, resources, and ownership.
- Ingestion exists from SCM, cloud, CI/CD, and observability.
- The relationship/dependency model is sufficient.
- Search and permissions fit.
- Lifecycle metadata and APIs exist.

### 19.2. Extend a catalog when

- The core entity model is good but lacks a few fields/relationships.
- Specialized scorecards or workflow actions are needed.
- A supported API/plugin model exists.
- Customizations do not fork core or cause upgrade drift.

### 19.3. Build a catalog when

- The domain model is genuinely specialized.
- Existing catalogs have graph/lifecycle logic that cannot be reasonably extended.
- Capacity exists for search, data ingestion, schema evolution, and operations.
- Long-term TCO is justified.

### 19.4. Data governance

- Every field has a source of truth.
- Owners can be verified and transferred.
- Relationships have provenance.
- Stale data has a clear state.
- Duplicate entities are handled.
- Deleted resources keep tombstones if needed.
- Access control applies to both UI and API.

### 19.5. Federation vs centralization

A central catalog aids search and analytics, but does not need to own every piece of data. Federation allows each domain to keep its source of truth and share metadata. Choose based on freshness, ownership, query needs, and failure behavior.

## 20. Provisioning and orchestration: boundaries to consider

An IDP should not re-implement a provisioning engine if existing IaC/provider controllers are mature. However, simply calling a resource-creation API is not enough to manage the lifecycle.

### 20.1. Use an existing provisioning engine when

- Provider coverage fits.
- State management and drift detection meet needs.
- Module/provider governance exists.
- Policy checks and secure credential handling exist.
- Plan/apply/destroy with approvals are supported.

### 20.2. Build orchestration when

- Workflows span multiple systems of record.
- Domain-specific approvals and lifecycles exist.
- Consolidated status, retries, and compensation are needed.
- A dedicated self-service API is needed.

### 20.3. Avoid rebuilding an IaC engine

If you write your own resource state, dependency graph, drift detection, and provider abstraction, the organization is creating a new provisioning platform. Prove the capability gap and cost before choosing this.

### 20.4. Workflow orchestration differs from provisioning

Workflow orchestration manages the sequence of steps, approvals, timeouts, and overall state. A provisioning engine manages desired resource state. They can coordinate:

- The workflow receives and authorizes the request.
- Policy evaluates the request.
- The provisioner executes resource changes.
- The workflow tracks operations and reconciles.
- The catalog updates metadata.

### 20.5. Failure semantics

Criteria must verify:

- Timeouts after the provider has already created the resource.
- Retries do not create duplicates.
- Cancelling an operation cleans up partial resources.
- How provider rate limits/outages are handled.
- Whether drift is reconciled.
- Whether deletion checks shared dependencies.
- Whether audits have correlation IDs across steps.

## 21. Commercial, procurement, and vendor management

Buy/adopt usually requires evaluating contracts and vendor risk. These can affect operations and exit more than brochure features.

### 21.1. Commercial model

Verify:

- Pricing units and volume tiers.
- Minimum commitments and renewals.
- Overage charges.
- Support tiers.
- Professional services.
- Training and sandbox licenses.
- Data egress and export fees.
- Price protections and termination terms.

### 21.2. Service commitments

- Availability SLO/SLA and exclusions.
- Support response by severity.
- Maintenance windows.
- Incident notification.
- Recovery objectives.
- API rate limits.
- Deprecation notices.
- Upgrade windows and backward compatibility.

### 21.3. Vendor risk

- Financial/operational viability.
- Security certifications and audit reports.
- Subprocessors and supply chain.
- Data handling/residency.
- Access by vendor support personnel.
- Vulnerability disclosure and remediation.
- Business continuity and disaster recovery.

### 21.4. Exit clauses

Contracts should specify:

- Data export formats and timeframes.
- Deletion certification.
- Transition support.
- Continued read-only access if needed.
- Pricing during transition.
- Ownership of custom extensions and data.
- Notice periods and renewal deadlines.

### 21.5. Open-source licenses

Review license obligations, redistribution, modification, attribution, patent clauses, and dependency licenses. Consult legal/procurement review when needed. Do not infer commercial rights or distribution obligations solely from a repository being public.

## 22. Context-driven decision framework

A sequence of questions can be used to pick a model before diving into a vendor shortlist.

### 22.1. Strategic questions

1. Which journey creates the greatest value?
2. Which capabilities are truly differentiating?
3. Can existing systems be reused?
4. Do stable APIs/integrations exist?
5. Does the team have capacity to operate a core platform?
6. Do data/security constraints rule out SaaS or certain models?
7. What is the TCO across scale and horizon?
8. Are exit/migration feasible?

### 22.2. Reference decision tree

~~~mermaid
flowchart TD
    A[Define journey and outcomes] --> B{Existing product meets mandatory needs?}
    B -- No --> C{Distinctive capability justifies internal ownership?}
    C -- Yes --> D[Build the missing domain capability]
    C -- No --> E[Search/adopt another component or redesign scope]
    B -- Yes --> F{Existing toolchain integration is adequate?}
    F -- Yes --> G[Buy/adopt and configure]
    F -- No --> H{Can integration layer close the gap?}
    H -- Yes --> I[Hybrid: adopt core and own adapters/workflows]
    H -- No --> J[Build or replace the constrained capability]
~~~

This is a heuristic to structure discussion, not an automated formula. Security gates, operating capacity, and TCO can change the outcome.

### 22.3. When to choose Build

- The capability creates clear differentiation.
- Product fit gaps are large and evidenced.
- The team has product/engineering/SRE/security capabilities.
- Long-term maintenance budget exists.
- The value of control/customization outweighs cost and risk.

### 22.4. When to choose Buy/Adopt

- Journeys are common and product fit is high.
- Time-to-value is critical.
- The vendor/maintainer has reliable support and roadmap.
- Customization within extension points is sufficient.
- TCO and exit terms are acceptable.

### 22.5. When to choose Hybrid

- Good products exist for some common capabilities.
- Journeys require specialized integrations or policies.
- Clear boundaries and canonical models can be designed.
- The team has capacity to maintain the integration layer.
- Deployment/migration can proceed capability by capability.

## 23. Do not choose a model by organization size alone

Scale affects economics, yet does not decide alone. A small organization with strict regulatory constraints and specialized workflows might need to build an orchestration layer. A large organization can buy/adopt if a product fits well and the toolchain is standardized.

### 23.1. Small organizations or teams just starting a platform

Prioritize:

- Time-to-value.
- Low operational burden.
- Simple toolchain.
- Managed capabilities if policy allows.
- One or two golden paths with clear outcomes.

Do not build a catalog, workflow engine, and identity service simultaneously without proven demand.

### 23.2. Growing organizations

Prioritize:

- Standardizing the service model.
- Integrating systems of record.
- Ownership and support.
- Template governance.
- Automating repetitive requests.
- Metrics and cost visibility.

Hybrid can make sense if multiple platforms already exist and big-bang migration is undesirable.

### 23.3. Large/regulated organizations

Prioritize:

- Isolation and delegated administration.
- Audit, data residency, and policy enforcement.
- Multi-region/multi-cloud.
- Lifecycle and exception governance.
- Vendor risk and exit.
- Integration ownership and incident model.

Do not assume an enterprise product automatically solves specialized requirements; require PoCs and evidence.

## 24. Capability-gap-driven decisions

A practical approach is evaluating each capability by current fit, gap, criticality, and cost to close.

### 24.1. Capability fit matrix

| Capability | Current state | Gap | Criticality | Candidate response |
| --- | --- | --- | --- | --- |
| Catalog | Basic metadata exists | Lacks dependencies/lifecycle | High | Adopt/extend |
| Template | Scattered repo templates | Lacks version governance | High | Own templates, use engine |
| Workflow | Manual tickets | Lacks orchestration | High | Adopt engine + custom workflow |
| IAM/secrets | Enterprise services | Incomplete integration | Critical | Consume and integrate |
| Observability | Existing tools | Out-of-sync metadata | High | Integrate |
| Analytics | No baseline | Lacks event model | Medium | Build metrics layer |

### 24.2. Estimating gap closure

For each gap, record:

- Can it be configured?
- Does an extension point exist?
- Does it need an adapter or custom core?
- Initial and maintenance effort?
- Risk/security impact?
- Does it complicate upgrades?
- Can it be solved by changing the journey instead of adding code?

### 24.3. Choosing where to invest

Prefer owning capabilities internally when:

- The gap affects strategic outcomes.
- No suitable product exists.
- Deep internal domain knowledge is crucial.
- Operational capacity exists.
- Investment creates value across multiple journeys.

Prefer consuming capabilities when:

- Standards or mature services exist.
- Building adds no differentiation.
- Operational risk is high.
- APIs and support meet requirements.

## 25. Scenario A: an organization starting its IDP

### 25.1. Context

An organization has 12 engineering teams, around 80 services, and one main Kubernetes cluster. Developers create repositories through source control, deploy via existing CI/CD, and request namespaces/databases via tickets. No reliable service catalog exists yet, though enterprise IAM, a secret manager, and observability are already in place.

### 25.2. Capability gaps

- Catalog/ownership: no clear system of record.
- Templates: some sample repositories exist without version governance.
- Workflows: manual requests without shared status.
- Provisioning: IaC modules exist and are managed by the cloud team.
- IAM/secrets: standard systems exist, requiring integration.
- Observability: platform exists, requiring service metadata registration.

### 25.3. Suitable approach

A hybrid approach can fit:

- Adopt a mature catalog/portal.
- Organization owns golden paths and service metadata conventions.
- Use an existing workflow engine or orchestration service.
- Call approved IaC modules.
- Consume existing IAM, secret manager, and observability.

The organization does not need to build an entire portal or provisioning engine. Capabilities to invest in first are ownership, template governance, and workflows connecting repetitive tickets.

### 25.4. Pilot

Select a staging web service creation journey. Measure time-to-first-deploy, number of manual handoffs, success rate, and developer effort. If catalog ingestion and workflows fail to meet the service model, test an extension or another component before writing a custom core.

## 26. Scenario B: multi-cloud, multi-CI/CD, and internal systems

### 26.1. Context

A large organization runs workloads across two clouds, self-managed Kubernetes, and legacy VMs. Units use different CI/CD engines, multiple identity boundaries, and distinct production approval processes.

### 26.2. Risks of an all-in-one product

A single product might support one cloud/CI engine very well while offering only read-only or limited connectors for others. If full standardization is forced before having a migration plan, the IDP project turns into a drawn-out toolchain replacement program.

### 26.3. Suitable approach

Hybrid/compose can retain:

- A shared portal/catalog experience.
- Canonical service metadata and ownership model.
- Separate adapters for each cloud and CI/CD.
- Existing IAM and secret managers per trust boundary.
- Shared policy layer for mandatory controls.
- Golden paths by service archetype and platform domain.

### 26.4. Required boundaries

- Do not pool all cloud credentials into a single admin account.
- Do not force all CI engines into a single abstraction if semantics differ.
- Catalog preserves source references and freshness metadata.
- Connectors have dedicated owners and contract tests.
- Workflows carry correlation IDs across systems.
- Provider-specific capabilities are exposed in a controlled way.

### 26.5. Selection conditions

Choose hybrid only if there is an integration/platform team capable of maintaining adapters and handling cross-system incidents. Otherwise, limit scope to common journeys first and expand by domain.

## 27. Scenario C: legacy estate and varied maturity levels

### 27.1. Context

An organization has new services on Kubernetes, applications on VMs, batch jobs, and on-premises systems. Some teams have automated pipelines while others still release manually. All workloads cannot be migrated at once.

### 27.2. Selection direction

Catalog and discovery can be shared capabilities; provisioning and deployment paths should match archetypes. The IDP does not need to force every workload onto the same runtime. You can adopt a catalog, own metadata conventions, and compose workflows by service type.

### 27.3. Migration by maturity

| Maturity | IDP capability |
| --- | --- |
| Level 0: unknown | Register service, owner, and support contact |
| Level 1: discoverable | Catalog, dependencies, docs, and runbooks |
| Level 2: standardized | Templates, CI/CD conventions, and observability |
| Level 3: self-service | Provisioning, identity, and workflow automation |
| Level 4: governed lifecycle | Policy, scorecards, rotation, and decommission automation |

This is an example tiering. Organizations must define maturity based on their own standards and risk.

### 27.4. Do not confuse catalog coverage with automation maturity

A service being recorded in the catalog does not mean it is self-service. The catalog must show actual capability/maturity and data sources. Otherwise, adoption dashboards will exaggerate success.

### 27.5. Exit criteria for legacy migration

- Owners and dependencies are clear.
- Runtime/deployment path has a support owner.
- Credential and resource lifecycles are controlled.
- Runbooks and observability are adequate.
- Plan exists to migrate or retire manual workflows.
- Remaining exceptions have owners and review dates.

## 28. Designing a PoC to compare the three models

The PoC must test build/buy/hybrid hypotheses against the same journey and acceptance criteria. Do not let each option demo a different use case.

### 28.1. Choose a standard journey

For example: a developer creates a new API service from a template, provisions staging, receives workload identity/secret binding, deploys via pipeline, and appears fully in the catalog.

### 28.2. Comparing implementations

**Option A — Build**

- Develop required portal/API/catalog/workflows in-house.
- Reuse existing identity, secrets, CI/CD, and IaC.
- Record implementation and maintenance effort.

**Option B — Buy/adopt**

- Use an off-the-shelf product or project for portal/catalog/workflows.
- Configure connectors and templates.
- Record extension limits and licensing/operations.

**Option C — Hybrid**

- Use an off-the-shelf catalog/portal.
- Build domain workflows/APIs and certain adapters in-house.
- Reuse provider systems and IaC.

### 28.3. Keeping test conditions consistent

- Same service archetype and environment.
- Same identity, permissions, and policies.
- Same source control/CI/CD/provisioning systems.
- Same acceptance criteria.
- Same number of participating developers.
- Same failure scenarios.
- Explicitly note mocked or unintegrated parts.

### 28.4. PoC scenarios

| Scenario | What to prove |
| --- | --- |
| Happy path | Service created and deployed successfully |
| Unauthorized request | Server-side authorization works |
| Provider timeout | Workflow reconciles without duplicates |
| Partial failure | Can clean up/continue properly |
| Secret handling | No markers leaked in logs/outputs/history |
| Template update | Versioning and migration |
| Catalog drift | Source-of-truth and reconciliation |
| Decommission | Dedicated identity/resources revoked |
| Platform outage | Workflow state and runtime degradation |

### 28.5. Measuring both build effort and operate effort

Record:

- Setup and integration time.
- Lines of custom code only as reference info, not as an outcome.
- Number of connectors requiring internal maintenance.
- Time spent debugging errors.
- Upgrade/configuration time.
- Staffing required for on-call.
- Developer task completion and satisfaction.
- 1-, 3-, and 5-year TCO ranges if applicable.

## 29. Sample decision matrix

A decision matrix should separate mandatory gates, weighted criteria, evidence confidence, and remediation costs.

### 29.1. Mandatory gate table

| Gate | Build | Buy/adopt | Hybrid |
| --- | --- | --- | --- |
| Organization SSO | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Scoped authorization | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Secret-safe workflow | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Required integrations | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Audit export | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Data/hosting constraints | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |

### 29.2. Weighted criteria table

| Criterion | Weight | Build score | Buy/adopt score | Hybrid score |
| --- | ---: | ---: | ---: | ---: |
| Journey fit | 20 |  |  |  |
| Integration depth | 20 |  |  |  |
| Security/governance | 15 |  |  |  |
| Reliability/operability | 15 |  |  |  |
| Extensibility | 10 |  |  |  |
| TCO | 10 |  |  |  |
| Portability/exit | 5 |  |  |  |
| Time to value | 5 |  |  |  |
| **Total** | **100** |  |  |  |

Scores must be accompanied by evidence references and confidence. If an option fails a gate, do not rank it by total score.

### 29.3. Documenting trade-offs

For each option, record:

- Greatest benefit.
- Largest gap.
- Risks that cannot be fully mitigated.
- Custom/remediation costs.
- Required operational capabilities.
- Exit conditions.
- Reason for acceptance or rejection.

## 30. Decision record for choosing build/buy/hybrid

The template below helps capture context, alternatives, decision, and review conditions.

~~~yaml
decision:
  id: idp-build-buy-hybrid-001
  title: Choose an IDP ownership and sourcing model
  status: proposed
context:
  primary_journey: create-provision-secure-deploy-service
  outcomes:
    - reduce_time_to_first_deploy
    - reduce_manual_handoffs
    - improve_service_ownership
    - preserve_security_and_audit
capability_strategy:
  portal: adopt
  catalog: adopt_and_extend
  golden_paths: own
  workflow_domain: own
  orchestration_engine: consume
  provisioning: consume_existing_iac
  identity_and_secrets: consume_enterprise_services
  integrations: own_adapters
alternatives:
  - build
  - buy_or_adopt
  - hybrid_compose
decision:
  selected_model: hybrid_compose
  rationale:
    - existing_toolchain_is_retained
    - internal_workflows_need_customization
    - core_capabilities_are_available
risks:
  - connector_maintenance
  - cross_system_observability
  - catalog_data_consistency
mitigations:
  - assign_connector_owners
  - version_integration_contracts
  - test_reconciliation
review:
  owner: platform_product_owner
  date: to_be_set
  next_checkpoint: pilot_exit_review
~~~

This template is illustrative only, not a default decision. An actual decision record needs alternatives considered, mandatory gate evidence, TCO, staffing, risk acceptance, approvers, and review date.

## 31. Phased implementation plan

### 31.1. Phase 1 — Discovery and architecture

- Select priority journeys and personas.
- Measure baseline.
- Build capability map and current-state inventory.
- Identify systems of record and integration constraints.
- Score capability gaps.
- Propose build/buy/hybrid per capability.

### 31.2. Phase 2 — PoC and decision

- Select shortlist.
- Run identical journeys and acceptance tests.
- Verify mandatory gates.
- Estimate TCO/staffing.
- Assess vendor/maintainer risk.
- Document decision record.

### 31.3. Phase 3 — Foundation

- Establish identity, authorization, and audit.
- Standardize service metadata.
- Establish connector contracts.
- Choose workflow/provisioning boundaries.
- Build or configure one golden path.
- Create observability and support models.

### 31.4. Phase 4 — Pilot

- Onboard a representative cohort.
- Measure task success, elapsed time, and handoffs.
- Test provider failures and recovery.
- Gather feedback.
- Close security/operational gaps.

### 31.5. Phase 5 — Scale and optimize

- Expand service archetypes.
- Expand connectors by priority.
- Retire replaced manual workflows.
- Optimize TCO and reliability.
- Review vendor contracts/upgrades.
- Measure outcomes periodically.

## 32. Change management and adoption

An IDP changes how developers work. Even with a strong technical solution, adoption can stay low if the transition lacks user support.

### 32.1. Adoption plan

- Identify early adopters and champions.
- Publish supported golden paths and limitations.
- Provide quickstarts and troubleshooting.
- Offer office hours or a support channel.
- Collect feedback by journey.
- Publish roadmap and known issues.

### 32.2. Do not force adoption by policy before the platform is ready

Only mandate golden paths when:

- The path is supported and has an owner.
- Security/reliability controls are verified.
- A migration path exists for existing services.
- A reasonable exception process exists.
- Support and escalation are in place.

### 32.3. Retiring manual paths

To avoid maintaining two ways of working forever:

- Identify manual paths and owners.
- Announce retirement dates.
- Measure usage and blockers.
- Support migration.
- Only retire when the replacement meets acceptance.

## 33. Common mistakes when comparing build, buy, and hybrid

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Choosing by trend or brand | Model fails to address pain points | Start from journeys and capability gaps |
| Comparing the entire platform as a single block | Misses chance to assign ownership by capability | Decompose capabilities |
| Assuming build is cheap because there is no license cost | Ignores staffing, support, and upgrades | Calculate lifecycle TCO |
| Assuming buy needs no platform team | Nobody owns integrations and roadmap | Assign product/technical owners |
| Calling cobbled-together tools hybrid | Integrations lack contracts and support | Design domain model and boundaries |
| Unnecessarily building identity/secret storage | Raises security risk and maintenance | Consume specialized systems |
| Using one admin credential for all connectors | Large blast radius | Per-connector identity and scope |
| Custom-forking a vendor's core | Hard upgrades and impacted support | Use extension points |
| Judging open source by stars alone | Ignores maintainers, license, and support | Check governance and release health |
| Omitting coexistence costs | Artificially low TCO | Include migration/dual-run |
| Replacing the entire toolchain at once | Drawn-out project, low adoption | Roll out by journey/capability |
| Lacking an exit strategy | Lock-in is hard to unwind | Test export/migration from the start |
| Skipping failure scenarios | Demo succeeds while production fails easily | Test timeouts, partial failures, retries |
| Not measuring developer effort | Only knows the platform is installed | Measure journey outcomes |
| Lacking a decision owner | Trade-offs never get settled | Assign a decision-maker |

## 34. Workshop: selecting a model for an IDP

### 34.1. Context

An organization has 40 teams, 600 services, two cloud providers, Kubernetes, and legacy VMs. It has enterprise IAM, a secret manager, CI/CD, and observability. Developers must open multiple tickets to create services; the platform team has 6 engineers and cannot operate many additional core systems.

### 34.2. Group tasks

1. Select three high-impact journeys.
2. Build a capability map and classify differentiating/commodity/context-specific.
3. Identify current systems of record.
4. Assign Own, Configure, Integrate, Consume, or Delegate.
5. Design one build, one buy/adopt, and one hybrid reference architecture.
6. Estimate 3-year staffing/TCO.
7. Choose a PoC journey and failure scenarios.
8. Document mandatory gates and decision owner.

### 34.3. Discussion questions

- Does the portal need to be built in-house?
- Can the catalog be adopted and extended?
- Which workflows are truly specialized?
- Can existing CI/CD and IaC be retained?
- Who will own the connectors?
- Is there enough capacity for on-call and upgrades?
- What happens if a vendor raises prices or discontinues the service?
- If legacy services cannot migrate, how does the IDP support them?

### 34.4. Deliverables

- Capability ownership map.
- Three-option architecture diagrams.
- TCO/staffing assumptions.
- Risk register.
- PoC plan and acceptance criteria.
- Decision record.

## 35. Self-check questions

1. How do build, buy/adopt, and hybrid differ in accountability?
2. Why decompose an IDP into capabilities before choosing a model?
3. How do differentiating capabilities differ from commodity capabilities?
4. Why does building a portal not mean building identity/secret managers?
5. What internal roles does buy/adopt still require?
6. What is the biggest risk of hybrid/compose?
7. How does a canonical domain model reduce coupling?
8. Why separate the control plane from runtime?
9. What lifecycle costs must TCO account for?
10. Which assumptions does break-even analysis depend on?
11. How do vendor lock-in, internal lock-in, and integration lock-in differ?
12. How should the shared responsibility model be examined?
13. What risks does migration/coexistence help reduce?
14. When should legacy services be kept in the IDP?
15. Why must a PoC use the same journey and acceptance criteria?
16. How do you measure build effort and operate effort?
17. Why should one admin credential not be used for all connectors?
18. When should manual paths be retired?
19. Who is the decision owner and who needs to join the review?
20. What conditions allow scaling a pilot?

## 36. Acceptance checklist for selecting build/buy/hybrid

### 36.1. Strategy and capability

- [ ] Journeys, personas, and outcomes are defined.
- [ ] Decision scope is clearly documented.
- [ ] The IDP is decomposed into capabilities.
- [ ] Differentiating, commodity, and context-specific capabilities are classified.
- [ ] Ownership is assigned by capability.
- [ ] Systems of record and data owners are identified.

### 36.2. Architecture and integration

- [ ] A reference architecture exists for the selected option.
- [ ] API/event contracts and canonical model are defined.
- [ ] Identity and authorization are scoped.
- [ ] Connectors have owners, tests, and lifecycles.
- [ ] Workflows have retries, idempotency, and reconciliation.
- [ ] Control plane is separated from runtime.
- [ ] Data ownership and failure boundaries are clear.

### 36.3. Economics and operating model

- [ ] TCO includes licensing, build, integration, operations, support, and exit.
- [ ] Staffing and on-call are estimated.
- [ ] Bus factor and continuity are evaluated.
- [ ] Pricing by user/service/execution is modeled.
- [ ] Break-even assumptions are recorded.
- [ ] Cost of not solving is estimated conservatively.

### 36.4. Security and risk

- [ ] Shared responsibility and vendor access are reviewed.
- [ ] Secret/identity/key boundaries are checked.
- [ ] Plugin/connector permissions are scoped.
- [ ] Audit, retention, and incident handling have owners.
- [ ] Vendor, internal, and integration lock-in are evaluated.
- [ ] Portability/export is tested.
- [ ] Risk register has mitigations and owners.

### 36.5. PoC, decision, and rollout

- [ ] Options use the same journey and acceptance criteria.
- [ ] Happy path and failure/recovery scenarios have run.
- [ ] Representative developers execute tasks themselves.
- [ ] Build/operate effort and TCO are recorded.
- [ ] Decision record states alternatives and rationale.
- [ ] Pilot success/exit criteria are defined.
- [ ] Migration/coexistence and legacy paths have plans.
- [ ] Support, docs, and adoption plan are ready.

## 37. Practical conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, choosing among building, using an off-the-shelf product, and composing multiple components is a decision about ownership, capabilities, and operating model. Building fits when the organization needs deep control over a differentiating capability and has a team to maintain it. Buy/adopt fits when a mature product satisfies the journey and significantly reduces time to value. Hybrid fits when the organization has existing toolchains and specialized systems to retain, yet still needs a unified experience and workflow.

Do not pick a single model for the entire IDP simply because it is easy to explain. Decompose capabilities, establish systems of record, assign Own/Configure/Integrate/Consume/Delegate, design integration contracts, and calculate lifecycle TCO. PoCs require identical journeys, identical conditions, and failure tests; decision records must capture trade-offs, staffing, risks, exit, and owners.

**A sustainable IDP owns the parts that create differentiating value, consumes mature specialized capabilities, and connects components through clear data, access, and operational accountability boundaries.**
