# Onboarding Running Services Without Forcing Full Recreation

## 1. Why Must an IDP Support Existing Services?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. Most organizations already operate hundreds or thousands of services before an IDP arrives. Those services carry operational history, users, data, pipelines, secrets, dashboards, cloud resources, and years of architectural decisions.

If an IDP supports only greenfield service creation, the platform team serves a small slice of demand while most systems remain outside the catalog, policies, observability, and self-service workflows. Forcing teams to recreate services just to onboard can cause downtime, endpoint changes, data migrations, identity changes, pipeline rewrites, and unnecessary risk.

**Brownfield onboarding** is the process of bringing a running service onto the IDP in controlled stages. The initial goal is making the service discoverable with verified owners, metadata, and reliable status. Only afterward do you layer on appropriate capabilities like policy checks, deployment integration, resource lifecycle, and golden-path adoption. A service can keep using its existing runtime, repository, and toolchain while the platform gradually standardizes management.

For example, a payment service runs on Kubernetes with Helm, Jenkins, Vault, and Grafana. Its team does not need to spin up a second service or migrate straight to a new template. They can start by verifying ownership, registering a catalog entity, linking the repository and production deployment, surfacing dashboards/runbooks, and later adding policy evidence and pipeline standardization on subsequent changes. Only with clear drivers should the team consider migrating parts onto a golden path.

The lesson **"Onboarding Running Services Without Forcing Full Recreation"** belongs to the **Adoption and Rollout** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It covers brownfield adoption strategy, adoption tiers, preserving sources of truth, verifying ownership and runtime state, controlling risk, incremental migration, and operational handover.

After this lesson, readers will be able to:

1. Distinguish greenfield service creation from brownfield service onboarding.
2. Discover existing services, repositories, workloads, dependencies, and owners.
3. Assess readiness and risk for individual services.
4. Select the appropriate adoption level: discover, register, observe, govern, orchestrate, or migrate.
5. Bring services into the catalog without creating duplicate identities or ownership.
6. Link CI/CD, runtime, observability, security, and cloud resources to services.
7. Preserve sources of truth and prevent dual-writes during onboarding.
8. Gradually standardize policies, metadata, pipelines, and lifecycles.
9. Plan migrations, rollbacks, validation, and operational handover.

> **Principle:** Onboarding a running service begins with clarifying identity, ownership, state, and operations. Alter runtimes or recreate services only when clear benefits, a migration plan, and evidence show risks remain within acceptable limits.

## 2. How Greenfield and Brownfield Adoption Differ

Greenfield starts from a brand-new service with minimal historical state or dependencies. Brownfield works with live resources serving traffic and multiple pre-existing sources of data.

| Dimension | Greenfield | Brownfield |
| --- | --- | --- |
| Service identity | Can issue a new stable ID | Must discover and bind existing identity |
| Ownership | Declared upfront | May be missing, stale, or conflicting |
| Runtime | Provisioned via golden path | Already exists and serves traffic |
| IaC | Generated from template | May be absent, drifted, or partially managed |
| Pipeline | Standardized from day one | Legacy scripts, runners, and approvals |
| Secrets | Provisioned to baseline | Must inventory and transition access safely |
| Observability | Bootstrapped by default | Varying dashboards/alerts/logging setups |
| Policy | Enforced at creation | Requires assessment, evidence, and remediation |
| Change risk | Usually bounded to new service | Can affect production and live data |
| Migration | No legacy state | Requires coexistence and rollback |

### 2.1. Onboarding Does Not Mean Migrating

Onboarding brings a service under IDP visibility and governance. Migrating changes how the service is built, deployed, provisioned, or operated. A service can be thoroughly onboarded without migrating its runtime.

### 2.2. Catalog Registration Is Not a Control Takeover

Registering a service in the catalog does not automatically make the catalog the authority for every field or grant the IDP permission to write into providers. Specify which fields are reference-only, which sync, and which become managed after owner approval.

### 2.3. Do Not Measure Adoption by Imported Count Alone

A catalog holding 500 entries with wrong owners, stale runtime mappings, and no telemetry is not 500 well-onboarded services. Measure coverage, quality, ownership, and real-world usability.

## 3. Brownfield Adoption Tiers

Not every service needs the same depth of integration. Use maturity tiers to choose appropriate next steps.

| Level | Goal | Capability |
| --- | --- | --- |
| 0. Discovered | Know the service exists | Inventory and candidate record |
| 1. Registered | Have identity and owner | Catalog, metadata, lifecycle contacts |
| 2. Observable | See current state | Repo, deployments, dashboards, alerts |
| 3. Governed | Have evidence and guardrails | Policy status, ownership, security findings |
| 4. Orchestrated | IDP coordinates selected workflows | Deploy/provision/approval integrations |
| 5. Standardized | Gradually adopt golden paths | Pipeline/template/profile migration |
| 6. Optimized | Lifecycle management and continuous improvement | Automated reconciliation, SLOs, cost, and adoption |

### 3.1. Tiers Are Not a Rigid Linear Ladder

A service might reach Level 3 for observability/governance while retaining its old pipeline. Another uses IDP deployment orchestration without migrating database provisioning yet. Track capabilities per dimension rather than slapping on one misleading overall badge.

### 3.2. Every Step Needs an Outcome and Owner

For example, "registered" requires a stable service ID, verified owner, and repository/runtime references. "Observable" requires up-to-date telemetry links and clear health semantics. "Governed" requires policy evidence, exceptions, and remediation ownership.

### 3.3. Stopping at the Right Tier Is Valid

A service nearing retirement may only need owner, dependencies, cost, and a decommission plan. Do not invest in golden-path migration for short-lived services unless risk demands it.

## 4. Starting with Inventory and Discovery

Brownfield onboarding starts by locating real services and related components, not just trusting a spreadsheet of repositories submitted by teams.

### 4.1. Discovery Sources

- Git repositories and organization/group metadata.
- Kubernetes namespaces, workloads, labels, and ingresses.
- Cloud resources, accounts, projects, and tags.
- CI/CD pipelines, deployment jobs, and artifacts.
- DNS records, certificates, and load balancers.
- Observability dashboards, alerts, and service maps.
- Secrets manager paths/policies (metadata only, never secret values).
- Databases, queues, topics, buckets, and caches.
- Existing CMDBs/service catalogs.
- Incident/on-call records and runbooks.
- Billing/cost allocation exports.
- API gateways, service meshes, and network flow inventories.

