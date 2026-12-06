# Separating Portal Selection from Building Out IDP Capabilities

## 1. Why separate selecting a portal from building an IDP?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. A complete IDP requires many coordinated capabilities: service catalog, templates, self-service APIs, workflow orchestration, identity, policy guardrails, provisioning, CI/CD, runtime integration, observability, lifecycle management, and platform operations.

A portal is usually the first surface users see. It provides navigation, search, forms, catalog views, links, dashboards, and sometimes workflow UIs. As a result, organizations easily equate buying or deploying a developer portal with already having an Internal Developer Platform. Yet a portal delivers real value only when the underlying capabilities actually exist, with owners, contracts, permissions, and operability.

A polished portal can display a "Create service" button, yet that button does not by itself create a repository, issue workload identity, provision a namespace, configure CI/CD, register a service owner, enforce policies, or supply a runbook. If those steps still rely on tickets, personal scripts, and stateless manual work, the portal simply puts a new UI layer over the old process.

Conversely, an organization may already have strong capabilities while forcing developers to hunt separately for Git, CI, cloud consoles, Kubernetes dashboards, secrets managers, and observability. In that case, a portal can create a unified entry point, link workflows, and clarify status without replacing specialized systems.

For example, a company already has GitLab, Jenkins, Terraform, Kubernetes, Vault, and Grafana. Buying a portal can improve service discovery, owner lookup, dashboard viewing, and workflow triggering. However, for the service creation journey to truly work, the platform still needs an API verifying team/identity, versioned templates, idempotent provisioning workflows, policy checks, CI/runtime adapters, operation status, audit, and support. The portal solves discoverability and interaction; the capability stack creates the outcome.

This lesson, **"Separating Portal Selection from Building Out IDP Capabilities"**, belongs to the **Solution Selection** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It helps organizations scope investments accurately, avoid buying a portal expecting it to materialize a platform, and avoid building a custom portal when the actual need is integrating and strengthening underlying capabilities.

After this lesson, readers will be able to:

1. Distinguish a portal, a developer platform, and the IDP capability stack.
2. Describe how a portal creates value across discovery, interaction, workflow entry, and status visibility.
3. Identify the execution capabilities required to complete golden paths end-to-end.
4. Build a capability map and assess maturity/gaps.
5. Evaluate portals on integration capability, extensibility, security, UX, and lifecycle.
6. Decide whether to buy, build, extend, or defer a portal based on need.
7. Prioritize capabilities by developer outcomes, risk, and operational readiness.
8. Design a roadmap from the current toolchain to a mature IDP.
9. Set metrics measuring platform outcomes rather than portal usage alone.

> **Principle:** A portal is a communication and coordination surface for developers. An IDP is the set of capabilities capable of executing, governing, and operating developer work. Choosing a portal does not mean completing an IDP.

## 2. Defining the portal and the IDP capability stack

Use a consistent vocabulary when comparing products or discussing architecture.

| Concept | Role | Example |
| --- | --- | --- |
| Developer portal | Entry point and interaction UI | Search, catalog views, forms, dashboards |
| Service catalog | Registry of services, owners, dependencies, and lifecycle | Service entities, team ownership |
| Golden path/template | Supported standard way to create or change a service | HTTP service template |
| Self-service API | Contract for requesting capabilities | Create service, provision database |
| Workflow engine | Coordinates multi-step flows and state | Repo → policy → namespace → deploy |
| Provisioning capability | Creates/manages real resources | Cloud accounts, namespaces, databases |
| Policy engine | Evaluates/enforces guardrails | Quotas, identity, network, compliance |
| Runtime platform | Where workloads execute | Kubernetes, VMs, serverless |
| Operations capability | Observation, recovery, and support | SLOs, alerts, runbooks, on-call |
| IDP product | Internal product combining capabilities into journeys | Self-service developer lifecycle |

### 2.1. A portal is one component of the IDP product

A portal typically manages discovery and interaction experiences. It can integrate a catalog, docs, templates, and workflow forms. A portal does not by default own resource state, identity authority, cloud permissions, or runtime lifecycles.

### 2.2. Capabilities can live across multiple systems

CI/CD may be provided by Jenkins or GitHub Actions; provisioning may rely on Terraform/OpenTofu, Crossplane, or cloud APIs; policy may use policy-as-code; observability may rely on existing tools. The IDP needs contracts and orchestration so these capabilities work together.

### 2.3. An IDP is a product outcome, not a component checklist

Combining a portal + catalog + CI + Kubernetes does not constitute an IDP if developers cannot finish work seamlessly, status is untrustworthy, and no one holds end-to-end accountability. Capabilities must connect into journeys with real outcomes.

### 2.4. Separating control plane from execution plane

The control plane manages intent, identity context, policy, catalog, workflows, and operation state. The execution plane handles builds, provisioning, deployments, and running workloads. The portal usually sits at the control plane surface; execution capabilities reside across multiple services and providers.

## 3. What problems does a portal solve?

A portal delivers clear value when developers struggle to find information, understand systems, and know where to begin.

### 3.1. Discoverability

Developers can find:
- Services and owners.
- Golden paths and templates.
- Supported APIs and resources.
- Documentation and examples.
- Runbooks, dashboards, and on-call.
- Platform status and known issues.

### 3.2. Consistent interaction

A portal can provide a unified experience across forms, search, navigation, validation messages, and workflow status, even when underlying capabilities belong to different systems.

### 3.3. Context aggregation

A service page can aggregate repositories, deployments, runtime health, cost, dependencies, alerts, and documentation. This data requires provenance, freshness, and deep links back to source systems.

### 3.4. Guided workflows

A portal can guide developers through structured steps: choosing a template, entering inputs, viewing policy summaries, submitting requests, tracking operations, and finding next actions. Actual execution must be handled by authorized APIs/workflows/backends.

### 3.5. Self-service entry point

A portal helps developers discover and invoke self-service actions. Yet self-service is genuine only when requests are verified, executed per policy, stateful, recoverable, and do not depend on an operator executing steps manually behind the scenes.

