# Operating the Developer Portal as an Internal Product

**Chapter: Platform Governance**

Backstage is not just a website that aggregates links to DevOps tools. When combining Software Catalog, ownership metadata, Software Templates, TechDocs, plugins, and the identity system, the portal becomes the interaction point between developers and the organization's shared platforms. Therefore, the portal must be operated as an internal product: with users, needs, service commitments, owners, budgets, roadmaps, support processes, and value measurement.

This lesson belongs to the DEVOPS_BACKSTAGE service. The goal is to build an operating model for the platform team to manage the portal across its lifecycle: defining the product and users, assigning responsibilities, maintaining Catalog quality, governing plugins and golden paths, ensuring security, supporting developers, measuring adoption, and driving continuous improvement.

A portal is considered successful when developers complete their work faster and more safely, ownership information is more reliable, self-service workflows are observable, and the platform team can sustain the service at a reasonable cost. The number of plugins or page visits is only a secondary signal, not the ultimate outcome.

## 1. Shifting from an Implementation Project to an Internal Product

An implementation project typically has a handover point and an end date. A developer portal continues to evolve as the organization adds teams, services, cloud accounts, tools, security processes, and operational requirements.

| Project perspective | Internal product perspective |
|---|---|
| Completed according to initial scope | Continuously solves developer needs |
| Measures schedule and go-live date | Measures outcomes, adoption, and reliability |
| Handed over to an operations group | Has a long-term product owner and service owner |
| Features delivered in ad-hoc batches | Roadmap driven by research and feedback |
| Tested prior to handover | Has SLOs, support, incident, and release processes |
| Build cost | Total cost of development, operations, and support |

Backstage requires a product lifecycle: discovery, design, delivery, operation, measurement, and retirement. Every new feature must have target users, a problem to solve, an owner, a support model, and success criteria.

## 2. Writing a Product Charter for the Developer Portal

The product charter describes why the portal exists and its boundaries. It serves as the guiding document for the roadmap, prioritization, and governance decisions.

A charter should include:

- **Vision:** developers can find services, understand ownership, create standardized projects, and self-serve routine work.
- **Users:** application developers, platform engineers, SREs, security, engineering managers, and service owners.
- **Problems:** lack of a trustworthy catalog, scattered documentation, inconsistent service creation processes, slow onboarding, and difficulty finding the right support contact.
- **Capabilities:** Software Catalog, templates, TechDocs, plugin integrations, identity, and permissions.
- **Non-goals:** the portal does not replace every system of record such as Git providers, CI/CD, cloud control planes, or incident management.
- **Outcomes:** reduced time to find information, higher percentage of services with owners/docs, fewer manual tasks, and higher self-service workflow success rates.
- **Constraints:** security, privacy, data residency, budget, staffing, and existing systems.
- **Decision owner:** the person accountable for prioritization and accepting trade-offs.

Example brief charter:

~~~yaml
product:
  name: Developer Portal
  mission: "Enable engineers to discover and operate software through governed self-service workflows"
  primary_users:
    - application-developers
    - platform-engineers
    - sre
    - service-owners
  capabilities:
    - software-catalog
    - software-templates
    - techdocs
    - devops-integrations
  outcomes:
    - faster-service-discovery
    - higher-catalog-ownership-coverage
    - safer-self-service
    - lower-onboarding-friction
  product_owner: platform-product-owner
~~~

This is an illustrative charter for discussion, not a Backstage configuration schema.

## 3. Defining Personas and Developer Journeys

Do not design the portal solely from the perspective of the team building it. Describe the jobs that each persona needs to complete.

| Persona | Need | Typical journey |
|---|---|---|
| New developer | Know where to start and who provides support | Sign in → find template → create service → read TechDocs |
| Service owner | Manage metadata and service operations | Catalog → update owner/docs → view CI/CD and runtime |
| Platform engineer | Standardize golden paths | Build template/plugin → roll out → measure adoption |
| SRE | Quickly understand a service during an incident | Catalog → dependencies → dashboards → runbook |
| Security engineer | Assess posture and control access | Find entity → check owner → inspect policy/evidence |
| Engineering manager | Understand catalog health and ownership status | Dashboard → coverage → orphan/stale entities → action |