### 4.2. Never Assume One Repository Equals One Service

One service may span multiple repositories; a monorepo may house multiple deployable services; a repository may be a library or infrastructure code. Identify runtime boundaries and ownership instead of merely counting repos.

### 4.3. Discovery Record

| Field | Meaning |
| --- | --- |
| Candidate ID | Temporary ID during discovery |
| Name/aliases | Current and historical names |
| Repositories | Related repos and roles |
| Runtime targets | Cluster/account/namespace/service |
| Environments | Dev, staging, production |
| Owner candidates | Declared or inferred teams/individuals |
| Dependencies | DBs, queues, APIs, secrets, external services |
| Deployment mechanism | CI/CD/GitOps/manual |
| Observability | Dashboards, logs, alerts, traces |
| Data classification | Data type and sensitivity |
| Lifecycle | Active, migrating, deprecated, unknown |
| Evidence | Source, timestamp, and confidence |

### 4.4. Read-Only Discovery First

Start by reading inventory and metadata. Never auto-apply labels, alter permissions, edit deployment manifests, or import state into IaC before verifying authority. Discovery collectors should operate with least privilege and auditing.

### 4.5. Reconciling Multiple Sources

Git metadata may list Team A, an old catalog lists Team B, and cloud tags specify Cost Center C. Record the conflict rather than picking whichever source is easiest to read. Verify against team directories, service owners, and resource authorities.

## 5. Establishing Service Identity and Preventing Duplicate Records

A frequent mistake is importing the same service multiple times under different names or repositories.

### 5.1. Stable Logical Service ID

Create or confirm a stable ID independent of:
- Display name.
- Repository URL.
- Namespace.
- Cluster.
- Cloud resource ID.
- Team name.
- Deployment tool.

Those attributes shift over a service's lifecycle; the logical service ID preserves historical continuity.

### 5.2. Aliases and Historical Names

Store old names, repo renames, namespace renames, and legacy IDs as aliases with source and timestamps. Do not mint a new service just because a repository was renamed.

### 5.3. Mapping Services to Resources

A service may own runtime components and depend on shared resources. Distinguish:
- Owned resources: managed by the service team.
- Shared resources: managed by platform/shared-service owners.
- Consumed dependencies: used by the service without owning them.
- External systems: dependencies outside the organization.

Never assign ownership to a service solely because a resource tag mentions the service name.

### 5.4. Identity Resolution

Use evidence such as deployment annotations, repository metadata, catalog references, IaC state, and owner confirmation. If confidence is low or conflicts exist, hold in pending-verification status.

### 5.5. Duplicate Detection

Use composite signals:
- Runtime workload identity.
- Repository/deployment linkage.
- Stable labels/annotations.
- API/service name.
- Owner confirmation.
- Resource dependency graph.

Never auto-merge two records solely on similar names. Merges require audit trails and undo capability.

## 6. Ownership: Verifying Who Is Accountable

Running services may have changed hands several times or lack any clear owner.

### 6.1. Distinguishing Owner Roles

- Service owner: accountable for lifecycle and outcomes.
- Technical owner: maintains code/runtime.
- Operational owner: on-call and incident response.
- Data owner: classification/access/retention.
- Platform owner: shared capabilities or infrastructure.
- Cost owner: budget and allocation.

One team can hold multiple roles, yet each role must be explicit.

### 6.2. Verifying Ownership

Use team directories, repository `CODEOWNERS`, on-call schedules, incident histories, deployment approvals, and engineering manager confirmation. Never treat the latest Git commit as sole proof of ownership.

### 6.3. Owner Unknown

When ownership cannot be verified:
- Mark status `OWNER_UNVERIFIED`.
- Route to service stewardship or engineering management.
- Disallow destructive lifecycle actions.
- Restrict privileged resource provisioning.
- Set a verification deadline and retain evidence.

### 6.4. Ownership Transfers

If a service switches teams during onboarding, run a transfer workflow: old/new approvers, effective date, access updates, cost center, alerts, secrets, runbooks, and audit. Changing a catalog owner label alone is incomplete.

### 6.5. Keep the Catalog from Becoming an Unmaintained Directory

Reconfirm owners periodically or on triggers such as team renames, repository transfers, incident escalations, or HR/directory changes. Detect stale owners automatically.

## 7. Assessing Services Before Picking an Adoption Path

Each service warrants a quick assessment across risk, complexity, and readiness.

### 7.1. Assessment Dimensions

| Dimension | Question |
| --- | --- |
| Criticality | Impact if the service is disrupted? |
| Data | Does it hold sensitive or stateful data? |
| Ownership | Are owners/on-call verified? |
| Architecture | Monolith, microservice, batch, event-driven? |
| Runtime | VM, Kubernetes, serverless, managed platform? |
| Deployment | Automated pipeline or manual? |
| IaC | Do resources have declarative state? |
| Security | How are secrets, identity, network, and scans handled? |
| Observability | Are logs, metrics, traces, and alerts adequate? |
| Dependencies | DBs, queues, external APIs, shared components? |
| Changeability | Are maintenance windows and test coverage present? |
| Lifecycle | Active, legacy, deprecated, or slated to retire? |

### 7.2. Risk Classification

Group services as:
- Low: stateless, staging/non-critical, clear owner, repeatable deployments.
- Medium: production services with rollback, observability, and understood dependencies.
- High: stateful, critical, restricted data, owner conflicts, or manual operations.
- Unknown: missing evidence on runtime, data, or ownership.

Unknown does not mean low risk. For high or unknown risk, begin with read-only discovery and owner verification.

### 7.3. Adoption Suitability

A service may be ready to register/observe yet not ready for deployment automation. Track readiness separately by capability:
- Catalog.
- Observability.
- Policy.
- Provisioning.
- CI/CD.
- Secrets/identity.
- Lifecycle.

### 7.4. Service Cohorting

Group services by pattern and risk:
- Stateless HTTP services.
- Stateful APIs.
- Batch workers.
- Event consumers/producers.
- Legacy VM services.
- Regulated/critical services.
- Deprecated services.

