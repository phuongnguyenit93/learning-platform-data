# Avoiding Shifting All Application Operations onto the Platform Team

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an Internal Developer Platform (IDP) requires a shared responsibility model between the platform team and application development teams.
2. Distinguish operating a platform product from operating individual applications/services.
3. Design ownership boundaries grounded in the service catalog, service owners, SLOs, runbooks, on-call, and change permissions.
4. Build golden paths and self-service workflows so application teams handle routine work within defined guardrails.
5. Choose a centralized, federated, or hybrid organizational model based on scale, maturity, and domain characteristics.
6. Design support models, escalation paths, and incident command so incidents reach the team with context and control.
7. Define RACI across provisioning, deployment, security, reliability, cost, incident response, and lifecycle management.
8. Measure platform adoption, developer experience, operational toil, service ownership, and SLO quality.
9. Identify anti-patterns such as the platform team becoming a ticket queue, shared on-call for every application, or app teams handing over all production responsibility.
10. Build a roadmap to transition from manual operations to shared responsibility without creating ownership gaps.

## 1. Context: The Platform Team Becomes the Operations Team for Every Service

An organization builds an IDP so developers can self-create services, provision databases, set up workspaces, and deploy along golden paths. Early on, the platform team is highly helpful: creating repositories, wiring pipelines, issuing secrets, watching deployments, and handling alerts for teams.

Over time, every request piles onto the platform team:
- Developers open tickets just to change environment variables.
- When an app fails health checks, the platform team has to debug code.
- When database queries slow down, the platform team gets paged despite not owning schemas or queries.
- A service deployment fails due to business configuration, yet the app team waits on the platform team to fix it.
- Alerts from every application route into one shared platform on-call schedule.
- App teams do not know their SLOs, runbooks, or rollback steps because they assume the platform team owns production.
- The platform team has to request access to business data to investigate incidents.
- Every minor change needs manual approval, turning the self-service portal into a UI wrapper over tickets.
- The platform roadmap stalls because most capacity goes to support and doing tasks on behalf of app teams.

As a result, the platform team has no time left to improve the platform. App teams gradually lose the capability to operate their own services. Developers wait longer, incidents drag out because responders lack domain context, and the organization replaces old manual toil with a new bottleneck.

The root issue lies in the responsibility model. An IDP standardizes how services are created and operated, yet it cannot automatically absorb ownership of every application. The platform team owns the platform product and shared capabilities. Application teams own their services, business behavior, and operational outcomes. Both sides collaborate through contracts, guardrails, observability, and escalation procedures.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the goal is enabling developers to self-create services, provision resources, and deploy via standard paths. The operating model must preserve self-service at scale while making clear who is accountable when a service or the platform fails.

> **Principle:** The platform team is responsible for making the operational path safe, easy to use, and reliable; the app team is responsible for operating the services they build on that path.

## 2. Distinguishing Platform Operations and Application Operations

### 2.1. Platform Operations

Platform operations covers maintaining delivery of shared capabilities for developers:
- Developer portal and service catalog.
- Templates, scaffolders, and golden paths.
- Self-service APIs and workflow orchestrators.
- Provider adapters and control plane.
- Shared build/deployment platforms.
- Identity integrations, policy engines, and guardrails.
- Shared observability pipelines and telemetry platforms.
- Secrets integrations, resource provisioning, and quota services.
- Platform runtimes, databases, queues, and control-plane dependencies.
- Documentation, support models, platform SLOs, and release lifecycles.

The platform team owns reliability, capacity, security posture, upgrades, incident response, and roadmaps for these components.

### 2.2. Application Operations

Application operations covers running a specific service or product:
- Application code, business logic, and API contracts.
- Application configuration and feature flags.
- Database schemas, queries, migrations, and data lifecycle.
- Business-level SLIs/SLOs and alert thresholds.
- Service runbooks, dashboards, and troubleshooting guides.
- Deployment decisions, rollbacks, and release validation.
- Capacity planning based on service traffic and workloads.
- Application dependency health and degradation strategies.
- Incident triage tied to code, data, or business behavior.
- Customer communication and business impact assessment.
- Vulnerability remediation in code and dependencies managed by the app team.

The app team holds context on domain logic, code paths, data models, and customer impact; therefore, they must retain decision rights and operational capability for application operations.

### 2.3. Shared Operations

Some activities require collaboration:
- Production readiness and threat modeling.
- SLO design and dependency mapping.
- Incident response spanning multiple services or platform dependencies.
- Security controls, vulnerability response, and compliance evidence.
- Disaster recovery, backup/restore, and resilience exercises.
- Capacity planning for shared infrastructure and application demand.
- Cost allocation, budgets, and optimization.
- Breaking changes, migrations, and deprecations.
- Policy exceptions and risk acceptance.

Shared responsibility does not mean vague joint ownership. Every activity needs one accountable owner, executors, consulted roles, and an explicit escalation path.

### 2.4. Ownership Boundary Table

| Capability / activity | Platform team | Application team |
|---|---|---|
| Developer portal and service catalog | Own product, availability, and lifecycle | Supply accurate metadata |
| Service templates | Own templates, defaults, and maintenance | Select, configure, and update services |
| Self-service provisioning | Own workflows, provider integrations, and contracts | Declare needs, owners, and scope |
| Application code | Provide build/deploy paths | Own code, reviews, and releases |
| Shared deployment system | Own runners, controllers, and platform SLOs | Own deploy intent, validation, and rollback decisions |
| Application runtime behavior | Provide runtime capability and telemetry | Own health, performance, and business behavior |
| Database service | Own provisioning/integration if platform-provided | Own schemas, queries, migrations, and data correctness |
| Secrets platform | Own broker/integration/policy mechanisms | Own secret usage, rotation needs, and app config |
| Application alerts | Provide telemetry/alerting capabilities | Own alert meaning, thresholds, and responses |
| Platform alerts | Own triage and remediation | Assist when incidents affect services |
| Application incidents | Support platform dependencies | Lead incidents and customer/business impact |
| Platform incidents | Lead platform incidents | Execute app-side mitigations when needed |
| Cost | Provide allocation/visibility | Own usage patterns and service optimization |
| Security | Provide guardrails and shared controls | Own application risk and remediation |

This table is a baseline. Organizations can adapt RACI to their operating model, provided owners are explicitly named for each service and capability.

