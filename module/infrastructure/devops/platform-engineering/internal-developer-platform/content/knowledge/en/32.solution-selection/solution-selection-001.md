# Building Selection Criteria from User Journeys and Integration Requirements

## 1. Start from the job developers need to get done

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through standard pathways (*golden paths*). An IDP may include a service catalog, software templates, a self-service API, workflow orchestration, policy guardrails, integrations, and operational capabilities. When selecting or building a solution, the first question is not which tool has the most features, but **what job developers are trying to complete, where they are getting stuck, and what systems need to be connected to complete that job**.

For example, a developer wants to create a new service. The current journey might involve requesting a repository, finding a template, requesting a namespace, creating a database, requesting a secret, configuring a pipeline, registering DNS, adding a dashboard, requesting production access, and waiting on multiple teams to handle them. Each step has a different portal, form, and owner. An IDP can connect these steps into a guided flow with clear status and consistent policy.

If selection is based only on a feature checklist such as "has catalog, has template, has Kubernetes integration", the organization might choose a product with many checkboxes yet still fail to complete the developer's journey. The catalog may not reflect real owners; templates may not integrate with the permission system; pipelines may not receive workload identity; the self-service API may create resources without registering observability or support ownership.

Therefore, selection criteria should start from **user journeys, outcomes, and integration requirements**, and then translate into capabilities, quality attributes, constraints, and verifiable evidence.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify personas, jobs-to-be-done, and the developer journey that needs improvement.
2. Collect pain points, baselines, and measurable outcomes.
3. Translate journeys into functional requirements and quality attributes.
4. Map integrations across source control, CI/CD, cloud, Kubernetes, IAM, secrets, observability, and ITSM.
5. Distinguish mandatory conditions, scored criteria, and assumptions that need verification.
6. Build a scoring model with weights, disqualifying thresholds, and evidence sources.
7. Compare build, buy, adopt, and compose across TCO, risk, capability, and operating model.
8. Design a PoC based on a real journey and write an auditable decision record.

## 2. Why select based on user journeys

An IDP is an internal product. Its value is demonstrated when developers complete their work faster, wait less, and need to understand fewer internal details of each underlying infrastructure platform. If selection is designed solely from the platform team's perspective, the solution may optimize for governance while adding extra steps for users.

### 2.1. A feature checklist does not describe outcomes

Two solutions may both have a "service catalog", yet one solution may:

- Only store metadata and link to other systems.
- Include ownership, dependencies, lifecycle, scorecards, and integrated actions.
- Sync from repositories and cloud resources.
- Support self-service workflows in the context of a service.

Having the same feature name does not mean having the same capability or experience. Criteria must ask **what a developer can do, in how much time, in how many steps, and whether they have to leave the journey**.

### 2.2. Journeys clarify handoff points across multiple systems

A service creation journey typically goes through:

1. Discovering templates and engineering standards.
2. Initializing the repository and service metadata.
3. Provisioning runtime, database, queue, or storage.
4. Creating identity and secret bindings.
5. Creating pipelines, building, and deploying.
6. Setting up observability, alerts, and ownership.
7. Requesting promotion/production access per policy.
8. Operating, modifying, scaling, and decommissioning.

Each step has one or more owning systems. The journey helps reveal where integration is needed, what data must be exchanged, and who is the source of truth.

### 2.3. A good solution does not have to do everything itself

An IDP can orchestrate existing specialized tools instead of replacing all of them. For example:

- Source control continues to manage repositories and reviews.
- CI/CD continues to build/test/deploy.
- Cloud providers continue to manage resources.
- Secret managers continue to store credentials.
- Identity providers continue to authenticate users/workloads.
- Observability platforms continue to store metrics/logs/traces.

The IDP provides a unified experience and policy layer that invokes the APIs/automation of these systems. Selection criteria must evaluate integration and orchestration capabilities, not just replacement capabilities.

## 3. Defining the scope of the selection decision

Before scoring, it must be made clear what the organization is selecting. "Choosing an IDP" can have many different scopes.

### 3.1. Types of decisions

| Scope | Question to answer |
| --- | --- |
| **Platform product** | Buy/adopt a developer portal or build an experience layer in-house? |
| **Catalog** | Which catalog to choose, or use the existing catalog and extend it? |
| **Template/scaffolding** | Which template engine to use and how to manage versions? |
| **Workflow/orchestration** | Use a workflow engine, GitOps, or a self-service API? |
| **Provisioning** | Use Terraform/OpenTofu, Crossplane, cloud APIs, or a platform-specific controller? |
| **Policy** | How are policy-as-code, admission controls, approval workflows, and exception management handled? |
| **Integration layer** | Connector framework, event bus, API gateway, or custom adapters? |
| **Operating model** | Which team owns the platform, connectors, golden paths, and support? |

### 3.2. Defining in-scope and out-of-scope

For example, a decision might only select a developer portal and catalog, while CI/CD, cloud provisioning, and the secret manager are already standardized. If not stated explicitly, vendors may score based on out-of-scope features, or the PoC may expand into replacing the entire toolchain.

Explicitly document:

- Capabilities to be selected.
- What roles existing systems will retain.
- Which integrations are mandatory.
- Which parts will be developed internally by the organization.
- Which environments/teams are included in the pilot.
- Organizational changes or migrations that are out of scope.

### 3.3. Distinguishing strategic decisions from technical decisions

A strategic decision may choose between adopting a managed platform, building an internal product, or composing multiple components. Subsequent technical decisions then select the API model, plugins, database, workflow engine, deployment pattern, and integration adapters. Technical details should not be locked in before agreeing on outcomes and the operating model.

## 4. Identifying personas and jobs-to-be-done

An IDP serves multiple groups. Each group has different goals, permissions, and expectations. Selection criteria should reflect key personas without needing to build a separate portal for every individual.

### 4.1. Common personas

| Persona | Primary job | Common needs/pain points |
| --- | --- | --- |
| **Application developer** | Create, run, modify, and debug services | Doesn't know where to start; waits on resources/access; lacks guidance |
| **Tech lead/architect** | Choose patterns, review designs, and enforce engineering standards | Hard to know which services are compliant; hard to reuse good patterns |
| **Platform engineer** | Build and operate platform capabilities | Manual tickets, fragmented connectors, hard to manage drift |
| **SRE/operations** | Ensure reliability, capacity, and incident readiness | Missing owners, runbooks, telemetry, and lifecycle visibility |
| **Security/IAM** | Manage identity, policy, secrets, and audit | Inconsistent permissions, missing evidence and exception tracking |
| **Engineering manager** | Manage productivity, cost, and delivery risk | No metrics on journeys, adoption, and bottlenecks |
| **Service owner** | Accountable for a service in production | Hard to find dependencies, on-call contacts, and lifecycle status |

### 4.2. Writing a job-to-be-done

A job-to-be-done should describe context, motivation, and outcome, for example:

> When needing to create a new service for a product, a developer wants to initialize it from a supported template with a compliant repository, runtime, secret bindings, pipeline, and ownership, so they can deploy a first change without having to track down owners of each underlying platform system.

This job is better than a requirement like "need a portal with a template wizard", because it does not impose a specific interface or technology.

### 4.3. Writing jobs by user group

**Developer**

- Find a template matching the language/runtime.
- Create the service and environment.
- Provision dependencies per policy.
- Deploy and view status.
- Find troubleshooting guidance.

**Platform engineer**

- Create and version golden paths.
- Manage connectors, policies, and templates.
- Observe workflow failures.
- Release changes safely.

**Security/SRE**

- View owners, access, dependencies, and compliance evidence.
- Enforce guardrails.
- Handle exceptions and incidents.
- Revoke resources/identities upon decommission.

### 4.4. Avoiding generic personas

"Developer" is not a single persona. A team creating a new service, a team migrating a legacy app, and a team operating hundreds of workloads have different needs. It is necessary to distinguish novice/expert, greenfield/migration, stateless/stateful, cloud-native/legacy, and criticality levels.