Cohorting enables reusable onboarding playbooks without forcing one template onto every service.

## 8. Choosing an Adoption Path Based on Current State

There are multiple onboarding paths; no single migration template fits all services.

| Path | Description | When appropriate |
| --- | --- | --- |
| Register only | Register identity, owner, docs, and lifecycle | Stable services with infrequent changes |
| Observe first | Link runtime, deploys, and telemetry | Need visibility before governance |
| Govern in place | Add metadata, policy evidence, and findings | Services needing control before migrating |
| Integrate existing pipeline | Connect current CI/CD | Existing toolchain satisfies requirements |
| Adopt IaC gradually | Import or manage individual resources | Need partial lifecycle automation |
| Move to golden path | Transition pipeline/template/profile | Clear value and migration window |
| Replatform | Change runtime/platform | Driven by reliability/cost/security needs |
| Retire | Enter decommission lifecycle | No longer needed or replaced |

### 8.1. Register First, Change Later

For production services, registration and observability are low-risk starting points. They establish visibility and ownership so subsequent changes have accountable stewards.

### 8.2. Integrate Current Pipelines

If the existing pipeline already enforces quality gates, approvals, artifact provenance, and rollback, integrate status and metadata before considering pipeline replacement.

### 8.3. Adopt IaC Along Resource Boundaries

You can import a namespace or database into IaC after verifying state without importing an entire account or cluster. Each resource needs an owner and plan review.

### 8.4. Replatform Only with Clear Drivers

Drivers include end-of-life runtimes, unacceptable security risk, cost inefficiency, or SLO gaps. Never replatform just to make a service resemble a new template.

~~~mermaid
flowchart TD
    Candidate["Existing service discovered"] --> Owner{"Identity and owner verified?"}
    Owner -->|No| Resolve["Resolve ownership and identity"]
    Resolve --> Owner
    Owner -->|Yes| Risk{"Risk and runtime mapping understood?"}
    Risk -->|No| Observe["Read-only discovery and assessment"]
    Observe --> Risk
    Risk -->|Yes| Need{"What outcome is needed?"}
    Need -->|Visibility| Register["Register and observe in place"]
    Need -->|Governance| Govern["Add evidence and progressive controls"]
    Need -->|Workflow automation| Integrate["Integrate existing CI/CD and tools"]
    Need -->|Material platform gap| Migrate["Plan bounded migration with rollback"]
    Register --> Validate["Owner acceptance and reconciliation"]
    Govern --> Validate
    Integrate --> Validate
    Migrate --> Validate
~~~

## 9. Brownfield Onboarding Lifecycle

A reference lifecycle breaks onboarding into verifiable gates.

~~~mermaid
flowchart TD
    Discover["Discover service and resources"] --> Resolve["Resolve identity and ownership"]
    Resolve --> Assess["Assess risk and readiness"]
    Assess --> Plan["Choose adoption path and change plan"]
    Plan --> Register["Register catalog and metadata"]
    Register --> Observe["Connect runtime, CI/CD and telemetry"]
    Observe --> Govern["Apply policy evidence and guardrails"]
    Govern --> Integrate["Automate selected workflows"]
    Integrate --> Validate["Validate state, SLO and owner acceptance"]
    Validate --> Mature["Adopt more golden-path capabilities"]
    Assess -->|High risk or unknown| ReadOnly["Read-only inventory and remediation plan"]
    ReadOnly --> Resolve
~~~

### 9.1. Gate 1: Identity and Ownership

Do not execute resource mutations while service identity or ownership remains unverified.

### 9.2. Gate 2: Runtime Mapping

Confirm production/staging targets, dependencies, and deployment mechanisms. When mappings are uncertain, show only candidate links.

### 9.3. Gate 3: Safe Integration

Read status first; then test non-destructive operations in staging. Verify permissions, idempotency, event delivery, and rollback.

### 9.4. Gate 4: Owner Acceptance

The service owner confirms catalog data, links, policy findings, and support paths. The platform team must not declare a service onboarded just because an import job finished.

### 9.5. Gate 5: Ongoing Lifecycle

Post-onboarding, reconciliation and owner reviews continue catching drift, stale metadata, and orphan resources.

## 10. Service Catalog: Recording Reality Without Taking Over Control

The catalog serves as the discovery hub and service identity registry, yet team-owned metadata must be separated from data synced from external authorities.

### 10.1. Minimum Metadata

- Stable service ID.
- Display name and description.
- Owning team/service owner.
- Lifecycle state.
- Criticality/environment.
- Repository links.
- Runtime/deployment references.
- API/documentation/runbook links.
- Dependencies.
- Data classification.
- Cost center or billing reference.
- On-call/incident contact.

### 10.2. Field-Level Authority

| Field | Suggested authority | How the IDP uses it |
| --- | --- | --- |
| Service ID | Catalog registry | Stable key |
| Owner team | Team directory + owner approval | Verified reference |
| Repository URL | Git provider | Synchronized link |
| Runtime target | Kubernetes/cloud inventory | Observed mapping |
| Deployment revision | CD/GitOps system | Read-only status |
| Lifecycle | Service owner/catalog workflow | Governed update |
| Cost actual | Billing system | Read-only projection |
| Classification | Data governance authority | Policy input |
| On-call | Incident management | Link/route |
| Docs/runbook | Repository/docs system | Link and freshness |

### 10.3. Imported vs. Managed Fields

Record field provenance: source, `observedAt`, sync method, and confidence. Imported fields can be read-only; managed fields require workflows and audits. Never let users edit a projection while thinking they updated the source.

### 10.4. Catalog Reconciliation

Cross-check the catalog against Git/runtime/provider inventories to spot:
- Services with no runtime.
- Runtimes with no service record.
- Repositories pointing to wrong services.
- Stale owners.
- Duplicate records.
- Unmanaged resources.

### 10.5. Catalog Status

Distinguish `DISCOVERED`, `REGISTERED`, `VERIFIED`, `STALE`, `OWNER_UNVERIFIED`, and `RETIRING`. Avoid a single `onboarded` boolean that obscures confidence levels.

## 11. Connecting Existing Repositories and CI/CD

Do not force teams to switch source control or pipelines merely to appear in the IDP.

