# Managing Exceptions, Standard Changes, and Feature Deprecation Plans

An internal platform can only support safe self-service when teams know which standards apply, how to request exceptions, and what happens when standards or capabilities change. Without clear workflows, the Software Catalog quickly accumulates inconsistent metadata, Software Templates scaffold services in divergent ways, TechDocs points to outdated guidelines, and integrated plugins may continue calling deprecated APIs.

Platform governance establishes verifiable decision-making for those changes. The goal is to maintain a consistent baseline that makes the portal operable, while allowing product teams to handle edge cases through scoped exceptions with accountable owners and expiration dates. Standards must have lifecycles; legacy capabilities must have clear migration paths and retirement criteria.

In Backstage, the Software Catalog identifies services, owners, systems, and lifecycles; Software Templates scaffold compliant configurations from day one; TechDocs stores standards, guides, and runbooks; and plugins can display compliance status or connect to approval systems. Backstage provides the foundation for this experience, while exception approval workflows, change control, and deprecations must be designed around organizational policies or integrated via dedicated plugins and workflows.

After this lesson, learners will be able to:

- Build a technical standard lifecycle from proposal to retirement.
- Distinguish exceptions, deviations, waivers, risk acceptance, and emergency overrides.
- Evaluate exceptions by scope, risk, compensating controls, and expiration.
- Design approval workflows with owners, risk acceptors, and audit trails.
- Manage standard changes using RFCs, impact analysis, versioning, and migration plans.
- Publish standards and compliance status via Software Catalog, TechDocs, and portal plugins.
- Update Software Templates to generate new services matching current standards.
- Plan deprecations for legacy APIs, plugins, templates, actions, annotations, workflows, and standards.
- Measure adoption, exception debt, migration progress, and developer experience impact.
- Run reviews, communications, rollbacks, and cleanup through a repeatable process.

## 1. Governance Scope and Principles

Platform governance is more than writing a policy document. A standard takes effect only when users know it exists, understand how to apply it, have tooling to do the right thing, and have a clear process when compliance is temporarily impossible.

### 1.1. Three Types of Decisions

| Decision type | Question to answer | Example |
|---|---|---|
| Standard | What must be true for every in-scope workload? | Production services must declare an owner and expose a health endpoint |
| Exception | Which case may deviate from the standard, for how long, and who accepts the risk? | A legacy workload cannot yet migrate to identity federation |
| Deprecation/retirement | When is a legacy capability no longer recommended or supported? | Template v1 stops accepting new projects after the announced date |

These three decisions relate to one another without replacing each other. An exception is not a silent way to rewrite a standard; deprecation does not automatically revoke active exceptions; changing a standard does not mean every existing service must migrate overnight.

### 1.2. Foundational Principles

1. **Clear scope:** standards specify target workloads, environments, and exclusions.
2. **Clear rationale:** every requirement links to an objective such as security, reliability, operability, cost, or developer experience.
3. **Clear ownership:** every standard, exception, and capability has an accountable owner.
4. **Verifiable evidence:** compliance is proven via metadata, configurations, pipelines, or operational checks.
5. **Time-bound exceptions:** exceptions carry expiration dates and exit plans.
6. **Phased standard changes:** new standards include impact assessments, migration guides, and transition windows.
7. **Responsible retirement:** deprecations include advance notice, replacements, support, and removal criteria.
8. **Balanced automation:** automate repeatable checks; avoid turning every contextual decision into an unexplainable rigid rule.
9. **Never mask risk:** dashboards must separate `compliant`, `exception-approved`, `overdue`, and `unknown`.
10. **Evidence-based reviews:** periodically review whether standards still solve the right problem without creating undue burden.

### 1.3. Governance Does Not Mean Centralizing Every Decision

The platform team should own the baseline, tooling, and workflow. Service owners are accountable for applying standards within their services. Security, architecture, SRE, or data governance participate when exceptions touch their domains. Decisions must reach the people with the right expertise and authority to accept risk.

## 2. Roles and Responsibilities Model

An unclear process creates two failures: requests stall because nobody holds decision authority, or practitioners self-approve their own exceptions. Define responsibilities before exposing workflows in the portal.

### 2.1. Core Roles

| Role | Responsibility |
|---|---|
| Platform owner | Owns roadmap, baseline, and self-service experience |
| Standard owner | Authors, maintains, clarifies, and proposes updates to a standard |
| Service owner | Ensures service compliance, updates metadata, executes migrations |
| Exception requester | Documents deviation, rationale, scope, duration, and mitigations |
| Risk owner | Accepts residual risk within delegated authority |
| Security/architecture reviewer | Provides domain-specific technical review |
| Change approver | Approves broad-impact or production changes |
| Deprecation owner | Coordinates notices, migrations, support, and removal |
| Portal maintainer | Maintains Catalog, Templates, TechDocs, and governance-surfacing plugins/workflows |

One person may wear multiple hats in small teams, yet a requester must never self-approve high-risk exceptions for their own workload. For decisions impacting security or sensitive data, risk-acceptance authority must be explicitly assigned.

### 2.2. Sample Responsibility Matrix

| Activity | Platform | Service owner | Security/Architecture | Change approver |
|---|---|---|---|---|
| Propose standard | R/A | C | C | I |
| Impact analysis | R | C | C | A for major changes |
| Apply standard | C | R/A | C | I |
| Request exception | C | R | C | I |
| Risk assessment | C | R | R/C | A per risk tier |
| Approve exception | C | C | C | A or delegated risk owner |
| Announce deprecation | R | C | C | A if broad impact |
| Migrate and remove | C | R/A | C | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This matrix is illustrative; organizations must assign one Accountable owner per decision.

