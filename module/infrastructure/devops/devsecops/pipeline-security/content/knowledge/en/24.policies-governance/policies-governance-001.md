# Separating Responsibilities Across Development, Platform, Operations, and Security Teams

Securing a CI/CD pipeline is a cross-cutting responsibility spanning multiple teams. Development owns source code, build definitions, and change quality; the platform team operates runners, identity integrations, registries, and CI services; operations is responsible for stability, environment configuration, and deployment execution; and security defines policies, assesses risks, and verifies controls. If responsibility boundaries are unclear, a critical control can lack an owner, multiple teams may assume another team is handling it, or one team may modify and self-approve privileged actions.

Separating responsibilities does not mean splitting the pipeline into isolated silos. Teams share accountability for security outcomes, yet each activity requires an ultimate accountable party, executors, consulted parties, and informed parties. The RACI model clarifies roles; a decision-rights matrix defines who can approve exceptions, policy changes, or privileged deployments; and an escalation mechanism defines how to resolve disagreements or incidents that exceed a single team's scope.

This lesson guides you through designing a responsibility model for a CI/CD pipeline, from source and workflows to runners, dependencies, secrets, artifacts, security gates, and production deployments. It focuses on boundaries between development, platform, operations, and security; distinguishing ownership from execution permissions; enforcing separation of duties; managing risks and exceptions; building a RACI; and establishing handoffs, audits, and periodic reviews.

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why clear ownership and decision rights must be defined in pipeline security.
- Distinguish Responsible, Accountable, Consulted, and Informed in the RACI model.
- Define the roles of development, platform, operations, security, and the service owner.
- Separate modification, operation, approval, and auditing permissions.
- Design separation of duties for source changes, releases, policies, and production deployments.
- Build a RACI by CI/CD activity and trust boundary.
- Handle shared responsibility when using platform services, vendors, or shared runners.
- Specify authority for risk acceptance, waivers, break-glass access, and escalation.
- Link responsibilities to evidence, audit logs, KPIs/KRIs, and action items.
- Review the model when architecture, teams, or processes change.

## 1. Why Separating Responsibilities Matters

### Ambiguous Responsibility Creates Control Gaps

A pipeline can consist of dozens of workflows and services. During an incident or risky change, common questions arise:

- Who is responsible for locking a runner suspected of compromise?
- Who owns the workload identity issuance policy?
- Who decides whether a vulnerability can receive a waiver?
- Who ensures a release artifact cannot be overwritten?
- Who approves a production deployment?
- Who verifies that the scanned digest matches the digest running at runtime?
- Who updates the threat model after an incident?
- Who is responsible when a shared CI service experiences an outage?

If the answer is "the CI team," "the security team," or "the application team" without a specific role, work can be delayed or carried out by someone without proper authority. Risk increases when one group operates a tool without owning the policy, or when one group owns an application without controlling the runner and registry.

### Shared Outcome, Explicit Ownership

Pipeline security is a shared outcome. However, each activity must have a single ultimate owner accountable for ensuring the activity is completed and evidenced.

For example:

- Development is responsible for the service's source code, declared dependencies, and build definitions.
- The platform team is responsible for the runner platform, CI control plane, registry service, and platform-provided identity integrations.
- Operations is responsible for target environments, rollouts, health, and post-deployment operations.
- Security is responsible for security policies, risk frameworks, threat reviews, and independent verification.
- The service owner is ultimately accountable for the service's risks and outcomes, even when controls are provided by other teams.

Do not offload all security responsibility onto the security team. Security defines and advises on policies, while system-owning teams must still implement, operate, and maintain controls within their scope.

### Clear Boundaries Reduce Over-Privileged Access

When permissions and ownership are explicit, you can restrict:

- Who can modify workflows and who can approve workflow changes.
- Who can configure runners and who can access running workloads.
- Who can issue secrets and who can consume secrets.
- Who can push artifacts and who can promote artifacts.
- Who can change security gates and who can grant waivers.
- Who can grant production access and who executes deployments.

No principal should hold all permissions simply because teams have not agreed on who performs each step.

## 2. Principles for Designing a Responsibility Model

### One Clear Accountable Party per Activity

In RACI, each activity should have a single Accountable (A) role that bears final responsibility for the outcome. Multiple Responsible (R) roles may execute the work together, but multiple groups should not be listed as A for the same decision without a clear tie-breaking mechanism.

If responsibility needs to be split across domains, decompose the activity into smaller decisions. For example, "releasing a service" can be split into:

- Confirming source and build candidate.
- Verifying security evidence.
- Approving the release.
- Executing promotion.
- Approving the production deployment.
- Executing the rollout and confirming health.

Each activity has its own owner and decision authority.

### Ownership Must Match Control Capability

Do not assign responsibility to a team if it lacks the permissions or resources to fulfill it. If development is responsible for securing workflows but lacks permissions to configure required reviews, branch protection, or identity claims, identify the control owner on the platform side and make the service owner accountable for ensuring the configuration is applied.

The model should explicitly state:

- Who is accountable for the outcome.
- Who has permission to change the configuration.
- Who approves sensitive changes.
- Who operates and responds to failures.
- Who performs independent verification.
- How teams coordinate when permissions span multiple systems.

### Least Privilege and Separation of Duties

Responsibility does not equate to admin access. Each role receives only the permissions it needs:

- A developer can edit source and workflows within the repository scope.
- A platform operator manages runners/registries but does not automatically hold release approval authority for every service.
- A security reviewer can verify policies but does not necessarily have deployment permissions.
- A production operator has permission to execute an approved rollout but cannot alter a signed artifact.
- A risk owner can accept residual risk within their authority, but cannot modify evidence.

### Decision Rights Must Be Bounded

For each type of decision, define:

- Scope: repository, service, environment, or organization-wide.
- Risk level: standard, high, critical, or emergency.
- Required approver: which role is authorized.
- Evidence: information required before deciding.
- Validity: duration, release, or change request covered.
- Escalation: who resolves disagreements.

Do not use a single blanket approval permission for every type of change.

## 3. Core Roles in the CI/CD Pipeline

### Development Team (Development)

Development owns application logic and changes produced by the service repository. Typical responsibilities:

- Protecting source code, branches, pull requests, and code reviews.
- Maintaining build/test definitions in the repository.
- Pinning dependencies, actions, plugins, and base images per policy.
- Preventing secrets from entering source, image layers, logs, or artifacts.
- Remediating findings in code and dependencies.
- Providing SBOMs, build metadata, and release notes when required by process.
- Ensuring tests are bound to the exact commit/artifact.
- Maintaining service-owned deployment configuration.
- Coordinating with security and platform when trust boundaries change.
- Providing an on-call owner during releases or incidents.

Development does not unilaterally grant production policy exceptions without risk authority. Having code merge permissions also does not automatically grant publish or production deploy permissions.

### Platform Team (Platform/CI Platform)

The platform team provides and operates shared services so pipelines run securely:

- CI orchestrator, runner fleet, and runner images.
- Runner isolation, ephemeral lifecycles, and network boundaries.
- Identity federation, workload identity integrations, and token brokers.
- Artifact registries, package proxies, and caching services.
- Signing/provenance infrastructure if owned by the platform.
- Secret integrations and secure variable delivery.
- Logging, audit pipelines, and telemetry.
- Platform policy enforcement and service availability.
- Backups, recovery, capacity, and patching for platform services.

The platform team is responsible for the control plane and shared configurations under its management. It should not alter a service's business policies or accept risk on behalf of the service owner.

### Operations Team (Operations/SRE/Release Operations)

Operations is responsible for target environments and deployment execution:

- Managing environments, clusters/accounts, namespaces, and deployment targets.
- Maintaining rollouts, rollbacks, health checks, and operational runbooks.
- Verifying change windows, maintenance windows, and readiness.
- Monitoring runtime, availability, and drift.
- Managing incident response within operational scope.
- Checking deployment records and runtime artifact digests.
- Coordinating production access grants via JIT mechanisms.
- Ensuring actual changes match the approved change-set.
- Managing backups/restores and migration impact within its domain.

Operations must not bypass security gates simply to meet availability targets. In an emergency, use the defined break-glass procedure and record an audit trail.

### Security Team (Security/Product Security/DevSecOps)

Security defines requirements and helps verify risks:

- Maintaining security baselines and pipeline policies.
- Building threat models and reviewing trust boundary changes.
- Defining required security gates and severity thresholds.
- Guiding SAST/SCA/secret/container/IaC scanning.
- Verifying provenance, signatures, SBOMs, and supply-chain controls.
- Reviewing privileged access, identities, and exceptions.
- Advising on incident response and compromise investigations.
- Evaluating residual risk and recommending remediation.
- Independently verifying control enforcement.
- Tracking trends, policy drift, and action items.

Security does not replace the responsibilities of development, platform, or operations. Security may define mandatory conditions and exercise risk-acceptance authority per governance, but controls must be implemented and operated by the system owners.

### Service Owner and Product Owner

The service owner holds overall accountability for the service, including risk, reliability, release readiness, and cross-team coordination. The product owner may own business priorities and accept product impact, but does not automatically hold authority to accept security risk beyond delegated limits.

Explicitly designate who serves as:

- Service accountable owner.
- Technical owner.
- Operational owner/on-call.
- Security contact.
- Release approver.
- Risk acceptance authority.

Ensure these roles do not exist solely on an org chart without designated backups when someone is unavailable.

### Risk Owner, Approver, and Incident Commander

These roles hold distinct decision authorities:

- **Risk owner:** accepts residual risk within delegated limits.
- **Approver:** approves a specific change or release.
- **Incident commander:** coordinates incident response and makes emergency decisions under incident authority.
- **Control owner:** ensures a control is designed, operated, and evidenced.
- **Auditor/reviewer:** performs independent assessment without modifying the evidence or control under review.

In small organizations, one individual may hold multiple roles, but appropriate separation of duties must be preserved for sensitive actions.

## 4. RACI and How to Use It

### Four Types of Responsibility