### 11.1. Repository Linkage

Store provider, organization/project, repository ID, URL, default branch, and ownership evidence. Prefer immutable repository IDs over URLs because URLs change on rename or transfer.

### 11.2. Pipeline Discovery

Locate pipelines via repository, service metadata, deployment target, and artifact digest. Never match solely by job name, which collides across projects.

### 11.3. Status Integration

Surface:
- Last successful build.
- Current pipeline run.
- Artifact digest.
- Deployment revision.
- Approval status.
- Last `observedAt`.
- Deep link to the CI/CD system.

Stale status must be flagged; pipeline success does not automatically equal runtime health.

### 11.4. Keeping Existing Pipelines

Integrate legacy pipelines via webhooks, APIs, or polling. Once evidence identifies pain and capability gaps, standardize individual stages or adopt shared pipeline libraries.

### 11.5. Preventing Unintended Triggers

Start onboarding by reading pipeline metadata only. Never auto-trigger production deployments, alter branch protections, or install write-scoped webhooks without owner approval.

## 12. Connecting Runtime and Cloud Resources

Runtime mapping is sensitive because binding the wrong resource skews dashboards or causes automation to touch production mistakenly.

### 12.1. Runtime References

Store:
- Provider/account/project.
- Region/zone.
- Cluster/namespace.
- Workload kind/name.
- Stable labels/annotations.
- External resource IDs.
- Environment.
- `observedAt`/source.

Do not expose credentials or internal topology outside authorized scope.

### 12.2. Verifying Mappings

Use deployment manifests, GitOps applications, workload labels, service endpoints, provider tags, and owner confirmation. For critical services, require two independent evidence sources or owner attestation.

### 12.3. Read-Only First

Initially only read resource inventories, statuses, and health. Never patch labels, annotations, replicas, network policies, or IAM permissions just to "tidy up" metadata.

### 12.4. Shared Resources

A database cluster or ingress controller may serve multiple services. The catalog must represent `consumed`/`shared`/`owned` relationships rather than attributing an entire shared resource to one service.

### 12.5. Runtime State vs. Desired State

Desired state may live in Git/IaC; observed state lives in providers/Kubernetes. Keep them separate and surface drift instead of auto-syncing from newly imported sources.

## 13. Observability Onboarding for Running Services

When a service already emits telemetry, prioritize linking and verifying it before replacing monitoring stacks.

### 13.1. Linking Telemetry

- Log queries or service labels.
- Metrics dashboards.
- Distributed traces.
- SLO/error budget dashboards.
- Alerts and routing.
- On-call schedules.
- Runbooks.
- Incident histories.

### 13.2. Checking Completeness

Have the service owner verify:
- Are request/error/latency metrics present?
- Are health signals available?
- Do logs include correlation IDs?
- Do alerts route to the right team?
- Do dashboards include environment filters?
- Does the runbook cover common failures?
- Is telemetry retention compliant?

### 13.3. Avoid Creating Duplicate Dashboards

The IDP can provide links and summaries. Create new dashboards only to close concrete gaps or provide uniform multi-service views.

### 13.4. Alert Ownership

An alert lacking an owner or routing to a disbanded team is an operational gap. Onboarding should flag it and create a remediation item rather than altering paging policies without owner approval.

### 13.5. SLO Baseline

If the service already has SLOs, import references and verify semantics. If not, work with the service owner to define user-facing indicators and measure a baseline before setting targets.

## 14. Security and Policy for Brownfield Services

Running services often fall short of full platform baselines. Separate detection, exceptions, remediation, and enforcement.

### 14.1. Assessment Before Enforcement

Collect:
- Workload identities and permissions.
- Secrets usage/rotation.
- Network exposure.
- Image provenance/vulnerabilities.
- Runtime security context.
- Data classification.
- Audit logging.
- Backup/restore evidence.
- Owner/on-call.

Never turn on policy enforcement that can block production workloads before understanding its blast radius.

### 14.2. Observe Mode

Run policies in audit/observe mode to surface findings. Attach severity, evidence, owner, and remediation deadlines. Never equate "policy evaluated" with "policy passed."

### 14.3. Time-Bound Exceptions

When a service cannot yet meet a control:
- Record control/resource/scope.
- Reason and evidence.
- Approver.
- Compensating controls.
- `expiresAt` and review date.
- Remediation plan.

Exceptions must not hide observed violations from dashboards.

### 14.4. Progressive Enforcement

Follow a staged sequence:
1. Observe only.
2. Warn and log findings.
3. Block new unsafe changes.
4. Enforce on newly created resources.
5. Migrate existing resources by cohort.
6. Enforce broadly after the remediation window.

Critical security exposures may demand immediate containment via incident processes; progressive rollout is no excuse to delay incident response.

### 14.5. Avoid False Compliance

Missing evidence, stale scanner outputs, or unknown owners must never default to `PASS`. Display `UNKNOWN`/`STALE` and require restoring visibility.

## 15. IaC Adoption: Incremental State Import

Bringing existing resources under IaC enables versioning and lifecycle automation, yet careless imports can trigger replacements or destructive plans.

### 15.1. Before Importing

- Confirm external resource ID.
- Verify resource owner and change authority.
- Back up state/configurations.
- Read provider schema/version.
- Compare actual state against desired config.
- Identify immutable/replace-only attributes.
- Test imports in sandbox or non-production.
- Verify plans show zero unintended changes.

### 15.2. Import Is Not Apply

Importing links an existing resource into IaC state; it does not prove the config is standardized or safe. After importing, write configuration matching actual state before proposing any modifications.

### 15.3. Illustrative Terraform Workflow

~~~bash
# 1. Confirm resource ID and provider/account/region first
terraform init

# 2. Import existing resource into prepared state address
terraform import module.service.aws_instance.legacy i-0123456789abcdef0

# 3. Inspect state and write config matching actual settings
terraform state show module.service.aws_instance.legacy

# 4. Generate plan for review; never apply if unexpected replacements appear
terraform plan -out=onboarding.tfplan
terraform show onboarding.tfplan
~~~

This is an illustrative example; resource addresses, providers, and import syntax depend on module/version. Never run these commands directly against production simply because you are onboarding. Change approvals and backups must follow organizational policy.