### 2.3. Ownership in the Backstage Catalog

Every component/service needs a reachable owner and a valid lifecycle. Owners can be groups or users depending on the identity model. Use consistent entity references so the portal can display ownership, link docs, and route requests.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: developer-portal
  description: Internal developer portal
  annotations:
    backstage.io/techdocs-ref: dir:.
    governance.example.com/standard-set: platform-baseline-2026
    governance.example.com/exception-status: none
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-experience
~~~

Annotations prefixed with `governance.example.com` are illustrative organization-defined metadata; Backstage does not automatically interpret them as an exception workflow. Plugins or automation must read and validate those values. Never place sensitive content or full risk dossiers inside annotations; keep official records in a system with proper access control and auditing.

## 3. Lifecycle of a Standard

Standards need states and version histories so developers know which document is currently in force.

### 3.1. Suggested States

| State | Meaning | Transition condition |
|---|---|---|
| Draft | Being authored | Has an owner and problem statement |
| Proposed | Submitted for review | Includes scope, rationale, and impact analysis |
| Accepted | Approved | Reviews/approvals completed |
| Active | Currently enforced | Has effective date and verification checks |
| Deprecated | Discouraged for new workloads | Has notice, replacement, and deadline |
| Retired | No longer applied or supported | Remaining workloads/consumers resolved |
| Superseded | Replaced by another standard | Links to replacement standard |

Avoid overloading a single status field with every meaning. Approval status, effective status, and migration status may be three separate dimensions. For example, a standard version may be `Accepted` while its effective date remains in the future.

### 3.2. Minimum Standard Content

A well-written standard should contain:

- Stable ID and title.
- Owner/team.
- Purpose and risk mitigated.
- Applicable scope and exclusions.
- Mandatory (MUST), recommended (SHOULD), and optional (MAY) requirements.
- Compliant and non-compliant configuration examples.
- Compliance verification method.
- Exception request process.
- Version, publish date, and effective date.
- Previous standard and replacement links if applicable.
- Changelog and next review schedule.

### 3.3. Distinguishing MUST, SHOULD, and MAY

- **MUST:** mandatory baseline requirement; violations require remediation or an approved exception.
- **SHOULD:** recommended default; alternatives allowed when trade-offs are documented.
- **MAY:** supported option, not a compliance requirement.

Avoid marking every line as MUST. When everything is mandatory, standards become rigid and the exception queue turns into a bottleneck for minor variations.

### 3.4. Versioning

Use clear versioning for standards tied to contracts or automated checks:

- Patch: wording, example, or link fixes without changing requirements.
- Minor: additional guidance or backward-compatible requirements that do not break current compliance.
- Major: changes to requirements, scope, or evidence forcing existing workloads to migrate.

This is a suggested versioning convention, not mandatory SemVer for every doc. Every change must clearly state whether compliance checks changed.

## 4. Building a Standards Catalog in Backstage

The Backstage Software Catalog surfaces components and ownership; TechDocs houses guides; Templates scaffold compliant configs upfront. Combining them narrows the gap between policy and daily execution.

### 4.1. Catalog Structure

Organize governance documentation into categories:

| Category | Content |
|---|---|
| Security baseline | Identity, secrets, dependencies, vulnerabilities, and access |
| Service baseline | Owner, lifecycle, health, logging, SLOs, and runbooks |
| Delivery baseline | CI/CD, artifact provenance, rollouts, and rollbacks |
| Documentation baseline | TechDocs, ownership docs, and operational runbooks |
| Data baseline | Classification, retention, migrations, and access |
| Plugin/integration baseline | API contracts, credentials, permissions, and support |

### 4.2. Linking Standards to Catalog Entities

Use annotations or link metadata to point from Components to standard sets, exception records, and remediation guides. Keep Catalog entities concise; store detailed content in TechDocs or an access-controlled governance system.

Example annotations:

~~~yaml
metadata:
  annotations:
    governance.example.com/standard-set: platform-baseline-2026
    governance.example.com/standard-version: "2.1"
    governance.example.com/compliance-report: https://governance.example.com/components/developer-portal
    governance.example.com/exception-record: https://governance.example.com/exceptions/EXC-1042
~~~

URLs above are examples. Never expose unrestricted internal URLs on entities if unauthorized portal users could read sensitive details.

### 4.3. Software Templates Generating Compliant Baselines

Templates should:

- Generate `catalog-info.yaml` with owner, system, and lifecycle.
- Add basic TechDocs structure.
- Include appropriate CI pipelines and security scanning.
- Provide default health endpoints, logging, and telemetry.
- Add `CODEOWNERS` or review rules.
- Initialize required governance annotations/links.
- Document how to request exceptions when the template does not fit.

Templates should not copy static standard documents into every repository only to go stale. Use versioned templates, references to current standards, and drift checks.

### 4.4. TechDocs as the Guidance Source

Each standard needs a discoverable TechDocs page containing:

- Objective, scope, and version.
- Compliance guides by service type.
- Configuration examples.
- Validation commands or pipeline checks.
- How to handle false positives.
- Exception workflow.
- Changelog and deprecation schedule.

When TechDocs builds from a repository, ensure navigation, owners, and links to authoritative sources remain accurate. Whenever a standard changes, update examples, templates, and checks together to avoid documentation drift.

### 4.5. Governance Plugins

A dedicated plugin can display:

- Applicable standard set and version for a component.
- Compliance state and last check timestamp.
- Active exceptions, owners, and expiries.
- Findings needing remediation.
- Deprecation notices affecting the component.
- Buttons to initiate requests or link to approval workflows.

Plugins must fetch status from authoritative sources via authenticated/authorized APIs. Never make frontend state authoritative or allow risk approvals to be modified via unauthenticated requests.

## 5. Managing Exceptions

An exception is a governed decision allowing a workload to deviate from one or more requirements for a bounded time. Exceptions are neither indefinite waivers nor releases of service-owner accountability.

### 5.1. When Should an Exception Be Requested?

Reasonable cases include:

- A legacy workload cannot meet a new standard before the deadline due to vendor dependencies.
- Regulatory or data-residency constraints mandate a different setup.
- Edge/device environments do not support the shared baseline.
- Migration carries downtime risks exceeding allowed change windows.
- An alternative control provides equivalent or stronger protection.

Never use exceptions to avoid routine maintenance, cover missing owners, skip reviews, or ignore known defects without a plan.

### 5.2. Required Request Fields

| Field | Purpose |
|---|---|
| Exception ID | Unique identifier |
| Requester and service owner | Requesting person and accountable team |
| Catalog entity refs | Impacted services/components |
| Standard ID/version | Specific requirement not met |
| Deviation | Exact description of the difference |
| Business/technical rationale | Why the exception is needed |
| Scope | Environment, region, data class, endpoint, or workload |
| Risk assessment | Threats, likelihood, impact, and residual risk |
| Compensating controls | Mitigating measures currently in place |
| Expiry date | Expiration date |
| Remediation plan | Steps and milestones to exit the exception |
| Evidence | Logs, scans, architecture reviews, or tests |
| Approvers | Reviewers and risk acceptors |

Requests missing scope or expiry are ineligible for approval.

### 5.3. Risk Assessment

Use a clear matrix:

| Tier | Characteristics | Suggested approval |
|---|---|---|
| Low | Minor impact, no effect on sensitive data or security boundaries | Standard owner |
| Medium | Affects one service or operational control, clear compensating controls | Platform owner and service owner |
| High | May impact production availability, integrity, or access boundaries | Domain risk owner/Security and change approver |
| Critical | Severe risk to data, tenant isolation, compliance, or platform | Executive risk acceptance process; may be rejected |

Risk tiers should not be calculated merely by multiplying likelihood × impact and auto-approving. Evaluate threat scenarios, exposure scope, detection capability, recovery capability, and compensating control effectiveness.

### 5.4. Compensating Controls

When a service cannot yet meet a standard, apply temporary risk-reducing measures:

- Network segmentation or allowlists.
- Tightened least-privilege permissions.
- Increased logging/alerting and access reviews.
- Reduced data sensitivity or stripped unnecessary data.
- Rate limits and quotas.
- Additional backup/restore testing.
- Manual approvals for privileged operations.
- Isolating workloads from public ingress.

Compensating controls need owners, verification methods, and expiries. A statement like "monitor more closely" is not an auditable control unless it names specific metrics, alerts, responders, and thresholds.

### 5.5. Approval Workflow

1. Service owner creates a request linked to Catalog entities.
2. Standard owner verifies the exact requirement and version.
3. Domain reviewers assess threats, impacts, and compensating controls.
4. Risk owner decides to accept, reject, or request more evidence.
5. If approved, record expiry, remediation milestones, and review dates.
6. Publish status in the portal respecting access permissions.
7. Notify owners ahead of expiration.
8. Upon expiry, close, renew with fresh review, or escalate.

Approvers must hold authority matching the risk tier. Creating a request or tagging `Approved` in the Catalog does not prove valid approval occurred.

### 5.6. Exception States

| State | Meaning |
|---|---|
| Draft | Being prepared |
| Submitted | Submitted |
| In review | Under evaluation |
| Approved | Approved with an expiry |
| Rejected | Denied |
| Remediation | Executing exit plan |
| Expired | Past expiration date |
| Closed | Standard met or no longer applicable |
| Revoked | Revoked prior to expiry |

`Approved` never means permanent. An exception without an expiry is invalid governance data.

### 5.7. Renewals

A renewal is a fresh decision, not an automatic extension of an old date. Requesters must:

- Update remediation status and explain delays.
- Identify newly emerged risks.
- Prove compensating controls remain active.
- Propose a new expiry and concrete milestones.
- Obtain approval matching the current risk tier.

If exceptions are repeatedly renewed, the standard owner should re-evaluate standard feasibility or invest in a shared migration path. Never let exceptions become a shadow standard.

### 5.8. Distinguishing Deviation, Exception, Waiver, and Risk Acceptance

Organizations may vary terminology, yet workflows must separate observed violations from permission grants and risk decisions:

| Concept | Meaning | Permits continuing? |
|---|---|---|
| Deviation | Actual workload differs from standard requirements | Does not grant exemption on its own |
| Exception | Time-bound decision permitting deviation within approved scope | Yes, strictly within scope and duration |
| Waiver | Formal exemption record per organizational policy; usually states exempted requirement and conditions | Only when approved by authorized authority |
| Risk acceptance | Risk owner's decision accepting residual risk after reviewing controls | Risk acceptance alone does not replace other approvals or legal obligations |
| Emergency override | Temporary measure to resolve an incident or mitigate immediate impact | Only under emergency policy, with expiry and post-review |

A scanner-detected deviation is not an exception. A risk owner stating they accept a risk is also insufficient if the standard mandates security or regulatory sign-off. Waivers and exceptions may share one workflow in an organization; what matters is clearly defining authority, scope, expiry, and auditing.