### 3.6. What a portal does not solve on its own

- Does not automatically create cloud resources without provisioning integration.
- Does not enforce authorization if backends/providers do not check it.
- Does not standardize pipelines without CI/CD capabilities.
- Does not guarantee runtime reliability.
- Does not establish ownership if directory/catalog authority is unclear.
- Does not supply on-call, incident response, or SLOs.
- Does not guarantee cost attribution and resource cleanup.

## 4. Signs an organization actually needs a portal

Not every organization needs to buy or build a portal immediately. Some pain points can be resolved with docs, CLIs, an existing service catalog, or small workflow integrations.

### 4.1. When a portal can create value

- Developers do not know which services/tools/capabilities exist.
- Ownership and dependency information is scattered.
- Entry points and documentation are duplicated.
- Developers must memorize many URLs and distinct processes.
- Journey status is fragmented across many places.
- Teams need a unified interface to discover and request capabilities.
- Sufficient backend APIs/workflows already exist for the portal to connect.

### 4.2. When a large portal is not yet needed

- Only one or two simple workflows exist.
- Developers already work smoothly via CLI/API.
- An existing service catalog meets discovery needs.
- Main pain points sit in provisioning, identity, or reliability.
- Backend capabilities lack contracts or owners.
- Nobody is staffed to maintain portal UX/plugins/integrations.
- A new portal would become yet another place requiring manual metadata updates.

### 4.3. A portal is not an independent goal

Do not set a goal of "100% of developers logging into the portal" untied to task outcomes. Developers might use the CLI or API directly and still achieve self-service. The portal should support interaction modes fitting each persona.

### 4.4. Discovery before buying

Interview developers, observe journeys, and measure handoffs, time-to-first-deployment, support tickets, and context switches. Identify pain points solvable through a shared interface.

## 5. Signs an organization must build out underlying capabilities

When a developer clicks a button yet still has to file a ticket or wait on an operator, the bottleneck often lies in execution capabilities.

### 5.1. Common capability gaps

- No API exists to create resources.
- APIs exist yet lack an authorization model.
- Templates lack versions or owners.
- Provisioning is non-idempotent.
- Workflows do not persist operation state.
- Policies exist only in documents.
- CI/CD pipelines lack reusable standards.
- Runtimes lack quotas/isolation.
- Secrets rely on static credentials.
- Observability is unlinked from service identities.
- Cleanup and decommissioning are manual.
- Capabilities lack on-call/runbooks.

### 5.2. Manual work hidden behind a portal

If a portal accepts a request and creates a ticket for an operator to process manually, that can be a useful transitional step, yet it is not self-service automation. Expose status, owner, and SLA transparently, and measure manual interventions.

### 5.3. Integration gaps

Existing tools may possess sufficient capabilities while remaining disconnected. In such cases, building adapters, API contracts, or event integrations can deliver value before buying another platform product.

### 5.4. Operational gaps

A capability may work in a demo yet lack monitoring, retries, reconciliation, capacity, incident response, and release ownership. Maturing operations is often more important than adding portal widgets.

### 5.5. Product gaps

Without a journey owner, feedback loops, and a roadmap, technical components evolve inconsistently. An IDP needs product management and service ownership, not merely engineering integration.

~~~mermaid
flowchart TD
    Pain["Developer pain observed"] --> Discover{"Hard to find services, docs or owners?"}
    Discover -->|Yes| Portal["Improve portal, search and catalog experience"]
    Discover -->|No| Execute{"Can the journey execute end to end?"}
    Execute -->|No| Capability["Invest in API, workflow, provisioning or policy capability"]
    Execute -->|Yes| Integrate{"Are existing tools connected and status trustworthy?"}
    Integrate -->|No| Adapter["Build adapters, contracts and reconciliation"]
    Integrate -->|Yes| Product["Improve journey design, ownership and feedback"]
    Portal --> Measure["Measure completed developer outcome"]
    Capability --> Measure
    Adapter --> Measure
    Product --> Measure
~~~

## 6. Capability map: from developer intent to outcome

A capability map distinguishes the interaction surface from execution functions.

| Layer | Capability | Portal contribution | Backend/platform responsibility |
| --- | --- | --- | --- |
| Discover | Search, catalog, docs | Navigation, search, views | Catalog authority, indexing, ownership |
| Decide | Template/profile selection | Guided choices, explanations | Eligibility, schemas, policy constraints |
| Request | Self-service forms | Collect and validate inputs | AuthN/AuthZ, API contracts, idempotency |
| Orchestrate | Workflow visibility | Timelines, status, next actions | Durable workflows, retries, compensation |
| Provision | Resource requests | Request UI and result links | Cloud/IaC/Kubernetes provider actions |
| Build | CI initiation/status | Trigger and display | Build workers, tests, artifact provenance |
| Deploy | Release controls/status | Approval views, rollout visibility | CD/GitOps, runtime health, rollbacks |
| Secure | Policy/evidence | Explain decisions/findings | Policy engine, identity, scanning, audit |
| Operate | Service health | Dashboards and runbook links | Telemetry, SLOs, alerting, incident response |
| Govern | Ownership/lifecycle | Forms and catalog views | Source of truth, approvals, retention, cost |

### 6.1. Portal contributions and backend responsibilities must stay separate

The portal can display quotas while the backend enforces them. The portal can show an owner while the catalog/directory determines authority. The portal can show "deployment healthy" while status comes from runtime/CD sources with freshness metadata.

### 6.2. Capabilities can be reused across multiple interfaces

One self-service API can be invoked from the portal, CLI, GitOps automation, or service integrations. Do not embed business logic solely in the frontend if capabilities should be reusable.

### 6.3. Capabilities can be provided by existing tools

You do not need to build every capability from scratch. Map existing systems, check APIs/automation, authority, and operational fit, then decide whether to integrate, extend, replace, or build.

### 6.4. Assign capability owners