## 3. Shared Responsibility Requires Clear Contracts

### 3.1. Ownership Is Not Created Automatically by Using the Platform

A service generated from a template does not automatically become the platform team's operational responsibility. At service creation time, the catalog must capture the owning team and minimum operational metadata.

Ownership must be maintained across the lifecycle:
- On service creation: identify owning team and technical contacts.
- On deployment: link deployments to service owners and environments.
- On team changes: transfer ownership and access.
- On service retirement: archive, decommission, and clean up.
- If an owning team disbands: follow a transfer process; never leave orphan services.

### 3.2. Service Ownership Contract

A minimum contract for a production service should include:
- Service name and business purpose.
- Owning team and escalation contact.
- Criticality/tier and data classification.
- Repository and deployment pipeline.
- Runtime/environment/provider references.
- Service SLO and dashboard.
- Alert routing and on-call schedule.
- Runbook, rollback, and dependency map.
- Backup/restore and disaster recovery expectations.
- Security contact and vulnerability process.
- Cost center/budget owner.
- Lifecycle state and deprecation plan.

Not all metadata must live in a single file. The catalog can reference each system's source of truth, provided freshness and completeness are verifiable.

### 3.3. Ownership Must Be Paired with Permissions and Capability

You cannot hold an app team accountable for incidents if they:
- Cannot view their service's logs, metrics, or traces.
- Lack permissions to roll back or scale within approved scopes.
- Do not know how to access runbooks.
- Lack permissions to deploy or restore the service.
- Are excluded from incident reviews.
- Lack on-call staff or escalation paths.

Equally, do not grant the platform team broad access to business data merely because they run the control plane. Access must follow least privilege and specific operational purposes.

### 3.4. Ownership Is a Lifecycle

~~~mermaid
flowchart TD
    Create["Create service from template"] --> Assign["Assign owner and criticality"]
    Assign --> Ready["Operational readiness"]
    Ready --> Run["Operate service and review SLO"]
    Run --> Change["Deploy, scale, migrate and improve"]
    Change --> Run
    Run --> Transfer["Transfer ownership when team changes"]
    Transfer --> Run
    Run --> Retire["Decommission and archive"]
    Retire --> End["Remove access, resources and catalog entry"]
~~~

Each transition needs an accountable person, completion criteria, and evidence. The platform team supplies supporting workflows; application owners confirm aspects belonging to their services.

## 4. Platform Team Operating an Internal Product

### 4.1. Product Mindset

The platform team must treat developers as users and the IDP as a product:
- Understand personas: backend developers, data engineers, SREs, security engineers, team leads.
- Capture pain points and recurring workflows.
- Prioritize by developer impact, risk, and adoption.
- Maintain a roadmap and product owner.
- Set service levels for platform capabilities.
- Use feedback and usage data to iterate.
- Manage versioning, compatibility, and deprecation.
- Publish changelogs and migration guidance.

If the platform team simply takes tickets and runs manual actions, the IDP becomes a centralized ops team. A product mindset converts repetitive requests into self-service capabilities with guardrails.

### 4.2. Platform Team Owns Platform Outcomes

Example outcomes:
- Developers create new services within expected lead times.
- Provisioning workflows achieve strong success rates and recovery.
- Portal/catalog maintain appropriate availability.
- Golden paths reduce cognitive load and misconfigurations.
- Security controls apply consistently.
- Platform upgrades do not disrupt services outside contracts.
- Support requests drop through docs and self-service.
- Developers handle most routine operations independently.

The platform team holds end-to-end accountability for the platform product, including operating owned components and coordinating with providers/shared infrastructure.

### 4.3. The Platform Team Does Not Become the Default Application Helpdesk

Requests should route by root cause and ownership:
- Portal, API, template, or provisioning engine bugs: platform team.
- Code, query, business configuration, or application dependency bugs: app team.
- Shared cluster/network/provider failures: platform or infrastructure owner, coordinating with app teams.
- Policy/security control failures: policy owner/security team, with app team providing context.
- Multi-service outages: incident commander coordinates relevant owners.

A request may enter via platform support, yet must transition to the right owner post-triage. Handoffs must carry evidence, not merely reassign tickets.

## 5. Choosing the Right Operating Model

### 5.1. Centralized Platform Team

One central team builds and operates platform capabilities for the whole organization.

Best suited when:
- The organization is small or standardizing its platform.
- Toolchains and cloud footprints are fairly uniform.
- Reducing duplication and establishing initial guardrails are priorities.
- Few domains require bespoke policies.

Risks:
- Demands from teams queue up.
- The platform team becomes a bottleneck.
- Domain context gets lost.
- Decisions concentrate in one group.

Mitigate risks via self-service, a product roadmap, delegated ownership, and a contribution model.

### 5.2. Federated Platform Model

A core platform provides common capabilities; domain/platform champions or enabling teams extend them for domain needs.

Best suited when:
- Multiple business domains have diverse requirements.
- Multiple providers/regions or compliance boundaries exist.
- One central team cannot deeply understand every workload.
- Teams possess strong engineering capability and clear ownership.

Standardize contracts, compatibility, and governance to prevent each domain from building incompatible separate platforms.

### 5.3. Embedded Model

Platform engineers work closely with stream-aligned teams for a bounded period to solve concrete problems, then roll capabilities back into the platform product or hand operational control to the app team.

Best suited for:
- Initial adoption.
- Complex migrations.
- Onboarding new domains.
- Uplifting team SRE/operability skills.

Embedded support must have clear goals and time limits. If extended indefinitely, platform engineers turn into permanent application operators.

### 5.4. Hybrid Model

Many organizations combine:
- Central platform team: portal, control plane, common workflows, and shared services.
- Stream-aligned/application teams: build and operate their own products.
- Enabling teams: coaching, reliability, security, and migrations.
- Infrastructure specialists: networking, compute, identity, or data platforms.
- Security/governance: policy and risk oversight.

### 5.5. Model Comparison

| Model | Strengths | Risks | When it fits |
|---|---|---|---|
| Centralized | Standardization and focused investment | Bottlenecks and domain distance | Early stage, uniform footprint |
| Federated | Close to domains, flexible scaling | Fragmentation and policy drift | Multi-domain, high autonomy |
| Embedded | Fast adoption, skill transfer | Long-term dependency | Migrations and capability uplift |
| Hybrid | Balances shared capabilities and ownership | Requires clear contracts/governance | Mid-to-large organizations |