For each journey, document:

1. Trigger: when does the user start?
2. Task: what do they want to accomplish?
3. Steps: which systems must they interact with?
4. Friction: where do delays, confusion, or handoffs to others occur?
5. Success: what outcome proves the work is complete?
6. Failure path: if an integration fails, what information and support does the user need?

For example, the "create a new service" journey does not end when a template generates a repository. It is only complete when the repository is created, the owner is accurate, the catalog entity appears, the pipeline runs, starter documentation is readable, and the service owner knows the next step.

## 4. Establishing an Ownership Model and RACI

The portal requires clear ownership at the product, platform, and individual integration levels.

| Role | Primary responsibility |
|---|---|
| Platform Product Owner | Vision, roadmap, prioritization, outcomes, and stakeholder alignment |
| Portal Service Owner | SLOs, operations, incidents, capacity, and portal lifecycle |
| Tech Lead | Architecture, engineering standards, and technical decisions |
| Catalog Steward | Schema, metadata policy, ownership coverage, and data quality |
| Plugin Owner | Plugin maintenance, integrations, dependencies, and support |
| Template/GitOps Owner | Golden paths, scaffolder actions, and template lifecycle |
| Security/Identity Owner | Authentication, authorization, secrets, and security reviews |
| Domain/Service Owner | Metadata, docs, dependencies, and entity data within the domain |
| Support/Enablement | User guidance, triage, and onboarding |

Illustrative RACI:

| Activity | Product Owner | Service Owner | Catalog Steward | Plugin Owner | Security |
|---|---|---|---|---|---|
| Roadmap | A/R | C | C | C | C |
| SLO/incident | C | A/R | I | R per plugin | C |
| Catalog policy | C | C | A/R | I | C |
| Plugin release | I | A | C | R | C |
| Permission model | C | R | C | C | A/R |
| Deprecation | A | R | C | R per plugin | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Each activity should have exactly one accountable owner to prevent decisions from stalling. Adjust the RACI to match organizational scale, but never leave critical plugins without a maintainer.

## 5. Dividing Platform Ownership and Domain Ownership

The developer portal is a shared product, whereas the data and services in the Catalog belong to multiple domains.

The **Platform team** is responsible for:

- Backstage core, frontend/backend deployment, and shared infrastructure.
- Auth integration, permission framework, and platform-wide policies.
- Catalog schema conventions, validation, and ingestion mechanisms.
- Plugin framework, shared plugins, and golden-path tooling.
- SLOs, observability, backups, upgrades, and security baseline.

The **Domain/service team** is responsible for:

- Accurate entity metadata.
- Owner, lifecycle, system/domain relationships, and dependencies.
- TechDocs, runbooks, and links to operational systems.
- Support status and contacts.
- Confirming metadata changes or service deprecation.

Do not expect the platform team to guess the owners of thousands of services. Likewise, do not allow individual domains to deploy plugins with broad permissions or alter platform-wide policies without review.

## 6. Governing the Software Catalog as Product Data

The Software Catalog is only useful when its data is sufficiently accurate, owned, and kept up to date. The Catalog does not automatically become the source of truth for every attribute; each field must have an identified system of record.

Example Component entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API for processing payment requests
  tags:
    - java
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
~~~

Governance rules:

- Every production Component must have a valid owner.
- Entities must use explicit namespaces following conventions.
- Lifecycle and type must use a controlled vocabulary.
- Domain/System relationships must reflect the actual architecture.
- Annotations must point to valid integration sources.
- Do not put secrets, tokens, or personal data into metadata.
- Entities that no longer exist must be marked or decommissioned according to process.
- Do not let the Catalog become a place for manually re-entering data that already has a source of truth.

Catalog descriptors can be stored in repositories or other locations ingested by the Catalog. Choose an ingestion model that fits, with auditing and the ability to remediate errors.

## 7. Defining Catalog Quality Score and Remediation

Do not merely count total entities. Measure quality across attributes that matter to users and operations.

Example metrics:

| Dimension | Question | Example check |
|---|---|---|
| Ownership | Who is accountable? | Owner entity exists and is an active group |
| Documentation | Are usage/operations guides available? | Valid TechDocs ref, home page exists |
| Lifecycle | What stage is the service in? | Controlled lifecycle value |
| Relationships | What does the service depend on? | System/domain/dependencies are declared |
| Operational links | Can related tools be opened? | Valid dashboard, CI/CD, repository links |
| Freshness | Is metadata still accurate? | Last reviewed or source update |
| Completeness | Are required fields populated? | Schema/policy validation |

Example policy:

~~~yaml
catalog_quality:
  production_component:
    required:
      - owner
      - lifecycle
      - system
      - techdocs
    freshness_days: 180
    remediation:
      owner_missing: notify-domain-owner
      docs_missing: create-docs-task
      stale_entity: request-review
~~~

This is an illustrative policy; storage and enforcement must be implemented using an appropriate validator, catalog processor, or governance automation.

Each finding should have an owner, severity, due date, and remediation method. A dashboard that merely shows "42% missing docs" without identifying teams and actions will not improve quality.

## 8. Governing Data Sources and the Entity Lifecycle

For each entity type, define:

- Who creates the entity: template, repository annotation, import, or integration?
- Which system is the source of truth for owner, lifecycle, and repository?
- Who is allowed to modify fields?
- When data conflicts, which source wins?
- When a repository is archived or a team is disbanded, how is the entity handled?
- How often must metadata be refreshed or confirmed?
- How are changes audited and erroneous metadata restored?

Recommended lifecycle workflow:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Registered: metadata validated
    Registered --> Active: owner accepts
    Active --> ReviewDue: review interval elapsed
    ReviewDue --> Active: owner confirms
    ReviewDue --> Remediation: data stale or invalid
    Remediation --> Active: issues fixed
    Active --> Deprecated: retirement approved
    Deprecated --> Archived: dependencies migrated
    Archived --> [*]
~~~

Backstage Catalog has its own processing/refresh states; the diagram above represents an organizational governance lifecycle, not the Catalog's default internal states.

## 9. Governing Software Templates and Golden Paths

Software Templates turn platform standards into self-service workflows. A good template reduces repetitive work and produces operable outputs.

Every template should have:

- An owner and support group.
- Target personas/use cases.
- An input schema with validation and clear descriptions.
- A well-defined output repository/project.
- Default security, observability, CI/CD, and ownership.
- Documentation and examples.
- Tests for actions and generated output.
- Versioning, changelog, and deprecation policy.
- Metrics on starts, completions, failures, and adoption.

A golden path is a well-supported route with safe defaults; it should not be turned into a barrier for every use case. Allow exceptions with justification, an owner, and a review deadline. Track exceptions to improve templates rather than simply blocking users.

## 10. Governing the Plugin and Integration Lifecycle

Each plugin carries its own upgrade cost, dependencies, access permissions, and support overhead. Before installing or developing a plugin, evaluate:

- The user problem to be solved.
- Whether the plugin is compatible with the running Backstage version.
- Maintenance status, release cadence, and dependencies.
- Required read/write permissions and external credentials.
- Data flow, telemetry, and stored data.
- Performance, rate limits, and failure behavior.
- Owner, support, upgrade, and exit plan.

Lifecycle:

1. Proposal: includes a problem statement and user evidence.
2. Review: architecture, security, privacy, and support review.
3. Pilot: rolled out to a small group.
4. Production: has an owner, SLO/alerts, and runbook.
5. Maintenance: monitors compatibility, vulnerabilities, and adoption.
6. Deprecation: announcement, migration path, and deadline.
7. Retirement: revokes credentials, routes, dependencies, and data per policy.

An unmaintained plugin or outdated dependency is an operational risk, even if the UI appears to be working.

## 11. Internal Plugin Development Policy

Internal plugins must adhere to shared standards:

- Separate frontend and backend according to the version-appropriate Backstage architecture.
- Never place secrets or credentials in the frontend bundle.
- Backend routes must authenticate requests and enforce authorization.
- Use service-to-service credentials scoped to the target plugin.
- Configure timeouts, retries, and circuit breakers for external APIs.
- Apply rate limiting and caching consistent with data semantics.
- Include correlation IDs in logs without unnecessary tokens or PII.
- Expose health/readiness endpoints and metrics to observe dependencies.
- Maintain unit/integration tests and contract tests.
- Perform dependency scanning and publish release notes.
- Provide graceful fallbacks or clear messages when a provider is unavailable.