Every capability needs an owner, API/contract, SLO/support expectation, security boundary, release lifecycle, and documentation. Without an owner, the portal exposes a feature nobody stands behind.

## 7. Developer journeys as the unit of evaluation

Evaluate portals and capabilities by the jobs developers need to complete, not by screen or plugin counts.

### 7.1. New service creation journey

A journey might include:
1. Developer discovers supported profiles.
2. Verifies team identity and eligibility.
3. Chooses template and enters metadata.
4. Creates repository and catalog record.
5. Provisions staging resources.
6. Configures workload identity/secrets.
7. Creates CI/CD workflow.
8. Builds artifact and deploys.
9. Verifies runtime health.
10. Locates endpoints, logs, metrics, and runbook.

The portal can act as entry point and status view. Remaining steps need execution capabilities and owned integrations.

### 7.2. Service modification journey

Developers need to update templates, resource profiles, or deployment configs; the platform must validate policies, review changes, reconcile desired state, and offer rollbacks. The portal can guide and display reviews, yet the backend must manage the lifecycle.

### 7.3. Service operation journey

Developers need to view health, trace incidents, check dependencies, roll back, or request scaling. The portal can aggregate context; observability, incident management, and runtime systems still perform the specialized work.

### 7.4. Service retirement journey

Requires verifying owners, consumers, data retention, dependencies, resource cleanup, and audit. A "Delete service" button is insufficient if the backend lacks lifecycle orchestration.

### 7.5. Definition of done

Judge journey completion when the developer achieves the actual outcome—such as a healthy deployed service with owner and telemetry. A portal page load or form submission is not completion.

## 8. Capability 1: service catalog and ownership

The catalog underpins discoverability, routing, policy, and lifecycle. The portal typically supplies the UI, yet the catalog data model and authority must be designed separately.

### 8.1. What the catalog must manage

- Stable service identities.
- Display names and descriptions.
- Owning teams and service owners.
- Repository and runtime references.
- APIs/components/systems.
- Dependencies and consumers.
- Environments and criticality.
- Lifecycle state.
- Documentation, runbooks, dashboards.
- Data classification and cost allocation.

### 8.2. Source of truth

Define which fields are managed by the team directory, Git provider, runtime inventory, CMDB, or service owners. The portal must not become an arbitrary database for every field.

### 8.3. Catalog quality

Measure owner verification, stale metadata, orphaned services, duplicate records, dependency completeness, and link freshness. A catalog packed with entries pointing to wrong owners worsens incident routing.

### 8.4. Catalog actions

May offer registration, ownership transfer, dependency updates, lifecycle transitions, and deprecation workflows. Actions changing authority require approvals, audit, and validation.

## 9. Capability 2: templates and golden paths

The portal can display templates and prompt for inputs. Golden paths must be versioned, tested, operated, and improved like products.

### 9.1. Template capabilities

- Supported runtimes/base images.
- Repository structures.
- Build/test pipelines.
- Deployment manifests.
- Health checks.
- Resource requests/limits.
- Workload identities.
- Observability defaults.
- Ownership metadata.
- Security controls.
- Upgrade/migration paths.

### 9.2. Golden path lifecycle

A golden path needs an owner, version, support matrix, release notes, compatibility policy, deprecation, and migration. Templates created once and abandoned quickly grow obsolete.

### 9.3. Opinionated defaults

Defaults reduce decision fatigue and enforce safe patterns. They must be explained, inspectable, and offer controlled extension points.

### 9.4. The portal is not the template engine

A portal can integrate a template engine, yet logic generating repositories, validating schemas, creating resources, and maintaining generated artifacts must live in an independently testable capability.

## 10. Capability 3: self-service APIs and workflow orchestration

The self-service API is the execution contract of the IDP. The portal is merely one client among many.

### 10.1. API requirements

- Authentication and authorization.
- Verified tenant/team context.
- Input schemas and validation.
- Idempotency.
- Async operation model.
- Stable error codes.
- Rate limits and quotas.
- Audit/correlation IDs.
- Versioning and compatibility.
- Cancellation/retry semantics.

### 10.2. Durable workflows

Long-running workflows require persistent state, retry policies, timeouts, compensation, and operator recovery. Never rely on a browser session or a long-lived HTTP request.

### 10.3. Portal and CLI share the same contract

If the portal embeds its own business logic while the CLI calls a different API, the two experiences drift. Use shared backend APIs and capability services.

### 10.4. Manual approvals

Privileged actions may include human approvals. Workflows must display owner, reason, queue state, expected next action, and audit. Approvals should not be blind tickets uncorrelated with operations.

## 11. Capability 4: provisioning and resource lifecycle

True provisioning needs provider integrations, desired/observed state, quotas, ownership, and cleanup.

### 11.1. Provisioning capabilities

- Account/project/subscription setup.
- Networks, namespaces, and compute.
- Databases, queues, caches, storage.
- DNS/certificates.
- Secret references and workload identity.
- Quotas, tags, cost allocation.
- Backups/retention/lifecycle.
- Deprovisioning and orphan cleanup.

### 11.2. IaC and provider adapters

Terraform/OpenTofu, Crossplane, cloud APIs, or Kubernetes operators can supply execution. The IDP must define source of truth, state ownership, plan reviews, drift detection, and rollbacks.

### 11.3. Safety boundaries

The portal must not create privileged resources simply because a user sees a button. The backend must verify tenant, owner, allowed profiles, policies, quotas, and approvals before triggering side effects.

### 11.4. Resource lifecycle

Create, update, scale, rotate, backup, restore, transfer, and delete are distinct operations. Each requires authorization, audit, state transitions, and recovery.

### 11.5. Cost control

Display cost estimates or budget context when reliable data exists. Enforce quotas and TTLs in the backend. Portal views do not replace billing authority.

## 12. Capability 5: identity, secrets, and policy guardrails

A portal cannot replace identity providers or policy enforcement merely through forms and role-based navigation.

### 12.1. Identity