No single model fits every organization. Choose based on workload diversity, app team capability, required controls, and coordination overhead.

## 6. Team Topologies and Interaction Modes

### 6.1. Stream-Aligned Teams

A stream-aligned team owns a value stream or product domain. They build, release, and operate services serving that domain.

App teams need:
- Product/domain context.
- Code and data ownership.
- Service-level SLOs.
- Dashboards/runbooks.
- On-call or support rotations scaled to criticality.
- Permission to deploy/roll back within guardrails.
- Capability to handle and learn from incidents.

### 6.2. Platform Team

The platform team delivers internal services reducing cognitive load for stream-aligned teams:
- Service catalog and scaffolding.
- Provisioning/deployment workflows.
- Standard runtime patterns.
- Shared observability/security integrations.
- Documentation and developer support.
- Platform reliability and lifecycle.

### 6.3. Enabling Team

An enabling team helps app teams build necessary skills:
- SLO design.
- Incident response.
- Threat modeling.
- Database operations.
- Performance testing.
- Migration onto golden paths.

Enabling teams uplift capabilities and step back once teams become autonomous. They do not take long-term application ownership.

### 6.4. Interaction Modes

Three modes apply:
1. **X-as-a-Service:** app teams consume capabilities via APIs/portals/docs with clear contracts.
2. **Facilitating:** platform/enabling teams run time-bound workshops, pairing, or migrations.
3. **Collaboration:** both sides co-solve a complex problem over a bounded period.

Favor X-as-a-Service for repetitive work. Reserve collaboration for architectural shifts, major incidents, or unstandardized new capabilities.

## 7. Golden Paths: Standardizing Practices While Keeping Ownership in App Teams

### 7.1. What a Golden Path Provides

A golden path may include:
- Repository and service skeleton.
- Build/test pipeline.
- Container/build artifact conventions.
- Deployment workflow.
- Runtime baseline and resource profiles.
- Health checks and telemetry instrumentation.
- Secret/config integrations.
- Security scans and policy checks.
- Starter SLOs/dashboards/runbooks.
- Service catalog registration.
- Cost tags and ownership metadata.

The platform team owns template quality and compatibility. The app team writes domain logic, picks configs, verifies readiness, and operates the service.

### 7.2. Golden Paths Are Upgradeable Defaults

Golden paths require:
- Versioning and changelogs.
- Owners and support lifecycles.
- Backward compatibility policies.
- Migration tooling or guides.
- Deprecation dates.
- Tests for templates and generated services.
- Controlled override mechanisms.

Old templates should not be abandoned. The platform team tracks version adoption and supports risk-based migrations.

### 7.3. Guardrails and Autonomy

Guardrails define safe boundaries:
- Allowed runtimes/base images.
- Network exposure.
- Secret handling.
- Resource limits/quotas.
- Required security checks.
- Production deployment gates.
- Data classification.
- Backup/retention baselines.

Within guardrails, app teams freely choose business configs, release timing, permitted scaling profiles, alert thresholds, rollback strategies, and domain architecture.

### 7.4. Controlled Escape Hatches

Not every workload fits a golden path immediately. An escape hatch requires:
- Stated rationale and owner.
- Specific control being overridden.
- Risk/impact assessment.
- Appropriate approver.
- Compensating controls.
- Expiry/review date.
- Migration or re-entry plan.

Escape hatches are transparent exception mechanisms—not permanent shortcuts bypassing governance.

## 8. Self-Service Instead of Ticket Handoffs

### 8.1. Classifying Requests

Routine tasks should be automated:
- Creating services from templates.
- Provisioning development workspaces.
- Creating sandbox databases.
- Attaching resource bindings.
- Creating pipelines.
- Deploying to development/staging.
- Rotating secrets via workflow.
- Requesting quota within limits.
- Viewing cost/usage.
- Decommissioning team-owned resources.

The platform team builds workflows, policies, and provider integrations. The app team initiates, monitors, and acts on outcomes.

### 8.2. When Are Tickets or Human Approvals Needed?

Cases carrying higher risk or policy exceptions:
- Production access exceptions.
- Exceeding quotas/budgets.
- Public network exposure.
- Data classification exceptions.
- New provider accounts/regions.
- Destructive operations affecting data.
- Breaking changes or high-risk migrations.
- Security incidents and break-glass actions.

Tickets should capture decision context, evidence, and approvers; never use tickets as an API substitute for every routine action.

### 8.3. Every Request Needs an Owner

Each operation captures:
- Requester.
- Owning team.
- Target service/resource.
- Environment.
- Requested action.
- Policy/approval state.
- Operation status.
- Escalation contact.

Platform support does not become the owner of a resource merely because they triggered or debugged a workflow.

### 8.4. Handoffs with Full Context

When platform support hands an issue to an app team, supply:
- Operation/request ID.
- Service/resource reference.
- Timestamp and environment.
- Error category and trace link.
- Checks already performed.
- Side effects that occurred.
- Actions the app owner must confirm.

App teams hand back to the platform team when evidence shows the defect lies inside a shared platform capability.

## 9. Support Model: Right-Sized Support, Right Owner

### 9.1. Support Tiers

The support model should distinguish self-service help, platform support, and application ownership.

| Tier | Channel / mechanism | Scope | Owner |
|---|---|---|---|
| Tier 0 | Docs, catalog, troubleshooting, status page | Guidance and common answers | Platform product |
| Tier 1 | Developer support channel, office hours | Triage issues, platform usage guidance | Platform support rotation |
| Tier 2 | Domain/app team support | Code, data, config, and service behavior | Application team |
| Tier 3 | Platform engineering / provider specialists | Portal, control plane, shared runtime, and provider integration | Platform/infrastructure owner |
| Incident response | Incident channel, on-call, and incident commander | Impactful, multi-service, or production incidents | Service owner and incident commander |

Tiers are routing paths, not barriers forcing incidents through multiple queues. For production impacts, the first responder triages and pulls in the right owner immediately.

### 9.2. Support Contract