Never treat a plugin as "trusted because it is internal." A plugin with access to cloud or repository APIs can become a sensitive access vector. Permissions must be scoped by service identity and resource.

## 12. Governing TechDocs and Operational Documentation

TechDocs is part of the developer experience, while documentation quality belongs to the domain/service owner.

Establish minimum standards:

- Overview page explaining the service's purpose and scope.
- Architecture describing key components and dependencies.
- Local development or build instructions.
- Deployment/release procedure.
- Runbooks for common failures.
- Ownership and escalation contacts.
- Links to dashboards, repositories, and CI/CD.
- Review date or freshness confirmation mechanism.

The platform team governs the build/publish pipeline, shared storage, and plugin. The domain team is accountable for content and accuracy. Documentation containing internal information must be classified, access-controlled, and not made public merely for convenience.

## 13. Identity, Access, and Permission Governance

Because the portal centralizes many capabilities, the permission model must be consistent.

Define:

- Sign-in providers and resolvers.
- Mapping user/group identities to entity references in the Catalog.
- Roles for platform admin, plugin maintainer, service owner, and developer.
- Permissions to view entities, edit metadata, run templates, and invoke actions.
- Service identity between plugins and backends.
- External provider permissions such as GitHub Apps, cloud roles, or Kubernetes ServiceAccounts.
- Processes for temporary access grants, reviews, and revocation.

Principles:

- Least privilege by action and resource.
- Never use a shared admin token across multiple plugins.
- Enforce permissions in the backend; hiding buttons in the frontend is insufficient.
- Use ownership metadata for authorization only when policies are explicitly configured.
- Audit permissions and permission changes.
- Provide break-glass access with time bounds and auditing.
- Test both positive and negative cases.

When an integration returns 401/403, identify the exact identity and trust boundary before granting new permissions.

## 14. Security and Privacy Review for New Capabilities

Every new template, plugin, or integration requires a threat review proportional to its permissions and data access.

Checklist:

- What data is read, written, transmitted, and stored?
- Does it involve personal data, secrets, or production information?
- What data do external providers receive?
- Who are tokens issued to, and with what scopes?
- Where are credentials stored and rotated?
- Is network egress restricted?
- What information could logs/traces expose?
- Are auditing and an incident contact in place?
- Is there a way to quickly disable/revoke the capability?
- Are retention and deletion policies clear?

Separate development, staging, and production environments. Do not allow test templates to deploy to production by default. Do not grant a plugin access to all repositories or cloud accounts when only a narrow subset is needed.

## 15. SLOs and Service Health for the Portal

The developer portal is an internal service, yet it still needs reliability objectives. SLOs should reflect actual user experience rather than mere process health.

Example SLIs:

| SLI | Measurement | Illustrative target |
|---|---|---|
| Portal availability | Successful requests for critical pages/APIs | 99.9% monthly |
| Catalog freshness | Source changes reflected within time bound | 95% within 10 minutes |
| TechDocs availability | Entity docs open and assets load successfully | 99.5% |
| Template completion | Valid tasks complete without platform errors | 98% |
| Search latency | p95 search response time | Under 1 second |
| Integration health | Success rate of provider requests | Per provider's own SLO |

Targets are illustrative only; establish a baseline and align with internal users. Define the numerator/denominator, window, exclusions, and maintenance handling. Do not bundle all plugins into a single SLO if they have different criticality levels.

## 16. Observability and Service Ownership

Operational dashboards should show:

- Frontend/backend request rates, latency, and errors.
- Catalog ingestion/refresh failures and entity processing errors.
- TechDocs build/publish/read errors.
- Scaffolder task successes/failures/duration.
- Plugin dependency latency, timeouts, and rate limits.
- Database/cache/queue health.
- Authentication/permission denials and token refresh failures.
- Pod availability, restarts, CPU/memory, and capacity.
- Build version, configuration revision, and deployment events.