## 5. Discovering the current journey

Journey mapping must be grounded in actual work. Interviews and workshops are useful, but should be cross-checked against tickets, pipeline logs, provisioning timestamps, support requests, and user observation.

### 5.1. Collecting evidence

- Interview developers, tech leads, platform engineers, SREs, and security.
- Observe a developer performing a task end-to-end.
- Review tickets/requests and approval wait times.
- Measure the time to create repositories/resources/pipelines.
- Analyze pipeline failures and manual retries.
- Count the number of system switches or context switches.
- Collect pain points by service type and environment.

Do not only ask "what features do you want?". Ask about the last time they completed the task, which step was slow, who they had to ask, what errors occurred, and what workarounds they used.

### 5.2. Sample journey map: creating a new service

| Stage | What the developer does | Systems/teams involved | Potential pain points |
| --- | --- | --- | --- |
| Discover | Find standards and templates | Wiki, portal, platform team | Don't know which templates are supported |
| Bootstrap | Create repo and metadata | Source control, catalog | Re-entering information multiple times |
| Provision | Request namespace/database/queue | Cloud, Kubernetes, ticketing | Waiting on multiple owners, lacking status |
| Secure | Request identity and secret | IAM, PKI, secret manager | Manual credentials, confusing scopes |
| Build | Create pipeline and test | CI/CD, registry | Inconsistent configuration across repos |
| Deploy | Push to environment | CD/GitOps, cloud | Don't know where failures occurred |
| Operate | Dashboards, alerts, ownership | Observability, on-call | Missing metadata and runbooks |
| Retire | Delete service/resources | Cloud, IAM, data owners | Credentials and resources left behind |

### 5.3. Measuring each stage

For each stage, record:

- Observable start/end events.
- Active time and waiting time.
- Number of system switches.
- Number of times data is re-entered.
- Manual interventions and approvals.
- Failure/retry rate.
- Owners and dependencies.
- Satisfaction level or perceived effort.

Separate active time from elapsed time. An operation that takes 10 minutes of work but waits 2 days for approval should be prioritized differently from a 2-hour operation that is fully automated.

### 5.4. Future journey

Design the target journey from outcomes:

1. The developer selects the service type and environment.
2. The IDP displays matching templates/policies.
3. The developer provides minimal input.
4. The IDP verifies identity and permissions.
5. The workflow invokes connectors to provision repository/resources/secrets.
6. The pipeline is configured and deployed.
7. The catalog updates owner/dependency/status.
8. The developer receives status, errors, and next actions.

Not everything has to be one click. A controlled approval can still sit inside a golden path if the user knows the reason, owner, and wait status.

## 6. Turning pain points into outcomes and measures

Selection criteria should be tied to a verifiable outcome. Without a baseline, a team may evaluate based on impressions or polished demos.

### 6.1. Outcome statements

Examples:

- Reduce elapsed time from service request to first deployment.
- Reduce the number of manual tickets required to create a standard service.
- Increase the percentage of services that have an owner, dashboard, and runbook right at provisioning.
- Reduce errors caused by inconsistent pipeline/identity configurations.
- Increase the rate of resources decommissioned together with their associated credentials.
- Reduce the time the platform team spends handling repetitive requests.

### 6.2. Metrics tied to the journey

| Outcome | Suggested metric | Interpretation |
| --- | --- | --- |
| Faster onboarding | Time to first successful deploy | Measured from request/creation to passing deployment |
| Fewer manual steps | Manual handoffs per service | Number of handoffs to other people/teams |
| Better self-service | Self-service completion rate | Share of workflows completed without manual out-of-policy tickets |
| Fewer errors | Provisioning failure/retry rate | Failures by stage and root cause |
| Better operations | Owner/observability coverage | Services with owner, dashboard, alert, and runbook |
| Better security | Policy compliance at creation | Share of resources meeting guardrails from the start |
| Better lifecycle | Decommission completeness | Dedicated credentials/resources revoked with evidence |
| Lower developer effort | Developer satisfaction/effort score | Task-specific perception, not just a general survey |

### 6.3. Defining metrics clearly

For each metric, document:

- Start and end events.
- Population and exclusions.
- Environment/service type.
- Data source and owner.
- Sampling/aggregation.
- Baseline, target, and review period.
- Factors that could skew the metric.

For example, **time_to_first_deploy** should not start from repository creation if some teams already had repositories beforehand. A consistent starting point must be defined, distinguishing the first successful deployment from the first attempted deployment.

### 6.4. Avoiding optimizing harmful metrics

If optimizing solely for provisioning speed, the platform might bypass security approvals or grant overly broad permissions. If optimizing solely for adoption, teams might be forced into an unsuitable golden path. Balance developer speed, reliability, security, operability, cost, and user autonomy.

## 7. Translating journeys into verifiable requirements

After understanding journeys and outcomes, translate each pain point into a requirement. Good requirements describe observable behavior or attributes; avoid describing implementation too early.

### 7.1. Functional requirements

Functional requirements describe the capabilities the solution must provide:

- Search and view services/templates by type, owner, maturity, and supported runtime.
- Initialize services from versioned, lifecycle-managed templates.
- Create repositories, metadata, and ownership.
- Provision infrastructure via API or IaC.
- Issue workload identity, secret bindings, and certificates per policy.
- Initialize CI/CD and deploy per environment.
- Display workflow state, redacted logs, and next actions.
- Manage approvals, exceptions, and policy decisions.
- Sync dependencies, resource status, and owners into the catalog.
- Support updates, scaling, rotation, decommissioning, and audit.

### 7.2. Quality attributes

Quality attributes describe how well the solution must perform:

| Attribute | Selection question |
| --- | --- |
| Usability | Can developers complete tasks without knowing internals? |
| Reliability | Do workflows have retry, recovery, and idempotency? |
| Availability | Do the portal/API/control plane meet operational targets? |
| Performance | Do search, catalog, and self-service actions have acceptable latency? |
| Security | Do identity, authorization, secrets, and audit meet the threat model? |
| Scalability | Can it serve the expected number of services, teams, workflows, and events? |
| Extensibility | Can templates/connectors be added without forking core? |
| Operability | Are there metrics, logs, traces, runbooks, and an upgrade path? |
| Portability | Does it reduce unnecessary lock-in to a single vendor/platform? |
| Accessibility | Are the UI and CLI/API usable by diverse user groups? |

### 7.3. Constraints and assumptions

Constraints are boundaries that must be obeyed, for example:

- Must run only within specific networks/regions.
- Must integrate with the existing identity provider.
- Must not pass plaintext secrets through the control plane.
- Must support Kubernetes and certain legacy deployments.
- Catalog/audit data must be stored in approved locations.

Assumptions are conditions assumed to hold that require verification—for example, that an internal system's API will remain stable, the IAM team can provide workload federation, or a vendor supports the current plugin version. Do not treat an assumption as a confirmed requirement.

### 7.4. Requirements with acceptance criteria

Example:

**Requirement:** Developers can create a web service from a supported template and deploy to staging without creating manual tickets for each underlying platform system.

**Acceptance criteria:**

- The developer is authenticated using organizational identity.
- The template creates a repository and a catalog entity with an owner.
- Provisioning invokes an approved API/IaC.
- Secrets are referenced via bindings and do not appear in outputs.
- The pipeline builds/tests/deploys successfully.
- The catalog displays status, owner, and links to logs/dashboards.
- Errors include a reason code, correlation ID, and remediation guidance.

### 7.5. Distinguishing requirements from solutions

| Requirement | Possible implementations |
| --- | --- |
| Developers find services and owners | Catalog, search index, metadata ingestion |
| Create services to standard | Template/scaffolder |
| Provision resources per policy | Terraform/OpenTofu, Crossplane, cloud API |
| Track workflows | Workflow engine, event model, status API |
| Access control | OIDC, RBAC/ABAC, policy engine |
| Observe services | Metrics/logs/traces integration |