### 5.9. Emergency Exceptions and Overrides

Emergency overrides apply when action is needed ahead of normal reviews—such as temporarily permitting an integration to restore service or isolating a check causing severe false positives. They are never arbitrary shortcuts for routine requests.

Minimum process:

1. Authorized emergency responder logs incident ID, rationale, scope, and action needed.
2. Choose the shortest duration needed to contain the incident; never leave overrides without expiries.
3. Apply compensating controls and monitor continuously during the override.
4. Log actor, timestamp, before/after state, and evidence in the audit log.
5. Notify risk owner and standard owner per emergency policy.
6. Conduct post-incident review: assess residual risk, revoke/convert to a formal exception, or close.
7. If continuation is needed past the emergency window, file a standard exception with full review and approval.

If the portal is unreachable during an incident, record evidence in an approved incident system and sync back upon recovery. Never treat unaudited manual changes as valid emergency overrides.

## 6. Sample Exception Record

The example below models a legacy service unable to migrate identity providers within the current deadline:

~~~yaml
apiVersion: governance.example.com/v1
kind: StandardException
metadata:
  id: EXC-1042
  title: Temporary identity integration deviation
spec:
  component: component:default/legacy-billing
  standard:
    id: SEC-IDENTITY-004
    version: "3.0"
    requirement: workload-identity-federation
  requester: user:default/alex
  serviceOwner: group:default/billing-team
  scope:
    environments:
      - production
    regions:
      - region-a
  rationale: Vendor integration requires a staged migration.
  risk:
    tier: high
    residualRisk: medium
  compensatingControls:
    - id: network-allowlist
      owner: group:default/platform-security
      evidence: https://evidence.example.com/EXC-1042/network
    - id: credential-rotation
      owner: group:default/billing-team
      frequency: 30d
  remediation:
    plan: Migrate to federated workload identity.
    milestones:
      - date: 2027-01-15
        action: Complete vendor compatibility test
      - date: 2027-02-15
        action: Migrate production workload
  approval:
    status: approved
    riskOwner: group:default/security-risk-owners
    approvedAt: 2026-12-01
  expiresAt: 2027-03-01
~~~

This schema is conceptual for designing APIs or workflows; Backstage will not natively recognize `StandardException` without custom catalog processors/plugins and schemas. Evidence URLs are examples. Real systems must enforce read permissions, validate entity references, and audit all changes.

## 7. Changing Technical Standards

Standards evolve with threat models, cloud services, frameworks, regulations, costs, or operational practices. Yet a single change can impact hundreds of components. An RFC process identifies who is impacted and what actions they must take.

### 7.1. When Is an RFC Required?

- Changes to MUST/SHOULD requirements.
- Changes to security or identity baselines.
- Changes to CI/CD, artifact signing, or deployment requirements.
- Changes to mandatory Catalog metadata.
- Changes to Software Template structures or bootstrap workflows.
- Deprecating widely used APIs/plugins/actions or tools.
- Changes introducing significant migration work or downtime.

Typo fixes or link updates that leave contracts intact can use lightweight editorial changes, though still logged in changelogs.

### 7.2. RFC Structure

An RFC should state:

1. Problem statement and evidence.
2. Goals, non-goals, and principles.
3. Current standard and its limitations.
4. Proposed change and considered alternatives.
5. Security, privacy, reliability, cost, and developer experience impact.
6. List of impacted components/teams.
7. Compatibility and migration strategy.
8. Tooling/Template/TechDocs/plugin updates.
9. Rollout, rollback, and success criteria.
10. Owners, approvers, timeline, and communication plan.

### 7.3. Impact Analysis from the Catalog

The Software Catalog helps locate components by owner, system, lifecycle, tags, and annotations. Before changing a standard:

- Identify in-scope entities.
- Find accountable owners and groups.
- Separate `production`, `experimental`, `deprecated`, and `archived`.
- Identify templates or plugins that generated legacy patterns.
- Check dependencies or integrations relying on the changing contract.
- Flag components missing metadata as `unknown`, not implicitly compliant.

The Catalog reflects ingested data. When metadata is incomplete or entities are unregistered, impact analysis may miss targets. Supplement inventories from CI, cloud accounts, or runtime telemetry as needed.

### 7.4. Compatibility Assessment

Evaluate changes across layers:

| Layer | Question |
|---|---|
| Catalog | Do entity schemas, owners, lifecycles, or annotations change? |
| Template | Do older templates still produce valid outputs? |
| TechDocs | Do navigation, plugins, or build requirements change? |
| Plugin/API | Are endpoints, permissions, events, or data contracts breaking? |
| Identity | Do group mappings, token claims, or role bindings change? |
| CI/CD | Do pipelines, secrets, runners, or artifact policies change? |
| Runtime | Do resources, probes, networks, or deployment configs change? |
| Data | Are schemas, retention, encryption, or migrations affected? |

### 7.5. Change Classification

| Type | Example | Handling |
|---|---|---|
| Editorial | Wording/link fixes | Light review, log in changelog |
| Non-breaking | Adding guidance or optional checks | Announce and update tooling |
| Breaking | Changing required metadata or auth contracts | RFC, migration window, compatibility bridge |
| Security emergency | Revoking an exploitable integration | Emergency change, containment, post-review |

### 7.6. Transition Windows

Set deadlines based on realistic migration capacity rather than applying identical timelines to every service. Consider:

- Number of impacted components and teams.
- Release cadences and change freezes.
- Migration complexity.
- Customer/data impact.
- Platform team support capacity.
- Automation and rollback feasibility.