Publish:
- Support channels and hours.
- Severity definitions.
- Response targets by severity.
- Information required when opening requests.
- Escalation path when unresponsive.
- After-hours incident reporting path.
- Scope of platform support.
- Responsibilities app teams own themselves.

Response targets commit to starting responses/triage—not resolving every bug within a fixed deadline. Incident priority follows impact and urgency.

### 9.3. Office Hours and Enabling Support

Office hours suit design questions, migrations, and onboarding. Time-bound pairing helps app teams learn how to:
- Read dashboards and traces.
- Design SLOs.
- Build actionable alerts.
- Roll back deployments.
- Manage resource lifecycles.
- Write runbooks and rehearse incidents.

After support sessions, action items and ownership return to the app team or platform backlog accordingly.

### 9.4. Ticket Quality

A good ticket includes:
- Service/resource and owner.
- Environment and timestamp.
- Request/operation ID.
- Expected and actual behavior.
- Error messages/traces.
- Business impact.
- Steps already tried.
- Severity and workaround if any.

Tickets should not simply state "platform broken" with zero evidence. Platform support can help collect evidence and classify.

## 10. Incident Management: Service Owners Lead Application Incidents

### 10.1. Incident Ownership

The incident lead is determined by impact scope and failing component:
- Application incident: service owner/app on-call leads triage and coordination.
- Platform incident: platform on-call leads coordination.
- Shared infrastructure incident: infrastructure/provider owner leads the infrastructure side.
- Cross-service/major incident: an appointed incident commander coordinates globally; each team retains technical ownership of its components.

The incident commander coordinates timelines, communications, and priority calls. They do not automatically debug every component.

### 10.2. Incident Flow

~~~mermaid
flowchart TD
    Detect["Alert or user report"] --> Triage["Assess impact and scope"]
    Triage --> Scope{"Affected boundary?"}
    Scope -->|Application| App["Application owner leads"]
    Scope -->|Platform| Plat["Platform on-call leads"]
    Scope -->|Multiple/shared| IC["Incident commander coordinates"]
    App --> Mitigate["Mitigate and restore service"]
    Plat --> Mitigate
    IC --> Owners["Assign component owners"]
    Owners --> Mitigate
    Mitigate --> Verify["Verify recovery and SLO"]
    Verify --> Review["Blameless review and actions"]
    Review --> Improve["Improve app or platform capability"]
~~~

### 10.3. How Platform Supports Application Incidents

Platform team:
- Verifies health of portal, deployment controllers, clusters, network, identity, and shared dependencies.
- Supplies telemetry and traces from shared layers.
- Executes platform-side mitigation if a platform component failed.
- Coordinates provider escalation when platform-owned resources are impacted.
- Communicates blast radius and workarounds for shared capabilities.

Application team:
- Assesses business impact and affected endpoints.
- Checks code, config, data, and dependency behavior.
- Chooses rollback, feature disablement, or app mitigation.
- Confirms service recovery via SLIs.
- Communicates with product/customer stakeholders per company process.

### 10.4. Do Not Let Incidents Stall at Boundaries

If root cause is unclear, the team receiving the incident first runs safe triage and retains coordination until an owner accepts. Use a shared incident channel so both sides see evidence. Handoffs must confirm the recipient and next action; never close an incident just because a ticket was transferred.

### 10.5. Blameless Post-Incident Reviews

Reviews focus on:
- Impact, timeline, and detection.
- Contributing factors.
- Gaps in observability/runbooks/ownership.
- Why guardrails or automation did not prevent the failure.
- Recovery and communication.
- Action items, owners, and due dates.
- Opportunities to improve platform capabilities or app practices.

Never use reviews to blame individuals. If an app team could not restore a service due to missing permissions or runbooks, that is an operating model gap to fix.

## 11. On-Call, Escalation, and Action Permissions

### 11.1. App Teams Need On-Call Scaled to Criticality

Production services need response paths matching their impact:
- Tier-1/critical services have primary/secondary on-call and escalation.
- Less critical services may use business-hours support or shared rotations.
- Experimental services need owners and cleanup paths, not production-grade on-call.
- Never place a service on an on-call rotation without actionable alerts and runbooks.

Every service catalog entry must show how to reach the active owner.

### 11.2. Platform On-Call

Platform on-call handles:
- Developer portal/API outages.
- Provisioning/deployment controller failures.
- Shared runtime/control-plane degradation.
- Template or policy releases impacting multiple teams.
- Shared telemetry/identity integration outages.
- Platform capacity and provider adapter incidents.

Platform on-call does not take every application alert simply because the service runs on the platform.

### 11.3. Escalation Path

A solid escalation path defines:
1. Primary owner and response window.
2. Secondary owner or team lead.
3. Platform/infrastructure specialists when shared dependencies are involved.
4. Incident commander for major incidents.
5. Security, privacy, compliance, or vendor escalation as needed.

Escalation must follow service metadata and dependency graphs—not memorizing individuals' names.

### 11.4. Action Permissions

App on-call needs permissions to roll back, scale within quotas, disable features, inspect telemetry, and execute runbooks. Platform on-call needs permissions to restore platform components, pause workflows, roll back platform releases, and manage provider integrations. Sensitive actions still follow authorization, auditing, and approval policies.

Never grant broad admin privileges to all on-call staff. Use scoped roles, JIT access, and break-glass procedures under the incident process.

## 12. SLOs: Platform SLOs and Application SLOs Are Distinct Layers

### 12.1. Platform SLOs

Platform SLOs measure capability delivery:
- Portal availability.
- API latency/error rates.
- Provisioning success rate and completion time.
- Deployment controller availability.
- Workflow recovery success.
- Catalog freshness.
- Policy evaluation latency.
- Shared telemetry delivery.

The platform team sets SLIs/SLOs for capabilities it owns, publishing dependencies and error budgets.

### 12.2. Application SLOs

App teams define SLIs/SLOs around user journeys:
- Request availability.
- Endpoint latency.
- Error rates.
- Business transaction success.
- Queue processing delay.
- Data freshness/correctness.
- Dependency degradation behavior.

The platform can supply dashboards/telemetry mechanisms and SLO templates. App teams set targets matching product/customer promises and own responses.

### 12.3. Dependency SLOs

An application relies on platform runtime, databases, networks, identity, and deployment. Dependency maps distinguish:
- Platform SLO breaches.
- Application SLO breaches from code/config.
- Provider/shared infrastructure breaches.
- Business dependency breaches.

