# The Role of Backstage at the Portal, Catalog, and Developer Experience Layer

## 1. Where does Backstage sit in an Internal Developer Platform?

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through standard pathways (*golden paths*). An IDP typically combines a developer portal, service catalog, software templates, a self-service API, workflow orchestration, provisioning, identity, secrets, policy, CI/CD, and observability.

**Backstage** is an open-source developer portal platform, originally created at Spotify, built to provide an extensible interface for developer experience. Backstage stands out for three capabilities:

- **Portal:** a single entry point for developers to discover tools, documentation, services, and workflows.
- **Software Catalog:** models services, components, APIs, resources, systems, domains, groups, and ownership into an explorable graph.
- **Software Templates/Scaffolder:** creates repositories and bootstraps software from parameterized templates and actions.

Backstage has a plugin ecosystem and extension points to integrate other capabilities. It can be a key component of an IDP, yet deploying Backstage alone does not create a complete platform. Provisioning, CI/CD, IAM, secret management, policy enforcement, runtime operations, and reliability still require appropriate systems and owning teams.

To choose Backstage for the right role, it is essential to understand **how it provides the experience and catalog layer, which systems it orchestrates, what data it owns, and which responsibilities remain outside the portal**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of Backstage in an IDP architecture.
2. Distinguish portal, catalog, scaffolder, plugins, and control plane.
3. Describe Software Catalog, entity models, descriptors, and ownership.
4. Explain Software Templates/Scaffolder and golden paths.
5. Analyze the plugin ecosystem, integration patterns, and security boundaries.
6. Identify what Backstage does and which systems must be integrated to complete developer journeys.
7. Evaluate benefits, limitations, operational costs, and adoption prerequisites.
8. Design a PoC to validate whether Backstage fits the organization.

## 2. Backstage is a developer portal framework

Backstage provides a framework for building a developer portal. The portal aggregates information and tools related to software development into a unified, context-aware experience with consistent navigation.

### 2.1. What problems does a developer portal solve?

In a multi-team organization, developers often have to hunt for information across many places:

- Repositories and source code in source control.
- Pipelines and deployments in CI/CD.
- Runtimes and resources in cloud/Kubernetes consoles.
- API specifications across multiple systems.
- Documentation in wikis or docs sites.
- Ownership and on-call in catalogs/CMDB/ITSM.
- Dashboards, alerts, and traces in observability platforms.
- Service creation guides across different template repositories.

A portal can consolidate common links, metadata, and actions into one place. When well integrated, a developer can navigate from a service to its repository, APIs, dependencies, deployments, dashboards, docs, and owner without needing to know how every underlying system is organized.

### 2.2. Backstage provides a framework and extension model

Backstage includes a frontend app, backend services, a plugin architecture, and Software Catalog. The organization can:

- Use existing plugins.
- Configure navigation, themes, pages, and the catalog.
- Add internal plugins.
- Write backend integrations to enterprise APIs.
- Connect the catalog to source systems.
- Integrate template workflows with source control and other systems.

Backstage is a foundation for building a portal; how complete the experience is depends on configuration, plugins, integrations, metadata quality, and the operating model.

### 2.3. Backstage is not a turnkey product for every capability

Do not assume installing Backstage automatically provides:

- Complete cloud resource provisioning.
- A Kubernetes control plane.
- A CI/CD engine.
- Enterprise IAM or a secret manager.
- Policy enforcement at provider boundaries.
- Production runtime monitoring.
- An incident management and on-call platform.
- Golden paths owned and supported by the organization.

Backstage can display information or trigger workflows related to these capabilities. Execution and enforcement systems usually live in specialized providers or platform services.

## 3. Position of Backstage in an IDP architecture

A typical architecture places Backstage at the developer experience, catalog, and scaffolding layer; other underlying platform systems handle execution.

### 3.1. Conceptual architecture

~~~mermaid
flowchart TD
    DEV[Developer] --> BS[Backstage Portal]
    BS --> CAT[Software Catalog]
    BS --> SCAF[Scaffolder / Templates]
    BS --> PLUG[Plugins and Actions]
    SCAF --> SCM[Source Control]
    PLUG --> API[IDP Self-service API]
    API --> WF[Workflow Orchestrator]
    WF --> IAC[Provisioning / IaC]
    IAC --> CLOUD[Cloud / Kubernetes]
    WF --> IAM[Identity / IAM]
    WF --> SEC[Secrets / PKI]
    WF --> CI[CI/CD]
    CAT --> SCM
    CAT --> CI
    CAT --> OBS[Observability]
    CAT --> CMDB[CMDB / ITSM]
    API --> AUD[Audit / Policy]
~~~

This diagram illustrates layering, not a default Backstage deployment. Depending on architecture, Scaffolder actions may call services directly or go through an API/workflow layer. High-privilege actions must be authorized and audited in the backend/provider.

### 3.2. Experience layer

Backstage gives developers a single place to:

- Find software components and owners.
- Explore APIs, systems, and dependencies.
- Read docs and technical standards.
- Select templates to create services.
- Open plugins displaying builds, deployments, health, or cost.
- Execute authorized actions.

### 3.3. Catalog layer

Software Catalog stores and displays entity metadata and relationships. It helps answer:

- Which services exist?
- Who owns them?
- Which system/domain does a service belong to?
- Which APIs or dependencies does it have?
- Where is the source repository?
- Which documentation and dashboards are associated?
- What lifecycle/maturity stage is the service in?

The catalog does not guarantee every field is accurate on its own. Quality depends on descriptors, processors, entity providers, source systems, and governance.

### 3.4. Automation entry point

Scaffolder and plugin actions can serve as entry points for automation—for example, creating a repository, registering a catalog entity, or launching a provisioning workflow. Actual execution typically requires connecting to specialized APIs.

### 3.5. Execution/control plane

Provisioning, deployment, policy enforcement, and runtime lifecycles require an execution layer with state, authorization, retries, reconciliation, and audit. Backstage can initiate or display operations; the portal frontend must not become a store of credentials or execute every production task directly.

## 4. Software Catalog: foundation of service discovery

Software Catalog is one of Backstage's central capabilities. It provides an entity model to organize software descriptions and relationships across components.

### 4.1. Catalog entities

Common kinds in the catalog model include:

- **Component:** a unit of software such as a service, website, library, or job.
- **API:** an interface provided or consumed by software.
- **System:** a collection of components/APIs cooperating to deliver a capability.
- **Domain:** a business area or high-level ownership boundary.
- **Resource:** infrastructure/resources associated with software.
- **Group:** a group of people or team.
- **User:** a user identity in the catalog.
- **Location:** a location containing descriptors/catalog data.

Depending on version and plugins, custom kinds or additional entity types may exist. Agree on an internal catalog model before extending it.

### 4.2. Entity relationships

Examples:

- Group owns Component.
- Component belongsTo System.
- System belongsTo Domain.
- Component providesApi API.
- Component consumesApi API.
- Component dependsOn Resource or Component.
- User memberOf Group.

Relationships form a graph helping developers navigate from a service to its owner, dependencies, APIs, and related systems.

### 4.3. Entity identity

An entity's identity is typically formed from kind, namespace, and name. A display name should not be treated as an immutable ID across other systems. When syncing from multiple sources, define namespaces, source references, collision handling, and rename behavior.

### 4.4. Ownership

Ownership helps developers find the right team for support or change reviews. Each entity should point to a real owner group or user and have a transfer process when teams rename or reorganize.

Catalog ownership is metadata and a discovery aid. It does not automatically grant access permissions or replace IAM authorization.

### 4.5. Lifecycle and metadata quality

The catalog can store lifecycle, tags, system, domain, description, and annotations. The organization must define:

- Which fields are required.
- Who is allowed to update them.
- Which source is the source of truth.
- How stale metadata is detected.
- How entities are retired.
- How orphaned entities or defunct owners are handled.

### 4.6. The catalog is not a default CMDB replacement

Backstage Catalog focuses on software entities and developer context. A CMDB/asset inventory may manage assets, ownership, configurations, and compliance under a different model. Both can integrate, yet which system owns each data type must be explicitly defined.

## 5. Catalog descriptors and metadata-as-code

Backstage can read entity descriptors from repositories or configured locations. Metadata-as-code keeps ownership and service metadata alongside source code.

### 5.1. Catalog descriptor example

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Order processing API
  annotations:
    github.com/project-slug: acme/orders-api
  tags:
    - backend
    - go
spec:
  type: service
  lifecycle: production
  owner: team-orders
  system: commerce
  dependsOn:
    - resource:default/orders-database
~~~

This example illustrates a descriptor. Annotations, owner, lifecycle, system, and dependencies must follow organizational conventions; referenced values must exist and be verified.

### 5.2. Benefits of metadata-as-code

- Metadata is reviewed alongside pull requests.
- Ownership can be updated via code review workflows.
- Changes have history and audit trails in source control.
- Templates can generate compliant descriptors from the start.
- The catalog can sync automatically from repositories.

### 5.3. Risks of metadata-as-code

- Developers may forget to update descriptors when owners or dependencies change.
- Repositories may be archived/deleted while entities remain.
- A team may declare inaccurate or incomplete metadata.
- Multiple sources may write to the same field.
- Entity references may be renamed or duplicated.

### 5.4. Catalog processors and entity providers

Processors can validate, enrich, or transform entity data during catalog processing flows. Entity providers can ingest entities from external systems into the catalog. When selecting and designing:

- Identify source and provenance.
- Avoid overwriting fields owned by another system.
- Define refresh/reconciliation schedules.
- Handle deletions and orphan cleanup.
- Restrict permissions and network access.
- Monitor processing errors and stale entities.

### 5.5. Catalog ingestion strategy

You can combine:

- Descriptors inside repositories.
- SCM discovery.
- Cloud/resource inventories.
- CI/CD deployment metadata.
- CMDB/ITSM.
- Observability service registries.

Do not ingest everything simply because a connector exists. Choose metadata that helps developers complete tasks and supports ownership/lifecycle.

## 6. Software Templates and Scaffolder

Backstage Scaffolder helps developers initialize software from parameterized templates. Templates can generate repositories, config files, docs, catalog descriptors, and trigger actions integrating with other systems.

### 6.1. What problems do templates solve?

If each team creates services in its own way, pipeline configurations, logging, health checks, ownership, and security become inconsistent. Templates provide an organization-vetted starting point so developers can focus on product logic.

### 6.2. A golden path typically includes

- Choosing the appropriate archetype: API, worker, frontend, batch, or library.
- Gathering minimal inputs: name, owner, runtime, system, and environment.
- Creating the repository and initial structure.
- Adding the catalog descriptor and ownership.
- Creating a CI/CD pipeline or reusable workflow.
- Configuring quality, security, and policy checks.
- Registering docs, dashboards, alerts, and runbooks.
- Triggering provisioning workflows if needed.

Not every step has to live inside a single template. A template can call a dedicated workflow service for actions requiring approvals, state tracking, or elevated permissions.

### 6.3. Template definition

A template typically declares metadata, parameters, steps, and outputs. Steps invoke actions to generate content, publish repositories, or interact with APIs.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: go-service
  title: Go service
  description: Create a Go service following internal standards
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
        owner:
          title: Owning team
          type: string
  steps:
    - id: fetch
      name: Generate service
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: TEMPLATE_PARAMETER_NAME
          owner: TEMPLATE_PARAMETER_OWNER
  output:
    links:
      - title: Repository
        url: GENERATED_REPOSITORY_URL
~~~

This is a simplified example illustrating structure. Placeholder values must be replaced with valid template expressions; actions that publish repositories and outputs must be declared, installed, and granted appropriate permissions in a real environment.

### 6.4. Scaffolder actions

Actions are the units of execution in a task. You can use actions provided by the ecosystem or write custom actions for internal systems. Evaluate:

- Input schemas and validation.
- Backend execution identity.
- Permissions and allowed destinations.
- Timeouts, retries, and idempotency.
- Error handling and task status.
- Output redaction.
- Test harnesses and versioning.

### 6.5. Templates do not replace a provisioning platform

Templates can call actions to create requests or start workflows. Complex resource lifecycles such as databases, clusters, cloud accounts, or production access should be handled by IaC/provider controllers or a workflow service with state, authorization, audit, and reconciliation.

### 6.6. Template lifecycle

The organization must manage:

- Owners and supported service types.
- Versioning and compatibility.
- Golden path documentation.
- Deprecation and migration.
- Generated code update strategy.
- Security patch propagation.
- Adoption and support metrics.