During transition windows, both old and new standard versions may be accepted under explicit deadlines and statuses. Never maintain two baselines indefinitely.

## 8. Standard Change Process from Proposal to Enforcement

### 8.1. Proposal and Review

1. Standard owner creates an RFC.
2. Define objectives and evidence.
3. Query the Catalog to list impacted components/teams.
4. Invite Security, SRE, Architecture, and relevant service owners to review.
5. Document feedback, decisions, and trade-offs.
6. Set effective dates, migration windows, and deprecation dates.

### 8.2. Tooling Preparation

Before the new standard takes effect:

- Update Software Templates to generate compliant new configs.
- Update TechDocs, runbooks, and example repos.
- Update CI or catalog validation policies/checks.
- Update plugins displaying compliance status and remediation guidance.
- Build adoption and exception dashboards.
- Test rules against compliant, non-compliant, and false-positive cases.

Never enable fleet-wide enforcement before testing rules and preparing finding-resolution workflows.

### 8.3. Wave-Based Rollout

Suggested rollout sequence:

1. Internal platform services.
2. Pilot teams representing diverse workloads.
3. Newly scaffolded services from Templates.
4. Production services with straightforward migrations.
5. Legacy/regulated/high-dependency services.

Each wave needs an owner, completion criteria, and escalation paths. Proceed to the next wave only when tooling, docs, and support can keep up.

### 8.4. Progressive Enforcement

| Stage | Control mechanism |
|---|---|
| Informational | Display status and guidance |
| Advisory | Warn in portal/CI without blocking |
| Required for new services | Block new creation if unmet |
| Required at release | Pipeline blocks promotion on open findings |
| Runtime enforcement | Policy blocks unsafe configurations/behaviors |

Match enforcement strictness to risk. Critical security policies may require early blocking; documentation updates often stay advisory. For approved exceptions, enforcement must verify validity, scope, and expiry rather than disabling the entire control.

### 8.5. Post-Implementation Evaluation

After the effective date, track:

- How many components migrated.
- Which findings were false positives.
- How many new exceptions were filed.
- Remediation turnaround time.
- Template adoption.
- Impact on lead times and failure rates.
- Unplanned support load across teams.

If a standard reduces safety or imposes disproportionate toil, the standard owner must revise or roll back the change through governance.

## 9. Deprecation and Retirement Plans

Deprecation announces that a capability is no longer recommended or will lose support. Retirement/removal is when the capability actually shuts down. Separate these two milestones so consumers have time to migrate.

### 9.1. Items Subject to Deprecation in the Backstage Ecosystem

- APIs/backend plugins or extension points.
- Software Templates and template actions.
- Custom organization-defined Catalog annotations or entity fields.
- TechDocs plugins, generators, or publishing workflows.
- CI actions, pipeline templates, or container base images.
- Identity provider integrations or permission policies.
- Legacy standard versions or workflows.
- Scheduled tasks, data sources, or external integrations.

### 9.2. Deprecation Notice Metadata

Every notice requires:

- Deprecation ID and affected capability.
- Owner and rationale.
- Announcement date.
- Date discouraged from new use.
- End-of-support date (if different).
- Target removal date.
- Replacement and migration guide.
- Affected consumers/components.
- Compatibility bridge if provided.
- Support channel and escalation.

### 9.3. Deprecation Stages

| Stage | Action |
|---|---|
| Announced | Publish rationale, scope, replacement, and timeline |
| Migration available | Provide tools, docs, templates, and support |
| Deprecated | Discourage for new workloads; warn existing consumers |
| Sunset scheduled | Publish support-end date and removal criteria |
| Read-only/frozen | No new features; bug/security fixes only per policy |
| Retired | Shut down or delete capability |
| Archived | Preserve docs, decisions, and artifacts needed for audits |

Never delete an API or Template immediately upon marking it deprecated. Identify active consumers and ensure migration paths exist.

### 9.4. Measuring Adoption and Usage

Do not merely count repositories. Verify:

- How frequently the template ran over a time window.
- Whether the API/plugin receives request traffic.
- Which Scaffolder templates still reference the action.
- Which Catalog entities still carry the annotation.
- Whether older TechDocs versions are still built or linked.
- Whether service owners acknowledged the notice.
- Whether migrations completed in production.

Combine static search, Catalog inventories, CI scans, runtime telemetry, and logs. Never rely on a single data source if it misses consumers.

### 9.5. Zero Observed Usage Is Not Enough to Remove

A capability may show low traffic yet remain essential for periodic workflows or disaster recovery. Before removal, confirm:

- At least one critical business cycle has elapsed.
- No hidden consumers or batch jobs remain.
- Owners confirmed readiness.
- Backups/exports or archives are complete.
- Security/legal retention obligations are met.
- Rollback or restore plans are considered.

## 10. Plan for Retiring a Software Template or Plugin

Suppose Template v1 created services lacking owners and TechDocs. Template v2 adds metadata, CI, and operational docs.

### 10.1. Announcement Phase

1. Mark Template v1 deprecated in the catalog/template docs.
2. Make v2 the default option for new projects.
3. Notify owners of repositories scaffolded from v1 if inventory exists.
4. Publish migration guides and host office hours.
5. Set a cutoff date for accepting new projects.

### 10.2. Migration Phase

- Update `catalog-info.yaml` with owner/system/lifecycle.
- Add TechDocs and runbooks.
- Align pipelines with the new template.
- Replace deprecated actions or dependencies.
- Run compliance checks and resolve findings.
- Mark migrated components in the Catalog/governance service.