Strong dependency SLOs do not guarantee strong end-to-end service SLOs. App teams must implement timeouts, retries, fallbacks, bulkheads, and graceful degradation.

### 12.4. Error Budgets and Actions

When an application error budget burns down:
- The app team inspects change failure rates, traffic patterns, and dependencies.
- They may cut release risk, add tests, or prioritize reliability work.
- The platform team provides evidence if shared capabilities contributed.
- If a platform SLO breaches, the platform team addresses platform roadmap/reliability.

Never substitute the platform error budget for the application error budget. The two layers interact, but ownership differs.

### 12.5. Layered SLO Example

| SLI | Owner | Illustrative target example |
|---|---|---|
| Portal monthly availability | Platform | 99.9% |
| Provision request success | Platform | 99.5% |
| Checkout API availability | Commerce app team | 99.95% |
| Checkout p95 latency | Commerce app team | Per user journey |
| Payment authorization success | Payments app team | Per business objective |

Numbers are illustrative. Organizations must set targets based on criticality, user expectations, cost, and dependency risks.

## 13. Production Readiness and Handovers

### 13.1. Readiness Is a Shared Responsibility with Clear Owners

The platform team supplies readiness checklists and automated checks. The app team is responsible for proving the service satisfies criteria before taking production traffic.

Checklist:
- Service owner and escalation contact.
- Complete service catalog metadata.
- SLOs/SLIs and dashboards.
- Alert routing and actionable runbooks.
- Proper health/readiness/liveness probes.
- Resource requests/limits and capacity profile.
- Dependency map and timeout/retry policies.
- Backup/restore and data retention.
- Security scans, threat model, and secret handling.
- Deployment/rollback/feature flag strategies.
- Load/performance tests matched to criticality.
- Incident communication and support coverage.
- Cost owner/budget tags.

### 13.2. Platform Readiness Checks

The platform can automate checks for:
- Template version still supported.
- Pipeline includes required stages.
- Workloads specify resource requests/limits.
- Identity and secret bindings follow policy.
- Telemetry instrumentation present.
- Network exposure complies with guardrails.
- Catalog has owner and environment.
- Deployment policy matches service criticality.

Passing automated checks does not prove business readiness. The app owner must verify behavior, data safety, and operational response.

### 13.3. Ownership Acceptance

Before production, the app owner confirms:
- The team understands what the service does and whom it impacts.
- Someone is assigned to receive alerts.
- Permissions and runbooks exist to mitigate issues.
- Rollback/restore plans exist.
- Dependency and escalation maps exist.
- The team knows when to engage the platform team.

Do not onboard a service into the production support model as ready until an owner exists.

## 14. Change Management and Platform Lifecycle

### 14.1. Platform Changes

The platform team manages:
- Template versions.
- API contracts and schemas.
- Provider adapters.
- Shared runtime upgrades.
- Policy bundles.
- CI/CD controllers.
- Portal/catalog integrations.

Changes require release notes, compatibility impacts, migration guidance, staged rollouts, and rollback strategies.

### 14.2. Application Changes

App teams manage:
- Code/config releases.
- Database schema migrations.
- Feature flags.
- Dependency upgrades.
- Capacity tuning.
- Business behavior changes.

App teams pick release timing within deployment guardrails and own post-deploy behavior verification.

### 14.3. Breaking Changes

When the platform changes a contract:
1. Publish deprecation notices and deadlines.
2. Identify affected services via the catalog.
3. Supply migration paths/tooling.
4. Test with early adopters.
5. Track adoption and blockers.
6. Provide an exception process for services unable to migrate yet.
7. End support per published lifecycle.

The platform team does not unilaterally modify application code or data migrations for individual services without appropriate ownership and approvals.

### 14.4. Shared Release Calendar

Maintain a calendar for platform upgrades, cluster maintenance, provider migrations, and critical application releases. Calendars prevent stacking risky changes simultaneously and give app owners time to coordinate.

## 15. Security and Compliance Under Shared Responsibility

### 15.1. Platform Controls

Platform/security owners build:
- Identity federation and workload identity.
- Policy-as-code and admission controls.
- Approved base images and artifact provenance.
- Secret brokers and encryption integrations.
- Network policy baselines.
- Audit pipelines and retention.
- Vulnerability scanning integrations.
- Resource isolation and tenant boundaries.

### 15.2. Application Controls

App teams own:
- Secure coding and dependency updates.
- Application authorization.
- Data classification and data minimization.
- Input validation and business abuse cases.
- Properly scoped secret usage.
- Application threat models.
- Vulnerability remediation inside the service.
- Data backups/retention per product requirements.
- Security incident triage tied to app behavior.

### 15.3. Shared Control Evidence

A control may be implemented by the platform while the app team proves its service uses it properly. For example:
- Platform provides the secret broker; app team uses the right bindings.
- Platform provides base images; app team upgrades versions per policy.
- Platform provides audit sinks; app team logs security-relevant business events.
- Platform enforces network defaults; app team declares ingress/egress needs.
- Security team defines policies; platform enforces them and app teams remediate findings.

### 15.4. Risk Acceptance

Exceptions need a business owner, technical owner, security approver, scope, expiry, compensating controls, and review date. The platform team enforces guardrails and runs the exception workflow; risk acceptance rests with authorized roles under governance.

## 16. FinOps and Cost Ownership

### 16.1. Platform Provides Visibility

The platform team supports:
- Cost allocation tags.
- Resource inventories.
- Usage dashboards.
- Quota/budget controls.
- Cost estimates in provisioning flows.
- Idle resource detection.
- Shared cost allocation models.

### 16.2. App Teams Manage Demand

App teams:
- Choose resource profiles fitting workloads.
- Right-size capacity for traffic.
- Scale down non-production when idle.
- Optimize queries, caches, and storage.
- Track cost per transaction or cost per service.
- Delete unneeded resources.
- Explain unusual usage spikes.

The platform team can offer recommendations/automation, while product owners and app teams decide application cost/performance trade-offs.

### 16.3. Shared Infrastructure Costs

Costs for cluster control planes, telemetry pipelines, and the portal can be allocated by usage, team count, or shared overhead. Allocation rules must be transparent. Never dump all shared costs onto the platform team if app workloads drive most consumption.