Do not write a requirement as "must use product X" unless it is a pre-decided constraint.

## 8. Mapping integration requirements

An IDP rarely replaces the entire toolchain. Integration capability determines whether the platform can connect existing systems into a cohesive journey.

### 8.1. Overall integration map

~~~mermaid
flowchart LR
    D[Developer] --> P[IDP Portal / CLI / API]
    P --> C[Service Catalog]
    P --> W[Workflow Orchestrator]
    W --> SCM[Source Control]
    W --> CI[CI/CD]
    W --> IAC[Provisioning / IaC]
    IAC --> K8S[Kubernetes / Cloud]
    W --> IAM[Identity / IAM]
    W --> SM[Secret Manager / PKI]
    W --> POL[Policy Engine]
    C --> OBS[Observability]
    C --> ITSM[ITSM / Change]
    W --> AUD[Audit / Event Store]
    CI --> REG[Artifact Registry]
    CI --> K8S
~~~

This diagram is a conceptual model. In practice, systems may communicate directly via API, event bus, GitOps, or provider controllers. What matters is identifying the data owner, authentication, failure semantics, and reconciliation mechanism.

### 8.2. Source control integration

Evaluate:

- Creating repositories/projects and configuring branch protections.
- Creating webhooks/app installations with narrow scopes.
- Syncing catalog metadata from repositories.
- Supporting monorepo, multi-repo, forks, and template repositories.
- Managing deploy keys/tokens/OIDC trust.
- Receiving events from PRs, merges, branch deletions, and releases.
- Supporting audit and ownership transfer.

### 8.3. CI/CD and artifact integration

- Creating pipelines from templates or reusable workflows.
- Triggering builds/tests/deployments and tracking status.
- Passing workload identity or short-lived tokens.
- Managing artifact registry, provenance, and SBOM metadata.
- Supporting per-environment approvals/promotions.
- Collecting logs/metrics without exposing secrets.
- Handling cancellation, retry, timeout, and rerun.
- Syncing deployment state back to the catalog.

### 8.4. Cloud, Kubernetes, and provisioning

- Creating namespaces/projects/accounts/resources via API/IaC.
- Managing quotas, capacity, and region constraints.
- Supporting multiple clusters/cloud accounts if required.
- Drift detection and reconciliation.
- Dependency-ordered teardown.
- Managing state backends and provider credentials.
- Supporting workload identity and resource tagging.
- Displaying provisioning status and cost/owner metadata.

### 8.5. Identity, IAM, secrets, and PKI

- OIDC/SSO and group/team mapping.
- RBAC/ABAC and delegation.
- Workload identity federation.
- Secret references/bindings and runtime delivery.
- Certificate issuance/renewal/revocation.
- KMS/HSM key references and permissions.
- Audit events and least privilege.
- Rotation, decommissioning, and emergency revocation.

### 8.6. Observability, incident, and ITSM

- Automatically registering services with monitoring/logging/tracing.
- Attaching service/environment/owner labels.
- Creating dashboard, alert, and SLO templates.
- Linking runbooks, on-call, and incident management.
- Creating change/request records when required by policy.
- Syncing incident/deployment status.
- Avoiding logging credentials or sensitive data into telemetry.

### 8.7. Developer communication and documentation

- Displaying docs by template/version.
- Guiding next actions and troubleshooting.
- Notifications containing links to operations and owners.
- Chat/ticketing integration per policy.
- Never sending secrets or raw provider responses through notifications.

## 9. Evaluating integration quality, not just connector count

A product with many connectors may still integrate poorly if its connectors are read-only, lack lifecycle support, or fail to handle errors.

### 9.1. Evaluation dimensions

| Dimension | Question |
| --- | --- |
| Coverage | Does it connect required systems and real use cases? |
| Depth | Is it read-only or does it support create/update/rotate/revoke? |
| Authentication | OAuth/OIDC, workload identity, mTLS, or static tokens? |
| Authorization | Is access scoped by team/service/environment/resource? |
| Data model | Is the mapping of metadata, owner, status, and relationships clear? |
| Eventing | Do webhooks/events have retry, signature, ordering, and replay? |
| Failure handling | How are timeouts, rate limits, partial failures, and provider outages handled? |
| Reconciliation | Does it detect drift and reconcile against provider state? |
| Audit | Does it record actor, operation ID, correlation ID, and result? |
| Maintainability | Who updates the connector when APIs change? |

### 9.2. Integration contract

For each system, document:

- System of record and data owner.
- Objects/entities being synced.
- Read/write operations.
- API version and authentication.
- Authorization scopes.
- Rate limits, quotas, and pagination.
- Event/webhook semantics.
- Retry/idempotency behavior.
- Error mapping and support owner.
- Audit/observability requirements.

### 9.3. Source of truth and data ownership

Multiple systems should not write to the same field without clear rules. For instance, a service's owner might come from the catalog or source control CODEOWNERS; environment status might come from the deployment controller; cost owner might come from cloud tags. Define:

- Which system owns which field.
- Which systems are allowed to write.
- How conflicts are resolved.
- How stale metadata is detected.
- How resynchronization happens after an outage.

### 9.4. Eventual consistency and lifecycle

The catalog may update with a delay after a resource is provisioned or deployed. Criteria should specify freshness targets, event lag, reconciliation frequency, and how **ready**, **pending**, **stale**, or **unknown** states are displayed. Do not display ready when only the request has been accepted.

### 9.5. Connector lifecycle

A connector is also software that needs an owner and lifecycle:

- Versioning and compatibility.
- Credential rotation for the connector.
- API deprecation handling.
- Contract/integration tests.
- Rate limiting and circuit breakers.
- Observability and on-call.
- Security review and dependency updates.
- Rolling back/disabling a connector on failure.

## 10. Defining security and governance requirements

IDPs are typically granted permissions to create resources and credentials. If a platform holds broad permissions without enforcing context-aware authorization, it can become a shortcut to bypass existing controls.

### 10.1. Identity and access model

Selection criteria should examine:

- SSO/OIDC/SAML support aligned with organizational systems.
- User, group, team, and service identity mapping.
- RBAC/ABAC scoped by service, environment, action, and resource.
- Delegation and ownership transfer.
- Workload identity and short-lived credentials.
- Break-glass and dual approval.
- Access reviews and deprovisioning.

### 10.2. Policy-as-code and guardrails

- Policy versioning and testing.
- Evaluation prior to provisioning/deployment.
- Enforcement at the API/provider boundary.
- Exceptions with owner, reason, expiry, and audit.
- Policy decision traces with reason codes.
- Policy rollout by environment/cohort.
- Defined fail-open/fail-closed behavior.

### 10.3. Secret handling

- Secret values never appear in the catalog, logs, traces, or workflow history.
- Connectors use workload identity or scoped credentials.
- Secret delivery supports runtime and rotation.
- Output redaction and marker tests.
- KMS/HSM integration if required.
- Decommissioning/revocation with evidence.

### 10.4. Audit and compliance

- Who initiated the request and who approved it?
- Which policy was applied?
- Which provider actions ran?
- How did the operation succeed/fail?
- Which resource/credential versions changed?
- Can it be queried by service, owner, environment, and incident?
- How are audit retention and integrity protected?

### 10.5. Multi-tenancy and blast radius

Evaluate tenant/team isolation, namespace/account boundaries, data access, plugin permissions, and connector credentials. A bug in one plugin should not allow access to secrets or resources of all teams. Platform operator scope should also be bounded.

## 11. Operational and reliability requirements

An IDP can become a critical dependency for developer workflows. Evaluate how it behaves when underlying platform systems or the IDP itself experience failures.

### 11.1. Workflow reliability

- Idempotent operations.
- Durable workflow state.
- Retries with exponential backoff and jitter.
- Timeout/cancellation semantics.
- Partial failure and compensation.
- Reconciliation after provider outages.
- Queuing/backpressure and rate limiting.
- Correlation IDs across connectors.