| Code | Role | Meaning |
|---|---|---|
| R — Responsible | Executor | Performs the work or operates the process |
| A — Accountable | Ultimate owner | Accountable for the outcome and final decision |
| C — Consulted | Subject-matter input | Provides expertise or review before a decision |
| I — Informed | Notified stakeholder | Receives updates after or during execution |

A RACI is not a list of system permissions. Someone can be R without having approval rights; someone who is C does not hold veto power unless specified by policy. Technical permissions must be enforced separately via IAM, branch protection, registry ACLs, approval services, and deployment controls.

### Rules for Building a RACI

- Each activity has a single A.
- There is at least one R for every actionable activity.
- C is reserved for parties that must be consulted before a decision; avoid making every team C.
- I receives information without blocking approval.
- RACI describes concrete activities rather than broad process names.
- Distinguish control owners from service owners.
- Escalate when A lacks the authority or resources to act.
- Record roles instead of individual names so the model survives staffing changes.
- Assign primary and backup owners for critical activities.
- Review the RACI when architecture, organization, or vendors change.

### General RACI Example

Columns: DEV = development; PLAT = platform; OPS = operations; SEC = security; SVC = service owner.

| Activity | DEV | PLAT | OPS | SEC | SVC |
|---|---|---|---|---|---|
| Protect source and review code | R | C | I | C | A |
| Maintain service workflows | R | C | I | C | A |
| Operate runner platform | C | A/R | I | C | I |
| Configure runner trust tiers | C | R | I | A | I |
| Pin service dependencies | R | C | I | C | A |
| Operate dependency proxy | I | A/R | I | C | I |
| Manage service secrets | R | R* | C | C | A |
| Operate shared secret broker | I | A/R | C | C | I |
| Define security baseline | C | C | C | A/R | I |
| Remediate code findings | A/R | C | I | C | I |
| Manage artifact registry service | I | A/R | C | C | I |
| Publish service artifacts | R | C | I | C | A |
| Approve standard release | C | I | C | C | A/R |
| Operate production environment | I | C | A/R | C | I |
| Approve production deployment | C | I | R | C | A |
| Verify security gates | R | R | C | A | I |
| Accept security risk | C | I | C | R/C | A* |
| Coordinate incident | C | R | R | R | A* |
| Update threat model | C | C | C | R | A |

`*` Role A must map to actual authority. Risk acceptance may belong to a delegated risk owner rather than defaulting to the service owner. An incident commander may hold A during an incident under incident command policy. Secret management should separate owners of the secret value, the secret platform, and usage permissions.

This table is a starting example, not a mandatory RACI for every organization. Before adopting it, replace roles with your actual organizational structure, verify a single A per activity, and explicitly define approve/revoke rights.

## 5. Separating Ownership Across the CI/CD Lifecycle

### Source and Workflows

| Activity | Primary Ownership | Coordination |
|---|---|---|
| Source code and code review | Development | Security advises on rules; service owner accountable |
| Branch protection and repository policy | Repo/service owner or platform per governance model | Security defines baseline |
| Service workflow definitions | Development | Platform provides reusable workflows; security reviews trust boundaries |
| Shared reusable workflows/actions | Platform team or shared component owner | Security reviews; consumer teams pin versions |
| Third-party action approval | Platform/security per policy | Development evaluates need |
| Workflow permission scope | Workflow owner | Platform enforces token claims; security reviews |

Development is responsible for workflow logic introduced into its repositories. The platform team is responsible for execution mechanisms and the control plane. Security defines minimum requirements and inspects permission paths.

### Runners and Execution Environments

- Platform owns the runner fleet, image baselines, patching, ephemeral lifecycles, and isolation.
- Development is responsible for scripts/build commands and ensuring jobs do not introduce malicious code or out-of-scope actions.
- Operations coordinates network routes and environment requirements when runners access operational systems.
- Security defines trust tiers, hardening baselines, isolation requirements, and tests.
- The service owner accepts residual risk within delegated authority.

If runners are vendor-managed, the platform team must still define shared responsibility, contracts, evidence, and vendor-incident response procedures.

### Dependencies, Caches, and Artifacts

- Development pins dependencies and remediates application dependency vulnerabilities.
- Platform operates proxies, registries, caches, and permission boundaries.
- Security defines allowed sources, scanning policies, provenance, and immutable release requirements.
- Operations verifies actual digests during deployment and maintains deployment inventory.
- The service owner is accountable for release risk and artifact lifecycle.

Do not assign generic "dependency management" to the platform team if only development knows which dependencies an application uses. Conversely, do not assign full registry security to development if ACLs and the registry service belong to the platform team.

### Secrets and Identity

Distinguish:

- Secret owner: responsible for purpose, rotation, and valid consumers.
- Secret platform owner: operates the secret manager/broker, auditing, and availability.
- Identity owner: manages issuers, audiences, federation trust, and role mappings.
- Workflow owner: declares minimal identity requirements in jobs.
- Security: defines policies and reviews privileges.
- Operations: manages secret/identity bindings in runtime environments.

Do not let developers create long-lived production credentials simply because a pipeline needs to deploy. Prefer short-lived workload identities scoped by job and environment.

### Security Gates and Policies