Outdated templates may continue creating services that no longer meet standards. Display supported/deprecated status and migration guidance.

## 7. Plugin ecosystem and extensibility

Backstage is designed around a plugin model. Plugins extend the frontend, backend, catalog processing, or workflow actions. This is a strength when integrating diverse tools, yet requires governing quality and security boundaries.

### 7.1. Plugin categories

- Catalog: entity providers, processors, catalog pages, and relation views.
- Scaffolder: template actions and custom workflows.
- Documentation: TechDocs and docs integrations.
- Search: indexing and search providers.
- CI/CD: build, test, and deployment status.
- Kubernetes/cloud: displaying workload or resource context.
- Source control: repository, pull request, and ownership links.
- Observability: dashboards, logs, traces, and alerts.
- Security: vulnerability, policy, or compliance context.
- Internal plugins: enterprise systems without public connectors.

Plugin names and support levels vary across the ecosystem. Inspect specific plugins for compatibility, maintenance, and support before depending on them.

### 7.2. Frontend and backend plugins

Frontend plugins provide pages, cards, tabs, entity views, and interactions. Backend plugins provide APIs, processors, providers, or actions. A plugin may include both, yet you must distinguish where each executes and which permissions it uses.

### 7.3. Plugins are not automatically secure

Backend plugins can access networks, databases, or credentials configured for the backend. Frontend plugins can expose sensitive data or call APIs under user context. Review:

- Publisher, source, and release provenance.
- Permissions and token scopes.
- Network egress.
- Dependency vulnerabilities.
- Data access and logging.
- Compatibility with the Backstage version.
- Owner, update cadence, and incident contact.

### 7.4. Plugin registry and allowlist

A production portal should maintain an approved plugin list, pinned versions, owners, and a compatibility matrix. Do not allow arbitrary developers to install broad-privilege backend plugins freely.

### 7.5. When do custom plugins make sense?

Write internal plugins when:

- The use case is critical and used by many teams.
- The internal system has a stable API.
- No suitable maintained plugin exists.
- An owner and support budget exist.
- Extension points are supported.

If you only need to display simple links or metadata, annotations, cards, or built-in configuration may suffice instead of writing a large plugin.

## 8. Documentation and TechDocs

Documentation is part of the developer experience. Backstage can integrate docs into the portal so developers view guidance within the context of a service or component.

### 8.1. TechDocs in the portal experience

TechDocs is the documentation-as-code capability in the Backstage ecosystem. Organizations can store documentation alongside source repositories and render it in the portal. Configure build/publish flows, storage, and permissions per your chosen architecture.

### 8.2. Useful content

- Service overview and architecture.
- Local development and testing.
- Deployment/release procedures.
- API usage and examples.
- Dependencies and integrations.
- Operational runbooks.
- SLOs, dashboards, and alerts.
- Security/data handling notes.
- Ownership and escalation.

### 8.3. Docs need a lifecycle

- Owner and review dates.
- Build/link validation.
- Versioning aligned with service releases or branch strategies.
- Access controls per classification.
- Handling stale documentation when services retire.
- Avoid putting secrets, private endpoints, or sensitive information into broadly readable internal docs.

### 8.4. Documentation does not replace support

A portal helps developers self-serve answers, yet you still need owners for docs, known issues, support channels, and incident escalation. A search result does not guarantee documentation is still accurate.

## 9. Search and service discovery

Search helps developers find services, APIs, templates, docs, and owners. Search value depends on metadata quality, indexing, relevance, and access control.

### 9.1. Search use cases

- Finding services by name, domain, owner, or runtime.
- Finding APIs by capability.
- Finding supported templates.
- Finding docs and runbooks.
- Finding dependencies or related components.
- Finding plugins/tooling and guides.

### 9.2. Search quality

Evaluate:

- Indexed data sources.
- Freshness and indexing latency.
- Ranking/relevance.
- Filters/facets.
- Synonyms and naming conventions.
- Permission-aware search.
- Handling stale/deleted entities.
- Search analytics and zero-result queries.

### 9.3. Permission-aware discovery

Search and the catalog must respect access controls. A user should not see restricted information simply because data is centrally indexed. Verify query results, entity pages, linked docs, and API endpoints.

### 9.4. Measuring service discovery

- Search-to-open rate.
- Zero-result rate.
- Time to find an owner.
- Time to find a runbook/API.
- Stale entity rate.
- Search queries leading to support requests.

Do not optimize click-through alone; the goal is developers finding accurate information to finish their task.

## 10. Portal integrations: displaying status and actions in context

Backstage can integrate many systems so developers can inspect status and trigger actions right from a service page.

### 10.1. Source control

Can display repository links, pull requests, branches, ownership files, and code metadata. Check:

- SCM provider support and API permissions.
- Repository discovery.
- Webhook/refresh behavior.
- Multi-organization/project support.
- User identity mapping.
- Token scopes and rotation.

### 10.2. CI/CD

Plugins can display build status, pipeline runs, deployments, or release metadata. Determine:

- CI/CD is the system of record for build/deploy status.
- Whether Backstage is read-only or allowed to trigger/rerun.
- Whether user authorization is properly propagated.
- Status freshness and polling/event behavior.
- Whether logs are redacted.

### 10.3. Kubernetes and cloud

The portal can display workload/resource context. Do not grant cluster-admin to the backend solely to display status. Use read-only, namespace-scoped identities or intermediary services per your threat model.

### 10.4. Observability

Link service entities to dashboards, alerts, logs, traces, and SLOs. Metadata such as service name, environment, owner, and cluster must map consistently to telemetry labels.

### 10.5. Security and quality signals

Can display vulnerability findings, policy status, dependency health, test coverage, or compliance scores. Display source, timestamps, severity semantics, and owner; do not treat an aggregate score as absolute proof of compliance.

### 10.6. Plugin actions and execution boundaries

A button in the portal can trigger an action, yet the backend must check permissions and call the execution system. Do not put cloud admin credentials in the browser or frontend configuration. Production actions require approvals, audit, operation state, and failure handling.

## 11. Authentication, authorization, and the permission framework

The portal is where users interact, yet permissions must be enforced in the backend and execution systems. Backstage supports authentication and provides a permission framework for organizations to integrate authorization; exact configuration depends on version, backend modules, and policy implementation.