### 16.4. Cost Guardrails

Quotas, budget alerts, and cost-limiting policies need:
- Owners.
- Thresholds and escalation.
- Forecasts.
- Override approvals.
- Cleanup policies.
- Exception expiries.

Application cost alerts should route to app owners; shared platform cost anomalies route to the platform owner.

## 17. Observability, Catalog, and Service Ownership Data

### 17.1. Service Catalog as the Ownership Registry

The catalog should answer:
- Which domain does this service serve?
- Which team owns it?
- Who receives alerts?
- Where does the service run?
- What are its dependencies?
- Where are its SLOs and dashboards?
- Which runbooks apply?
- What are its criticality/data classifications?
- What is its lifecycle state?

The catalog is not just a list of components; it is the lookup source for ownership and operational context.

### 17.2. Sample Metadata

Illustrative example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  annotations:
    idp.example.com/criticality: tier-1
    idp.example.com/runbook: https://docs.example.invalid/runbooks/checkout
    idp.example.com/slo-dashboard: https://observability.example.invalid/checkout
spec:
  type: service
  lifecycle: production
  owner: team-commerce
  system: checkout
~~~

Metadata must validate against schemas and sources of truth. URLs, team names, and criticalities in the example are purely illustrative.

### 17.3. Freshness and Ownership Drift

Check:
- Owning team still exists.
- On-call contacts have active routes.
- Runbook links are not broken.
- SLOs/dashboards have live data.
- Repository and deployment mappings match.
- Service lifecycle reflects reality.
- Dependency maps update when architecture shifts.

Catalog entries missing owners must trigger remediation tasks. Never assign the platform team as the default owner for unowned services.

### 17.4. Telemetry Context

Logs/metrics/traces should carry service name, environment, version, team/owner, and appropriate operation/correlation IDs. Platform supplies instrumentation conventions; app teams ensure required business events and semantic attributes are emitted while keeping sensitive data out of telemetry.

## 18. RACI for IDP Operations

RACI:
- **R (Responsible):** directly executes the work.
- **A (Accountable):** holds final accountability and decision authority.
- **C (Consulted):** consulted prior to action/decision.
- **I (Informed):** kept informed.

Each row should have one clear A. Examples below use generic roles; organizations must map them to actual teams/roles.

| Activity | Platform team | App team | Security | Infrastructure/provider |
|---|---|---|---|---|
| Portal and service catalog | A/R | C/R metadata | C | I |
| Templates/golden paths | A/R | C, adopt | C | C |
| Application code and config | C | A/R | C | I |
| Provisioning control plane | A/R | R request/validation | C | C/R provider |
| Application SLO | C | A/R | I | C |
| Platform SLO | A/R | I | I | C/R dependency |
| Application incident | C/R platform diagnosis | A/R | C if security impact | C |
| Platform incident | A/R | C/R mitigation | C | C/R |
| Application vulnerability | C tooling | A/R remediation | C/oversight | I |
| Platform vulnerability | A/R remediation | I/C impact | C/oversight | C/R |
| Production readiness | R framework/checks | A/R service readiness | C | C |
| Cost allocation tooling | A/R | C | I | C |
| Application cost optimization | C | A/R | I | C |
| Platform upgrade | A/R | C/testing | C | C/R |
| Application decommission | C workflow | A/R | C | R cleanup by scope |
| Policy exception | R workflow/enforcement | R request/mitigation | A/C approval | C |

RACI does not replace policies, service contracts, or incident command. For each specific activity, designate A per organization and distinguish application owners from platform capability owners.

## 19. Decision Rights: Who Decides What?

### 19.1. Platform Decision Rights

Within the platform product scope, the platform team decides:
- API/template contracts.
- Supported runtimes and platform lifecycles.
- Default resource profiles.
- Platform SLOs and support models.
- Upgrade schedules and deprecations.
- Guardrail implementations.
- Platform incident mitigation.
- Platform roadmap and product prioritization.

Broad-impact decisions require consulting app teams, security, and infrastructure owners.

### 19.2. Application Decision Rights

Within the service scope, the app team decides:
- Code architecture and business behavior.
- Service SLOs and alert semantics.
- Release timing within policy.
- Application rollbacks/feature flags.
- Schemas/queries and data lifecycles.
- Resource sizing within approved profiles.
- Dependency timeouts/retries/fallbacks.
- Application incident mitigation.
- Application deprecations and customer communication.

### 19.3. Joint Decision Rights

Require joint decisions:
- Production readiness.
- Breaking platform changes.
- Shared runtime migrations.
- Cross-service dependency changes.
- Disaster recovery exercises.
- Critical security exceptions.
- Capacity plans for shared resources.
- Incidents with multi-domain blast radius.

Joint decisions must have a decision owner, deadline, and record. Never let decisions vanish into meetings with no accountable owner.

## 20. Governance Without Bureaucracy

### 20.1. Guardrails Before Manual Approvals

Favor automatically checkable policies:
- Allowed regions/resource types.
- Network exposure.
- Image provenance.
- Required labels/owners.
- Quotas/budgets.
- Production promotion gates.
- Secret binding rules.

Reserve human approvals for decisions carrying risk, trade-offs, or exceptions needing judgment.

### 20.2. Governance Forum

A recurring forum may include the platform product owner, app representatives, security, SRE/operations, and infrastructure. The forum decides:
- Platform standards.
- Roadmap and migration priorities.
- Broad-impact policy exceptions.
- SLO trends and recurring incidents.
- Deprecations and adoption blockers.

Never use the forum to approve individual routine requests already covered by policy.

### 20.3. Exception Register

Track exception ID, service/team owner, overridden control, risk, approver, compensating control, expiry, review date, and migration plan. Expired exceptions must be reviewed/revoked; never permit indefinite bypasses.

### 20.4. Contribution Model

App teams can contribute templates, plugins, documentation, and provider integrations following:
- Contribution guide.
- Code ownership.
- Security review.
- Compatibility tests.
- Maintainer approval.
- Versioning/support expectations.

The platform team retains responsibility for shared product quality and lifecycle. Contributions do not mean the platform team takes ownership of applications built by contributors.