### 10.3. Sunset Phase

- Block creating new repositories from Template v1.
- Keep the template read-only or archived through the published support window.
- Track remaining consumers and exceptions.
- Verify no pipelines depend on legacy actions.
- Remove Template v1 once exit criteria are satisfied.

### 10.4. Plugin/API Removal

For plugins or APIs:

- Identify impacted routes, permissions, config keys, and data stores.
- Check frontend and backend consumers.
- Provide new API versions or adapters if necessary.
- Log client/consumer usage at privacy-safe granularity.
- Publish migration guides and contract tests.
- Stop onboarding new consumers before removal.
- Archive audit-required data before dropping schemas or archiving repos.

## 11. Sample Deprecation Record

~~~yaml
apiVersion: governance.example.com/v1
kind: DeprecationNotice
metadata:
  id: DEP-2026-014
  title: Software Template v1 retirement
spec:
  capability:
    type: software-template
    name: service-template-v1
    version: "1.x"
  owner: group:default/platform-engineering
  status: announced
  announcedAt: 2026-12-01
  deprecatedAt: 2027-01-15
  newUsageBlockedAt: 2027-02-01
  removalAt: 2027-04-01
  replacement:
    name: service-template-v2
    docs: https://portal.example.com/docs/default/Component/service-template-v2
  migration:
    guide: https://portal.example.com/docs/default/Component/template-v1-migration
    supportChannel: "#platform-help"
  successCriteria:
    - all-production-components-have-owner
    - all-active-components-have-techdocs
    - no-template-v1-consumers
~~~

This structure is illustrative. Organizations must define schemas, workflows, and write permissions. Dates are sample timeline placeholders; real deadlines require approval and advance communication.

## 12. Embedding Governance into the Self-Service Experience

Developers should not have to read scattered docs to guess their next step. The portal can turn standards into guided actions.

### 12.1. On the Component Page

Display:

- Owner, system, lifecycle, and TechDocs.
- Applicable standard set/version.
- Compliance state: compliant, finding, approved exception, or unknown.
- Actionable findings and instructions.
- Exception ID, expiry, and remediation milestones.
- Relevant deprecation notices.

Unknown states must be surfaced explicitly. Missing data must never default to compliant.

### 12.2. Inside Software Templates

Templates can:

- Require owner/team and system.
- Generate schema-compliant `catalog-info`.
- Include TechDocs and CI by default.
- Pin baseline versions.
- Run validation before publishing repositories.
- Open issues or remediation tasks when fields are missing.

Never auto-create an exception merely because a user left a field blank. If a Template cannot satisfy a standard, prompt the user to state a reason and open a reviewed exception workflow.

### 12.3. Inside TechDocs

Documentation should provide:

- Current standards and versions.
- Adoption examples.
- Recent changes.
- Deprecated standards.
- Links to exception requests.
- Links to migration guides and support channels.

### 12.4. Inside Governance Plugins

Plugins can render statuses and trigger requests, while the authoritative decision engine must reside in a backend service enforcing authentication, authorization, and auditing. The backend must verify:

- Whether the requester has permissions on the component/exception.
- Whether the standard ID/version exists and is active.
- Whether the proposed expiry falls within policy limits.
- Whether the approver holds the right risk role.
- Whether evidence URLs comply with access policies.
- Whether the state transition is valid from the current state.

### 12.5. Permissions and Identity

Use Backstage identity to resolve users/groups, while explicitly mapping roles to governance permissions. Never infer approval authority merely because a user owns a component. An owner may request an exception while risk acceptance belongs to a different role.

When group memberships change, permissions must update from the source of truth. Audit logs should record actor, role/claim used, timestamp, and decision for traceability.

## 13. Automating Compliance and Drift Detection

Effective governance requires routine checks and actionable feedback.

### 13.1. Check Layers

| Layer | Example | Execution timing |
|---|---|---|
| Template validation | Owner, lifecycle, TechDocs skeleton | During service creation |
| Repository CI | `catalog-info` schema, required files, security config | Pull requests |
| Catalog processor | Entity validity and relations | Ingestion/refresh |
| Runtime inventory | Images, deployments, networks, identities | Scheduled or event-driven |
| Governance service | Exception validity, expiry, standard version | Scheduled and on portal view |
| Release gate | Critical findings, expired exceptions | Before production promotion |

### 13.2. Actionable Findings

Each finding should carry:

- Rule ID and standard version.
- Component entity reference.
- Severity/risk.
- Evidence and check timestamp.
- Remediation instructions.
- Owner.
- Due date or policy SLA.
- Exception link if applicable.

Avoid generic messages like "not compliant" lacking evidence and remediation steps.

### 13.3. Drift Detection

A service may comply at creation yet drift later due to manual config edits, outdated pipelines, or plugin changes. Combine:

- Git repository scans.
- Catalog entity metadata.
- Runtime/cloud inventories.
- CI policy results.
- Secret/identity config states.
- Versions and artifact provenance.

Every source needs a freshness timestamp. Stale data or collector failures must render as `unknown`, never `pass`.

### 13.4. Do Not Block Everything Immediately

Before enabling hard enforcement:

1. Run in audit-only mode.
2. Measure false positives and coverage.
3. Refine rules or documentation.
4. Notify affected teams.
5. Enforce on new services first.
6. Expand to production after the migration window.

Critical security controls may require earlier enforcement, while still maintaining an emergency exception path and an on-call responder for false positives.

## 14. Tracking Exception Debt and Adoption