Human identities, team memberships, and workload identities must be verified from authoritative sources. Backends/providers must check permissions on target resources; never trust frontend-supplied tenant IDs.

### 12.2. Secrets

Use a secrets manager/workload identity, rotation, and scoped access. Do not let portals store long-lived tokens or render secret values in browsers/logs.

### 12.3. Policy

Policies can check naming, ownership, regions, data classification, image provenance, network exposure, resource limits, and approvals. The policy engine must enforce at server/provider boundaries.

### 12.4. Policy outcomes

Distinguish PASS, DENY, WARN, EXCEPTION, and UNKNOWN. The portal explains outcomes and next actions; the backend stores policy versions, evidence, and audits.

### 12.5. Exceptions

Exceptions require scope, reason, approver, compensating controls, expiry, and a remediation owner. The portal can provide a request UI, yet the governance workflow must exist behind it.

## 13. Capability 6: CI/CD and release orchestration

The portal can trigger or monitor releases, yet builds and deployments must rely on reliable execution systems.

### 13.1. CI capabilities

- Builds/tests.
- Static analysis and dependency scanning.
- Artifact creation.
- SBOM/provenance/signing.
- Cache/runner management.
- Pipeline versioning.
- Failure/retry diagnostics.

### 13.2. CD capabilities

- Environment promotions.
- Approval gates.
- Progressive delivery/canary.
- Health verification.
- Rollbacks/roll-forwards.
- Deployment history.
- Change/audit records.

### 13.3. Portal integration

The portal can display pipeline timelines, approvals, artifact digests, deployment revisions, and deep links. Status must come from CI/CD sources with freshness and correlation.

### 13.4. Do not confuse triggering with release capability

A trigger-pipeline button only dispatches a request. A mature release capability requires artifact provenance, authorization, deployment strategies, runtime verification, and recovery.

## 14. Capability 7: runtime, observability, and operations

An IDP must help operate services after creation, not stop at provisioning.

### 14.1. Runtime capabilities

- Supported runtime profiles.
- Isolation/tenancy.
- Capacity/quotas.
- Scheduling/autoscaling.
- Networking/service discovery.
- Upgrade/patch lifecycles.
- Backups/restores.
- Runtime security.

### 14.2. Observability capabilities

- Logs, metrics, traces.
- Service health and SLOs.
- Dashboards/alerts.
- Dependency visibility.
- Deployment annotations.
- Incident context.
- Retention and access controls.

### 14.3. Operations capabilities

- On-call ownership.
- Runbooks.
- Incident response.
- Capacity management.
- Change/release management.
- Disaster recovery.
- Platform SLOs and error budgets.

### 14.4. Portal view

The portal can aggregate health, SLOs, costs, incidents, and runbook links. However, alert routing, telemetry collection, incident command, and recovery require execution systems and owners.

## 15. Capability 8: lifecycle, cost, and governance

An IDP does not merely create services; it must support services across their full lifecycle.

### 15.1. Lifecycle

- Creation/registration.
- Active operation.
- Ownership transfer.
- Upgrades/migrations.
- Decommissioning.
- Archival/retention.
- Audit/history.

### 15.2. Cost governance

- Resource attribution.
- Cost visibility/showback.
- Budgets/quotas.
- Idle/orphan detection.
- Rightsizing guidance.
- Cleanup approvals and evidence.

### 15.3. Governance

- Required metadata.
- Ownership reviews.
- Policy compliance.
- Exception expiry.
- Data classification.
- Audit retention.
- Approved capability catalog.

### 15.4. Portal contribution

The portal helps developers view status, receive reminders, request changes, and understand policies. Governance rules, approvals, enforcement, and audits require backend authority.

## 16. Reference architecture: portal and capability stack

The architecture must make clear that the portal is a client of the control plane, while underlying capabilities can be implemented by multiple specialized services and tools.

~~~mermaid
flowchart TD
    Dev["Developer / Team lead / Operator"] --> UX["Developer portal / CLI / API clients"]
    UX --> Gateway["IDP API gateway"]
    Gateway --> Auth["Identity and authorization"]
    Auth --> Catalog["Catalog and ownership"]
    Auth --> Policy["Policy and quota"]
    Gateway --> Workflow["Durable workflow orchestration"]
    Workflow --> Templates["Template and golden-path service"]
    Workflow --> Provision["Provisioning and IaC adapters"]
    Workflow --> CI["CI/CD integration"]
    Workflow --> Secrets["Secrets and workload identity"]
    Provision --> Runtime["Cloud / Kubernetes / runtime"]
    CI --> Artifact["Artifact registry and provenance"]
    CI --> Deploy["GitOps / deployment platform"]
    Deploy --> Runtime
    Runtime --> Observe["Observability and SLO"]
    Catalog --> View["Journey status and service view"]
    Policy --> View
    Workflow --> View
    Observe --> View
    View --> Audit["Audit, cost and lifecycle reporting"]
~~~

### 16.1. The portal must never be the sole security boundary

The frontend can hide actions when users lack permissions, yet the backend must authorize every request. The API gateway, workflow workers, and provider adapters must verify principal, tenant, target, and action.

### 16.2. Capability services must work independently of the portal

Developers can invoke self-service APIs via CLI or automation. Capabilities must not require a browser session to function. This allows swapping the portal without rewriting business logic.

### 16.3. Operation store and audit

Workflows need durable operation state, correlation IDs, actors, target resources, timestamps, policy decisions, and provider references. The portal displays timelines from this source without being the sole authority.

### 16.4. Integration boundaries

Each adapter needs an API contract, auth scope, error mapping, retries/rate limits, observability, and an owner. When swapping vendors, capability contracts remain stable if semantics stay compatible.

### 16.5. Data ownership

Catalog projections can aggregate data, yet sources of truth remain with the respective directory, Git provider, CI, runtime, billing, or security systems. Record source and freshness for every projection.

## 17. Evaluating portals: criteria beyond the interface