## 21. Anti-Patterns When Designing Operating Models

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| Platform team operates every application | Bottleneck, lost domain context | App teams keep service ownership |
| Every action requires a ticket | Self-service becomes a facade | Automate routine workflows |
| One on-call schedule for all services | Alert fatigue, lacking expertise | Service-based ownership and routing |
| Platform team assigned when app omits owner | Orphan ownership hidden | Block readiness, require explicit owners |
| App teams lack rollback permissions | Platform dependency during incidents | Scoped operational permissions |
| Platform team debugs business logic | Wasted capacity, wrong context | Route by component ownership |
| Golden path forced on every workload | Hidden escape hatches and shadow platforms | Paved roads + exception contracts |
| Platform SLO stands in for app SLO | No end-to-end accountability | Separate SLIs/SLOs by service |
| Support lacks severities/escalation | Loudest voice wins priority | Severities and response contracts |
| Shared responsibility without an A | Work falls through cracks | RACI/decision owners |
| Indefinite embedded platform support | App teams never build autonomy | Time-bound goals and exit criteria |
| Catalog used only for display | Stale ownership and metadata | Use catalog for routing/governance |

### 21.1. Signs the Platform Team Is Overloaded by App Operations

- Most sprint capacity goes to handling application tickets.
- Platform backlog fails to shrink even as headcount grows.
- App teams have no on-call or do not know their runbooks.
- Platform engineers routinely access business data.
- Routine operations require chat/approvals.
- Incidents drag out due to unclear owners.
- Service catalog lacks owners or escalation contacts.
- Platform roadmap consists solely of maintenance and support.

Measure these signals via support demand, handoff times, and ownership coverage rather than concluding from ticket count alone.

## 22. KPIs for Evaluating the Operating Model

| KPI | Suggested definition | Meaning |
|---|---|---|
| **Service ownership coverage** | Production services with owner, on-call, and runbook / total production services | Ownership clarity |
| **Self-service completion rate** | Routine operations completed without human handoff / routine operations | Autonomy |
| **Platform support deflection** | Questions resolved by docs/automation / total routine support requests | Self-service quality |
| **Time to first service** | Time from valid request to first service ready | Onboarding friction |
| **Application incident MTTR** | Time to restore application incidents | App operations effectiveness |
| **Platform incident MTTR** | Time to restore platform incidents | Platform reliability |
| **Handoff time** | Time from triage to right owner acceptance | Routing quality |
| **Platform toil ratio** | Platform team time on toil/support / total capacity | Capacity to invest in product |
| **App operational readiness** | Services passing readiness checks / production services | Operational discipline |
| **Golden path adoption** | Services using supported paths / eligible services | Standardization |
| **Exception age** | Age of open/unmigrated exceptions | Governance debt |
| **Catalog freshness** | Entries with valid/current metadata / in-scope entries | Ownership data quality |
| **SLO coverage** | Production services with reviewed SLOs / production services | Reliability ownership |
| **Cost ownership coverage** | Services with cost owners/budgets / production services | FinOps accountability |
| **Developer satisfaction** | Feedback scores by workflow/persona | Product experience |

### 22.1. Measuring Support Demand Properly

Classify tickets into platform defects, app defects, how-tos, access/policy, provider dependencies, feature requests, and incidents. Measure ticket counts, triage times, handoff times, reassignments, and root causes. The goal is eliminating repetitive work via product capabilities—not shifting tickets to another queue.

### 22.2. Platform Toil Ratio

For example, in a 100 engineer-day sprint:
- 35 days spent on incidents/support.
- 20 days spent on manual provisioning/maintenance.
- 45 days spent building capabilities and reliability.

The platform toil/support ratio could be defined as 55%. Organizations can split toil into recurring/manual vs. incident work to diagnose root causes. These numbers are hypothetical; agree on classification rules and avoid incentivizing ticket rejection to lower support numbers.

### 22.3. Measuring Autonomy Without Abandoning App Teams

High self-service completion is good only when quality holds. Track alongside:
- Provision/deploy success.
- Application incident rates.
- Rollback/change failure rates.
- Security policy violations.
- Developer satisfaction.
- Time to recover.
- Exception volume.

Autonomy must pair with guardrails, observability, and operational capability.

## 23. Roadmap to Transition to Shared Responsibility

### Phase 1: Map Ownership

- Inventory services, platform capabilities, and shared dependencies.
- Assign owning teams, criticalities, and lifecycles.
- Identify who is on-call and who holds rollback permissions.
- Classify current support demand.
- Find unowned services or ambiguous ownership.

### Phase 2: Establish Service Contracts

- Standardize catalog metadata.
- Require owners, runbooks, SLOs, and escalations.
- Define platform/app/shared boundaries.
- Create RACI and incident routing.
- Publish support tiers and severities.

### Phase 3: Build Paved Roads

- Standardize templates, pipelines, and runtime profiles.
- Add observability, policy, secret, and cost defaults.
- Automate routine operations.
- Provide docs, troubleshooting, and status.
- Build migration paths for existing services.

### Phase 4: Empower Operational Ownership

- Grant scoped permissions to app on-call.
- Train on rollbacks, incident response, and SLOs.
- Route alerts to service owners.
- Run game days and readiness reviews.
- Use embedded/enabling support with clear goals and exit criteria.

### Phase 5: Optimize Product and Governance

- Measure self-service completion, toil, and adoption.
- Automate top recurring support requests.
- Review exceptions and catalog freshness.
- Improve platform SLOs and roadmaps.
- Adjust the operating model as workloads/domains grow.

Never migrate every service at once. Pick a pilot cohort with clear owners and appropriate criticality, measure before/after, and expand by readiness.

## 24. Scenario Exercise: Platform Team Operating on Behalf of App Teams

**Context:** A company has 35 application services, 4 domain teams, and a 6-engineer platform team. The IDP already offers a portal, service catalog, templates, provisioning API, and deployment workflows. The platform team receives nearly every request after service creation.

Current state:
- Only 8 services have clear owners and on-call.
- Application alerts go to platform on-call.
- Platform engineers routinely roll back application deployments.
- App teams lack access to production traces.
- Templates include health checks, but lack starter runbooks.
- Every database resize requires a ticket.
- Service catalog lacks criticality or cost owners.
- Over half of the platform backlog goes to support.
- Incident reviews rarely include app owner representatives.
- Several teams wrote custom scripts outside the IDP for urgent tasks.