Every dashboard and alert needs an owner, a runbook, and a severity level. Alerts without an assignee or an actionable step merely create noise.

Separate platform failures from external provider failures. For example, a GitHub API 429 is not necessarily a full portal outage; the portal should degrade gracefully and inform users which functionality is affected.

## 17. Support Model and Developer Enablement

Define support channels and routing:

| Request type | First owner | Resolution path |
|---|---|---|
| Service not found | Catalog steward/domain owner | Check entity ingestion and metadata |
| Incorrect owner or dependency | Domain/service owner | Fix source metadata |
| Template repo creation fails | Template/plugin owner | Check actions, credentials, and provider |
| TechDocs not updating | Docs pipeline owner | Check source, generation, publishing, and cache |
| Portal unreachable | Portal service owner | Incident triage |
| Permission denied | Identity/security owner and plugin owner | Trace identity/policy |
| External plugin unavailable | Plugin owner | Check provider, retries, and degraded mode |

Enablement goes beyond written guides. Host office hours, onboarding sessions, short videos, template walkthroughs, and a developer champion network. Collect recurring questions to improve the portal or golden paths.

## 18. Incident Management and Degraded Mode

The portal can experience incidents caused by the Backstage backend, database, identity provider, Catalog processor, object storage, or external APIs.

Incident runbooks need:

- Service owner and escalation path.
- Severity and user impact.
- Dashboards, logs, traces, and dependency maps.
- How to disable or degrade non-essential plugins.
- How to protect Catalog data during backend failures.
- Backup/restore and recovery procedures.
- Communication channels and status updates.
- Post-incident reviews and action owners.

Not all plugins share the same criticality. If a CI/CD integration fails, the Catalog and TechDocs can continue operating. Design for graceful degradation so a single provider outage does not render the entire portal unusable.

## 19. Change, Release, and Upgrade Governance

Backstage core, frontend/backend plugins, and dependencies require controlled upgrades.

Release process:

1. Monitor release notes and breaking changes.
2. Verify package and plugin compatibility.
3. Update dependencies via pull requests.
4. Run unit, integration, permission, and smoke tests.
5. Build immutable images/artifacts.
6. Deploy to staging and test critical journeys.
7. Perform canary or environment-based rollouts where appropriate.
8. Monitor SLOs and integration health.
9. Roll back or roll forward based on data/config compatibility.
10. Write release notes and update runbooks.

Pay special attention to database and backend plugin migrations during upgrades. Rolling back the application does not automatically revert migrations. Ensure Backstage package versions are managed consistently according to verified release lines and compatibility.

## 20. Outcome-Based Roadmap and Prioritization

Use an outcome-driven roadmap rather than a wishlist of plugins to install.

Example:

| Phase | Outcome | Items |
|---|---|---|
| Foundation | Developers can find services and owners | Catalog ingestion, identity, ownership policy |
| Self-service | Create standardized services | Software Templates, Git provider, CI baseline |
| Documentation | Documentation is easy to find and trustworthy | TechDocs, docs-as-code, freshness |
| Operations | Understand services and operational status | Kubernetes/CI/CD/observability integrations |
| Governance | Quality and permissions are controlled | Catalog score, permission audit, lifecycle |
| Optimization | Reduce friction and cost | Search improvements, automation, usage analysis |

Prioritize based on user pain, impact, number of beneficiaries, effort, risk, and dependencies. A feature with high page views that does not improve a journey may not belong at the top of the roadmap.

## 21. Measuring Adoption and Real Value

Distinguish vanity metrics from outcome metrics.

| Vanity metric | Better outcome metric |
|---|---|
| Total logins | Percentage of target personas completing journeys |
| Number of installed plugins | Success rate of critical tasks using integrations |
| Total templates | Percentage of new services created via golden paths |
| Number of TechDocs pages | Percentage of services with useful and fresh docs |
| Total entities | Percentage of entities with accurate owners and metadata |
| Page views | Task completion time and support request rate |
| Portal visits | Self-service completion rate and reduction in manual work |

A metric suite should include:

- Activation: new users completing their first journey.
- Adoption: teams/services using target capabilities.
- Completion: tasks started and completed.
- Time-to-value: time from request to outcome.
- Quality: owner/docs/freshness coverage.
- Reliability: SLOs and error budgets.
- Support: ticket volume, repeat issues, and time-to-resolution.
- Safety: policy violations, anomalous permission denials, and secret findings.
- Cost: infrastructure, provider API, and operational costs.

Segment by persona/domain/team, while avoiding unnecessary personal data collection or using analytics for individual surveillance. Measurement data should serve product improvement and be governed by privacy policies.

## 22. Feedback Loops and Product Operating Cadence

Recommended operating cadence:

| Cadence | Activity | Output |
|---|---|---|
| Weekly | Triage support, incidents, integration health | Top issues and owners |
| Bi-weekly | Review roadmap and delivery | Sprint/iteration priorities |
| Monthly | Catalog quality and adoption review | Remediation plan |
| Monthly | SLO/error budget and cost review | Reliability/capacity actions |
| Quarterly | Developer research and stakeholder review | Outcomes and roadmap updates |
| Quarterly | Plugin/security/deprecation review | Risk register and lifecycle decisions |

Feedback should be turned into a decision log: problem, evidence, options, decision maker, review date, and outcome. Do not let the feedback backlog become an unowned list of opinions.

## 23. Deprecation and Retirement Policy

The portal will accumulate plugins, templates, integrations, and fields that are no longer suitable. A clear end-of-life process is required.

Before deprecating:

- Identify active users and dependencies.
- State the rationale and impact.
- Select a replacement or migration path.
- Announce ahead of time according to agreed notice periods.
- Provide migration guides and support owners.
- Track migration progress.
- Block new creation on the legacy capability where appropriate.
- Revoke credentials, permissions, and external resources after shutdown.
- Retain audit records and handle data per retention policy.

Do not delete an actively used plugin or template simply because it saw low traffic in a single month. Check criticality, seasonality, and dependencies before deciding.

## 24. Managing Cost and Operational Capacity

The portal incurs direct and indirect costs:

- Compute for frontend/backend and databases.
- Storage for TechDocs and artifacts.
- Networking, load balancers, and observability ingestion.
- External provider API quotas.
- Plugin maintenance and dependency upgrade costs.
- Support, onboarding, and incident response.
- Platform engineering opportunity cost.

Track cost per active team, cost per successful self-service task, or operating cost per capability if data is reliable. Do not optimize cost by degrading reliability below developer needs or cutting support for critical integrations.

Capacity planning must account for entity growth, request volume, plugin count, TechDocs volume, Scaffolder task concurrency, and team onboarding pace.

## 25. Governance Review: Monthly Scorecard Template

An aggregated scorecard helps the product owner and service owner make decisions.

| Dimension | Review question | Evidence |
|---|---|---|
| User outcomes | Which journeys improved or regressed? | Task completion, time-to-value, feedback |
| Catalog | Are owner/docs/freshness meeting targets? | Quality report and remediation |
| Self-service | Do templates produce usable outputs? | Completion/failures and generated repo checks |
| TechDocs | Is documentation fresh and accessible? | Publish freshness and read errors |
| Reliability | Are SLOs/error budgets met? | SLI dashboards and incidents |
| Security | Are permissions and credentials properly scoped? | Access audits, security reviews |
| Plugins | Which plugins lack an owner or are nearing EOL? | Plugin inventory/lifecycle |
| Cost | Where are costs increasing? | Infrastructure/provider/support costs |
| Roadmap | Which outcome should be prioritized next? | Research, decision log, dependencies |

Every finding must have an action, owner, due date, and verification method. A scorecard is not a report merely to present numbers; it must drive decisions and improvements.

## 26. Runbook for Operating the Developer Portal as a Product

**Step 1 – Define the product**

- Confirm the charter, personas, and journeys.
- Document outcomes and non-goals.
- Assign a product owner and service owner.

**Step 2 – Establish governance**

- Divide platform and domain ownership.
- Publish metadata and Catalog quality policies.
- Define plugin/template lifecycles.
- Establish permission and security reviews.

**Step 3 – Operate the service**