### 15.4. Scoping Resource Boundaries

Import independent resources first: namespaces, DNS records, or managed databases. Avoid importing entire accounts or shared clusters into one massive state file if ownership is ambiguous.

### 15.5. Post-Import Drift

If a plan proposes unexpected changes:
- Halt `apply`.
- Identify the actual writer.
- Inspect provider defaults and computed fields.
- Update configuration or split resource ownership.
- Re-review the plan.
- Save decision and audit records.

## 16. Gradually Standardizing Pipelines and Golden Paths

A legacy service does not need to overhaul its entire CI/CD pipeline upon onboarding.

### 16.1. Start with Visibility

Link repositories, pipelines, artifacts, and deployments. Identify which stages already enforce quality/security gates and which lack evidence or remain manual.

### 16.2. Standardize Low-Risk Pieces

You can introduce:
- Shared lint/test steps.
- Standard metadata labels.
- Build provenance.
- SBOM/artifact signing.
- Deployment annotations.
- Health checks.
- Standard telemetry links.

Deliver changes through pull requests reviewed by the service owner.

### 16.3. Keep Deployment Mechanisms Until There Is Reason to Switch

If existing Jenkins or Argo CD setups are reliable, the IDP can trigger or observe them. Switch pipelines only when benefits to reliability, security, maintainability, or developer workflows are demonstrated.

### 16.4. Template Adoption Need Not Regenerate Repositories

Use template compliance checks, reusable workflows, or upgrade PRs to bring standards into existing codebases. Never overwrite custom application code by regenerating entire repositories.

### 16.5. Compatibility and Deprecation

When migrating pipelines:
- Run parallel validation.
- Compare artifacts and test outcomes.
- Maintain a rollback path.
- Pick a cutover window.
- Monitor deployment success.
- Retire old pipelines once dependencies migrate.

## 17. Secrets, Identity, and Access Transitions

Secrets and permissions are often the trickiest aspect of brownfield onboarding because they scatter across systems and directly impact production.

### 17.1. Inventory Metadata Without Dumping Secret Values

Locate secret references, consumers, owners, rotation dates, and access policies. Never export secret values into catalogs or onboarding reports.

### 17.2. Workload Identity

If a service uses static credentials, plan a transition to workload identity. Start in staging, verifying audiences/subjects, permissions, and token refresh before touching production.

### 17.3. Dual Credential Window

When rotating credentials:
- Provision new credentials with least-privilege scope.
- Configure consumers to accept both briefly if safe.
- Verify traffic/actions use the new credential.
- Revoke the old credential.
- Inspect logs and failed auth metrics.
- Purge old secrets per retention.

Never maintain dual credentials indefinitely.

### 17.4. Least Privilege

Never grant onboarding service accounts cluster-wide or account-wide admin rights. Discovery adapters need read-only scopes; write scopes apply solely to approved operations.

### 17.5. Ownership Transfers

When a service changes owners, audit repository teams, CI secrets, cloud roles, Vault policies, alerts, and incident routing. Updating the catalog owner alone leaves transfers incomplete.

## 18. Dependencies and the Service Graph

A service cannot be onboarded accurately without knowing what it depends on and what consumes it.

### 18.1. Dependency Types

- Runtime call dependencies.
- Database/storage dependencies.
- Queue/topic dependencies.
- Identity/authorization dependencies.
- Shared platform dependencies.
- External vendors/APIs.
- Network/DNS/certificates.
- Build/deploy dependencies.

### 18.2. Evidence Sources

Combine service mesh/traces, API gateways, network flows, manifests, configuration references, CI/CD, IaC, and owner confirmation. Every source has blind spots; zero traffic during a window does not guarantee a dependency does not exist.

### 18.3. Producer/Consumer Ownership

Service A calling Service B does not mean A owns B. The catalog must capture `consumes`/`provides`, contracts, criticality, and owners on both sides.

### 18.4. Dependency Health

Link SLOs/statuses and incident context for critical dependencies. During onboarding, identify dependencies capable of breaking journeys or runtimes.

### 18.5. Dependency Lifecycle

When a dependency is deprecated, service owners need notifications and migration guidance. A service graph reveals impact before retiring shared tools.

## 19. Cost Attribution and Resource Hygiene

Onboarding offers a chance to connect services to cloud spend, provided cost is attributed accurately.

### 19.1. Resource Mapping

Map resources to services via stable IDs, provider tags, account/namespace mappings, and ownership evidence. Shared resources need explicit allocation rules.

### 19.2. Cost Source of Truth

Billing exports/provider billing are the authority for actual spend; catalog owners/cost centers provide metadata. The IDP can show projections while stating billing periods and freshness.

### 19.3. Missing Tags

Never attribute resource costs to a service purely by name matching. Generate findings, route to owners, and remediate via approved workflows.

### 19.4. Orphan Resources

Resources lacking owner/service mappings require:
- Discovery.
- Assessment of whether still active.
- Consumer identification.
- Temporary steward assignment.
- Owner resolution or retirement planning.
- Never deleting purely because the catalog lacks a record.

### 19.5. Cost Hygiene

Monitor idle resources, duplicate environments, oversized profiles, unattached volumes, and retention policies. Remediation requires owner approval whenever workloads could be impacted.

## 20. Brownfield Onboarding Workflow and Automation Boundaries

Discovery, linking, and validation can be automated progressively; mutations require authority and guardrails.

~~~mermaid
sequenceDiagram
    participant Owner as Service owner
    participant IDP as IDP onboarding
    participant Inventory as Read-only collectors
    participant Catalog as Service catalog
    participant Policy as Policy evaluator
    participant Ops as Platform operator
    Owner->>IDP: Request onboarding
    IDP->>Inventory: Discover candidate resources
    Inventory-->>IDP: Evidence and confidence
    IDP->>Owner: Confirm identity, owner and runtime mapping
    Owner-->>IDP: Confirm or correct references
    IDP->>Catalog: Register verified service
    IDP->>Policy: Evaluate controls in observe mode
    Policy-->>IDP: Findings, unknowns and exceptions
    IDP->>Owner: Present adoption plan
    Owner->>Ops: Approve selected changes
    Ops->>IDP: Execute bounded integration steps
    IDP-->>Owner: Status, evidence and next actions