- Security owns baselines, thresholds, and mandatory evidence definitions.
- Platform implements policy enforcement in the CI control plane, registry, identity broker, or admission controller.
- Development remediates findings and supplies application context.
- Operations verifies gates at deployment boundaries and coordinates when gates affect operations.
- The service owner is accountable for ensuring the service does not release when mandatory gates have not passed.

If a policy engine fails, the platform team owns availability; security defines fail behavior; the service owner and operations must not bypass gates unilaterally to push a release through.

### Releases and Deployments

- Development produces release candidates and metadata.
- Security verifies evidence and risk policies.
- The release approver authorizes a specific payload.
- The platform promotion service transfers the exact digest.
- Operations executes the rollout and verifies health.
- The service owner is accountable for service outcomes.
- Auditors/reviewers inspect post-deployment records.

Separate the artifact producer, approver, and executor. Approvals must bind to the digest, config revision, scope, and expiry; the executor receives only a JIT credential for the exact approved action.

## 6. Distinguishing Control Owner, Service Owner, and Operator

### Control Owner

The control owner is responsible for a specific control:

- Describing objectives and scope.
- Designing enforcement mechanisms.
- Defining evidence and logging.
- Maintaining configuration and tests.
- Tracking failures, drift, and exceptions.
- Evaluating effectiveness and driving improvements.

For example, the platform owner may be the control owner for ephemeral runners; the security owner for provenance policy; and the registry owner for immutable release repositories.

### Service Owner

The service owner holds overall accountability for service risk and outcomes:

- Identifying owners for relevant controls.
- Ensuring dependencies and shared services are governed.
- Prioritizing remediation.
- Accepting residual risk within authority.
- Ensuring release readiness and operational ownership.
- Coordinating incidents and post-incident actions.

The service owner does not necessarily operate every control directly, but must verify that controls have owners and evidence.

### Operator

An operator executes routine tasks or runbook actions:

- Running approved deployments.
- Monitoring health and alerts.
- Handling queues or outages.
- Revoking credentials per incident procedures.
- Performing rollbacks or containment within authority.

Operators must not unilaterally alter policies or accept risk outside delegated authority. If a runbook does not cover a situation, escalate rather than self-expanding permissions.

### Do Not Confuse Operational Access with Risk Ownership

A team with permission to restart runners does not automatically have authority to accept the risk of unverified runners. A team with deployment permissions does not automatically have authority to bypass security gates. A team administering a registry does not automatically decide which artifacts are released.

Operational permissions and risk-acceptance authority must be documented separately.

## 7. Separation of Duties for Sensitive Decisions

### Source Changes and Workflow Changes

For workflow changes that can expand permissions or alter trust boundaries:

- An author creates the change.
- Reviewers evaluate logic and permissions.
- Security/platform reviewers participate when runners, tokens, secrets, or deployment scopes change.
- An authorized maintainer merges the change.
- The control plane enforces required reviews and branch protection.

Do not let a workflow decide whether that same workflow has been reviewed. Required checks must come from trusted services and identities.

### Build, Signing, and Release

Separate:

- Build principal producing artifacts and provenance.
- Signing service verifying builder claims before signing.
- Scanner/verifier evaluating the artifact.
- Release approver authorizing the digest and evidence.
- Promotion principal moving the artifact to the release repository.
- Deploy principal reading only the artifact and executing the rollout.

Do not share a single token capable of building, signing, overwriting, and deploying. If one component is compromised, its permissions should not suffice to complete the entire release chain.

### Policies and Exceptions

- Policy authors must not self-approve changes that weaken critical controls.
- Security reviewers check policy semantics and tests.
- Platform deploys policy bundles under change control.
- Risk owners accept residual risk within their authority.
- Auditors/reviewers verify independently.

Waivers require a specific finding/digest/scope/expiry. Change authors must not self-approve waivers for their own changes when policy requires independence.

### Production Access

- Approvers authorize the payload and environment.
- Credential brokers issue JIT identities.
- Deployment services execute strictly within scope.
- Admission/controllers verify artifacts and policies.
- Operations verifies the rollout and runtime digest.
- Audit stores record approvers, executors, and resource changes.

Do not share an approver's user credential with a runner. Do not grant standing admin access merely to run a deployment.

## 8. Decision-Rights Matrix

### Defining Who Has Decision Authority

RACI describes work participation; a decision-rights matrix defines who makes the final decision. The two matrices complement each other without replacing one another.

| Decision | Proposer | Reviewer | Decision Maker | Conditions |
|---|---|---|---|---|
| Service workflow change | Development | Platform/Security when affecting trust | Repo/service maintainer | Review and required checks |
| Runner baseline change | Platform | Security/Operations | Platform owner per policy | Hardening tests and rollout |
| Security threshold change | Security | Service/platform owners | Security policy authority | Impact review and versioned tests |
| Publish release candidate | Development | Automated gate/Security | Release policy engine | Provenance and scans pass |
| Promote production artifact | Release service | Security/Operations | Release approver or policy | Digest, evidence, and approval |
| Production deployment | Release/Operations | Security/Service owner | Authorized production approver | Valid change payload and scope |
| Risk acceptance | Service owner/risk owner | Security/Control owner | Delegated risk authority | Scope, expiry, and compensating controls |
| Break-glass | Incident commander/operator | Security/Platform | Emergency authority | Incident ID, least privilege, audit |
| Revoke compromised identity | Security/Platform | Incident commander | Identity/control owner per runbook | Containment priority |