Exceptions represent a form of governance debt. Rising exception counts or ages signal unrealistic standards, missing tooling, or teams lacking migration bandwidth.

### 14.1. Suggested Metrics

| Metric | Interpretation |
|---|---|
| Active exceptions | Count of currently valid exceptions |
| Expired exceptions | Count of overdue unclosed exceptions |
| Exception age | Age since approval date |
| Renewal rate | Percentage of exceptions renewed |
| High-risk exception count | Open high-risk exceptions |
| Remediation completion | Completed milestones |
| Standard adoption | Percentage of in-scope components passing |
| Unknown coverage | Percentage of components lacking evaluation data |
| Template adoption | Percentage of new services using current templates |
| Deprecation migration | Percentage of consumers off legacy capabilities |

### 14.2. Slicing by Owner and Standard

Group exceptions by:

- Standard ID/version.
- Service owner/team.
- Risk tier.
- Environment/region.
- Reason category.
- Expiry bucket.

If multiple teams request exceptions for the same standard, revisit the standard or provide platform tooling support. If one service repeatedly renews, review its remediation plan and ownership.

### 14.3. Avoiding Wrong KPIs

Never set a "zero exceptions" mandate at all costs. That encourages teams to conceal deviations or under-report risks. Better goals ensure exceptions have owners, expiries, valid risk acceptance, verified compensating controls, and progressing remediation.

Similarly, never measure deprecation success solely by deleted capabilities. Track migrated consumers, post-migration errors, and adoption of the replacement.

## 15. Auditing, Security, and Data Protection

Governance records can reveal vulnerabilities, architecture details, dependencies, data classifications, or security controls. Protect both the data and state-transition permissions.

### 15.1. Audit Events

Record:

- Actor and identity/group context.
- Action and object ID.
- Before/after values or diffs.
- Timestamp and request/correlation ID.
- Rationale/ticket.
- Reviewer/approver and decision.
- Evidence references.
- Config/schema version.

Audit logs should be append-only or integrity-protected. Never let a requester erase the record of a rejected exception.

### 15.2. Protecting Evidence

- Never store passwords, tokens, or private keys inside exception records.
- Mask personal data and unnecessary customer data.
- Link to RBAC-protected evidence repositories.
- Apply retention per policy.
- Log who viewed or exported sensitive dossiers when required.
- Never expose detailed security findings across the Catalog to every user.

### 15.3. Separation of Duties

For high-risk cases:

- Requesters never self-approve.
- Service owners confirm remediation plans.
- Risk owners accept residual risk.
- Security/architecture reviewers provide expert assessments.
- Change approvers verify controlled rollouts.

Emergency actions may require fast decisions, yet must be audited and reviewed post-incident.

## 16. Runbook: New Standard Impacting Multiple Services

### 16.1. Before Publishing

1. Pin standard ID/version and owner.
2. Author RFC covering rationale, scope, and compatibility.
3. Query the Catalog and supplemental inventories.
4. Categorize components by impact level.
5. Inspect Templates, TechDocs, plugins, and CI policies.
6. Set effective dates, deadlines, and exception workflows.
7. Prepare migration guides, support channels, and dashboards.
8. Test rules on compliant, non-compliant, and unknown fixtures.

### 16.2. At Publication

1. Publish the standard and changelog.
2. Set the new version in the portal.
3. Notify affected owners/groups.
4. Enable informational/advisory checks.
5. Host Q&A/office hours for wide-reaching changes.
6. Monitor exception requests and false positives.

### 16.3. During the Migration Window

1. Track adoption and remediation milestones.
2. Support service owners facing tough dependency migrations.
3. Review exceptions according to risk tier.
4. Update templates/docs as issues surface.
5. Never bulk-renew without individual reviews.
6. Prepare enforcement for the next wave.

### 16.4. After the Effective Date

1. Verify compliance against latest data.
2. Escalate expired exceptions and critical findings.
3. Evaluate SLOs/developer experience.
4. Close the RFC with outcomes and follow-ups.
5. Schedule periodic standard reviews.

## 17. Runbook: Deprecating a Capability

1. Confirm owner and rationale for retirement.
2. Confirm replacement is ready.
3. Identify consumers via Catalog, source scans, and runtime telemetry.
4. Classify consumers by criticality.
5. Publish timeline and migration guide.
6. Stop onboarding new consumers.
7. Provide adapters/tooling if needed.
8. Monitor migration progress and unblock owners.
9. Confirm zero usage across a critical cycle.
10. Archive/export audit-required data.
11. Remove capability within a change window.
12. Monitor post-removal errors and keep rollback options if feasible.
13. Archive docs, changelogs, and decision records.

If an unknown consumer surfaces prior to removal, halt destructive steps, assess impact, and update the inventory. Never ignore a consumer simply because it lacks a Catalog owner.

## 18. Example Workflow from Request to Decision

A service wants to retain static credentials for 60 more days because a vendor does not yet support workload identity.

**Step 1 — Request:** the service owner submits an exception for standard `SEC-IDENTITY-004`, scoped strictly to production region A, with an end date and migration milestones.

**Step 2 — Review:** the security reviewer evaluates credential exposure, rotation, and network paths; the standard owner verifies the requirement version.

**Step 3 — Decision:** the risk owner may approve 30 days initially, requiring an allowlist, secret manager, 7-day rotation, and alerts on unexpected source usage. The 60-day mark must undergo re-evaluation rather than automatic approval.

**Step 4 — Portal:** the Catalog entity links to the exception ID; the governance plugin shows `approved`, expiry, and owner. TechDocs describes migration steps.