### Practical Tasks

1. **Ownership inventory:** classify the 35 services by owner, criticality, environment, and lifecycle.
2. **Responsibility map:** define platform, application, and shared operations.
3. **Service contract:** select mandatory metadata for production services.
4. **RACI:** assign provisioning, deployment, incidents, security, cost, and decommissioning.
5. **Support model:** design Tiers 0–3, severities, and escalation.
6. **On-call:** define which services need app on-call vs. business-hours support.
7. **Golden path:** add dashboards, SLOs, alerts, runbooks, rollbacks, and ownership metadata.
8. **Self-service:** pick routine tickets convertible to APIs/workflows.
9. **Permissions:** grant scoped rollback/scale rights to app on-call.
10. **Incident routing:** design handling for application, platform, and cross-service incidents.
11. **FinOps:** add cost owners, budget tags, and usage dashboards.
12. **Adoption:** plan a pilot with one domain and measure before/after.
13. **KPIs:** baseline service ownership coverage, self-service completion, and platform toil ratio.
14. **Governance:** build an exception register and golden path lifecycle.
15. **90-day roadmap:** sequence changes, owners, and target evidence.

### Suggested Solution Direction

First, the platform team and domain leads build a service inventory and confirm owners. For each production service, app teams take ownership of code, business behavior, SLOs, runbooks, alert responses, and rollbacks. The platform team retains ownership of the portal, catalog product, templates, provisioning/deployment control plane, shared runtime integrations, and platform SLOs.

Pilot with one domain having clear owners. Update templates to scaffold catalog metadata, dashboards, starter SLOs, runbooks, and alert routes. Grant app on-call access to telemetry and rollback within guardrails. Move in-quota database resizing to self-service; over-quota or production-impacting changes require policy approval.

Separate application alerts from platform on-call. Platform support handles portal/provisioning/shared dependency issues; app on-call leads application incidents. For cross-service incidents, an incident commander coordinates while each component owner handles their piece. Measure support demand and toil to show platform capacity freed for the roadmap.

### Evaluation Criteria

| Criterion | Passing bar |
|---|---|
| Ownership | Every production service has an owner and escalation |
| Responsibility | Platform/app/shared boundaries are clear |
| Support | Tickets route by scope and severity |
| On-call | Alerts reach teams with context and action permissions |
| Golden path | Scaffolds operational metadata and telemetry |
| Self-service | Routine operations need no manual tickets |
| Governance | Exceptions have owners, expiries, and reviews |
| FinOps | Services have cost owners and usage visibility |
| Adoption | Pilot, baselines, and outcome metrics exist |
| Sustainability | Platform roadmap retains capacity for product development |

## 25. Self-Check Questions

1. How do platform operations differ from application operations?
2. Why does using an IDP not automatically transfer service ownership to the platform team?
3. What information belongs in a service ownership contract?
4. Why must ownership be paired with permissions and operational capability?
5. How should the platform team treat the IDP as an internal product?
6. How do centralized, federated, embedded, and hybrid models differ?
7. What are the roles of stream-aligned teams and enabling teams?
8. Which operational defaults should a golden path include?
9. How do guardrails differ from human approvals?
10. Why do escape hatches require owners, risks, and expiries?
11. Which routine tasks should be self-service?
12. How do support tiers help route requests?
13. Who leads application incidents vs. platform incidents?
14. What is the incident commander responsible for?
15. Why do app teams need on-call and appropriate rollback permissions?
16. How do platform SLOs differ from application SLOs?
17. What evidence does production readiness require?
18. Who manages application code, database schemas, and business data?
19. How do platform/security/app teams share security controls?
20. How should FinOps separate shared platform costs from application demand?
21. How does the service catalog support ownership and incident routing?
22. How many accountable owners should an activity have in RACI?
23. How do you handle exceptions without creating permanent bypasses?
24. Which KPIs signal the platform team is getting pulled into application toil?
25. How do you measure self-service autonomy while preserving reliability and security?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Operating model** | How people, processes, responsibilities, and technology are organized to operate |
| **Platform operations** | Operating platform capabilities and components |
| **Application operations** | Operating a service, its code, data, and business behavior |
| **Shared responsibility** | Coordinated division of responsibilities across owners |
| **Service ownership** | End-to-end accountability for a service |
| **Stream-aligned team** | Team owning a value stream or product domain |
| **Enabling team** | Team uplifting capabilities and skills of other teams |
| **Golden path / paved road** | Standard path with built-in automation and guardrails |
| **Guardrail** | Automated constraint keeping operations within safe bounds |
| **Escape hatch** | Controlled exception process off the golden path |
| **RACI** | Responsible, Accountable, Consulted, Informed matrix |
| **Service catalog** | Registry of services, owners, dependencies, and operational metadata |
| **On-call** | Schedule receiving and responding directly to alerts/incidents |
| **Incident commander** | Role coordinating incidents and communications |
| **SLO** | Service Level Objective |
| **SLI** | Service Level Indicator |
| **Error budget** | Permitted error margin over a period per SLO |
| **Production readiness** | Operational readiness before serving production traffic |
| **Platform toil** | Manual/repetitive work draining platform team capacity |
| **FinOps** | Practice of managing and optimizing cloud/technology costs |
| **JIT access** | Just-In-Time temporary access based on need |
| **Exception register** | List of exceptions with owners, risks, and expiries |
| **Developer experience** | Developers' experience using the platform and workflows |

## Conclusion

**Avoiding shifting all application operations onto the platform team** is a core requirement of an Internal Developer Platform operating model. The platform team must own the platform product: portal, catalog, templates, self-service workflows, shared runtime integrations, guardrails, platform SLOs, and developer support. Application teams must retain ownership over the code, data, business behavior, application SLOs, runbooks, on-call, and incident response of the services they build.

Shared responsibility works when ownership comes with action permissions, the service catalog holds trustworthy data, golden paths provide operational defaults, self-service replaces routine tickets, and escalation routes incidents to the right owners. RACI, support tiers, decision rights, exception lifecycles, and KPIs help organizations avoid both extremes: the platform team doing everything for everyone, or app teams being left stranded with complex shared infrastructure. In an **Internal Developer Platform**, the platform team succeeds when developers can autonomously operate services within guardrails while the platform team retains time to improve shared capabilities and platform reliability.