~~~

### 20.1. Automation Suitable Early

- Read-only discovery.
- Candidate matching.
- Metadata validation.
- Link verification.
- Observability deep links.
- Stale data detection.
- Policy evaluation in observe mode.
- Report generation.

### 20.2. Automation Needing Approval

- Repository webhook creation.
- Branch protection changes.
- Pipeline edits.
- Runtime labels/annotations.
- IAM/secret changes.
- IaC import/state mutations.
- Production deployment integration.
- Resource cleanup or deletion.

### 20.3. Automation That Should Be Blocked Without Authority

- Deleting unrecognized resources.
- Replacing production workloads.
- Rotating secrets without consumer coordination.
- Changing network exposure.
- Transferring resource ownership.
- Applying Terraform plans with replacement/destruction.
- Disabling legacy pipelines before cutover validation.

### 20.4. Idempotency and Reconciliation

Each onboarding step needs a stable operation ID, idempotency key, and checkpoint. Retries must not duplicate catalog entities or webhooks. Reconciliation must distinguish expected transitions from drift.

## 21. Migration Strategy: From Adopt-in-Place to Gradual Modernization

A service may stay on its legacy runtime long-term or gradually adopt golden paths. Decide based on drivers and risk.

### 21.1. Adopt-in-Place

Keep code, runtime, and pipeline; layer on catalog, ownership, observability, policy evidence, and workflow links. Usually the lowest-risk starting point.

### 21.2. Incremental Modernization

Swap individual capabilities independently:
- Static credentials → workload identity.
- Manual namespaces → managed namespaces.
- Custom CI scripts → shared pipeline libraries.
- Ad hoc dashboards → standard observability profiles.
- Manual resource creation → approved self-service workflows.

Each change carries a baseline, owner, rollback, and verification.

### 21.3. Strangler Pattern

Build new capabilities alongside the legacy path, route a cohort or new workflow through the new path, and transition gradually once parity holds. Never switch all traffic or ownership in one step without evidence.

### 21.4. Replatform/Recreate

Choose only when:
- Runtimes reach end of support.
- Security risks cannot be mitigated in place.
- Large SLO/cost/performance gaps exist.
- Data architectures must change.
- Legacy dependencies obstruct operations.
- Business roadmaps require new capabilities.

Draft separate migration plans for data, DNS, certificates, identities, traffic, dependencies, and rollback.

### 21.5. Do Not Force Every Service to the Same Standard on the Same Deadline

Set minimum mandatory controls across all services while phasing advanced golden-path capabilities by cohort, criticality, and lifecycle. Publish exceptions and sunset dates openly.

## 22. Cutover, Rollback, and Continuity for Live Traffic Services

Brownfield changes must safeguard user-facing availability and data integrity.

### 22.1. Change Plan

Document:
- Affected services/resources.
- Current/target state.
- Owner and approvers.
- Dependencies.
- Change window.
- Pre-checks.
- Execution steps.
- Success/stop criteria.
- Rollback/forward-fix.
- Communication plan.

### 22.2. Pre-Change Checks

- Backup/restore verified if stateful.
- Traffic/health baseline stable.
- Current configuration snapshot saved.
- Deployment revision pinned.
- Credentials and permissions ready.
- Rollback path tested.
- On-call and service owner available.

### 22.3. Canary and Progressive Rollout

For pipeline, agent, or runtime changes, test in staging or against a single instance/replica/canary cohort. Watch errors, latency, saturation, and business signals before expanding.

### 22.4. Rollback Is More Than Reverting Code

It may require:
- Restoring configs.
- Revoking new credentials.
- Restoring previous routing.
- Reconciling IaC state.
- Reverting webhook/branch settings.
- Restoring data or replaying events.
- Reopening legacy workflows.

Identify the point-of-no-return for data migrations.

### 22.5. No Assumed Zero Downtime

Never promise zero downtime without checking protocols, state, sessions, connection draining, and dependency behavior. If downtime is required, announce and obtain approval per policy.

## 23. Post-Onboarding Validation

Mark a service at an adoption tier only when evidence proves links and workflows function.

### 23.1. Identity Validation

- No duplicate stable service IDs.
- Accurate repository/runtime bindings.
- Active, confirmed owner team.
- Accurate environment mappings.
- Shared/owned dependencies separated.

### 23.2. Operational Validation

- Deployment status reflects true source state.
- Dashboards/alerts route to the right owner.
- Runbooks open and are current.
- On-call contacts valid.
- Logs/traces searchable by service identity.
- Incident links do not leak out-of-scope data.

### 23.3. Governance Validation

- Required metadata complete.
- Policy evaluations include evidence and versions.
- Exceptions carry scopes/expiry.
- Findings have owners and remediation plans.
- Secrets are never exported.
- Audits record actors/correlation.
- Stale/unknown statuses display accurately.

### 23.4. Runtime Validation

- Health checks pass.
- Traffic stays within normal thresholds.
- Deployment revisions match.
- Resource mappings verified.
- Zero SLO regressions.
- Cost allocation carries freshness.

### 23.5. Owner Acceptance

Service owner signs off on:
- Catalog identity and metadata.
- Runtime/repository/deployment references.
- Dashboards/runbooks/on-call.
- Policy findings/exceptions.
- Actions the IDP is authorized to perform.
- Adoption roadmap and support expectations.

## 24. Operational Handover and Post-Onboarding Lifecycle

Onboarding does not end once the catalog entity exists. Services need ongoing operation and upkeep.

### 24.1. Handover Package

- Stable service ID and owner.
- Runtime/repository/resource bindings.
- Dependency graph.
- Current deployment/pipeline mechanism.
- Observability links.
- Security findings/exceptions.
- Cost attribution.
- Runbooks/on-call.
- Known limitations.
- Adoption tier and next actions.

### 24.2. Ongoing Reconciliation

Monitor:
- Owner/team changes.
- Repository renames/transfers.
- Runtime drift.
- New resources.
- Pipeline changes.
- Alert routing.
- Data classification.
- Cost tags/billing.
- Lifecycle states.
- Evidence freshness.

### 24.3. Review Cadence

Critical services warrant more frequent reviews than low-risk internal services. Trigger events—owner transfers, production migrations, new databases, security incidents, or provider account changes—also call for reassessment.