### 11.1. Authentication

Backstage must integrate with the organization's identity provider. Evaluate:

- OIDC/OAuth or SAML via the identity provider.
- User identity and group resolution.
- Session/token lifetime and refresh.
- Logout/revocation behavior.
- Service-to-service authentication.
- Separating development/test identities from production.

Authentication identifies who is calling; it does not by itself decide whether that person may create a database, view a restricted service, or trigger a production deployment.

### 11.2. Authorization

Permissions must be evaluated by:

- Actor/user/group.
- Resource/entity.
- Action.
- Team/service ownership.
- Environment and criticality.
- Approval state.
- Tenant/account/project.

Some portal actions may require only read permissions; provisioning, production deployments, and secret rotation require stronger privileges.

### 11.3. Backstage permission framework

The permission framework enables plugins and backends to check permissions via policy integrations. Organizations must:

- Define permission names and resource types.
- Configure the policy decision implementation.
- Bind permissions to actual plugins/actions.
- Check both API and UI.
- Test allow/deny and ownership boundaries.
- Audit privileged decisions.

Do not assume enabling the permission framework automatically enforces permissions across every plugin. Plugins must integrate permission checks properly; provider APIs must still enforce their own authorization.

### 11.4. Group ownership and identity mapping

Catalog group and user entities help display ownership. Sync groups from an authoritative identity/source system, handling renames, nested groups, and deprovisioning. Catalog owner metadata should not be used as the sole authorization proof without reliable permission checks.

### 11.5. Testing authorization

- A Team A user cannot read Team B's restricted entities.
- A developer cannot call admin actions merely by tampering with frontend requests.
- Scaffolder actions cannot bypass the requester's permissions.
- Backend plugins only use granted credentials.
- Service accounts lack out-of-scope permissions.
- Revoked permissions take effect per policy.

## 12. Security boundaries when deploying Backstage

Backstage typically consists of a frontend, backend, plugins, and connectors to internal systems. Every boundary must be evaluated against a threat model.

### 12.1. Frontend and backend

The frontend is not a place to store secrets or execute privileged actions. Tokens and credentials must be protected per authentication architecture; the backend must validate inputs, authorize actions, and invoke providers. Never trust client-supplied owner/team data without verification.

### 12.2. Backend plugins

Backend plugins may have network access or credential access per runtime configuration. Ensure:

- Only reviewed plugins are installed.
- Egress is restricted.
- Service identities are separated per integration where appropriate.
- Cluster/cloud admin is not granted by default.
- Secrets are managed outside public source/config.
- Dependencies are scanned and security fixes applied.
- Owners and incident contacts exist.

### 12.3. Scaffolder actions

Actions can perform side effects like creating repositories, calling APIs, or provisioning requests. Ensure:

- Parameters are validated.
- Destinations and actions are allowlisted.
- Permissions are scoped per requester/use case.
- Arbitrary shell execution from inputs is avoided.
- Task logs and outputs are redacted.
- Timeouts, quotas, and cancellation exist.
- Operation references are audited.

### 12.4. Secrets and credentials

Do not store secret values in catalog descriptors, public template parameters, frontend configurations, logs, docs, or entity annotations. Use a secret manager, workload identity, and secure backend handoffs. Backstage should retain only minimal required references/metadata.

### 12.5. Network and data protection

- Private connectivity to backend systems.
- Egress allowlists for plugins.
- TLS verification.
- Restricted database access.
- Backup encryption and retention.
- Log redaction.
- Data classification for docs/catalog.
- Security review before opening the portal to many teams.

### 12.6. Threat scenarios

| Threat | Potential consequence | Controls to verify |
| --- | --- | --- |
| Compromised backend plugin | Out-of-scope API/resource access | Least privilege, isolation, egress controls |
| Template input injection | Unintended repo/action creation | Validation, allowlists, safe execution |
| Spoofed catalog metadata | Wrong ownership or dependencies | Source validation, reviews, provenance |
| Token leaked in task logs | Unauthorized access | Redaction, scoped identity, rotation |
| UI-only permission checks | Direct API invocation bypass | Backend authorization |
| Stale owner mapping | Requests routed to wrong team or wrong access | Identity sync and ownership reviews |

## 13. Data ownership, catalog freshness, and governance

Backstage Catalog can aggregate metadata from many sources. Without data governance, the portal creates an illusion of centralization while actually displaying stale or conflicting data.

### 13.1. Defining the source of truth

Examples:

| Data | Possible source of truth | Backstage role |
| --- | --- | --- |
| Repository URL | SCM | Discover/link |
| Build/deploy status | CI/CD | Display/projection |
| Cloud resource state | Cloud/provider controller | Display/reference |
| Secret value | Secret manager | Do not store value |
| User/group membership | Enterprise IdP/directory | Consume identity metadata |
| Service owner | Catalog or designated ownership registry | Discover/display |
| Runtime telemetry | Observability platform | Link/display |

Each field needs a single official write owner or clear merge rules. Do not let different plugins overwrite each other.

### 13.2. Freshness and reconciliation

Define:

- Refresh intervals and event lag.
- Stale thresholds.
- Reconciliation frequency.
- Provider/API failure behavior.
- Duplicate entity handling.
- Deleted/archived source behavior.
- Retries and backfills.

Entities can display last-updated/source timestamps so developers understand reliability.

### 13.3. Catalog quality controls

- Required metadata validation.
- Owner group existence.
- Entity reference validation.
- Duplicate/collision detection.
- Description/tags conventions.
- Lifecycle status.
- Orphan detection.
- Data quality dashboards.

### 13.4. Catalog ownership

Distinguish:

- Entity owner: team accountable for the software.
- Catalog owner: group governing schema/ingestion.
- Source owner: team operating the source system.
- Platform owner: group operating Backstage.

These roles can belong to different people and require clear escalation paths.

### 13.5. Governance should not just be mandatory forms

Required metadata must provide value to developers and operators. If forms demand many fields that are never used for finding owners, provisioning, support, or policy, developers will fill them with dummy data. Require only data with clear owners, sources, and purposes.

## 14. Backstage and other IDP capabilities

Backstage is one component in the IDP ecosystem. Responsibilities must be clearly separated from specialized systems.