Selecting a portal should not be driven primarily by screenshots, themes, or plugin counts. Evaluate against developer journeys and integration with existing capabilities.

### 17.1. Developer experience

- Task-oriented search and discovery.
- Catalog usability and ownership navigation.
- Accessible, responsive UI.
- Forms and validation.
- Contextual documentation.
- Service views and deep links.
- Clear status/timelines.
- Persona-tailored customization without fragmenting UX.

### 17.2. Extensibility

- Plugin/extension model.
- API and event integration.
- Custom pages/components.
- Workflow form integration.
- Versioning and compatibility.
- Developer-friendly SDK/tooling.
- Test environments and previews.

### 17.3. Identity and security

- SSO/OIDC integration.
- Role/team mapping.
- Server-side authorization.
- Secret handling.
- Audit events.
- Tenant isolation.
- Permission delegation.
- Secure plugin execution model.

### 17.4. Data and catalog

- Schema extensibility.
- Stable entity identities.
- Ownership and dependency model.
- Source-of-truth integrations.
- Import/export.
- Search/indexing.
- Reconciliation and stale data handling.
- Lifecycle support.

### 17.5. Operations

- Availability/SLOs.
- Upgrades and rollbacks.
- Backups/restores.
- Scaling.
- Observability.
- Plugin failure isolation.
- Support model.
- Release cadence.
- Disaster recovery.

### 17.6. Ecosystem and portability

- Existing tool integrations.
- Supported API versions.
- Vendor lock-in.
- Metadata/configuration exportability.
- Self-hosted/managed deployment options.
- Community/vendor support.
- Roadmap transparency.

### 17.7. Total cost

Account for licenses/subscriptions, hosting, customization, integration engineering, plugin maintenance, upgrades, support, training, and migrations. A cheap portal requiring heavy custom plugins can have a higher TCO.

## 18. Portal evaluation: test by scenario, not just demos

Vendor demos rely on pre-staged happy paths. Supply real tasks and require running them through environments with realistic integrations.

### 18.1. Scenario-based evaluation

- A developer locates a service owner and runbook.
- A developer creates a service from a supported template.
- A request is rejected by policy.
- Provisioning takes time and the portal must display operation status.
- A provider returns a timeout after creating partial resources.
- Ownership transfer requires approval.
- A plugin/API dependency becomes unavailable.
- A service is deprecated and needs migration guidance.
- An operator looks up correlation IDs and audits.
- A developer uses the CLI instead of the portal and gets identical behavior.

### 18.2. Evaluation scorecard

| Dimension | Weight example | Evidence |
| --- | ---: | --- |
| Journey usability | 15% | Task completion and usability tests |
| Catalog/data model | 10% | Entity, ownership, dependency mapping |
| Extensibility/API | 15% | Building/testing a real integration |
| Identity/security | 15% | AuthZ, isolation, audit tests |
| Workflow integration | 15% | Async operations, retries, partial failures |
| Operations | 10% | SLOs, upgrades, backups, recovery |
| Portability | 5% | Export/import and contract ownership |
| TCO/support | 10% | 3-year costs and support evidence |
| **Total** | **100%** | Define weights per organization |

Weights are illustrative only. Mandatory security, compliance, and operational gates cannot be offset by high UX scores.

### 18.3. Bounded Proof of Concept

Choose one journey and one toolchain profile. Set clear timeframes, success criteria, data boundaries, and deliverables. The PoC must verify real integrations, not just themes and navigation.

### 18.4. Testing failure paths

Require demonstrations of:
- Permission denied.
- Invalid input.
- Rate limits.
- Timeouts.
- Partial provisioning.
- Retries/cancellations.
- Stale catalog data.
- Plugin/API outages.

### 18.5. Verifying exit strategy

Require proof that catalog metadata, workflow definitions, templates, configurations, and required audits can be exported. Do not assume all state transfers automatically to another system.

## 19. Capability gap assessment

After mapping current capabilities, identify gaps directly impacting journeys and separate UX gaps from execution gaps.

### 19.1. Capability statuses

Use categories such as:
- **Available and reliable:** has owner, contract, and SLO.
- **Available but manual:** capability exists yet requires operators.
- **Available but fragmented:** tools exist yet lack orchestration.
- **Partial:** supports only certain profiles/environments.
- **Missing:** capability does not exist.
- **Unowned/unknown:** lacks owner or evidence.

### 19.2. Gap record

Each gap requires:
- Affected journey.
- Persona.
- Current behavior.
- Desired outcome.
- Evidence and frequency.
- Risk/impact.
- Candidate solution.
- Dependencies.
- Owner.
- Effort/TCO.
- Success criteria.

### 19.3. Prioritizing gaps

Prioritize by:
- Severity of developer pain.
- Reach/frequency.
- Business value.
- Security/reliability risk.
- Reuse across journeys.
- Feasibility.
- Operational readiness.
- Measurement confidence.

### 19.4. Distinguishing symptoms from root causes

Developers failing to find resources may stem from poor portal search, missing catalog metadata, or stale ownership data. Picking a portal plugin only treats a symptom if source data remains wrong.

### 19.5. Do not build capabilities for a checklist

Capabilities should be funded only when backed by use cases, owners, and outcomes. You do not need every feature in a vendor IDP suite to claim platform value.

## 20. Build, buy, extend, or defer?

Each layer can have a different decision. You do not have to choose "buy everything" or "build everything."

| Decision | When appropriate | Example |
| --- | --- | --- |
| Buy portal | Need UI/search/catalog quickly, sufficient extensibility | Buy a portal product |
| Build portal | UX/workflows are differentiators and team can maintain | Custom portal |
| Extend existing portal | Current portal works well yet lacks integrations/views | Plugins/custom pages |
| Buy capability | Specialized capability with fitting managed product | Managed secrets/observability |
| Integrate existing tool | Current tool has suitable APIs/automation | CI/CD adapters |
| Build capability | No option meets core requirements | Custom workflows/provisioning |
| Defer | No current demand or dependencies unready | Advanced cost optimization |
| Retire duplicate | Duplicate, low-usage, ownerless capability | Legacy developer UI |