### 24.4. Support Boundaries

Clarify that the platform team owns the IDP control plane/adapters; service teams own application code/runtime; shared service owners own shared dependencies. Never blur ownership when an issue spans systems.

### 24.5. Lifecycle Transitions

The catalog can track `DISCOVERED`, `REGISTERED`, `VERIFIED`, `ACTIVE`, `DEPRECATED`, `RETIRING`, and `RETIRED`. Each transition needs explicit authority, evidence, and actions.

## 25. Metrics for Brownfield Adoption

Counting onboarded services is insufficient. Measure coverage, quality, risk reduction, and developer outcomes.

| Metric | Meaning |
| --- | --- |
| Discovery coverage | Share of active services discovered |
| Registration coverage | Share of services with catalog identities |
| Owner verification rate | Share of services with confirmed owners |
| Runtime mapping confidence | Share of verified bindings |
| Observability coverage | Share of services with telemetry links/health |
| Policy evidence coverage | Share of required controls with evidence |
| Unknown/stale rate | Share of metadata/evidence lacking freshness |
| Adoption by capability | Usage of CI, provisioning, policy, lifecycle integrations |
| Manual intervention rate | Frequency platform operators act manually |
| Orphan resource count | Resources missing owner mappings |
| Drift detection/remediation time | Speed spotting and fixing divergence |
| SLO regression | Onboarding impact on service availability |
| Migration success/rollback rate | Quality of subsequent changes |
| Developer satisfaction | Ease finding and operating services |

### 25.1. Segment by Risk and Lifecycle

Do not directly compare adoption rates of legacy critical systems against stateless internal tools. Report by cohort, criticality, environment, and adoption path.

### 25.2. Measure Metadata Quality

A registered service with an invalid owner or stale runtime link should not count as fully onboarded. Separate registered coverage from verified coverage.

### 25.3. Measure Value

Track time to locate an owner, incident routing accuracy, provisioning lead time, audit preparation effort, support tickets, and cost attribution completeness.

### 25.4. Onboarding SLOs

Examples:
- 100% of created catalog records hold stable IDs.
- 100% of write operations carry owner approval and audit.
- 99% of runtime projections display `observedAt`/source.
- Zero destructive operations during read-only discovery.
- Zero SLO regressions on critical services caused by onboarding.
- Owner verification backlogs routed with SLAs.

Tailor targets to baselines and risk appetite; never treat illustrative numbers as universal commitments.

## 26. Case Study: Onboarding a Legacy Payment Service onto the IDP

### 26.1. Context

Northstar Retail has run `payment-api` for three years:
- Repository on GitLab.
- Jenkins pipeline with custom scripts.
- Kubernetes production/staging.
- Managed PostgreSQL database.
- Static Vault credentials.
- Prometheus/Grafana dashboards.
- On-call via PagerDuty.
- Legacy catalog holding outdated owner info.

The platform team wants to bring the service onto the IDP for visibility and gradual control standardization. The product team refuses downtime or database recreation.

### 26.2. Discovery

- Verified repo ID, deployment manifests, and runtime labels.
- Cross-checked owners across GitLab, on-call, and team directory.
- Confirmed `payment-api` stable identity.
- Mapped PostgreSQL as a dependency owned by the data platform team.
- Identified Vault paths/consumers without reading secret values.
- Linked Jenkins jobs and deployment revisions.
- Verified dashboards/alerts/runbook.
- Assessed data classification and criticality.

### 26.3. Adoption Plan

Phase 1:
- Register service.
- Verify owner.
- Link repositories, runtime, CI/CD, dashboards, and on-call.
- Run read-only inventory.
- Surface stale/conflicting metadata.

Phase 2:
- Policy observe mode.
- Log findings for static credentials, missing provenance, and owner metadata.
- Build exception/remediation plans.
- Leave pipelines and runtimes untouched.

Phase 3:
- Test workload identity in staging.
- Add build provenance and deployment correlation.
- Standardize one CI stage via pull request.
- Verify dashboards and alerts.

Phase 4:
- Move one deployment workflow to IDP orchestration if the owner approves.
- Canary, monitor SLOs, and test rollback.
- Evaluate whether to replatform or continue adopt-in-place.

### 26.4. Success Criteria

- Service has a stable ID and verified owner.
- Runtime/repository/pipeline links are accurate.
- Catalog has no duplicate service records.
- Policy findings carry evidence and owners.
- Zero production downtime from onboarding.
- Zero leaked secrets.
- Developers locate deployments, logs, and runbooks easily.
- Team knows which capabilities the IDP can and cannot execute yet.

### 26.5. Lessons

- Brownfield adoption delivers value before migration.
- Ownership and identity must be verified before automation.
- Read-only integrations cut risk and establish baselines.
- Policy observe mode drives actionable remediation plans.
- Replatforming is an independent decision, never a prerequisite for onboarding.

## 27. Exercise: Building a Brownfield Onboarding Plan

**Context:** An IDP currently serves new services but lacks a brownfield process. The organization has:
- A monolith on VMs.
- A fleet of microservices on Kubernetes.
- A scheduled batch service.
- A payment service holding restricted data.
- A service with no clear owner.
- Multiple CI/CD tools and catalogs.

### 27.1. Tasks

1. Identify inventory and discovery sources.
2. Propose stable service identities and duplicate detection.
3. Verify business and operational ownership.
4. Assess risk and readiness for each service.
5. Select capability-by-capability adoption paths.
6. Design catalog metadata and field authority.
7. Link repositories, pipelines, runtimes, and observability.
8. Define policy observe-to-enforce progression.
9. Pick safe resource boundaries for IaC imports.
10. Plan secrets/workload identity transitions.
11. Map dependencies and shared resources.
12. Draft migration/cutover/rollback plans where needed.
13. Define owner acceptance and validation criteria.
14. Set adoption metrics and SLOs.
15. Design operational handover and lifecycle reviews.

### 27.2. Solution Guidance

- VM monolith can begin with register/observe without replatforming yet.
- Kubernetes microservices can adopt catalog, telemetry, and policy evidence first.
- Batch service needs scheduler, data input/output, and completion-signal mapping.
- Payment service requires data/security reviews, observe mode, and change approvals.
- Ownerless service needs stewardship assigned before any destructive automation.
- Pace adoption by risk and value rather than forcing every service at one speed.