| Capability | Role of Backstage | Typical execution/source system |
| --- | --- | --- |
| Portal | Provides UX and navigation | Backstage app |
| Service catalog | Entity discovery and relationships | Catalog providers/processors and metadata sources |
| Scaffolding | Collects input, creates projects, calls actions | SCM, template engine, internal APIs |
| CI/CD | Displays or triggers integrated actions | CI/CD platform |
| Provisioning | Initiates requests or workflows | IaC/provider controllers/cloud APIs |
| IAM | Integrates identity and permission checks | Enterprise IdP/IAM |
| Secrets/PKI | Triggers actions or shows appropriate refs/status | Secret manager/PKI |
| Policy | Shows/triggers policy-aware workflows | Policy engine and provider enforcement |
| Observability | Links dashboards/telemetry | Monitoring/logging/tracing platform |
| Incident/on-call | Shows owner/runbook/links | Incident management/on-call system |

### 14.1. Backstage is not the sole control plane

The control plane may consist of a workflow engine, API services, IaC controllers, a policy engine, and provider integrations. Backstage provides the entry point and context. If using Backstage as the execution engine for every task, you must prove state durability, permissions, retries, reconciliation, and operational guarantees.

### 14.2. Backstage does not replace systems of record

The catalog can index metadata from SCM, cloud, CI/CD, and CMDB. It should not overwrite state in those systems unless formally designated as the owner.

### 14.3. Backstage does not guarantee good golden paths

A golden path is an internal product combining templates, workflows, standards, docs, support, and lifecycle. Backstage provides the UI/catalog/scaffolder to distribute and launch it; the platform team must still design, maintain, and measure golden path quality.

## 15. Deployment architecture and operating Backstage

Backstage is an application that must be deployed and operated like a production service. Running it locally for a demo does not prove readiness.

### 15.1. Components to manage

- Frontend application.
- Backend application/services.
- Plugin packages.
- Database/storage per deployment architecture.
- Catalog ingestion/processing.
- Scaffolder task execution.
- Search indexing.
- TechDocs build/publish.
- Identity provider integration.
- External API credentials.
- Logs, metrics, traces, and audit.

Not every deployment needs the same number of services/databases; design based on scale, availability, and plugin requirements.

### 15.2. Production readiness

- TLS and ingress.
- Authentication/authorization.
- Database backup/restore.
- Secret management.
- Plugin dependency scanning.
- Build/release pipeline.
- Health/readiness checks.
- Resource limits and scaling.
- Rate limiting.
- Audit/log redaction.
- Disaster recovery.
- Upgrade/rollback.

### 15.3. Catalog processing and background tasks

Catalog ingestion, refreshes, search indexing, and Scaffolder tasks consume resources. Monitor queue/processing latency, errors, concurrency, and retries. A buggy plugin or provider rate limit must not bring down the portal for all users.

### 15.4. Upgrade management

Backstage core and the plugin ecosystem have version compatibility constraints. Before upgrading:

- Check release notes and breaking changes.
- Check plugin compatibility matrices.
- Run tests in staging.
- Check database/schema migrations.
- Verify catalog processors and Scaffolder actions.
- Have a rollback plan and backups.
- Monitor errors post-release.

### 15.5. Operational ownership

Assign:

- Backstage product/platform owner.
- Plugin maintainers.
- Catalog data stewards.
- Template/golden path owners.
- Security owner.
- SRE/on-call.
- Integration/provider owners.

Without owners, plugins and templates can break with nobody knowing how to fix them.

## 16. When is Backstage a good fit?

Backstage adds value when an organization needs a customizable developer portal, a software catalog, and a distribution hub for golden paths. Fit depends on UX needs, catalog model, plugin ecosystem, and operational capacity.

### 16.1. Signs of good fit

- Developers must hunt for information across many systems and teams.
- The organization needs a service catalog with ownership and dependency graphs.
- Multiple service archetypes need standardized templates.
- Existing toolchains have APIs or integration paths.
- The platform team can own the portal, plugins, and catalog quality.
- The portal needs to be extended by domain or team.
- You want an experience layer without replacing all of CI/CD, IAM, and cloud.

### 16.2. Signs requiring caution

- No owner exists for catalog metadata.
- Toolchains lack APIs and integrations require UI scraping.
- The organization expects installing a portal to instantly deliver a provisioning platform.
- No team exists to operate plugins, upgrades, and on-call.
- Developer journeys or golden paths are undefined.
- Security models demand controls unsupported by available plugins.
- The portal becomes a manual data-entry tool with no source of truth.

### 16.3. Backstage is not always the first choice

If the need is simply a list of links/docs, a lightweight portal or documentation site may suffice. If the organization needs a control plane delivering provisioning, policy, and lifecycle orchestration as primary capabilities, evaluate specialized platform/workflow products too. Backstage can sit as the frontend for those capabilities, yet should not be treated as an automatic substitute.

### 16.4. Fit depends on team ownership

Backstage is an extensible framework. That grants freedom yet shifts responsibility for plugin selection, UX design, metadata governance, integrations, and upgrades onto the organization. Without a product owner and engineering ownership, the portal can turn into an aimless custom project.

## 17. Limitations and trade-offs

### 17.1. The catalog needs good data

The catalog cannot discover every truth on its own. Wrong, stale, or ownerless metadata erodes trust. You must invest in ingestion, validation, ownership, and data stewardship.

### 17.2. Uneven plugin ecosystem

Plugins vary in maintenance, API compatibility, docs, security review, and feature completeness. One plugin may only read status without triggering actions; another may depend on a vendor's API. Evaluate each plugin individually rather than inferring quality from plugin count.

### 17.3. Customizations can sprawl quickly

Numerous custom pages, actions, backend plugins, and catalog processors can make the app hard to upgrade. Prefer supported extension points, keep plugins small, and ensure each has an owner and tests.

### 17.4. UX does not unify automatically

A portal with many plugins does not automatically provide a consistent experience. Standardize navigation, terminology, service context, permissions, status models, and error handling.

### 17.5. Portal dependency

If every developer action must go through Backstage, a portal outage can disrupt workflows. Keep supported API/CLI paths or operational routes for automation and incident recovery. Production runtimes must not depend on the portal on every request.

### 17.6. Hidden costs

Costs go beyond hosting Backstage infrastructure:

- Product management and user research.
- Catalog ingestion/data cleanup.
- Plugin development/maintenance.
- Template and golden path lifecycle.
- Identity/security reviews.
- Upgrade and compatibility testing.
- Documentation and support.
- On-call and incident response.

### 17.7. Do not optimize plugin count

More plugins is not an outcome. Add plugins only when they improve journeys or help developers find/finish tasks; unowned plugins become technical debt.

## 18. Operating model for Backstage

Backstage should be managed like an internal product. The platform team provides the foundation and guardrails; domain teams can own content, templates, or plugins under shared rules.

### 18.1. Roles

| Role | Responsibility |
| --- | --- |
| Platform product owner | Journeys, roadmap, prioritization, and adoption |
| Backstage platform team | Core deployment, upgrades, auth, backend, and reliability |
| Catalog steward | Entity schemas, ingestion, data quality, and ownership |
| Golden path owner | Templates, actions, docs, support, and migrations |
| Plugin owner | Code, dependencies, compatibility, security, and lifecycle |
| Security/IAM | Permission model, threat reviews, credential scopes |
| SRE/on-call | SLOs, monitoring, incidents, and DR |
| Domain teams | Metadata/service ownership and feedback |

### 18.2. Federated ownership

The platform team can own core and shared plugins, while domain teams own catalog metadata, templates, or domain plugins. Establish:

- Naming/schema conventions.
- Plugin approval and compatibility rules.
- Shared UI patterns.
- Security baseline.
- Owner and support metadata.
- Deprecation process.

### 18.3. Support model

- L1: docs, quickstarts, and self-service help.
- L2: Backstage/catalog/template support.
- L3: plugin/provider owners.
- Security escalation for permission/credential incidents.
- Vendor/community escalation when using managed support.

Catalog ingestion errors should route to the source/plugin owner; login errors to IAM; deployment errors to the CI/CD/platform owner. Do not route everything into a single shared queue.

### 18.4. Product roadmap

The roadmap should prioritize:

1. Service discovery and ownership.
2. One or two high-impact golden paths.
3. Integrations with source control and CI/CD.
4. Docs, runbooks, and observability links.
5. Safe self-service actions.
6. Lifecycle, scorecards, and analytics once data is trustworthy.

## 19. Measuring developer experience and Backstage effectiveness

Measuring user logins or installed plugin counts does not tell you whether developers finish their work better. Metrics should tie to journeys.

### 19.1. Discovery metrics

- Time to find a service owner.
- Time to find APIs/docs/runbooks.
- Search zero-result rate.
- Entity freshness and completeness.
- Orphaned service count.
- Dependency coverage.

### 19.2. Scaffolder metrics

- Template selection to task completion time.
- Scaffolder task success/failure rate.
- Retries and failure reasons.
- Time to first successful deploy.
- Generated service policy compliance.
- Template version adoption.

### 19.3. Portal usage metrics

- Weekly active developers by cohort.
- Task completion, not only page views.
- Search-to-success rate.
- Plugin usage tied to workflows.
- Support tickets after portal interactions.
- User effort/satisfaction per journey.

### 19.4. Platform operations metrics

- Portal/API availability and latency.
- Catalog processing lag and error rate.
- Scaffolder queue age and task failures.
- Plugin errors/latency.
- Upgrade lead time and rollback rate.
- Security findings and time to remediate.
- On-call incidents attributable to the portal/integrations.

### 19.5. Guardrail metrics

Monitor alongside:

- Authorization denials and privilege exceptions.
- Secret leakage findings.
- Stale/invalid ownership.
- Golden path policy violations.
- Resource orphaning/decommission gaps.
- Cost per successfully onboarded service.

Never place secret values, tokens, or sensitive personal data into metric labels. Use service/operation references and appropriate aggregation.

### 19.6. Metric definitions

For each metric, document:

- Start/end events.
- Population and exclusions.
- Data source.
- Owner.
- Baseline/target.
- Review cadence.
- Known biases.

For example, time-to-first-deploy must define when the clock starts: request start, service creation, or Scaffolder task start. Distinguish first attempted deployment from first successful deployment.

## 20. Building a Backstage PoC around a developer journey

The PoC should prove Backstage helps developers complete an end-to-end journey, not just that a catalog page looks nice.

### 20.1. Selecting a representative journey

Example: a developer creates a new API service and deploys to staging.

1. Log in with organizational identity.
2. Find the matching service template.
3. Fill in name, owner, runtime, and system.
4. Scaffolder creates the repository from the template.
5. Repository includes the catalog descriptor and docs.
6. CI/CD pipeline is created or linked.
7. Provisioning workflow is triggered via an approved API.
8. Catalog entity displays owner, repository, and dependencies.
9. Developer opens build/deployment status, dashboards, and runbooks.

### 20.2. PoC scope

- Backstage frontend/backend.
- Software Catalog and metadata ingestion.
- Scaffolder template and actions.
- Source control integration.
- CI/CD status integration.
- One provisioning API or workflow.
- Identity/permissions.
- Logs/metrics and support owner.

No need to integrate every provider during the PoC. Choose one representative service archetype and one environment.

### 20.3. Test cases

| Test | What to prove | Evidence |
| --- | --- | --- |
| Happy path | Repo and catalog entity created successfully | Task output, entity page |
| Invalid input | Template validation works | Validation result |
| Unauthorized action | Permissions enforced in backend | Deny response and audit |
| SCM API failure | Task displays clear error state | Redacted task log |
| Provision timeout | Workflow/provider reconciles | Operation history |
| Catalog drift | Metadata refresh and provenance | Before/after entity |
| Stale owner | Ownership validation | Warning/quality report |
| Plugin failure | Failure isolation | Health/metrics |
| Secret marker | No secrets leaked in outputs | Scan of logs/task history |
| Upgrade | Plugin/template compatibility | Test report |

### 20.4. Testing with real developers

Have representative developers execute tasks independently. Observe:

- Can they find the right template?
- Do they understand fields and owners?
- Do they know where the workflow stands?
- Can they find errors and next actions?
- Can they find docs, dashboards, and support contacts?
- Do they have to leave the portal to finish any step?
- How do effort and elapsed time change compared to baseline?

### 20.5. Exit criteria