**Step 5 — Review:** automation alerts prior to expiry; the service owner updates milestones. Once migration finishes, close the exception and update compliance. If unfinished, submit a renewal with a fresh risk review.

**Step 6 — Audit:** the decision log retains actor, approver, scope, controls, evidence, and expiry.

This workflow demonstrates combining Catalog, TechDocs, and plugins; the approval backend must be built and secured separately.

## 19. Lab Exercise: Updating a Standard and Retiring Template v1

Perform this in a Backstage lab or test repository. Never alter production policies or delete active templates without change approval.

### Scenario

The Platform team decides to update the service baseline:

- Every production Component must have a valid owner.
- Active Components must have TechDocs or an operational documentation link.
- Services must declare lifecycle and system.
- Template v1 will be replaced by Template v2 providing these defaults and files.

### Part A — Create the Standard

1. Write standard ID, version, owner, rationale, and scope.
2. Define MUST/SHOULD/MAY requirements.
3. Provide passing and failing `catalog-info.yaml` examples.
4. Define checks for owner, lifecycle, system, and TechDocs.
5. Define exception fields, risk tiers, and expiries.

### Part B — Impact Analysis

1. Find Catalog Components missing owners or TechDocs.
2. Group into `production`, `experimental`, and `archived`.
3. Record owning teams for each group.
4. Identify which Templates generated legacy entities.
5. Mark components missing inventory data as `unknown`.

### Part C — Exception Workflow

1. Submit a request for one legacy service.
2. Specify scope, risk, compensating controls, and expiry.
3. Assign appropriate reviewers and risk owners.
4. Simulate approve/reject/renew/expire transitions.
5. Verify the portal enforces access permissions on displayed data.

### Part D — Template Deprecation

1. Mark Template v1 deprecated and announce replacement v2.
2. Update v2 to scaffold owner, system, lifecycle, and TechDocs.
3. Write a migration guide for legacy repositories.
4. Add validation in CI or workflows.
5. Track remaining consumers using v1.
6. Define cutoff criteria for new projects and the removal date.

### Part E — Change Rollout

1. Write an RFC and impact analysis.
2. Run the policy in audit-only mode.
3. Fix false positives.
4. Test on internal services.
5. Expand to pilot teams.
6. Measure adoption, exception debt, and lead time.
7. Record the decision to promote, hold, or roll back.

### Deliverables

- Standard document with ID/version/owner/scope.
- RFC and impact analysis.
- One complete exception record.
- Catalog entity with governance metadata/links.
- Template v2 and migration guide.
- Deprecation notice for Template v1.
- Adoption/exception tracking dashboard or table.
- Decision log and runbooks.

### Completion Criteria

- Standard clearly distinguishes MUST/SHOULD/MAY with verifiable checks.
- Exception specifies scope, expiry, risk owner, and compensating controls.
- Requesters do not self-approve high-risk exceptions.
- Catalog entities link to standards and exception records.
- New template generates baseline-compliant metadata and docs.
- Deprecation includes replacement, consumer inventory, and timeline.
- Enforcement is phased and handles unknown/false positives.
- Audit trails and close/renew/revoke flows exist.

## 20. Platform Governance Checklist

### Standards

- [ ] Has ID, owner, version, and purpose.
- [ ] Scope and workload types described.
- [ ] MUST/SHOULD/MAY applied consistently.
- [ ] Examples, validators, and remediation documented.
- [ ] Exception workflow and review cadence exist.
- [ ] Templates, TechDocs, and CI reference the same version.

### Exceptions

- [ ] Request specifies service owner and Catalog entity.
- [ ] Standard ID/version and deviation are accurate.
- [ ] Scope, rationale, and risk assessment are complete.
- [ ] Compensating controls have owners and evidence.
- [ ] Risk owner/approvers hold proper authority.
- [ ] Expiry, milestones, and reminders are set.
- [ ] Renewals undergo fresh review.
- [ ] Expired/revoked/closed states reflect accurately in the portal.

### Standard Changes

- [ ] RFC includes problem statement and impact analysis.
- [ ] Consumers discovered via Catalog and supplemental inventories.
- [ ] Compatibility and migration strategies tested.
- [ ] Templates, plugins, TechDocs, and policies updated.
- [ ] Effective date and migration window announced.
- [ ] Enforcement scales progressively by risk.
- [ ] Rollback and post-change reviews exist.

### Deprecation

- [ ] Owner, rationale, replacement, and timeline documented.
- [ ] Consumer inventory is trustworthy.
- [ ] Migration guide and support channel ready.
- [ ] New consumer onboarding blocked prior to removal.
- [ ] Usage verified across critical business cycles.
- [ ] Audit-required data/evidence archived.
- [ ] Removal has change approval and verification.

### Portal and Security

- [ ] Catalog ownership and lifecycles are valid.
- [ ] TechDocs displays active standards.
- [ ] Templates generate compliant defaults.
- [ ] Governance plugins fetch data from authenticated backends.
- [ ] Permissions separate requesters, reviewers, and risk owners.
- [ ] Audit logs protect integrity.
- [ ] Unknown/stale data is never treated as compliant.
- [ ] Evidence and exception records do not leak secrets/PII.

**Operating principle:** standards require owners, versions, and verifiable checks; exceptions require scope, compensating controls, a risk acceptor, and an expiration date; standard changes require RFCs and migration windows; deprecations require consumer inventories, replacements, and removal criteria. Backstage surfaces these decisions to the right service owners through Catalog, Templates, TechDocs, and plugins, while decision integrity must be protected in backend workflows and audit systems.