Specific role names must be defined in organizational governance. When a decision spans multiple domains, designate a decision owner and escalation path so approvals do not stall.

### Authority Must Be Bounded

Each authority definition must specify:

- Decision type.
- Maximum risk level.
- Environment and service scope.
- Approve/deny/revoke rights.
- Delegation rules.
- Backup approver.
- Required evidence.
- Expiry or review date.
- Escalation path.

Do not infer security authority from generic job titles like manager. Permissions must be explicitly granted in the approval service and IAM.

## 9. Shared Responsibility with Platform Services and Vendors

### Using Shared Services Does Not Eliminate Consumer Responsibility

When CI runners, registries, secret managers, or scanners are shared services, responsibility is split:

- The provider/platform operates the service and control plane.
- Consumer teams configure proper scopes and use the service correctly.
- Security defines baselines and evaluates assurance.
- The service owner confirms the dependency aligns with service risk.
- Operations integrates the service into operational workflows.

For example, the platform secures the registry service, yet the service team must still pin digests and restrict workflow package permissions. A scanner provider may guarantee uptime, yet the service owner remains accountable for not releasing when required scan evidence is missing.

### Evaluating Vendors and External Services

When a critical tool is vendor-provided:

- Identify what data is sent externally.
- Identify identities and permissions the vendor can use.
- Determine processing/storage locations and retention.
- Review security assurances and incident notification terms.
- Define SLAs, support escalation, and evidence access.
- Define outage/fallback options.
- Assess log and artifact export capabilities.
- Define integration revocation procedures upon contract termination.

Do not treat vendor certifications or reports as proof that internal configurations are secure. Consumers must still verify integrations, permissions, and data flows.

### Shared Responsibility Matrix

| Control | Platform/provider | Consumer/development | Security | Operations |
|---|---|---|---|---|
| Runner host patching | A/R | I | C | I |
| Workflow permissions | C/enforce | A/R | C | I |
| Registry availability | A/R | I | C | C |
| Package provenance | C/tooling | R | A/policy | I |
| Artifact digest pinning | C/guidance | R | C | R at deploy |
| Secret broker security | A/R | R for usage scope | C | R for runtime binding |
| Production change approval | I | R for change payload | C | R for execution readiness |
| Runtime health | C/platform | C/service behavior | I/C | A/R |

Adapt this matrix to actual contracts and architectures. For managed services, distinguish provider-operated controls from consumer-configured controls; never assume a provider owns the entire security outcome.

## 10. Cross-Team Handoff Processes

### Handoffs Require Clear Inputs and Outputs

An effective handoff is more than passing a ticket. It must include:

- Service/repository and owner.
- Incident/change/release ID.
- Artifact digest and config revision.
- Environment/resource scope.
- Evidence and policy decision.
- Completed items and open items.
- Risks/residual risk.
- Credentials/permissions to grant or revoke.
- Runbook and rollback plan.
- Recipient and acknowledgement timestamp.

Handoffs must require explicit acknowledgement from the receiving team for work with production or security impact.

### Example Handoff from Development to Platform

Development provides:

- Workflow change and revision.
- Required runner capabilities.
- Dependency/source access requirements.
- Expected artifact types and outputs.
- Test evidence and known limitations.

Platform confirms:

- Runner class and network scope.
- Identity/permission mapping.
- Registry destination.
- Logging/telemetry.
- Isolation and capacity.
- Platform constraints consumers must follow.

### Example Handoff from Security to Service Owner

Security provides:

- Finding and evidence.
- Policy clause and severity/risk context.
- Remediation recommendation.
- Pass/fail or waiver conditions.
- Due date/SLA per policy.

Service owner confirms:

- Remediation owner.
- Target date.
- Compensating controls.
- Risk acceptance if within authority.
- Completion evidence and re-test plan.

### Example Handoff from Release to Operations

Release pipeline provides:

- Artifact digest and provenance reference.
- Security gate decision.
- Approval payload digest.
- Deployment configuration/plan digest.
- Environment and resource scope.
- Rollout/rollback instructions.

Operations verifies:

- Approval is still valid.
- Target matches scope.
- JIT credentials are issued.
- Runtime digest matches.
- Health and audit records are updated.

## 11. Escalation and Resolving Disagreements

### When Teams Disagree

Example disputes:

- Development wants to continue a release despite a scanner error.
- Operations wants to roll back, while the service owner worries about business impact.
- Platform wants to shut down a runner pool, while application teams need capacity.
- Security requires credential rotation, while platform lacks an automated procedure.
- A risk owner wants a waiver, while the control owner believes mitigations are insufficient.

An escalation process should define:

1. Recording the disputed decision and supporting evidence.
2. Identifying the decision owner per policy.
3. Assessing impact and deadlines.
4. Identifying safe actions that may proceed.
5. Routing to the appropriate risk/security/incident authority.
6. Recording the decision, rationale, scope, and expiry.
7. Notifying affected teams.
8. Tracking follow-up actions after the decision.

Do not resolve disagreements by granting temporary access to the requester and reviewing later.

### Principle When a Decision Is Missing

For sensitive actions, if no authorized approver is available or required evidence is missing, hold or block the action per policy. Steps with no side effects and no privilege expansion may proceed if safely isolated.

### Escalation SLAs

Define response times for:

- P1/security incidents.
- Production deployment blocks.
- Credential compromises.
- Required scanner outages.
- Risk waiver requests.
- Runner/registry outages.
- Critical policy changes.

SLAs must bind to owners and contact channels. An unstaffed queue without backups is not an effective escalation process.

## 12. Risk Acceptance and Waivers

### Who May Accept Risk

Risk acceptance must be executed by a role authorized for the severity level and scope. A service owner may accept business risk within limits, whereas risks exceeding policy or organizational obligations may require higher security/risk authority.

Distinguish:

- Findings verified as false positives.
- Technical exceptions with compensating controls.
- Risk acceptance for residual risk.
- Emergency break-glass during incidents.

Each category has its own workflow, authority, and duration.

### Contents of Risk Acceptance

Records should include:

- Risk ID and related threat/control.
- Artifact digest, service, repository, or environment.
- Finding/evidence and impact.
- Reason remediation cannot be completed yet.
- Compensating controls.
- Risk owner and approver.
- Creation date, expiry, and review date.
- Revocation conditions.
- Action items and due dates.
- Incident/change references.

Do not accept broad risks such as "accept vulnerabilities for this release" without specifying the digest and scope.

### Do Not Let Waivers Replace Remediation Indefinitely

Waivers must expire and be reviewed. Re-evaluate if conditions change or a new artifact digest is produced. Track waiver counts, age, domains, and owners; repeated waivers may indicate that a policy or platform lacks safe enablement capabilities.

## 13. Incident Ownership and Response Coordination

### Role Allocation During a Pipeline Incident

A typical model:

- Incident commander coordinates and prioritizes actions.
- Security lead assesses threats, compromises, and evidence.
- Platform lead isolates runners/services, revokes identities, and restores platform components.
- Development lead identifies affected source, workflows, dependencies, and artifacts.
- Operations lead evaluates production runtime, rollouts, and rollbacks.
- Service owner decides on service impact and coordinates stakeholders.
- Communications owner sends notifications per incident policy.

The incident commander coordinates but does not necessarily execute every operation. Control owners execute actions within their assigned scope and report outcomes.

### Preparing Before an Incident Occurs

Runbooks must clearly state:

- Who can disable workflows/repositories.
- Who can quarantine packages or lock registries.
- Who can revoke workload identities/tokens.
- Who can isolate runner pools.
- Who can halt deployments or roll back.
- Who owns audit/evidence stores.
- Who decides on consumer notifications.
- Who updates threat models and action registers.

Maintain primary and backup contacts. Run exercises to confirm actual permissions match the runbook.

### Post-Incident

Assign clear ownership for:

- Evidence preservation.
- Timeline reconstruction.
- Root causes and contributing factors.
- Threat model updates.
- Control remediation.
- Regression tests.
- Risk acceptance.
- Independent verification.
- Closure approval.

Do not allow the team that caused a change to solely validate its own remediation without appropriate review.

## 14. Governance for Policies and Control Changes

### Policy Owner vs. Implementation Owner

Policies should distinguish:

- Policy owner: defines objectives, scope, and requirements.
- Implementation owner: implements enforcement in platforms/workflows.
- Control operator: operates, monitors, and handles failures.
- Service owner: ensures service compliance.
- Reviewer/auditor: verifies independently.

For example, security may own a policy requiring provenance. Platform implements the verifier and registry enforcement. Development produces provenance in the required format. The release service verifies the subject digest. The service owner is accountable for ensuring releases do not bypass gates.

### Policy Changes Require Governance

Every policy change should include:

- Business/security rationale.
- Owner and reviewers.
- Version and effective date.
- Impact assessment.
- Test cases.
- Rollout/rollback plan.
- Exception handling.
- Consumer communication.
- Audit record.

Do not let a single team lower security thresholds in its own repository when the policy is an organization-wide baseline.

### Managing Drift and Compliance

Periodically compare policies against actual configurations:

- Workflow permissions.
- Runner labels/groups/isolation.
- Registry ACLs and immutability.
- Identity trust conditions.
- Secret scopes/TTLs.
- Required gates and bypasses.
- Approval roles/scopes.
- Deployment admission policies.
- Audit retention.

Drift owners must be defined. If a control lives in the shared platform, platform remediates; if service configuration is wrong, the service team fixes it; security verifies the baseline.

## 15. Evidence and Auditing of Responsibilities

### Recording Who Did What and Under Which Authority

Audit records should link:

- Principal/user/workload identity.
- Role and authority exercised.
- Repository/service/environment.
- Workflow/run/job ID.
- Artifact/config digest.
- Action and resource.
- Approval/change/incident ID.
- Policy version and decision.
- Timestamp, correlation ID, and outcome.
- Owner and reviewer when an exception applies.

Do not log only "approved by user X"; record which payload was approved, which scope applied, and which authority allowed that user to approve.

### Protecting Audit Logs

Audit logs must:

- Be stored off the runner.
- Have separated write/delete permissions.
- Have appropriate retention.
- Support correlation across CI, registries, identity, and deployments.
- Exclude secrets and tokens.
- Alert if audit pipelines are disabled or lose data.
- Support export for investigations and independent audits.

### Ownership Evidence

Evidence can include:

- Service catalog with owners and backups.
- Versioned RACI/decision-rights matrices.
- Access reviews and permission snapshots.
- Approval records.
- Control test results.
- Runbook acknowledgements.
- Incident assignments and closure evidence.
- Policy review records.
- Risk acceptance/waiver registers.

Documentation is only valuable when kept current and aligned with actual permissions.

## 16. Metrics and Governance Indicators

### Measuring Coverage and Ownership

Track:

- Percentage of repositories with a service owner and security contact.
- Percentage of workflows with an owner and reviewer.
- Percentage of critical controls with a control owner and backup.
- Percentage of production deployments with digest-bound approval records.
- Percentage of services with an in-cycle RACI review.
- Number of activities without an Accountable party.
- Number of admin permissions or shared credentials without an owner.
- Number of open and overdue waivers.

### Measuring Coordination Effectiveness

Track:

- Time from finding to owner assignment.
- Time from assignment to remediation.
- Escalation turnaround time.
- Percentage of handoffs acknowledged.
- Number of incidents delayed due to unclear ownership.
- Percentage of overdue action items.
- Percentage of control tests failing due to poor coordination.
- Number of releases halted due to unclear evidence/approvals.

Use metrics to improve processes, not to incentivize bypassing gates to boost throughput.

### Periodic Reviews

Review quarterly or on the governance cadence:

- RACI and decision rights.
- Primary/backup owners.
- Shared service/vendor responsibilities.
- Permissions and privileged roles.
- Waivers/risk acceptances.
- Incident trends and post-incident actions.
- Policy drift and test coverage.
- Service catalog and contact/escalation paths.

Review immediately when organizational structures, architectures, or shared-service ownership change.

## 17. Example: Release Blocked Due to Missing Provenance

Suppose a service is ready to release an image, but the provenance service failed to generate an attestation. Development wants to release because tests passed; platform is handling an outage; security insists provenance cannot be skipped; and operations needs to preserve the production change schedule.

Handling responsibility model:

1. Development confirms the candidate digest, source revision, and build run; it does not mark provenance as passed.
2. Platform confirms the outage, impact scope, and ETA of the provenance service.
3. Security confirms provenance is a required release gate and assesses whether any fallback verifier/evidence is allowed by policy.
4. The service owner evaluates the business impact of delaying, without unilaterally changing security policy.
5. The release gate transitions to PAUSE; signing/promotion credentials are not issued.
6. If an approved fallback exists, platform supplies evidence and security verifies it.
7. If no fallback exists, wait for service recovery; then generate/verify attestation for the exact digest.
8. The release approver reviews the payload and current evidence.
9. Operations deploys the exact approved digest and verifies runtime.
10. After the incident, owners create actions to improve provenance service availability and recovery.

Condensed RACI:

| Activity | DEV | PLAT | OPS | SEC | SVC |
|---|---|---|---|---|---|
| Identify candidate/source | R | I | I | C | A |
| Investigate provenance outage | I | A/R | I | C | I |
| Determine gate/fallback policy | C | C | C | A/R | I |
| Decide service impact priority | C | C | C | C | A |
| Approve release payload | C | I | C | C | A/R or release approver |
| Deploy exact digest | I | C | A/R | C | I |
| Post-incident remediation | R per action | R per action | R per action | C/R | A for service |

Without a valid fallback, there is no release. Each team executes the work within its control and supplies evidence to the decision owner.

## 18. RACI and Ownership Register Templates

### YAML RACI Template

```yaml
raci:
  service: "service-name"
  version: "1"
  reviewed_at: "YYYY-MM-DD"
  roles:
    - DEV
    - PLAT
    - OPS
    - SEC
    - SVC
  activities:
    - id: "workflow-security"
      activity: "Review and maintain service workflow permissions"
      accountable: "SVC"
      responsible: ["DEV"]
      consulted: ["PLAT", "SEC"]
      informed: ["OPS"]
      evidence:
        - "workflow-review-record"
        - "permission-snapshot"
      review_trigger: "workflow-permission-change"
```

This template illustrates how to store roles and evidence. Organizational schemas may differ; validate that each activity has one accountable and at least one responsible party.

### Ownership Register Template