### 20.1. Buy the portal, build capabilities

A common approach: buy the UI/search/catalog shell to save interface development time, while investing in APIs, workflows, policies, and integrations tailored to the internal environment.

### 20.2. Keep using the existing portal

If the organization already has an internal portal, service catalog, or well-adopted engineering homepage, consider extending it. Replacing a portal purely for a new IDP roadmap can erode adoption and add migration work.

### 20.3. Build capabilities, not UI first

If the largest pain points are slow provisioning, inconsistent identity, or pipelines lacking rollbacks, prioritize backend capabilities. A CLI/API can prove outcomes before investing in a portal.

### 20.4. Defer when demand does not yet exist

No need to buy cost optimization or multi-region orchestration modules simply because a vendor offers them. Record the gap, triggers, and conditions to revisit.

### 20.5. Decisions can be mixed

You can buy a portal, retain an existing catalog, build workflow orchestration, use cloud providers for provisioning, integrate existing CI/CD, and buy managed observability. What matters are contracts and ownership.

## 21. Operating model: who owns the portal and capabilities?

An IDP needs an operating model so the portal and backend capabilities evolve coherently.

### 21.1. Product/journey owner

Accountable for:
- Developer outcomes.
- Journey definitions.
- Roadmap/priorities.
- Adoption metrics.
- Feedback loops.
- Cross-capability coordination.

### 21.2. Portal owner

Accountable for:
- UX/navigation/search.
- UI releases and accessibility.
- Plugin framework.
- Portal availability.
- Frontend telemetry.
- Compatibility and support.

### 21.3. Capability owners

Each capability has a distinct owner:
- Catalog/metadata.
- Templates/golden paths.
- Identity/policy.
- Workflows/APIs.
- Provisioning/runtime.
- CI/CD.
- Secrets.
- Observability.
- Cost/lifecycle.

### 21.4. Platform operations

Accountable for platform SLOs, on-call, incident response, capacity, backups/restores, release rings, security patching, and dependency management.

### 21.5. Security/governance

Defines mandatory controls, exception processes, audit requirements, data classification, and policy ownership. The portal UI must never act as the authority granting permissions.

### 21.6. Reference RACI

| Activity | Product/journey | Portal team | Capability owner | Security/platform ops |
| --- | --- | --- | --- | --- |
| Journey outcome | Accountable | Consulted | Responsible | Consulted |
| Portal UX | Consulted | Accountable/Responsible | Consulted | Consulted |
| API/workflow behavior | Accountable | Consulted | Responsible | Consulted |
| Authorization/policy | Consulted | Informed | Responsible | Accountable |
| Runtime reliability | Informed | Informed | Responsible | Accountable |
| Adoption measurement | Accountable | Responsible for UI events | Responsible for capability events | Consulted |
| Incident response | Informed | Responsible for portal issues | Responsible for capability issues | Accountable by incident role |

RACI must be tailored to the organization; crucially, avoid multiple owners each assuming someone else operates the capability.

## 22. Maturity roadmap from portal to IDP

A realistic roadmap tracks outcomes and capability readiness, not deployed page or plugin counts.

~~~mermaid
flowchart TD
    P0["Stage 0: Discover current tools and developer pain"] --> P1["Stage 1: Portal entry point and service catalog"]
    P1 --> P2["Stage 2: Verified ownership and service visibility"]
    P2 --> P3["Stage 3: Self-service APIs and durable workflows"]
    P3 --> P4["Stage 4: Provisioning, identity and policy guardrails"]
    P4 --> P5["Stage 5: CI/CD, runtime and operations integration"]
    P5 --> P6["Stage 6: Lifecycle, cost and continuous optimization"]
    P2 -.->|Capability gap| Back["Invest in backend capability"]
    Back --> P3
~~~

### 22.1. Stage 0: discovery

- Map journeys and pain.
- Inventory tools/capabilities.
- Establish sources of truth and owners.
- Measure baselines.
- Select the first use case.

### 22.2. Stage 1: entry point

- Portal/search/navigation.
- Catalog discovery.
- Documentation links.
- Basic service views.
- Basic SSO and authorization.

### 22.3. Stage 2: trusted visibility

- Owner verification.
- Repository/runtime links.
- Dependency graphs.
- Deployment and observability status.
- Freshness/provenance.

### 22.4. Stage 3: self-service

- API contracts.
- Durable workflows.
- Idempotency/retries.
- Operation status.
- Support and audit.
- One complete golden path.

### 22.5. Stage 4: guardrails

- Identity/workload credentials.
- Policy-as-code.
- Quotas and approvals.
- Provisioning automation.
- Secret integration.
- Resource lifecycles.

### 22.6. Stage 5: delivery and operations

- CI/CD integration.
- Artifact provenance.
- Progressive delivery.
- Runtime health.
- SLOs/alerts/runbooks.
- Recovery and incident response.

### 22.7. Stage 6: optimization

- Lifecycle automation.
- Cost attribution/showback.
- Drift/reconciliation.
- Fleet metrics.
- Golden path upgrades.
- Continuous developer feedback.

### 22.8. Do not treat stages as rigid maturity badges

An organization might have strong observability while provisioning remains manual. Report maturity per capability/journey rather than sticking a single label on the entire IDP.

## 23. Metrics: portal success vs IDP success

Measure both metric groups separately, then connect them to end-to-end outcomes.

### 23.1. Portal metrics

- Search success/zero-result rate.
- Time to find service owners/docs.
- Navigation/task completion.
- Portal availability and latency.
- Page/form error rates.
- Accessibility defects.
- Active users by eligible cohort.
- Deep-link success.

### 23.2. Capability metrics

- Self-service API success/errors.
- Provisioning lead time.
- Workflow completion.
- Manual intervention rate.
- Retries/partial failures.
- Policy evaluations/enforcement.
- Deployment health.
- Resource drift/cleanup.
- SLO and incident metrics.