- Developers complete the journey per acceptance criteria.
- Catalog metadata has owner/source and freshness.
- Templates produce services meeting standards.
- Permissions and secret handling pass negative tests.
- Integration failures have status and recovery paths.
- Portal/plugins have metrics, logs, runbooks, and owners.
- TCO and staffing are estimated.
- Security/architecture review has no unaccepted blockers.

## 21. Comparing Backstage with other options

Backstage should be evaluated against portal/catalog/scaffolding needs and the organization's ability to maintain the framework. Do not choose it solely because it is open source or has many plugins.

### 21.1. Option categories

- Self-hosted and self-extended Backstage.
- Vendor-supported/managed Backstage.
- Commercial developer portal with built-in catalog and workflows.
- Extended existing internal portal.
- Simple documentation/catalog combined with dedicated self-service APIs.
- A platform product bundling both portal and control plane.

### 21.2. Comparison criteria

| Criterion | Self-managed Backstage | Managed/commercial portal | Existing portal |
| --- | --- | --- | --- |
| UX customization | Flexible via plugins/code | Per extension model | Depends on platform |
| Catalog model | Extensible | Product-defined | May need to build |
| Plugin ecosystem | Open ecosystem, varying quality | Vendor-provided | Internal capacity |
| Operations | Organization accountable | Can share with vendor | Existing team |
| Upgrade burden | Internal | Per contract and config | Internal/vendor |
| Lock-in | Internal code/data model and plugins | Vendor/API/schema | Existing platform |
| Time to value | Requires setup/integration | Can be fast | Fast if already aligned |
| TCO | Staffing and maintenance | Licensing and integration | Extension costs |

### 21.3. Decision questions

- Do the catalog and entity model fit?
- How far do templates/scaffolder meet the journey?
- Do required plugins have owners and support?
- Can IAM, SCM, CI/CD, and observability be integrated?
- Does permission enforcement satisfy the threat model?
- Who will operate and upgrade it?
- Can metadata be exported and components replaced?
- Is the 3-year TCO reasonable?

## 22. Rollout and adoption

Portal deployment should start with a few high-value journeys and trustworthy data, then expand based on feedback.

### 22.1. Foundation

- Finalize service model and naming conventions.
- Set up authentication and permissions.
- Deploy the catalog with clear sources/owners.
- Build docs, navigation, and search.
- Establish plugin allowlist and update process.

### 22.2. Pilot

- Select a developer cohort.
- Select one service archetype.
- Integrate SCM and CI/CD.
- Add one narrow-scoped provisioning workflow.
- Measure task success and feedback.
- Refine metadata, templates, and UX based on results.

### 22.3. Scale

- Expand templates by archetype.
- Add plugins based on demand.
- Onboard catalog data from additional sources.
- Add operational signals and scorecards.
- Standardize support and ownership.

### 22.4. Retiring legacy paths

Only retire manual processes when:

- The golden path is supported and has an owner.
- Relevant service types have migrated.
- Security/reliability acceptance passes.
- An exception path exists for special cases.
- Communication and support are in place.

### 22.5. Feedback loop

Combine user interviews, task observation, search analytics, Scaffolder failure reasons, catalog quality, and support tickets. Prioritize the backlog by frequency, impact, and effort—not just plugin count or requests from a single team.

## 23. Scenario A: building a portal for a microservices-heavy organization

### 23.1. Context

An organization has 30 teams and several hundred services. Repositories reside in source control, deployments run through CI/CD, and workloads run on Kubernetes. Developers struggle to know which service belongs to which team, where APIs live, or which dashboard to inspect during incidents.

### 23.2. Role of Backstage

- Catalog ingests entity metadata from repositories and service registries.
- Ownership links services to groups.
- Relationships connect components, APIs, systems, and resources.
- Search helps find services, owners, docs, and APIs.
- Plugins display build/deploy status and dashboards.
- TechDocs brings runbooks and onboarding docs into service context.

### 23.3. What the platform team still must do

- Standardize catalog descriptors and ownership conventions.
- Establish sources of truth.
- Maintain processors/providers and integration credentials.
- Build data quality checks.
- Assign owners to plugins and docs.
- Measure stale entities and time-to-find-owner.

### 23.4. Expected outcomes

Developers find services, owners, APIs, and runbooks faster. SREs can trace dependencies and responsible teams during incidents. Outcomes should be measured by task completion and data quality, not simply ingested entity counts.

## 24. Scenario B: implementing a golden path with Scaffolder

### 24.1. Context

Teams create new services in inconsistent ways. Some repositories lack CODEOWNERS, health endpoints, security scanning, or observability defaults. The platform team wants to provide a golden path for API services.

### 24.2. Proposed flow

1. Developer selects the API template.
2. Scaffolder collects service name, owner, runtime, and system.
3. Template generates skeleton and catalog descriptor.
4. Action creates repository and branch protections.
5. Standard pipeline is attached to the repository.
6. Workflow service receives staging provisioning request.
7. Catalog entity is registered and linked to docs/dashboards.

### 24.3. Division of responsibilities

Scaffolder generates content and invokes actions. Source control owns the repository; CI/CD owns pipeline execution; IaC/provider controllers own resource state; IAM and secret manager own identities/credentials. Backstage displays status and links the parts of the journey.

### 24.4. Measuring success

- Template task completion rate.
- Time to first successful deploy.
- Percentage of generated services with owners and docs.
- Percentage passing policy checks on the first run.
- Support requests by template.
- Effort to update templates and migrate older services.

## 25. Scenario C: catalog federation and stale data

### 25.1. Context

An organization has service metadata in SCM, deployment data in CI/CD, cloud resource inventories, and ownership in a directory. The Backstage catalog aggregates these sources, yet duplicate entities and outdated owners appear.

### 25.2. Root causes

- Sources use different identifiers.
- Repository renames are not synced.
- Group memberships change while the catalog fails to refresh.
- Processors and entity providers write to the same field.
- Deleted resources are not handled.
- Refresh jobs fail while old entities remain displayed as current data.

### 25.3. Remediation

- Define immutable entity identities and source references.
- Assign an owner for each field.
- Separate provider ingestion from enrichment logic.
- Define refresh/reconciliation schedules.
- Display stale/unknown state when synchronization fails.
- Detect duplicate and orphaned entities.
- Audit ownership transfers and deletions.

### 25.4. Acceptance criteria