## 28. Game Day: Incorrect Runtime Mapping During Onboarding

### 28.1. Hypothesis

"When a service is mistakenly linked to another service's runtime resource, the IDP flags the conflict before enabling automation and never mutates production resources."

### 28.2. Preparation

- Two staging services with different owners.
- Catalog candidate records.
- Read-only discovery collector.
- Runtime mapping evidence and audit logs.
- Test integration action supporting dry-run.
- Stop condition for any production side effect.

### 28.3. Steps

1. Discover both services and their resources.
2. Intentionally bind Service A's candidate runtime ID to Service B.
3. Run identity/ownership consistency checks.
4. Verify mapping flips to `CONFLICT`/`UNVERIFIED`.
5. Verify the portal does not mark it verified.
6. Attempt a dry-run provisioning/deployment action.
7. Confirm the action is blocked due to unresolved mapping.
8. Correct the mapping using proper evidence and owner confirmation.
9. Reconcile catalog with provider inventory.
10. Verify audit logs preserve both the erroneous mapping and fix decision.
11. Confirm zero unintended resource mutations occurred.
12. Log action items on discovery signals and confidence thresholds.

### 28.4. Passing Criteria

| What to prove | Evidence |
| --- | --- |
| Identity safety | Services never merge by name alone |
| Ownership | Conflicts detected and routed |
| Read-only boundary | Discovery never mutates runtime |
| Automation guardrail | Unverified mappings block write actions |
| Auditability | Mapping changes log actors/evidence |
| Reconciliation | Catalog and provider inventories converge |
| Developer clarity | UI states reasons and next actions |
| No downtime | Zero impact on production workloads |
| Rollback | Wrong mappings can be fixed/restored |
| Learning | Confidence rules refined from game day |

## 29. Anti-Patterns When Onboarding Running Services

### 29.1. Forcing Service Recreation to Onboard

Increases migration risk and stalls adoption. **Register identity and observe first**.

### 29.2. Bulk Importing by Repository Name Alone

Easily duplicates records or links wrong runtimes. **Verify via multiple evidence sources and owners**.

### 29.3. Treating Catalog Registration as Ownership Transfer

Can shift authority unintentionally. **Separate registration from transfer workflows**.

### 29.4. Auto-Editing Production Labels During Discovery

Can break selectors, policies, or automation. **Read-only first; mutations require approval**.

### 29.5. Running Terraform Import Then Immediately Applying

Plans may propose replacing/destroying resources. **Import, inspect state, review plans, and seek change approval**.

### 29.6. Enabling Fleet-Wide Policy Enforcement Immediately

Can block running workloads. **Observe, assess, remediate, and enforce progressively**.

### 29.7. Copying Secret Values into the Catalog

Expands blast radius and data exposure. **Store references and metadata, never secret values**.

### 29.8. Assigning All Dependencies to One Service Record

Distorts costs, ownership, and lifecycles. **Separate owned, shared, and consumed resources**.

### 29.9. Treating Stale Status as Live Runtime Health

Webhooks/polling can lag. **Display `observedAt` and source freshness**.

### 29.10. Auto-Cleaning Resources Missing from the Catalog

Can delete valid or shared resources. **Discover, identify consumers, obtain owner review, then retire**.

### 29.11. Migrating Entire Pipelines at Once

Raises change risk and complicates rollbacks. **Standardize stage by stage or by cohort**.

### 29.12. Leaving Services Ownerless Post-Onboarding

Turns the catalog into an unmaintained inventory. **Enforce periodic owner verification and lifecycle reviews**.

### 29.13. Calling Every Service "Fully Onboarded"

Masks gaps in policies, telemetry, or ownership. **Report adoption levels per capability**.

### 29.14. Dropping Legacy Paths During Migration Windows

Can disrupt delivery. **Maintain bounded coexistence with single-writer authority**.

## 30. Checklist Before Marking a Service Onboarded

1. Is the stable service ID confirmed?
2. Were duplicate records/aliases checked?
3. Are owner/service team/on-call verified?
4. Are repository IDs and links accurate?
5. Are runtime targets/environment mappings accurate?
6. Are owned/shared/consumed resources separated?
7. Are dependencies and critical consumers mapped?
8. Does CI/CD status include source and freshness?
9. Does deployment revision match runtime?
10. Are dashboards/logs/traces/alerts/runbooks reachable?
11. Is data classification confirmed?
12. Do secrets use references and access policies only?
13. Are policy evidence/unknowns/exceptions displayed accurately?
14. Does cost mapping carry authority and freshness?
15. Do catalog fields record provenance?
16. Were automation scopes and write permissions reviewed?
17. Did read-only discovery avoid destructive actions?
18. Were IaC imports/plans reviewed where applicable?
19. Do mutations have rollback/change plans?
20. Has the service owner given acceptance?
21. Are support/on-call boundaries clear?
22. Are reconciliation and stale detection active?
23. Does the adoption tier reflect real capabilities?
24. Do known gaps and next actions have owners?
25. Are lifecycle review dates/triggers set?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, onboarding running services is essential for an IDP to deliver value across the existing estate. Brownfield onboarding never needs to start by recreating repositories, pipelines, databases, or runtimes. Discover services and resources, verify stable identities and ownership, assess risk, and choose an appropriate adoption path: register, observe, govern, integrate, automate incrementally, or migrate when justified.

A trustworthy process follows: **read-only discovery → identity/owner resolution → risk/readiness assessment → adoption plan → catalog registration → runtime/CI/CD/observability linkage → policy evidence → approved automation → validation/owner acceptance → reconciliation and lifecycle reviews**. Preserve field-level sources of truth, separate desired/observed state, protect secrets, and block automation on unverified mappings. IaC imports, identity transitions, pipeline migrations, and replatforming each demand dedicated change plans, canaries, rollbacks, and owner approvals.

The goal is helping developers find services, see who owns them, inspect real-time status, and gradually adopt self-service capabilities without disrupting live workloads. When adoption is tiered, evidence-driven, and clearly governed, an IDP expands smoothly from greenfield services across the legacy landscape without turning migration into a gatekeeper for every team.