```yaml
ownership:
  service: "service-name"
  contacts:
    service_owner: "role-or-team"
    technical_owner: "role-or-team"
    platform_owner: "role-or-team"
    operations_owner: "role-or-team"
    security_contact: "role-or-team"
    release_approver: "authorized-role"
    risk_owner: "authorized-role"
  controls:
    - control_id: "CTRL-RUNNER-01"
      control_owner: "platform-team"
      operator: "ci-platform-oncall"
      verifier: "security-review"
      backup_owner: "platform-backup"
      evidence_location: "approved-evidence-store"
      review_date: "YYYY-MM-DD"
```

Do not store credentials or sensitive personal contact details in public repositories. Use role/team aliases and controlled internal directory systems.

### Decision Record Template

```yaml
decision:
  decision_id: "DEC-0001"
  type: "production-risk-acceptance"
  subject_digest: "sha256:..."
  environment: "production"
  scope:
    service: "service-name"
    resources: ["deployment/service-name"]
    actions: ["update"]
  policy_version: "7"
  evidence_refs: []
  proposed_by: "service-team"
  consulted: ["platform-team", "security-team"]
  decided_by: "authorized-risk-owner"
  outcome: "approved-with-expiry"
  expires_at: "YYYY-MM-DDTHH:MM:SSZ"
  rationale: "Documented risk and compensating controls"
```

Decision records must be verified against the identity provider and approval service. Illustrative YAML alone does not confer authorization.

## 19. Testing the Responsibility Model

### Testing Permissions and Decision Paths

| Scenario | Expected Outcome |
|---|---|
| Developer modifies workflow permissions | Required review and policy check triggered |
| Developer tries to self-approve production risk against policy | Approval service rejects |
| Platform operator tries to publish artifact on behalf of service owner | Registry scope denies without appropriate role |
| Security reviewer requests control fix | Owner is assigned and action receives a deadline |
| Operations tries to deploy while gate is pending | Deployment API/admission rejects |
| Release approver lacks production role | Approval rejected |
| Service owner accepts risk beyond authority | Escalated to risk authority |
| Shared runner incident affects multiple services | Platform coordinates containment; service owners assess scope |
| Vendor scanner outage | Platform/vendor owner handles; security defines fail mode; service cannot bypass gate |
| A control lacks an owner | Governance review opens action to assign owner |
| Owner unavailable | Backup/escalation path activates |
| Handoff missing digest or scope | Receiving party declines execution responsibility until data is complete |
| Waiver expires | Gate rejects or requires new risk review |
| Audit record missing approver/executor | Release/deployment record fails compliance |
| Policy modified by unauthorized team | Change control rejects |
| Break-glass used | Incident ID, approver, scope, expiry, and post-review recorded |

### Acceptance Criteria

- Every critical activity has one Accountable and at least one Responsible party.
- Service owner, control owner, and operator are clearly distinguished.
- Decision rights are explicitly documented by scope and risk level.
- Development, platform, operations, and security have concrete responsibility boundaries.
- Separation of duties is enforced via system permissions.
- Approval does not equate to execution permission.
- Shared responsibility with vendors/platforms has owners and evidence.
- Handoffs include subject, scope, evidence, owner, and acknowledgement.
- Escalation includes authority, backups, and SLAs.
- Risk acceptance/waivers have expiry and properly authorized approvers.
- Incident response defines an incident commander and control owners.
- Audit records link principal, role, action, subject, and decision.
- RACI/ownership registers are versioned and periodically reviewed.
- Negative tests confirm unauthorized roles are denied.

## 20. Responsibility Separation Review Checklist

- [ ] Inventoried security activities across the CI/CD lifecycle.
- [ ] Every activity has a single clear Accountable party.
- [ ] Responsible executors exist and owners can control outcomes.
- [ ] Service owner, control owner, operator, approver, and risk owner are distinguished.
- [ ] Development owns service source/workflows/dependencies within scope.
- [ ] Platform owns shared runner/CI/registry/identity services within scope.
- [ ] Operations owns runtime environments, rollouts, health, and recovery.
- [ ] Security owns baselines, threat reviews, and policy assurance.
- [ ] Shared responsibility with vendors is documented.
- [ ] Modification, approval, execution, and audit permissions are separated.
- [ ] Decision-rights matrix defines scope, risk level, authority, and delegation.
- [ ] Approvals bind to artifact/config digests, environments, and change scopes.
- [ ] Production credentials are issued JIT and not shared with approvers.
- [ ] Handoffs include evidence, owner, deadline, and acknowledgement.
- [ ] Escalation paths have primary/backup owners and SLAs.
- [ ] Risk acceptances and waivers have owners, expiry, and compensating controls.
- [ ] Incident runbooks assign an incident commander and control owners.
- [ ] Audits prove who did what, under which authority, and on which subject.
- [ ] RACI and ownership registers are reviewed when changes occur.
- [ ] Tested invalid-role, bypass, and unavailable-owner scenarios.

Separating responsibilities across development, platform, operations, and security ensures CI/CD controls have clear owners, decision rights, and evidence. RACI clarifies who executes and who is ultimately accountable; the decision-rights matrix establishes who approves; and separation of duties prevents a single principal from creating, validating, and deploying privileged changes alone. When shared responsibilities, handoffs, escalations, risk acceptance, and auditing are managed together, teams collaborate along a shared chain of trust without ownership gaps or excessive privileges.