The catalog has clear provenance, freshness, and owners; renames do not create duplicate entities; source deletions have lifecycle behavior; read permissions are enforced; data quality is monitored.

## 26. Decision record for Backstage adoption

The template below helps document the rationale for choosing Backstage and capabilities lying outside the portal's scope.

~~~yaml
decision:
  id: idp-backstage-001
  title: Adopt Backstage as developer experience and catalog layer
  status: proposed
context:
  primary_journey:
    - discover_service_and_owner
    - create_service_from_golden_path
    - find_docs_and_operational_signals
  outcomes:
    - reduce_time_to_find_service_owner
    - improve_catalog_quality
    - reduce_manual_service_bootstrap
scope:
  backstage_capabilities:
    - developer_portal
    - software_catalog
    - scaffolder_templates
    - selected_plugins
  external_capabilities:
    - identity_and_access
    - secret_management
    - ci_cd_execution
    - infrastructure_provisioning
    - policy_enforcement
alternatives:
  - custom_portal
  - commercial_developer_portal
  - existing_internal_portal
decision:
  selected_approach: backstage_with_existing_platform_services
  rationale:
    - catalog_and_portal_requirements_fit
    - existing_toolchain_will_be_retained
    - platform_team_can_own_plugins_and_operations
risks:
  - catalog_data_quality
  - plugin_maintenance
  - upgrade_compatibility
  - permission_integration
mitigations:
  - assign_catalog_stewards
  - approve_plugin_registry
  - automate_compatibility_tests
  - enforce_backend_permissions
review:
  owner: platform_product_owner
  date: to_be_set
  next_checkpoint: pilot_exit_review
~~~

This template is illustrative. An actual decision record requires mandatory gate evidence, TCO, staffing, deployment model, security review, approvers, and a review date.

## 27. Self-check questions

1. What role does Backstage play in an IDP architecture?
2. How does a developer portal differ from a control plane?
3. What problems does Software Catalog solve for developers and SREs?
4. How are Component, API, System, Domain, Resource, and Group used?
5. Why does catalog ownership not automatically grant IAM permissions?
6. What are the benefits and risks of metadata-as-code?
7. What roles do catalog processors and entity providers play?
8. What sections does a Scaffolder template typically include?
9. Why does Scaffolder not replace an IaC/provisioning engine?
10. How do frontend plugins and backend plugins differ in trust boundaries?
11. When should you write a custom plugin?
12. How does TechDocs support developer experience?
13. Why does search require permission-aware filtering?
14. How does Backstage integrate with CI/CD and observability?
15. How must the permission framework be integrated by plugins/backends?
16. What data should not be stored in the catalog or task logs?
17. Who owns catalog metadata and plugin lifecycles?
18. What operational concerns must be checked before production?
19. When is Backstage a fit and when should another portal/control plane be considered?
20. What outcomes and failure cases must a PoC prove?

## 28. Acceptance checklist for Backstage's role

### 28.1. Portal and developer experience

- [ ] Primary developer journeys are defined.
- [ ] Navigation and terminology are consistent.
- [ ] Search helps locate services, owners, APIs, and docs.
- [ ] Entity pages provide useful links and context.
- [ ] Developers have next actions and support paths.
- [ ] Accessibility and usability are tested with real developers.

### 28.2. Software Catalog

- [ ] Entity model fits service architecture.
- [ ] Owner, system, domain, and relationships have clear semantics.
- [ ] Source of truth for each field is defined.
- [ ] Descriptor/schema validation works.
- [ ] Entity providers/processors have owners.
- [ ] Freshness, duplicates, orphans, and deletions are handled.
- [ ] Permission-aware discovery is tested.
- [ ] Catalog quality metrics have a dashboard.

### 28.3. Scaffolder and golden paths

- [ ] Templates have owners, versions, and documentation.
- [ ] Parameters are validated.
- [ ] Actions have permissions and allowed destinations.
- [ ] Repositories, catalog descriptors, and CI/CD are created/linked properly.
- [ ] Provisioning uses authoritative workflow/provider systems.
- [ ] Task logs/outputs do not leak secrets.
- [ ] Failures, retries, and timeouts have clear status.
- [ ] Template deprecation/migration has a process.

### 28.4. Plugins and integrations

- [ ] Plugins have publishers/owners and compatibility matrices.
- [ ] Dependencies and security posture are reviewed.
- [ ] Backend permissions and network egress are scoped.
- [ ] Plugin versions are pinned and tested before upgrades.
- [ ] Source control, CI/CD, cloud, and observability integrations have owners.
- [ ] Plugin failures are isolated and monitored.
- [ ] Disable/rollback and support paths exist.

### 28.5. Security and operations

- [ ] Authentication integrates enterprise identity.
- [ ] Authorization is enforced at backend and providers.
- [ ] Secrets live in a secret manager/secure handoff.
- [ ] Audit and log redaction are configured.
- [ ] Backup/restore, monitoring, and on-call are ready.
- [ ] Upgrade/rollback is tested.
- [ ] Portal outages do not create unnecessary dependencies for production runtimes.
- [ ] TCO and staffing are approved.

### 28.6. PoC and adoption

- [ ] Developers complete representative journeys.
- [ ] Baseline and target metrics are defined.
- [ ] Negative permission and failure scenarios are tested.
- [ ] Catalog metadata and template outputs are verified.
- [ ] Developer feedback is collected.
- [ ] Pilot exit criteria and rollout plans are clear.
- [ ] Manual paths are retired only after replacements are proven.

## 29. Practical conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Backstage fits best when treated as an extensible developer experience, Software Catalog, and Scaffolder layer. The portal helps developers locate services, owners, APIs, docs, and work status; the catalog provides context and relationships; templates bootstrap services along golden paths; plugins connect existing systems.

Backstage's value depends on the quality of metadata, templates, plugins, permissions, and integrations owned by the organization. IAM, secrets, CI/CD, provisioning, policy enforcement, and runtime observability still require separate systems of record and execution boundaries. A production portal needs a product owner, catalog stewards, plugin maintainers, security reviews, SREs, an upgrade strategy, and a support model.

**Select Backstage when the organization needs an extensible portal and is ready to invest in the catalog, golden paths, and integration lifecycle. Measure success by how much better developers find information and complete their work, not by the number of plugins or pages deployed.**