### 23.3. Journey outcome metrics

- Time-to-first-usable-service.
- Time-to-first-deployment.
- Number of handoffs.
- First-time success.
- Repeat usage.
- Golden-path share.
- Developer satisfaction.
- Support tickets per successful journey.

### 23.4. Guardrails

- Cross-tenant access.
- Secret exposure.
- Unowned resources.
- Policy bypasses.
- Change failure rate.
- Platform SLO impact.
- Cost per successful journey.
- On-call/support load.

### 23.5. Do not use portal MAU as a proxy for IDP adoption

A user can open the portal without finishing any work. A developer can use the CLI/API directly and still receive value. Measure eligible users, completed journeys, repeat usage, and outcomes.

### 23.6. Metrics must have denominators

For instance, completion rates must define the eligible cohort, started journeys, and time window. Do not pad denominators with users who have no need, nor exclude failed journeys from reports.

## 24. Case study: buying a portal while IDP capabilities remain incomplete

### 24.1. Context

Northstar Retail bought a developer portal to improve developer experience. The portal provided:
- Search and service catalog UI.
- Template browsing.
- Plugin framework.
- Dashboard widgets.
- SSO integration.

After three months, 70% of developers logged into the portal weekly, yet most still filed tickets to create namespaces, configure CI, and request workload identities. Leadership asked why service creation lead times had not decreased after buying a portal.

### 24.2. Discovery

Journey analysis revealed:
- The catalog held many service records, yet owners were stale.
- Templates created repositories only, without provisioning runtimes.
- CI pipelines differed across teams.
- Namespace provisioning still went through tickets.
- Workload identities were issued manually.
- Policies existed only in documentation.
- The portal displayed "request submitted" without durable operation status.
- No end-to-end journey owner existed.

### 24.3. Capability gap map

| Capability | Current state | Priority |
| --- | --- | --- |
| Portal/search | Available | Improve task navigation |
| Catalog ownership | Partial/stale | Verify sources and owners |
| Templates | Repo-only | Extend golden paths |
| Self-service API | Partial | Stable contracts/idempotency |
| Workflow orchestration | Missing | Build durable workflows |
| Provisioning | Manual tickets | Integrate IaC/providers |
| Identity | Manual | Workload identity workflow |
| Policy | Documentation only | Enforce server-side |
| CI/CD | Fragmented | Shared pipeline integration |
| Operations | Partial | Status, SLOs, runbooks, support |

### 24.4. Decision

Keep the current portal and invest in underlying capabilities:
1. Verify catalog ownership.
2. Build a self-service API for one service profile.
3. Build durable workflows and operation status.
4. Integrate namespace provisioning via IaC.
5. Automate workload identity issuance per policy.
6. Integrate CI pipelines and deployment health.
7. Add audit, runbooks, and support owners.

### 24.5. Pilot

Select three backend teams and the staging environment. Definition of done: the service has a repo, owner, namespace, workload identity, CI/CD, and healthy deployment; developers locate endpoints/logs/runbooks.

### 24.6. Hypothetical results

Post-pilot:
- Median time-to-first-staging-deployment dropped from two days to four hours.
- Manual tickets dropped sharply.
- Portal logins barely changed, yet journey completion rose.
- Two primary defects were team mapping and quota handling.
- Zero cross-tenant incidents occurred.
- Operators could inspect operation state and audit trails.

These numbers are hypothetical to illustrate decision-making; actual results must come from baselines and cohort telemetry.

### 24.7. Lessons learned

- The portal solved discoverability, not provisioning.
- Capability gaps must be identified per journey.
- Keep an existing portal if UX and extensibility suffice.
- Investing in APIs, workflows, identity, and policy produces self-service outcomes.
- High portal usage does not prove IDP maturity.

## 25. Exercise: choose a portal or invest in capabilities?

**Context:** An organization has 80 development teams. It already has Git hosting, CI, Kubernetes, cloud IaC, a secrets manager, and observability. Developers report:
- Hard to find service owners.
- Creating a new service takes multiple days.
- Pipelines vary across teams.
- Access approvals lack clear status.
- Unclear whether services have adequate logs/metrics/runbooks.

A vendor proposes a portal with a catalog, templates, plugin marketplace, and dashboards. The platform team has budget for one major initiative next quarter.

### 25.1. Tasks

1. Map developer journeys and pain evidence.
2. Inventory existing capabilities/tools.
3. Separate portal gaps from backend capability gaps.
4. Build a capability matrix and maturity assessment.
5. Pick one initial journey with a clear outcome.
6. Evaluate the portal vendor by scenarios.
7. Evaluate integration/API/extensibility/security/operations.
8. Compare buy/build/extend/defer.
9. Identify capability owners and a product owner.
10. Draft a staged roadmap.
11. Define portal, capability, journey, and guardrail metrics.
12. Design a pilot and success criteria.
13. Present TCO, risks, and exit strategy.

### 25.2. Suggested solution direction

- Difficulty finding owners may be a catalog/data quality gap, not purely a portal search gap.
- Slow service creation may be a provisioning/workflow gap.
- Divergent pipelines indicate a golden-path/CI integration gap.
- Unclear approval status indicates a workflow orchestration gap.
- Missing telemetry/runbooks indicate an operations/observability capability gap.
- Buying a portal may make sense to speed up UI delivery, yet must include a plan to fund backend capabilities.
- A CLI/API journey can validate value before expanding the portal.

## 26. Game day: portal shows success while capability fails

### 26.1. Hypothesis

"The portal displays a journey as complete only when backend capabilities and runtime evidence satisfy the definition of done; the UI never fabricates false success when an underlying dependency fails."

### 26.2. Preparation

- Staging portal and test tenant.
- Service creation workflow.
- Operation store and provider integration.
- Runtime health checks.
- Audit/correlation IDs.
- A dependency capable of injecting timeouts or partial failures.
- Stop conditions if production side effects occur.