### 11.2. Availability and degradation

Ask:

- If the portal is down, are the CLI/API still usable?
- If catalog search is down, can developers deploy existing services?
- If the workflow engine is down, how are in-flight operations recovered?
- If a cloud provider API is down, is state marked pending/unknown?
- If the secret manager is down, how do existing workloads continue running?
- Is there a controlled break-glass path?

An IDP should not make all runtime operations depend on continuous portal availability. Separate control plane actions from data plane/runtime behavior.

### 11.3. Operability

- Health/readiness and dependency checks.
- Metrics for workflow duration, failures, and queue age.
- Redacted and correlated logs/traces.
- Runbooks and on-call ownership.
- Backup/restore and disaster recovery.
- Upgrade/rollback strategy.
- Capacity planning and cost monitoring.

### 11.4. Scalability and performance

Evaluate:

- Number of developers/teams/services/environments.
- Catalog entities and event volume.
- Concurrent workflows and provisioning rate.
- Connector API quotas.
- Search latency and page load.
- Workflow queue throughput.
- Multi-region/tenant growth.

Do not use only current service counts; model growth and bursts, such as after an onboarding wave or migration.

### 11.5. Platform lifecycle

The solution must support versioning/migration for:

- Platform core and plugins.
- Templates and golden paths.
- Policy bundles.
- Connector/API integrations.
- Catalog schemas.
- Workflow definitions.

An outdated template may generate services that are no longer secure. Deprecation, migration guidance, and compatibility policies are required.

## 12. Categorizing criteria: mandatory, important, and optional

Do not put every wish into a single weighted scoring table where high scores can compensate for a security gap or missing mandatory integration. Separate **gates** from **scored criteria**.

### 12.1. Mandatory gates

A mandatory gate is a pass/fail condition. If not met, the option is disqualified or requires an approved remediation before proceeding. Examples:

- SSO/identity integration meets security baseline.
- Does not require storing plaintext secrets in the IDP control plane.
- Integrates with the source control and CI/CD systems in use.
- Capable of scoping permissions by service/environment.
- Audits privileged actions.
- Appropriate data residency/hosting.
- Way to export retained metadata and assets.
- Meets applicable legal/compliance constraints.

Gates must have acceptance tests or evidence. Avoid using the word "supports" without specifying to what extent.

### 12.2. Scored criteria

Scored criteria are factors that can be compared by degree of fulfillment:

- Effort reduction in the journey.
- Catalog and discovery quality.
- Template lifecycle and extensibility.
- Workflow UX and status visibility.
- Integration depth.
- Reliability/operability.
- Customization and developer autonomy.
- TCO and implementation speed.
- Migration and portability capabilities.

### 12.3. Desirable capabilities

Capabilities that may be useful in the future but are not required for the current decision:

- AI-assisted template selection.
- Advanced scorecards.
- Multi-region catalog federation.
- Custom analytics.
- Internal marketplace.

Place these on the roadmap or future options list; do not let them pull the selection away from priority journeys.

### 12.4. Documenting rationale for each gate

| Gate | Rationale | How to verify |
| --- | --- | --- |
| OIDC/SSO | Organizational identity integration | Login, group mapping, logout/session test |
| Scoped authorization | Prevent cross-team access | Negative test between two teams |
| Secret-safe workflow | Prevent credential leakage | Marker test on logs/output/history |
| API lifecycle | Provisioning/cleanup must actually execute | Create/update/revoke test |
| Audit | Trace privileged actions | Query by actor/operation/resource |
| Exportability | Prevent losing metadata when switching solutions | Sample export and import/read test |

## 13. Building criteria sets from journeys

A criterion should have a name, description, rationale, priority, measurement method, and evidence. This ensures reviewers share the same understanding.

### 13.1. Sample criterion card

~~~yaml
criterion:
  id: INT-04
  name: Provisioning integration depth
  journey_stage: provision
  user_outcome: developer can create approved resources without manual tickets
  requirement: platform invokes the approved provisioning API and tracks result
  priority: mandatory
  acceptance:
    - supports scoped workload identity
    - records operation and resource references
    - reconciles timeout and partial failure
  evidence:
    - live integration test
    - audit event
    - recovery demonstration
  owner: platform-engineering
~~~

This sample illustrates structure only. In real criteria sets, use language and thresholds appropriate to the organization.

### 13.2. Criteria must be verified through behavior

Instead of asking "does it have a workflow engine?", verify:

- Can it provision a resource via a real connector?
- Is a timeout after the provider already created the resource reconciled?
- Can an operation be cancelled and partially created resources handled?
- Can it display a reason code and owner for a blocked step?
- Can it retry without creating duplicate resources?

### 13.3. Avoid double-counting a capability

For example, usability may already be measured through task completion time and task success rate. If the same effect is put into "developer experience", "ease of use", and "workflow simplicity" with large weights, scoring will double-count it. Each criterion should measure a distinct aspect with a distinct description.

### 13.4. Distinguish coverage from depth

A solution with 20 read-only connectors is not necessarily better than a solution with 8 connectors that support create, update, revoke, and reconcile for core systems. Score coverage and depth separately against real journeys.

## 14. Building a weighted scoring model

After eliminating options that fail mandatory gates, weighted scoring can be used to compare the remaining ones. Scores help structure discussion; they do not replace judgment or evidence.

### 14.1. Selecting criterion categories

A reference set of categories:

| Category | Contents |
| --- | --- |
| Developer journey | Task completion, discoverability, status, docs, accessibility |
| Functional fit | Catalog, templates, workflows, lifecycle, scorecards |
| Integration | Coverage, depth, API/event model, identity, reconciliation |
| Security/governance | AuthN/AuthZ, secrets, policy, audit, isolation |
| Reliability/operations | Availability, workflow resilience, observability, DR |
| Extensibility | Plugin model, APIs, SDK, customization, upgrade compatibility |
| Economics | License, implementation, operations, migration, support |
| Strategic fit | Skills, roadmap, portability, vendor dependency |

### 14.2. Scoring scale

Example 1–5 scale:

| Score | Meaning |
| --- | --- |
| 1 | Does not meet or requires major custom work |
| 2 | Partially meets, with significant gaps/risks |
| 3 | Meets basic requirements with acceptable workarounds |
| 4 | Meets well, integration/operation demonstrated |
| 5 | Fully meets, with strong evidence and low operational burden |

N/A may be used when a criterion does not apply, but the reason and weight recalculation rule must be documented. Do not convert N/A into a score of 5.

### 14.3. Score calculation

With weight \(w_i\) and score \(s_i\) on a 1–5 scale:

\[
\text{Weighted Score}=\frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Weights can be expressed as percentages summing to 100. With mandatory gates in place, an option failing a gate cannot be rescued by its weighted score.

### 14.4. Weight example

| Category | Illustrative weight |
| --- | ---: |
| Developer journey | 25% |
| Integration | 20% |
| Security/governance | 15% |
| Reliability/operations | 15% |
| Functional fit | 10% |
| Extensibility | 5% |
| Economics | 5% |
| Strategic fit | 5% |
| **Total** | **100%** |

This is only an example. An organization with strict regulatory constraints might elevate security/governance and data residency into mandatory gates. An organization with a complex toolchain might increase the integration weight.

### 14.5. Illustrative comparison example

Suppose three options A, B, and C all pass mandatory gates:

| Category | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Developer journey | 25 | 4 | 3 | 5 |
| Integration | 20 | 4 | 5 | 3 |
| Security/governance | 15 | 4 | 4 | 3 |
| Reliability/operations | 15 | 4 | 3 | 4 |
| Functional fit | 10 | 4 | 5 | 4 |
| Extensibility | 5 | 3 | 4 | 5 |
| Economics | 5 | 4 | 3 | 4 |
| Strategic fit | 5 | 4 | 4 | 3 |

Total score results can help rank options, but reviewers still need to inspect which criteria create the differences and what evidence supports the scores. Do not use this illustrative table to claim any specific product is better.

### 14.6. Recording confidence alongside scores

A score of 4 based on a vendor demo has lower confidence than a score of 4 proven through integration tests and a reference deployment. Record confidence/evidence grade separately:

- **High:** independent test in a representative environment, with logs/evidence.
- **Medium:** limited PoC or verified reference.
- **Low:** slides, roadmap promises, or unverified claims.

## 15. Weights must reflect strategic priorities

Weights are not objective numbers that appear on their own. They express the organization's trade-offs. Representative stakeholders should be involved and rationales documented.

### 15.1. Deriving weights from pain points

1. Rank pain points by frequency and impact.
2. Estimate the number of personas/services affected.
3. Assess the risk if left unresolved.
4. Connect to strategic outcomes.
5. Translate into criterion categories and weights.
6. Test sensitivity when weights change.

### 15.2. Who participates in setting weights

- Developers representing different service types/teams.
- Platform engineering.
- SRE/operations.
- Security/IAM.
- Architecture.
- Engineering management/finance when TCO is critical.
- Procurement/legal when selecting a vendor.

Do not let vendors set weights or self-score the majority of criteria.

### 15.3. Sensitivity analysis

If simply changing the integration weight from 20% to 25% reverses the ranking, the decision is sensitive to this assumption. Do the following:

- Recalculate under several plausible weighting scenarios.
- Identify which criterion groups drive the shift.
- Increase evidence for sensitive criteria.
- Discuss trade-offs with the decision owner.

If results change dramatically when a criterion's score shifts by one level, that criterion needs a deeper PoC.

### 15.4. Do not let total scores mask critical gaps

Always accompany with:

- Mandatory gate results.
- Top strengths and gaps.
- High-risk assumptions.
- Cost/risk range.
- Confidence/evidence levels.
- Remediation effort.

A solution scoring 4.2 that requires a large custom security adapter may be less suitable than a 3.9 solution with standard integrations and simple operations.

## 16. Comparing build, buy, adopt, and compose

Not every choice is buying a complete product or writing everything from scratch. It is possible to adopt an existing platform, build certain differentiating capabilities, or compose specialized components.

### 16.1. Build

Appropriate when:

- Journeys or policies have specific requirements difficult to meet with existing products.
- The organization needs deep control over the data model, workflows, or UX.
- There is a product/platform engineering team capable of long-term ownership.
- The differentiating benefit outweighs maintenance costs.

Risks:

- Must build catalog, auth, workflows, connectors, audit, and upgrades in-house.
- Easy to end up with an internal portal only a few owners understand.
- Operational and security maintenance costs are underestimated.

### 16.2. Buy

Appropriate when:

- The product has suitable capabilities and required integrations.
- Speed of deployment is important.
- The vendor's support, roadmap, and security posture meet requirements.
- The organization accepts licensing and dependency.

Risks:

- Features/roadmap depend on the vendor.
- Customization may be limited.
- Licensing or pricing changes with scale.
- Export/migration can be difficult.

### 16.3. Adopt open-source or an existing platform

Appropriate when:

- A mature project satisfies most of the journey.
- The organization has capacity for operations, upgrades, and security patches.
- The ecosystem/plugins fit.
- The license and community/maintainer model are acceptable.

Risks:

- Must handle integration, upgrades, and support in-house.
- Community plugins vary in quality.
- Deep forks can raise upgrade costs.
- Community roadmaps do not guarantee internal SLAs.

### 16.4. Compose

Compose combines existing catalog, workflow engine, IaC, policy engine, identity, secrets, and observability into a unified experience layer.

Pros:

- Leverages existing investments and systems of record.
- Picks the right tool for each capability.
- Reduces big-bang replacement.

Risks:

- Multiple integration boundaries and owners.
- Data models/event semantics may be inconsistent.
- The platform team must maintain connectors and workflows.
- End-to-end experience may feel fragmented if orchestration is weak.

### 16.5. Build/buy/adopt/compose matrix

| Factor | Build | Buy | Adopt | Compose |
| --- | --- | --- | --- | --- |
| Time to initial value | Often long | Can be fast | Medium | Depends on integration |
| Customization | High | Within product limits | High within source limits | High per component |
| Internal ownership | Very high | Lower in core | High | High in integration layer |
| Vendor dependency | Lower, though other dependencies exist | High | Lower or maintainer-dependent | Distributed |
| Operational burden | High | Can be lower | High | High at integration |
| Upgrade responsibility | Internal | Shared per contract | Internal | Multiple components |
| Exit/migration | Internally controlled but must self-build | Check portability/export | Depends on data model | Depends on coupling |

There is no best default option. Choose based on capability gaps, journeys, integration complexity, operating model, and TCO.

## 17. Calculating Total Cost of Ownership

License fees or infrastructure costs do not reflect the full cost of an IDP. TCO must include implementation, integration, operations, migration, and the ongoing cost developers bear when the platform fails to resolve a journey.

### 17.1. Cost components

| Category | Examples |
| --- | --- |
| License/subscription | Per user, service, execution, environment, or feature |
| Infrastructure | Compute, storage, database, network, logging, and backup |
| Implementation | Setup, integration, migration, and customization |
| Platform team | Product management, engineering, SRE, security, and support |
| Connector maintenance | API changes, auth updates, tests, and incident handling |
| Training/change | Onboarding, docs, workshops, and adoption support |
| Vendor support | Premium support, consulting, and professional services |
| Exit/migration | Data export, replacement integration, and contract termination |
| Developer time | Remaining manual work, waiting, context switching, and workarounds |

### 17.2. Direct and hidden costs

A solution with a cheap license that requires many custom connectors can be more expensive than a managed option. A higher-priced platform that eliminates many repetitive tickets and cuts onboarding time may have a stronger business case. Both operational costs and developer effort must be estimated.

### 17.3. Simple TCO formula

\[
\text{TCO}_{year} =
\text{License}+\text{Infrastructure}+\text{Operations}+
\text{Integration}+\text{Support}+\text{Migration}
\]

For long-term comparison, calculate over a consistent horizon, e.g., 3 years, and include user/service growth, pricing tiers, inflation, and refresh cycles in assumptions.

### 17.4. Estimating benefits

You can estimate:

- Developer hours saved per service onboarding.
- Reduction in provisioning tickets.
- Reduction in platform engineer time spent on manual requests.
- Reduction in configuration error and rework rates.
- Reduction in time to find owner/dependencies during incidents.
- Reduction in idle resource costs from incomplete decommissioning.

Do not convert every minute saved into cash without reasonable assumptions. State ranges and confidence.

### 17.5. Cost per onboarded service

A reference metric:

\[
\text{Cost per onboarded service} =
\frac{\text{Platform cost in period}}{\text{Services successfully onboarded}}
\]

This metric must be paired with service complexity and quality. Onboarding many services quickly without owners, monitoring, or security guardrails is not a good outcome.

## 18. Risk, lock-in, and exitability

An IDP choice often ties into catalog schemas, templates, workflow definitions, plugins, and resource metadata. An exit strategy must be examined at selection time, not when a contract is about to expire.

### 18.1. Forms of lock-in

- **Data lock-in:** catalog metadata, workflow history, or scorecards in a proprietary format.
- **Workflow lock-in:** templates/workflows only run on one engine.
- **Integration lock-in:** connectors use proprietary APIs/SDKs.
- **Identity lock-in:** service identity or authorization depends on the vendor.
- **Operational lock-in:** only the vendor can debug or upgrade.
- **Commercial lock-in:** unpredictable pricing, renewal, or egress costs.

### 18.2. Portability criteria

- Export service catalog and relationships.
- Export template/source/workflow definitions.
- Versioned and documented APIs.
- Secret values are not locked inside the platform; the platform only stores references/bindings.
- Audit data is exportable per retention requirements.
- Resource ownership and provider IDs are preserved.
- Connectors or workflow engines can be swapped per capability.
- Migration path exists for user/group/permission mappings.

### 18.3. Not all lock-in needs to be avoided

Some degree of dependency is acceptable if it creates value and reduces burden. The goal is to know what you depend on, its replaceability, and the exit cost. Do not sacrifice experience just to achieve absolute portability.

### 18.4. Risk register

| Risk | Likelihood/impact | Mitigation | Owner |
| --- | --- | --- | --- |
| Unstable connector API | Medium/High | Contract tests, version pinning, adapter isolation | Integration owner |
| Vendor pricing scales steeply | Medium/High | Pricing scenarios, cap/exit clauses | Procurement |
| Plugin lacks security maintenance | Medium/High | Plugin review, allowlist, ownership | Platform security |
| Catalog data not portable | Low/High | Export tests and schema documentation | Platform product |
| Workflow outage blocks onboarding | Medium/High | Durable state, retry, manual fallback | Platform SRE |
| Customization causes upgrade drift | Medium/Medium | Extension points, avoid core forks | Platform engineering |

## 19. Designing a journey-based Proof of Concept

A PoC must prove key journeys end-to-end. A UI demo or a mocked connector is insufficient to verify integration and operations.

### 19.1. Selecting representative journeys

A pilot may include:

**Journey A — create a new web service**

- Developer selects a template.
- Creates repository and catalog entity.
- Provisions namespace/resources.
- Creates workload identity and secret binding.
- Creates pipeline, deploys to staging.
- Catalog displays owner, status, dashboard, and runbook.

**Journey B — modify and operate**

- Developer updates service metadata/template.
- Performs a new deployment.
- Views workflow status and errors.
- Verifies audit and policy.

**Journey C — decommission**

- Stops workload.
- Revokes dedicated identity/secrets.
- Deprovisions resources.
- Retains audit/tombstone.
- Verifies old credentials are no longer valid.

### 19.2. PoC must use real integrations at critical points

Mocks can be used for systems not yet permitted to connect, but they do not prove API authentication, permissions, rate limits, webhook semantics, or provider failure handling. Explicitly record what is mocked and what is real.

### 19.3. Designing test cases

| Test | Purpose | Evidence |
| --- | --- | --- |
| Happy path service creation | Verify end-to-end journey | Workflow trace and resource refs |
| Unauthorized request | Verify access boundary | Deny result and audit |
| Provider timeout | Verify retry/reconciliation | State history, no duplicates |
| Partial provision failure | Verify compensation | Resource inventory and cleanup |
| Secret marker | Verify secret-safe output | Scan of logs/history/artifacts |
| Catalog drift | Verify sync/reconcile | Before/after state |
| Decommission | Verify lifecycle closure | Revoke/provider state and tombstone |
| Template upgrade | Verify version/migration | Compatibility and migration result |

### 19.4. Testing usability with real developers

Assign tasks to representative users without click-by-click guidance. Observe:

- Can they find the right template?
- Do they understand fields/policies/approvals?
- Do they know where the operation stands?
- Can they troubleshoot errors or find the owner themselves?
- Do they have to leave the portal to complete the task?
- How do time, step count, and effort compare to baseline?

Record both task success and perceived effort. A vendor-led demo can hide real complexity.

### 19.5. PoC exit criteria

- All mandatory gates tested or have clear evidence.
- Priority journeys meet acceptance criteria.
- Critical integrations run through real auth/permissions.
- Failure/recovery cases tested.
- Security review has no unaccepted blockers.
- TCO/operating model estimated.
- Developer feedback collected.
- Gaps/remediations and assumptions documented.

## 20. Evaluating evidence and managing vendor claims

Every score must have a source. Distinguish proven capabilities from roadmap capabilities and marketing descriptions.

### 20.1. Evidence hierarchy

From strongest to weakest:

1. Independent test in a representative environment.
2. End-to-end PoC with real integrations and failure tests.
3. Verified reference customer matching the use case.
4. Official technical/API documentation and architecture review.
5. Scripted demo with limited scenarios.
6. Slides, brochures, or roadmap statements.

### 20.2. Vendor questionnaire

Ask specifically:

- Which APIs are used for each integration?
- Are connectors maintained by the vendor, partners, or customers?
- Does it support write operations, revocation, and reconciliation?
- How do authentication/authorization scopes work?
- What permissions do plugins have?
- What data is stored in the SaaS/control plane?
- How do audit export and retention work?
- What is the upgrade/deprecation policy?
- What is the SLA/support escalation?
- Is pricing per user, service, workflow, or connector?
- What are the exit/export formats and migration support?

### 20.3. Reference checks

Talk to reference customers about:

- Actual implementation timeline.
- Number of integrations that had to be customized.
- Monthly operational effort.
- Upgrade/incident history.
- Developer adoption and feedback.
- Pricing changes at scale.
- Capabilities that fell short of expectations.

Prioritize organizations with similar scale, toolchain, and governance.

### 20.4. Recording gaps and remediation

For each gap, record:

- Affected requirement.
- Severity.
- Required workaround/custom build.
- Effort, owner, and timeline.
- Post-remediation risk.
- Whether it impacts upgrades/vendor support.

Do not assign a score of 5 to a "customizable" feature without estimating cost and proving implementation feasibility.

## 21. Decision-making and governance

Solution selection is a cross-functional decision. It needs a decision owner, accountable reviewers, and a record stating trade-offs clearly. Decisions should not be made solely from a scorecard filled out by one team.

### 21.1. Roles in the decision process

| Role | Responsibility |
| --- | --- |
| Decision owner | Final accountability for choice and trade-offs |
| Platform product owner | Defines journeys, outcomes, and roadmap |
| Platform engineering | Evaluates architecture, integration, and operability |
| Developer representatives | Validates usability and real workflows |
| Security/IAM | Mandatory gates, identity, secrets, policy, and audit |
| SRE/operations | Reliability, support, DR, and incident model |
| Architecture | Fit with architecture principles and target state |
| Finance/procurement | TCO, commercial terms, and vendor risk |
| Legal/compliance | Contracts, data handling, and regulatory constraints |

### 21.2. Selection process

~~~mermaid
flowchart TD
    A[Define scope and decision owner] --> B[Research personas and current journeys]
    B --> C[Set outcomes and baseline]
    C --> D[Write requirements and integration map]
    D --> E[Define mandatory gates and weights]
    E --> F[Longlist and shortlist options]
    F --> G[PoC and evidence collection]
    G --> H[Score, sensitivity and TCO]
    H --> I[Risk and architecture review]
    I --> J[Decision record and approval]
    J --> K[Pilot, rollout and measure outcomes]
~~~

### 21.3. Longlist and shortlist

The longlist may include:

- Developer portal/platform products.
- Open-source portal/catalog.
- Existing internal portal extension.
- Workflow/provisioning platform.
- Composed architecture.

The shortlist should keep the number of options small enough for deep PoCs while remaining diverse enough to compare models. Do not include an option just to create an illusion of competition if it has already failed a mandatory gate.

### 21.4. Decision review

Before approval, present:

- Journeys and outcomes to improve.
- Mandatory gate results.
- Weighted scores and evidence confidence.
- TCO range and assumptions.
- Architecture/integration fit.
- Security, operational, and vendor risks.
- Gaps/remediation.
- Exit strategy.
- Pilot scope and success criteria.

### 21.5. Decision record

A decision record may include:

~~~yaml
decision:
  id: idp-solution-001
  title: Select an internal developer platform approach
  status: proposed
context:
  primary_journey: create-and-deploy-a-new-service
  target_users:
    - application-developers
    - platform-engineers
    - sre
  outcomes:
    - reduce_time_to_first_successful_deploy
    - reduce_manual_provisioning_handoffs
    - improve_owner_and_observability_coverage
scope:
  in_scope:
    - catalog
    - templates
    - self_service_workflows
    - core_integrations
  out_of_scope:
    - replacing_existing_ci_engine
mandatory_gates:
  - organization_sso
  - scoped_authorization
  - secret_safe_workflows
  - audit_export
  - required_integrations
selected_approach: compose_with_managed_portal
risks:
  - connector_maintenance
  - catalog_data_consistency
next_step: pilot
~~~

This is an illustrative template. An actual decision record needs owner, reviewers, date, alternatives considered, evidence references, TCO, risk acceptance, and approval.

## 22. Planning pilot and rollout

Selection does not end when signing a contract or deploying a portal. The solution must be verified in a real environment, outcomes measured, and adjustments made before scaling.

### 22.1. Selecting a pilot cohort

Select a representative group:

- One or two common service types.
- A developer team with varied experience levels.
- A platform engineer and SRE owner.
- A staging or sandbox environment.
- Real integration systems within a safe scope.

Avoid selecting only a team with deep platform expertise or an overly trivial service.

### 22.2. Success criteria

- Journey task completion meets targets.
- Time to first successful deploy improves over baseline.
- Manual handoffs decrease.
- Provisioning success and recovery meet thresholds.
- Security gates/audit pass.
- Catalog metadata and ownership are sufficiently accurate.
- Developer feedback reaches acceptable levels.
- The platform team can operate and support it.

### 22.3. Rollout stages

1. **Sandbox:** test integrations and guardrails.
2. **Pilot:** run real journeys with a small group.
3. **Early adopters:** expand service types and templates.
4. **General availability:** publish supported golden paths and support model.
5. **Optimization:** measure adoption, retire manual paths, and improve bottlenecks.

### 22.4. Migration and coexistence

Not every team migrates at once. Ensure:

- Existing services can continue using appropriate toolchains.
- There is an onboarding path for legacy services.
- The catalog syncs from existing sources.
- Forced migration solely to inflate adoption metrics is avoided.
- Manual paths slated for retirement have timelines and owners.
- A rollback plan exists if the platform does not yet meet reliability targets.

### 22.5. Feedback loop

Collect feedback from:

- Task observation and user interviews.
- Support tickets and search queries.
- Workflow failure reasons.
- Template adoption/version distribution.
- Time-to-outcome metrics.
- Developer satisfaction and effort scores.

Feed items into the backlog by impact and frequency, not just by the loudest requester.

## 23. Scenario A: selecting a solution for the new service creation journey

### 23.1. Context

An organization has multiple teams developing microservices on Kubernetes. Developers must create a repository, request a namespace, configure a pipeline, request secrets, and register dashboards across separate systems. Time from request to first deployment varies over multiple days.

### 23.2. Journey and outcomes

**Priority journey:** a developer creates a web service from a template and deploys to staging.

**Outcomes:**

- Reduce elapsed time to first deployment.
- Reduce repetitive provisioning tickets.
- Ensure owner, secret bindings, and observability exist right at creation.
- Increase ability to self-resolve workflow failures.

### 23.3. Mandatory gates

- Integration with SSO/organizational identity.
- Real source control and CI/CD.
- Provisioning via organization-approved IaC/API.
- Workload identity/secret references, no plaintext transmission.
- Audit for privileged operations.
- Catalog metadata includes owner and environment.

### 23.4. Scored criteria

| Criterion | Example weight | Verification method |
| --- | ---: | --- |
| Task completion | 20 | Developer executes journey independently |
| Integration depth | 20 | Provision, deploy, and status sync |
| Workflow resilience | 15 | Timeout, retry, partial failure |
| Catalog quality | 10 | Owner, dependency, lifecycle |
| Security/governance | 15 | Policy, secrets, audit |
| Extensibility | 10 | Adding templates/connectors |
| TCO/operability | 10 | Estimate and runbook review |

### 23.5. PoC

Have representative developers create a service. Use real repositories, Kubernetes sandbox, secret manager, and CI/CD. Test both happy path and provider timeout. Observe whether they understand status and handle errors. Measure baseline and post-pilot results.

### 23.6. Decision

Select an option that can orchestrate existing systems, reduce handoffs, and pass security gates. If a product has a polished catalog but cannot provision/track resources, explicitly document the integration gap and custom cost.

## 24. Scenario B: organization with multiple clouds and multiple CI/CDs

### 24.1. Context

An organization runs part of its workloads on cloud A, part on cloud B, self-managed Kubernetes, and some legacy applications. Teams use two different CI/CD engines. The goal is to unify discovery and self-service without replacing the entire toolchain at once.

### 24.2. Journeys to support

- Developers find services, owners, environments, and dependencies.
- Developers choose a golden path matching their runtime/cloud.
- The IDP creates metadata and invokes the corresponding provisioning adapter.
- The pipeline engine is selected per service/team policy.
- Identity and secrets are issued per trust boundary.
- The catalog syncs deployment/resource state.

### 24.3. Key integration criteria

- API/event abstraction does not lock into a single provider.
- Connectors have auth scopes per account/project/namespace.
- Consistent metadata mapping across clouds and CI systems.
- Retry/reconciliation across differing provider APIs.
- The catalog can display resources and owners uniformly.
- Templates can select pipelines/runtimes per policy.
- New providers can be added without forking platform core.

### 24.4. Risks

Premature abstraction can obscure provider differences and forfeit provider-specific capabilities. Custom connectors can raise support costs. Start with common journeys, keep provider-specific options controlled, and abstract only where it adds value.

## 25. Scenario C: extending the IDP to legacy services

### 25.1. Context

Some services run on VMs, on-premises databases, and self-managed pipelines. Teams cannot move to Kubernetes or cloud-native templates immediately.

### 25.2. Journey

- Register existing services into the catalog.
- Declare owner, runtime, environment, and dependencies.
- Link current pipelines/deployments.
- Integrate observability and runbooks.
- Create access/secret bindings per policy.
- Add lifecycle and decommission metadata.

### 25.3. Selection criteria

- Catalog ingestion from API/file/repository.
- Support for custom entities/schemas.
- Plugins/connectors to legacy systems.
- Does not force all services onto the same provisioning engine.
- Way to measure maturity/compliance without assuming all capabilities are automated.
- Migration roadmap and deprecation path.

### 25.4. Rollout approach

Start with discoverability, ownership, and operational metadata. Then automate high-value repetitive steps. Do not turn catalog registration into a massive manual data-entry project without owners or sync sources.

## 26. Common mistakes when building selection criteria

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Starting from a product list | Journeys and pain points are bent to fit tools | Start from tasks and outcomes |
| Interviewing only the platform team | Misses real developer effort | Observe representative users |
| Using a generic "developer" persona | Misses greenfield, legacy, and service criticality | Segment by job and context |
| Writing requirements by feature names | Checklist demo without proving behavior | Write acceptance criteria |
| Counting connectors | Ignores depth, auth, and failure handling | Evaluate integration contracts |
| Not defining source of truth | Catalog drift and ownership conflicts | Assign data owners per field |
| Weighted scores offsetting security gaps | Selecting an option that fails constraints | Use mandatory gates |
| Unjustified weights | Scores reflect personal opinions | Tie to impact/outcomes |
| Double-counting usability | One benefit gets multiplied across weights | Define non-overlapping criteria |
| Scoring from slides/demos | Low confidence treated as evidence | PoC and reference checks |
| Happy-path-only PoC | Unknown behavior during timeouts/outages | Test partial failure and recovery |
| Using mocks for mandatory integrations | Fails to prove real auth/permissions | Distinguish mock vs real integrations |
| Ignoring connector ownership | API changes break workflows | Assign owners, tests, and support |
| Counting license only | TCO is underestimated | Include integration, operations, and exit |
| Ignoring lock-in | Difficult to export/migrate upon change | Verify portability early |
| Forcing all services onto one golden path | Triggers workarounds and pushback | Allow supported paths by archetype |
| Measuring adoption only | High usage while journeys remain broken | Measure outcomes, success, and effort |
| Missing exit criteria | Pilot drags on without a decision | Define pass/fail and deadlines |
| Missing decision owner | Nobody is accountable for trade-offs | Assign a clear decision owner |
| Ignoring the operating model | Tool is bought with nobody to run it | Evaluate staffing/on-call/upgrades |

## 27. Worksheet: from journey to decision criteria

This worksheet can be used in a workshop to turn a specific journey into evaluable criteria.

### 27.1. Sample journey statement

~~~yaml
journey:
  name: create-and-deploy-a-service
  persona: application-developer
  trigger: a team needs a new web service
  desired_outcome: first successful staging deployment
  current_blockers:
    - manual_repository_request
    - separate_resource_approval
    - secret_setup_by_ticket
    - pipeline_configuration_repeated
  baseline:
    elapsed_time: measured_in_days
    manual_handoffs: to_be_measured
    failure_rate: to_be_measured
  target:
    elapsed_time: agreed_after_baseline
    self_service_completion: agreed_target
    policy_compliance: required
~~~

### 27.2. Sample requirement backlog

| ID | Journey stage | Requirement | Priority | Acceptance evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| J-01 | Discover | Find templates by runtime and maturity | Scored | Developer task test | Product |
| J-02 | Bootstrap | Create repo and catalog entity with owner | Mandatory | Live integration | Platform |
| J-03 | Provision | Provision resources via approved API/IaC | Mandatory | Provider audit | Platform |
| J-04 | Secure | Secret binding without exposing plaintext | Mandatory | Marker test | Security |
| J-05 | Deploy | Pipeline deploys staging and syncs status | Mandatory | End-to-end run | CI/CD owner |
| J-06 | Operate | Catalog links dashboard/runbook/on-call | Scored | Service review | SRE |
| J-07 | Retire | Revoke dedicated identity/resources with evidence | Scored/Mandatory | Decommission test | Platform |

### 27.3. Sample integration inventory

| System | System of record | Operations | Auth model | Failure/reconcile | Owner |
| --- | --- | --- | --- | --- | --- |
| Source control | Repository platform | Create/read/webhook | App/OIDC | Webhook replay | SCM owner |
| CI/CD | Pipeline platform | Create/trigger/status | Workload identity | Retry/status poll | CI owner |
| Cloud/IaC | Cloud provider/state backend | Provision/update/delete | Scoped role | State reconcile | Cloud platform |
| IAM | Identity provider | User/workload mapping | OIDC/federation | Token expiry | IAM owner |
| Secrets/PKI | Secret manager/CA | Bind/rotate/revoke | Workload identity | Version reconcile | Security platform |
| Observability | Telemetry platform | Register/link/query | Service identity | Metadata resync | SRE |

### 27.4. Sample scoring record

~~~yaml
score:
  option: option-a
  criterion: integration-depth
  weight: 20
  score_1_to_5: 4
  evidence_grade: medium
  evidence_refs:
    - poc-run-17
    - api-contract-review
  gaps:
    - external_partner_webhook_replay_not_tested
  remediation:
    owner: integration-team
    estimate: medium
  reviewer: platform-architecture
~~~

### 27.5. How to use the worksheet

1. Select a high-frequency, high-impact journey.
2. Identify persona, trigger, and desired outcome.
3. Measure baseline from real data.
4. List stages, pain points, and dependencies.
5. Write requirements and acceptance criteria.
6. Attach system of record, integration owner, and failure behavior.
7. Mark mandatory/scored/desirable.
8. Select weights and evidence plan.
9. Run a PoC with representative developers.
10. Document decision, gaps, and next steps.

## 28. Self-check questions

1. Why should IDP selection start from user journeys instead of a feature checklist?
2. How does a job-to-be-done differ from a UI requirement?
3. Why is it necessary to separate active time and waiting time?
4. How do you turn pain points into measurable outcomes?
5. How do functional requirements differ from quality attributes?
6. Why must you define a source of truth for catalog metadata?
7. How does integration coverage differ from integration depth?
8. Why do connectors need idempotency, reconciliation, and an owner?
9. How does a mandatory gate differ from a scored criterion?
10. Why must weighted scores not compensate for a failed security gate?
11. How do you choose weights and perform sensitivity analysis?
12. Why should confidence/evidence grade be separated from the score?
13. What trade-offs exist among build, buy, adopt, and compose?
14. What costs should TCO include beyond licensing?
15. What forms of lock-in exist and how do you verify portability?
16. What failure cases must a PoC test?
17. Why should real developers execute tasks themselves in usability tests?
18. When should a platform support legacy services?
19. Who should be the decision owner and which stakeholders need to participate?
20. What conditions allow transitioning from pilot to general availability?

## 29. Selection criteria acceptance checklist

### 29.1. User journeys and outcomes

- [ ] Personas represent developers, platform, SRE, and security.
- [ ] Jobs-to-be-done describe context and desired outcomes.
- [ ] Current journeys are observed or corroborated with evidence.
- [ ] Active time, waiting time, handoffs, and failure points are distinguished.
- [ ] Baseline and target metrics have definitions, sources, and owners.
- [ ] Target journeys do not force a specific implementation without reason.

### 29.2. Requirements and integration

- [ ] Functional requirements and quality attributes are separated.
- [ ] Constraints and assumptions are explicitly documented.
- [ ] Requirements have verifiable acceptance criteria.
- [ ] Integration map covers systems needed for the journey.
- [ ] System of record and data owners are identified.
- [ ] Integration depth, authentication, authorization, and event semantics are evaluated.
- [ ] Retries, timeouts, partial failures, idempotency, and reconciliation are verified.
- [ ] Connectors have owners, support, and upgrade lifecycles.

### 29.3. Security, reliability, and governance

- [ ] Mandatory security/compliance gates have tests/evidence.
- [ ] Identity, scoped authorization, and multi-tenancy are evaluated.
- [ ] Secret handling and audit meet policy.
- [ ] Workflow reliability, availability, and degradation are verified.
- [ ] Observability, on-call, backup/DR, and upgrade paths are evaluated.
- [ ] Shared resources, decommissioning, and incident paths are considered.

### 29.4. Scoring and economics

- [ ] Mandatory gates are separated from weighted scoring.
- [ ] Criteria do not double-count capabilities.
- [ ] Weights have rationale and stakeholder consensus.
- [ ] Scores include evidence/confidence grades.
- [ ] Sensitivity analysis has been performed.
- [ ] TCO includes license, infrastructure, integration, operations, support, and exit.
- [ ] Lock-in, exportability, and migration costs are evaluated.
- [ ] Risk register has owners and mitigations.

### 29.5. PoC and decision

- [ ] PoC covers an end-to-end journey with real integrations at mandatory points.
- [ ] Negative tests and failure/recovery scenarios are included.
- [ ] Representative developers execute usability tasks themselves.
- [ ] Gaps/custom work have estimates and owners.
- [ ] Reference checks and vendor claims are verified.
- [ ] Decision owner, alternatives, and trade-offs are recorded.
- [ ] Pilot success criteria and rollout stages are defined.
- [ ] Coexistence/migration/exit plans exist.

## 30. Practical conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, solution selection is a decision about developer experience, toolchain orchestration, and the platform operating model. Starting from real journeys reveals where developers lose time, wait, or use workarounds. Translating pain points into outcomes and requirements with acceptance criteria enables teams to evaluate solutions by actual behavior rather than feature counts.

Integration requirements must examine coverage, depth, authentication, authorization, source of truth, event semantics, failure handling, and connector lifecycle. Security, reliability, and compliance should have mandatory gates; weighted scoring compares options that pass the gates, accompanied by evidence confidence, TCO, risk, and sensitivity analysis. PoCs must involve real developers, real integrated systems, and representative failure scenarios.

A good choice does not necessarily replace all existing tools. It can orchestrate specialized systems through a service catalog, templates, a self-service API, and a policy layer, while giving journeys clear status, clear ownership, and a controllable lifecycle. **The ultimate criterion is that developers complete their work better, while the platform team can sustainably operate, secure, and evolve the solution.**