- Set up SLOs, dashboards, and alerts.
- Create support channels and escalation paths.
- Prepare incident/degraded-mode runbooks.
- Manage releases/upgrades and backups.

**Step 4 – Measure outcomes**

- Collect journey completion and time-to-value metrics.
- Measure Catalog quality and TechDocs freshness.
- Monitor plugin health and support burden.
- Evaluate cost and capacity.

**Step 5 – Improve**

- Review feedback and incidents.
- Select high-impact problems.
- Update the roadmap and decision log.
- Deprecate capabilities that no longer deliver value.
- Re-verify outcomes after changes.

## 27. Lab Exercise: Building an Operating Model for a Backstage Portal

Carry this out against a lab portal or a simulated platform scope.

### Part A – Product charter

1. Select three primary personas.
2. Describe three critical developer journeys.
3. Write the vision, problem statement, outcomes, and non-goals.
4. Assign a product owner and service owner.
5. Choose three outcome metrics with baselines and targets.

### Part B – Ownership and Catalog governance

1. Choose one domain and five sample Components.
2. Identify the source of truth for owner, lifecycle, system, and TechDocs.
3. Create a metadata policy for production components.
4. Classify entities missing an owner, docs, or dependencies.
5. Assign remediation owners and due dates.
6. Define the Active → Review → Deprecated → Archived lifecycle.

### Part C – Plugin and template lifecycle

1. Choose one Software Template and two plugins.
2. Document the user problem and owner.
3. Assess dependencies, permissions, data flow, and support cost.
4. Build the proposal → pilot → production → deprecation lifecycle.
5. Define success metrics and a rollback/disable plan.

### Part D – SLOs and support

1. Choose three SLIs for the portal.
2. Set SLO targets aligned with a simulated baseline.
3. Create dashboards for Catalog, TechDocs, and Scaffolder.
4. Write support routing for four incident types.
5. Create an incident scenario and a plugin degradation approach.

### Part E – Adoption and roadmap

1. Build a scorecard covering adoption, quality, reliability, security, and cost.
2. Select one vanity metric and replace it with an outcome metric.
3. Create a three-phase roadmap.
4. Conduct a simulated monthly operating review.
5. Record a decision log and action owners.

### Record Sheet

| Item | Required output |
|---|---|
| Product charter | Vision, personas, problems, outcomes, non-goals |
| Ownership | Product/service/platform/domain owners and RACI |
| Catalog | Source of truth, quality policy, remediation |
| Templates/plugins | Owner, lifecycle, permissions, support |
| TechDocs | Content owner, pipeline owner, freshness |
| Security | Identity, permissions, secrets, data flow |
| SLO | SLIs, targets, window, error budget |
| Support | Channels, triage, escalation, incidents |
| Adoption | Activation, completion, time-to-value |
| Roadmap | Outcomes, priorities, dependencies, owners |
| Review | Scorecard, decisions, and due dates |

## 28. Completion Criteria

Learners complete this lesson when they demonstrate that they can:

- Explain why a developer portal must be operated as an internal product.
- Produce a product charter with users, problems, outcomes, and non-goals.
- Describe developer personas and journeys with completion criteria.
- Assign product, service, platform, domain, and plugin ownership.
- Establish a RACI with clear accountable owners.
- Maintain a Catalog metadata policy, sources of truth, and remediation workflow.
- Manage lifecycles for Software Templates, plugins, and TechDocs.
- Conduct permission/security reviews for new capabilities.
- Maintain SLOs, observability, support, and incident processes.
- Measure adoption using task completion, time-to-value, and outcome metrics.
- Maintain an evidence-based roadmap and operating cadence.
- Follow a deprecation, migration, and credential retirement process.
- Use a scorecard with action owners and verification methods.
- Complete the operating model lab and explain the trade-offs.

A developer portal creates value when it becomes a reliable way of working for engineering teams. That requires clear product ownership, high-quality Catalog data, maintained golden paths, accountable plugin owners, and a service backed by SLOs and support. When adoption, quality, reliability, security, and cost are reviewed on an actionable cadence, Backstage can evolve alongside the organization rather than stagnating as a portal deployed once and left unattended.