### 26.3. Steps

1. Developer starts the service creation journey through the portal.
2. Let repository creation succeed.
3. Inject a failure during namespace provisioning.
4. Verify the API returns an appropriate operation state.
5. Verify the portal displays partial/pending/failed rather than success.
6. Retry with the same idempotency key.
7. Confirm no duplicate repository or catalog record is created.
8. Recover the provider and resume the workflow.
9. Wait for healthy deployment and available telemetry.
10. Verify the portal marks complete only after reaching definition of done.
11. Open deep links to source systems.
12. Look up audit/correlation IDs and support owners.
13. Reconcile portal status against provider/runtime state.
14. Collect feedback and update runbooks.

### 26.4. Passing criteria

| What to prove | Evidence |
| --- | --- |
| UI/backend separation | Portal does not make authorization decisions itself |
| State accuracy | Status matches operation/provider/runtime |
| Idempotency | Retries create no duplicates |
| Policy | Requests are authorized/enforced in the backend |
| Observability | Correlation spans the journey |
| Recovery | Partial failures have next actions |
| Ownership | Capability and support owners are clear |
| Developer experience | Clear errors with deep links |
| Audit | Actor, action, and outcome are logged |
| Outcome | Completion only when the service is usable |

## 27. Anti-patterns when selecting portals and capabilities

### 27.1. Buying a portal and declaring an IDP complete

An interface does not provision or operate services by itself. **Map capabilities and outcomes before claiming maturity.**

### 27.2. Evaluating portals by screenshots

Polished demos do not prove integration/recovery. **Run real scenarios and failure paths.**

### 27.3. Building a portal before knowing developer pain

Easy to build navigation for unnecessary processes. **Discover journeys first.**

### 27.4. Embedding business logic in the frontend

CLI/API and portal diverge in behavior. **Place capabilities inside backend contracts.**

### 27.5. Letting the portal become the source of truth for all data

Creates dual-writes and stale state. **Establish per-field authority by system.**

### 27.6. Many plugins without owners

Raises maintenance and security risk. **Every integration needs an owner, version, and SLO.**

### 27.7. Measuring portal logins instead of task completion

Confuses activity with value. **Measure completed/repeated journeys and outcomes.**

### 27.8. Building every capability simultaneously

Scope becomes bloated without early proof of value. **Pick a thin vertical slice.**

### 27.9. Neglecting operations

Demos work while nobody handles outages. **Establish runbooks, on-call, and recovery before rollout.**

### 27.10. Buying suites by feature checklists

Risks paying for capabilities overlapping the existing toolchain. **Evaluate fit, integration, and TCO.**

### 27.11. Lacking an exit strategy

Custom portals/plugins create new lock-in. **Require exports, contracts, and decommission plans.**

### 27.12. Treating maturity as a single number

One mature layer does not make an end-to-end journey complete. **Measure by capability and outcome.**

## 28. Checklist before deciding to invest in a portal

1. Are developer pain points and target journeys defined?
2. Does a portal solve discoverability/navigation/context gaps?
3. Can an existing portal/catalog be extended?
4. Do developers need a UI or do CLI/APIs suffice?
5. Do backend capabilities required for the journey already exist?
6. Are sources of truth and ownership clear?
7. Does the portal have API/plugin extensibility?
8. Are server-side authorization and tenant isolation present?
9. Do catalog schemas and data provenance fit?
10. Do workflows have durable operation state?
11. Does the portal display async status and partial failures?
12. Do integrations have owners and contracts?
13. Are accessibility/search/navigation tested?
14. Are upgrades/backups/restores/DR in place?
15. Is plugin failure isolation present?
16. Are support/SLOs/vendor roadmaps clear?
17. Does TCO cover customization and maintenance?
18. Are data/config exports and exit strategies in place?
19. Does the PoC include real tasks and failure scenarios?
20. Are success criteria tied to journey outcomes?

## 29. Checklist before declaring an IDP capability complete

1. Does the capability have clear users/jobs and outcomes?
2. Is there an API/contract independent of the portal?
3. Are authentication/authorization enforced in the backend?
4. Is tenant/owner context verified?
5. Are policies and quotas enforced?
6. Do operations have idempotency and durable state?
7. Do retries/timeouts/cancellations/compensation exist?
8. Are provider state and desired state distinguished?
9. Do audit/correlation IDs exist?
10. Are secrets/workload identities secure?
11. Is CI/CD/artifact provenance verified?
12. Do runtime health and observability exist?
13. Do SLOs, alerts, and runbooks exist?
14. Are capability owner/on-call assigned?
15. Do documentation/examples exist?
16. Do support/escalation paths exist?
17. Do lifecycle/cleanup/decommissioning exist?
18. Do metrics and feedback loops exist?
19. Are failure paths tested?
20. Can developers complete the journey end-to-end?

## 30. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, choosing a portal and building out an IDP are related yet distinct decisions. A portal delivers the entry point, discovery, navigation, contextual views, and guided interactions. An IDP requires underlying execution capabilities: an authoritative catalog, maintained templates/golden paths, self-service APIs, durable workflows, provisioning, identity, policy guardrails, CI/CD, runtime, observability, lifecycle, and operations.

Start from developer journeys and a capability map. Separate pain points belonging to portal UX from those belonging to data/ownership, APIs/workflows, provisioning, security, or operations. Evaluate portals through real tasks, integrations, failure paths, extensibility, security, SLOs, TCO, and exit strategies. You may buy a portal and build capabilities, extend an existing portal, start with CLI/APIs, or defer the portal when the backend is the bottleneck. No single choice fits every organization; choices must rest on evidence and ownership.

A mature IDP is not measured by plugin counts, screen counts, or logins. It is measured by developers completing work safely, quickly, and repeatably; resources having owners; policies being enforced; services having telemetry/runbooks; workflows having recovery; and the platform having operators and room to improve. A portal can make the experience seamless, while the capability stack ensures the self-service promise is fulfilled.
