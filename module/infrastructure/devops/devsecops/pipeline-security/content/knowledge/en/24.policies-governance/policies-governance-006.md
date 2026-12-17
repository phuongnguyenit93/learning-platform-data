# Inventorying Pipelines, Machine Accounts, Integrations, and Runners

A CI/CD pipeline is a system of components and identities working together to turn source code into artifacts and deploy them into target environments. A single service may use multiple repositories, workflows, reusable actions, runner pools, service accounts, workload identities, secret brokers, registries, scanners, and deployment controllers. If an organization inventories only repositories or primary pipelines, secondary release paths, legacy machine accounts, and rarely used runners can fall outside governance visibility.

A security inventory must answer practical questions: which pipelines can release; which jobs can receive credentials; which machine identities can read secrets or write artifacts; which integrations can access repositories or environments; which runners execute untrusted code; which components are shared across services; who owns each asset; and what evidence confirms the current configuration.

A static spreadsheet goes stale quickly. A useful inventory combines automated discovery, owner attestations, component relationships, effective permissions, and verification workflows. It must surface unowned assets, unused identities retaining privileges, over-scoped integrations, unpatched runners, and pipelines with out-of-band deployment paths.

This lesson explains how to build and maintain an inventory for CI/CD pipelines, machine accounts, integrations, and runners. It covers inventory scope, discovery sources, standardized schemas, dependency graphs, risk classification, effective permissions, identity lifecycles, runner isolation, shared responsibility, drift detection, auditing, and testing inventory completeness.

## Learning Objectives

After completing this lesson, you will be able to:

- Define the asset scope to inventory across the entire CI/CD lifecycle.
- Distinguish pipelines, workflows, jobs, machine identities, integrations, runners, and execution environments.
- Collect data from source control, CI control planes, IAM, secret managers, registries, cloud platforms, and deployment platforms.
- Standardize inventories with stable IDs, owners, purposes, scopes, permissions, lifecycles, and evidence.
- Map relationships across repositories, workflows, identities, runners, integrations, artifacts, and environments.
- Detect excess privileges, unowned credentials, unmanaged runners, and unneeded integrations.
- Assess risk by privilege, trust tier, exposure, blast radius, and criticality.
- Design continuous discovery, reconciliation, and drift alerting.
- Manage exceptions, shared services, and vendor integrations.
- Measure inventory coverage, freshness, ownership, and remediation effectiveness.

## 1. Inventory Purpose and Scope

### Inventory Is the Foundation of Control

You cannot protect what you do not know exists. An inventory enables you to:

- Identify every path that creates, signs, publishes, promotes, and deploys artifacts.
- Know which principals can perform each action.
- Identify which runners and environments execute source or scripts.
- Track which integrations hold read/write access to repositories, registries, cloud accounts, or ticketing systems.
- Link owners to assets and remediation duties.
- Assess blast radius if an identity, runner, or integration is compromised.
- Revoke privileges when services, repositories, or vendor integrations are retired.
- Reconcile actual configurations against policy baselines.
- Support incident response, audits, and access reviews.

An inventory is not merely reference documentation; it feeds policy engines, access reviews, threat models, incident response, and change governance.

### Inventory Along the Artifact Path

Start from the software delivery flow:

1. Source repository and branch/ref.
2. Workflow definitions and reusable workflows/actions.
3. CI orchestrator and job scheduler.
4. Runner pools, runner images, and execution workspaces.
5. Machine identities and secret access.
6. Dependency proxies, package registries, and caches.
7. Build outputs, SBOMs, provenance, and signatures.
8. Scanners, verifiers, and security gates.
9. Approval services and promotion identities.
10. Target artifact registries/repositories.
11. Deployment controllers, GitOps agents, and target environments.
12. Runtime workloads and post-deployment monitors.

Each step may involve multiple components and identities. For instance, one workflow might invoke a reusable workflow in another repository, run on a dedicated runner group, fetch an OIDC token, pull dependencies from a proxy, and publish artifacts to a registry. Every relationship must be captured.

### What to Include in the Inventory

| Category | Assets to Inventory | Examples |
|---|---|---|
| Source | Repositories, branches, workflow files | Application repo, deployment repo |
| Pipeline | Pipelines, workflows, jobs, triggers | Build, release, scheduled scan |
| Automation | Reusable workflows, actions, plugins | Shared release action |
| Machine identity | Service accounts, bots, workload identities | CI publisher, GitOps controller |
| Credential | Tokens, key references, secret bindings | OIDC role, registry token |
| Integration | App installations, webhooks, connectors | SCM-to-CI app |
| Runner | Pools, groups, instances, images | Ephemeral Linux runner |
| Dependency service | Proxies, mirrors, caches | Package proxy |
| Artifact service | Registries, namespaces, repositories | Candidate and release registry |
| Security service | Scanners, signers, verifiers, policy engines | SCA, provenance verifier |
| Deployment | Controllers, agents, targets | GitOps agent, cluster |
| External provider | SaaS/vendor services | Hosted runner or scanner |

Never store secret values in the inventory. Store references, secret manager paths, or credential identifiers alongside required metadata.

## 2. Distinguishing Inventory Objects

### Pipelines, Workflows, and Jobs

- **Pipeline:** the end-to-end flow building or deploying software.
- **Workflow:** the definition of triggers, jobs, and orchestration conditions.
- **Job:** an execution unit with specific permissions, runners, and environments.
- **Step/task:** operations executed inside a job.
- **Trigger:** initiating events such as push, pull request, tag, schedule, or manual dispatch.
- **Reusable workflow/action:** execution logic shared across repositories or teams.

A single workflow may contain jobs across different trust levels. Never assign a single blanket permission profile to an entire workflow when jobs carry differing privileges.

### Machine Identities and Credentials

A machine identity is a non-human principal used by automation or workloads. Common types include:

- CI platform service accounts.
- Repository/project bots.
- Organization-level bots.
- OIDC workload identities.
- Cloud service principals or roles.
- Kubernetes service accounts.
- Registry publisher/puller identities.
- Signing service identities.
- GitOps/deployment controller identities.
- Vendor integration identities.

A credential authenticates or authorizes an identity—such as a token, certificate, private key, or secret reference. One identity can hold multiple credentials; one credential can be misused across multiple jobs if shared.

### Integrations and App Installations

Integrations let one system access another. Examples:

- SCM apps connecting CI platforms.
- CI apps accessing cloud accounts.
- Scanner apps reading repositories and posting statuses.
- ChatOps bots triggering workflows.
- Ticketing integrations opening change requests.
- Registry integrations pulling dependencies.
- Observability integrations reading deployment events.

Inventory integrations at the app installation, tenant, organization, repository scope, and permission levels. Listing only a vendor name is inadequate.

### Runners and Execution Environments

Distinguish:

- Runner pool/group: collection of runners grouped by trust tier or workload.
- Runner instance: specific host/VM/container currently or previously running a job.
- Runner image: image/template and version used for provisioning.
- Execution environment: OS, runtime, toolchain, container, network, and workspace.
- Hosted runner: vendor-managed runner.
- Self-hosted runner: organization-managed runner.
- Ephemeral runner: runner destroyed after a job or bounded session.
- Persistent runner: runner persisting across multiple jobs, requiring residue management.

The inventory must record which jobs may execute on which runner types, not just that runners exist.

## 3. Identifying Discovery Data Sources

### Source Control

Collect:

- Repository ID, internal URL, and owner.
- Visibility, archived state, and default branch.
- Workflow files and workflow revisions.
- Branch protections, required reviews, and CODEOWNERS.
- Deploy keys, bots, and app installations.
- Webhooks, runner labels, and environment protections.
- Reusable workflow/action dependencies.
- Recent activity and last-used timestamps.

Do not inspect workflow files solely on the default branch. Check workflows invoked via reusable references, tags, commits, and release branches.

### CI Control Plane

Collect:

- Pipeline/workflow/job catalog.
- Triggers, schedules, and manual dispatches.
- Run history, actors, and repositories/refs.
- Runner groups, labels, and instance assignments.
- Job permissions and token issuances.
- Environment/secret bindings.
- Reusable workflow/action references.
- Pipeline variables and protected settings.
- Status checks, approval gates, and bypass events.

CI platform APIs or exports are typically the authoritative source for job states and runner assignments. Do not rely solely on repository YAML because settings may live in UIs or organization policies.

### IAM and Identity Providers

Collect:

- Principal ID and identity type.
- Owner/team and business purpose.
- Issuer, subject, audience, and trust conditions.
- Role/group memberships and effective permissions.
- Credential identifiers, creation/expiry, and last-used timestamps.
- Token TTLs, key age, and rotation status.
- Federation relationships and application registrations.
- Disabled, suspended, or orphaned states.
- Privileged permissions and scopes.

Reconcile declared permissions against effective permissions. Roles may inherit rights via groups, policy attachments, or organization bindings invisible in local config files.

### Secret Managers and Credential Brokers

Collect metadata without extracting secret values:

- Secret ID/path and owner.
- Consumer identities/workflows.
- Environment and scope.
- Version/rotation metadata.
- Last access and accessing principal.
- Expiry/lease duration.
- Dynamic secret roles.
- Policies and audit references.
- Credential broker audiences/claims.

Flag secrets lacking owners or consumers as orphaned for verification and controlled revocation.

### Registries, Dependency Proxies, and Caches

Collect:

- Registries/repositories/namespaces.
- Publisher, puller, and admin identities.
- Package coordinates and digests.
- Immutability/overwrite policies.
- Retention, quarantine, and replication settings.
- Cache namespace/key policies and owners.
- Dependency source allowlists.
- Access audits and last-used timestamps.
- Signature/provenance enforcement.

### Cloud, Kubernetes, and Deployment Platforms

Collect:

- Accounts/subscriptions/projects and environments.
- Clusters, namespaces, and service accounts.
- Workload identity bindings.
- Deployment controllers and GitOps agents.
- IAM roles/role bindings and admission policies.
- Network routes, egress, and secret bindings.
- Deployment histories, runtime image digests, and target resources.
- Break-glass principals and privileged roles.

### Vendor and SaaS Integrations

Collect:

- Vendor/service and tenant.
- Integration/app ID.
- Internal owner and business purpose.
- Accessed data categories.
- Permission scopes and installation targets.
- Token/certificate references and expiry.
- Contract/security assurances and incident contacts.
- Log availability, retention, and export capabilities.
- Renewal/termination dates and offboarding plans.

Link vendor inventories with procurement, security reviews, and service owners to avoid active integrations lingering after contracts or needs end.

## 4. Building a Standardized Inventory Schema

### Minimum Fields

Every record requires:

- Stable ID: unique identifier independent of display names.
- Type: pipeline, workflow, identity, integration, runner, registry, or service.
- Name and description.
- Owning team and accountable owner.
- Environment and scope.
- Purpose/business service.
- Source of truth and discovery method.
- Created/updated/last-seen/last-used timestamps.
- Lifecycle state.
- Trust tier and criticality.
- Effective permissions and credential references.
- Dependencies/relationships.
- Evidence references.
- Review date and exception references.

Never use display names as primary keys since names can change or collide.

### Example Record Schema

~~~yaml
inventory_item:
  id: "runner-pool-prod-release"
  type: "runner_pool"
  name: "production-release-runners"
  description: "Ephemeral runners for trusted release workflows"
  owner:
    team: "ci-platform"
    accountable: "platform-owner-role"
    backup: "platform-oncall"
  scope:
    organization: "example-org"
    repositories:
      - "service-a"
      - "service-b"
    environments:
      - "production"
  classification:
    trust_tier: "trusted-release"
    criticality: "high"
    data_sensitivity: "internal"
  configuration:
    image_digest: "sha256:..."
    ephemeral: true
    network_profile: "release-egress"
  lifecycle:
    state: "active"
    created_at: "2026-01-01T00:00:00Z"
    last_seen_at: "2026-12-14T00:00:00Z"
    review_due_at: "2027-01-01T00:00:00Z"
  evidence_refs:
    - "runner-config-snapshot"
    - "access-review-2026-Q4"
~~~

Adapt this illustrative schema to your tooling. Never place tokens, private keys, passwords, or secret values inside records.

### Standardizing Enums and Timestamps

Define shared values:

- Lifecycle: planned, active, suspended, deprecated, retired, unknown.
- Trust tier: untrusted, standard, trusted-build, trusted-release, production-control.
- Criticality: low, medium, high, critical.
- Ownership: owned, shared, vendor-managed, orphaned.
- Discovery status: confirmed, inferred, stale, unknown.
- Permission: read, write, publish, sign, deploy, admin, delete.
- Timestamp: UTC ISO 8601.

Retain both raw source values and normalized values for traceability. Never force a specialized permission into a generic label if doing so obscures its meaning.

## 5. Mapping Component Relationships

### Inventories Must Model Graphs

Isolated records cannot reveal blast radius. Model relationships:

- Repository triggers workflow.
- Workflow invokes reusable workflow/action.
- Job schedules onto runner pool.
- Job assumes machine identity.
- Identity reads secret or accesses registry.
- Build job produces artifact digest.
- Scanner evaluates artifact.
- Gate decision authorizes promotion.
- Promotion identity writes to release repository.
- Deployment controller pulls digest and applies config.
- Runtime workload assumes service identity.

Relationships can carry direction, scope, permissions, and evidence.

### Logical Graph Example

~~~text
Repository
  -> Workflow
      -> Job
          -> Runner pool
          -> Workload identity
              -> Secret reference
              -> Dependency registry
          -> Build artifact
              -> Artifact registry
              -> Scanner and verifier
                  -> Gate decision
                      -> Promotion identity
                          -> Release registry
                              -> Deployment controller
                                  -> Production environment
~~~

Graphs answer critical questions: if a runner pool is compromised, which repositories and identities are exposed? If a bot is revoked, which pipelines break? If an integration holds write access across many repositories, what is the blast radius?

### Do Not Confuse Dependency with Ownership

A pipeline may depend on a platform-managed registry, yet the service owner remains accountable for ensuring the service never consumes unverified artifacts. Document separately:

- Dependency provider/owner.
- Dependency consumer.
- Permissions exercised by the consumer.
- SLAs and failure behavior.
- Provider-owned controls/evidence.
- Consumer-owned controls/evidence.

## 6. Inventorying Machine Identities and Service Accounts

### Every Identity Requires an Owner and Purpose

Minimum inventory for machine identities:

- Principal ID and identity provider.
- Identity type: bot, service account, workload identity, service principal.
- Owning team and backup.
- Business purpose.
- Permitted repositories/workflows/jobs.
- Issuer, subject, and audience if federated.
- Roles, permissions, and resource scopes.
- Credential references, TTL, and expiry.
- Created, last-used, and last-reviewed timestamps.
- Rotation/revocation procedures.
- Incident contact and dependencies.

Flag identities lacking owners or purposes for investigation; never delete blindly before verifying dependencies.

### Prefer Short-Lived Workload Identities

For OIDC/workload federation, inventory:

- Issuer URL.
- Subject claims and repository/ref/environment bindings.
- Audience.
- Trust policy version.
- Assumed role.
- Session duration.
- Token issuance/assumption audits.
- Permitted workflow events and branches.
- Negative tests covering forks, branches, or out-of-scope repositories.

For long-lived credentials, record:

- Credential ID/reference (never secret values).
- Credential type and storage location.
- Owner and consumers.
- Creation date, expiry, and last rotation.
- Last-used timestamp and access logs.
- Revocation procedure upon compromise.

### Detecting Orphaned Identities

Indicators include:

- Owning team no longer exists.
- Repository is archived yet a bot retains privileges.
- Credentials show no `last-used` activity for extended periods.
- Service accounts lack purpose or consumers.
- Tokens lack expiration dates.
- Roles remain assigned to disabled principals.
- Vendor integrations ended yet apps remain installed.
- Machine accounts hold broader admin privileges than required.

Verify with owners and dependencies before revoking. For high-privilege identities, prefer controlled disabling, monitoring impact, and then deleting per lifecycle rules.

## 7. Inventorying Integrations and Connected Apps

### Permission Scopes Must Be Recorded Specifically

Every integration requires:

- Integration ID and app installation ID.
- Vendor/product and tenant.
- Internal owner and business purpose.
- Permission scopes.
- Accessible repositories/projects/organizations.
- Read/write/admin/delete capabilities.
- Webhook/event subscriptions.
- Credential type and expiry reference.
- Accessed/transferred data.
- Last-used timestamp and audit source.
- Contract/review/renewal dates.
- Offboarding owner.

An app may be installed at the organization level when only a few repositories need it. Restrict installations to specific repositories whenever supported by the platform.

### Checking Effective Permissions

Do not inspect only declared permission scopes. Verify:

- App installation targets.
- Organization/repository grants.
- Group inheritance.
- Actual token permissions.
- Webhook secrets/configs.
- API endpoints invoked by the integration.
- Ability to trigger workflow runs or alter statuses.
- Ability to read secrets or environment metadata.
- Rights to manage runners, branch rules, or deployments.

If an app holds write access when only read/status is required, schedule remediation to narrow its scope.

### Unused Integrations

Check last-used timestamps, event histories, owner confirmations, and dependencies. Before removing:

1. Identify consumers and workflows.
2. Check infrequent scheduled jobs or webhooks.
3. Confirm with the owner.
4. Create a change/communication record.
5. Revoke permissions or disable the installation.
6. Monitor downstream errors.
7. Delete credentials/webhook secrets per policy.
8. Update the inventory and audit trail.

Never delete an integration solely due to short-term inactivity if it supports disaster recovery or periodic operations.

## 8. Inventorying Runner Pools and Runner Instances

### Runner Pools

Record:

- Pool/group ID and owner.
- Trust tier and allowed repositories/workflows.
- Hosted/self-hosted status.
- OS/architecture and image digest.
- Ephemeral/persistent lifecycle.
- Network profile and egress rules.
- Host mounts, privileged mode, and runtime access.
- Identity/secret access.
- Cache/workspace policies.
- Concurrency, capacity, and patch baseline.
- Last health check and last review.

### Runner Instances

Record per-instance metadata:

- Runner ID/hostname or cloud resource ID.
- Pool/group and image version.
- Job/run ID and repository/ref.
- Provisioned/start/end timestamps.
- Principal/workload identity.
- Network profile.
- Patch/agent version.
- Ephemeral cleanup outcome.
- Incident/quarantine state.

Avoid retaining personal data or workspace contents unnecessarily. Instance inventories should retain metadata needed for investigations and lifecycle tracking without copying secrets or sensitive source.

### Hosted vs. Self-Hosted Runners

Hosted runners still require inventorying trust assumptions, image families, regions, isolation, token scopes, and vendor assurances. Self-hosted runners additionally require host owners, patching, networking, admin access, hardening, and teardown lifecycles.

Never assume hosted runners are unconditionally safe or self-hosted runners are inherently unsafe. Classify by trust boundaries, privileges, isolation, and evidence.

### Ephemeral vs. Persistent Runners

Ephemeral runners reduce inter-job state residue, yet require verifying:

- Instances are actually destroyed.
- Disks/workspaces are never reused.
- Credentials expire or are revoked.
- External caches are managed separately.
- Image provisioning is verified.
- Instances deregister after jobs finish.

Persistent runners demand stricter controls over cleanup, workspace isolation, patching, user access, and job scheduling. Never place untrusted jobs and release jobs on the same persistent runner state without strong isolation.

## 9. Inventorying Caches, Workspaces, and Dependency Paths

### Caches Carry Trust Context

Cache inventory includes:

- Cache service/namespace.
- Owner and consumer workflows.
- Key format and restore prefixes.
- Producer/consumer trust tiers.
- TTL and retention.
- Write/read permissions.
- Integrity/provenance controls.
- Last-used timestamp and access audits.

Caches written by untrusted jobs must never be consumed as trusted inputs in release builds without integrity checks and isolated namespaces.

### Workspaces and Persistent Volumes

Record:

- Workspace path/type and lifetime.
- Shared volumes/mounts.
- Job isolation.
- Cleanup policies.
- Access identities.
- Snapshots/backups.
- Data classification.
- Runner reuse conditions.

If workspaces are reused, run tests confirming subsequent jobs cannot read prior jobs' files, sockets, credentials, or metadata.

### Dependency Paths

Inventory dependency sources:

- Public registries.
- Internal proxies/mirrors.
- Git dependencies.
- Container base images.
- Package caches.
- Vendor download endpoints.
- Build tool/plugin repositories.

Record allowlists, TLS/trust configs, checksum/signature policies, proxy identities, fallback sources, and audits. A dependency proxy can become a trust anchor if every build trusts whatever it returns.

## 10. Assessing Privileges and Trust Tiers

### Building a Permission Inventory

For each principal or integration, build a matrix:

| Principal | Subject/scope | Permission | Environment | Trust tier |
|---|---|---|---|---|
| Build identity | Candidate namespace | write candidate | Build | Trusted-build |
| Scan identity | Artifact digest | read artifact/write report | CI | Standard |
| Promotion identity | Approved digest | copy to release | Release | Trusted-release |
| Deploy identity | Approved resource set | apply update | Production | Production-control |
| GitOps identity | Declared namespace | reconcile | Production | Production-control |

Replace examples with actual permissions queried from IAM/registries/deployment platforms.

### Assessing Effective Permissions

Aggregate:

- Direct grants.
- Group/role inheritance.
- Organization policies.
- Resource policies.
- Token claims and audiences.
- Environment protections.
- Conditional access rules.
- Temporary grants.
- Break-glass memberships.

Permission inventories must reflect effective access rather than declarations inside a single file.

### Criticality Ranking

Evaluate using:

- Privilege level.
- Resource scope.
- Cross-repository/tenant reach.
- Access to secrets/signing/production.
- Ability to alter policies or audits.
- Runner trust tier.
- External exposure.
- Artifact integrity impact.
- Availability impact.
- Dependency centrality.

An integration holding write access across hundreds of repositories or a shared runner pool may carry high criticality even without direct production deployment access.

## 11. Ownership, Lifecycle, and Reviews

### Explicit Owners for Every Record

Every item requires:

- Accountable owner.
- Technical/operator owner.
- Backup contact/role.
- Business purpose.
- Consumers.
- Review cadence.
- Remediation path.

For shared services, list both provider owner and consumer owners. For vendor-managed items, list the internal service owner accountable for the vendor relationship and evidence.

### Lifecycle States

Define states:

- Planned: approved but not yet deployed.
- Active: currently in use.
- Suspended: paused temporarily, recoverable.
- Deprecated: barred from new workloads.
- Retired: decommissioned with privileges revoked.
- Unknown: state unverified.

Never transition to retired simply because an owner claims an asset is unused; check credentials, integrations, runner registrations, and downstream dependencies.

### Risk-Based Reviews

Suggested cadences depending on organizational policy:

- Critical identities, signing, production runners, and deployment integrations: review more frequently.
- High-privilege service accounts and organization apps: at least on the scheduled access-review cycle.
- Standard runners/integrations: periodic owner review.
- Low-risk metadata: verify on changes or discovery updates.

Set cadences by risk rather than applying one schedule to every asset.

### Offboarding

When a service, repository, or vendor integration retires:

1. Confirm owner and consumers.
2. Inventory downstream dependencies.
3. Disable associated triggers or workflows.
4. Revoke machine identities and credentials.
5. Remove integrations/webhooks.
6. Delete runner registrations and resources per policy.
7. Delete or archive caches/artifacts per retention rules.
8. Update registry/secret/IAM permissions.
9. Verify no residual access paths remain.
10. Mark retired and archive evidence.

## 12. Continuous Discovery and Reconciliation

### Combining Automated Discovery with Owner Attestation

Automated sources discover repositories, workflows, app installations, identities, runners, registries, and cloud roles. Owners attest to purpose, criticality, dependencies, and business state.

Separate fields:

- Auto-discovered: IDs, permissions, timestamps, resource links.
- Owner-attested: purpose, service owner, expected consumers.
- Derived: risk scores, trust tiers, blast radius.
- Verified: evidence confirmed by reviewers.

Never allow owners to overwrite raw discovery evidence to conceal actual configurations.

### Multi-Source Reconciliation

Examples:

- Repository declares a workflow, yet the CI control plane shows no runs.
- CI control plane lists a runner group, yet the inventory lacks an owner.
- IAM contains a service account with no pipeline consumer.
- Secret manager logs access to a path by an uninventoried principal.
- Registry lists a publisher with no linked build workflow.
- Deployment controller holds production rights without a matching release path.
- Vendor app installation exists after the contract or service owner ended.

Each mismatch requires a status and remediation owner. Never auto-delete items merely because one source fails to return data.

### Freshness and Last-Seen Tracking

Record timestamps for:

- Last discovered.
- Last owner attestation.
- Last access review.
- Last used.
- Last configuration change.
- Last successful reconciliation.

Set freshness SLAs by criticality. Overdue items should alert and may face privilege restrictions per policy.

## 13. Detecting Drift and Uninventoried Assets

### Drift Is Divergence Between Expected and Actual State

Examples:

- New workflow appears without an owner.
- Runner pool provisioned outside IaC/control plane.
- Service account receives extra roles.
- Integration installed across a new organization.
- Registry ACL opens write access to a broad group.
- OIDC trust condition adds wildcards.
- Runner shifts from ephemeral to persistent.
- Job begins reading undeclared secrets.
- New deployment path bypasses gates.
- Audit retention decreases.

### Handling Drift

1. Detect and capture sources/evidence.
2. Identify affected items and owners.
3. Evaluate privilege, scope, and blast radius.
4. For high risks, pause or revoke per incident/change policy.
5. Determine whether drift reflects an approved or unauthorized change.
6. Restore baseline or file a valid change request.
7. Test effective permissions.
8. Update the inventory and audit log.
9. Add detection rules if drift previously went unseen.

Avoid auto-reverting every change blindly, as that could disrupt production. For unexplained privileged changes, contain per runbooks and incident authority.

### Shadow Pipelines

Shadow pipelines are workflows or deployment paths outside the main catalog—such as manual scripts, scheduled jobs, secondary GitOps repos, or bots calling APIs directly. Detect via:

- Registry publisher activity lacking build runs.
- Cloud deployment events lacking approval references.
- New app installations/webhooks.
- New service accounts or token usage outside expected subjects.
- Runner jobs unlinked to known repositories.
- New artifacts lacking provenance.
- Production changes lacking deployment records.

Every execution path capable of altering artifacts or production state must enter the inventory or be blocked.

## 14. Inventory in Incident Response

### Using Graphs to Determine Blast Radius

When a machine identity is compromised, query:

- Repositories/workflows/jobs using the identity.
- Accessible secrets and resources.
- Runner instances and network profiles.
- Published or consumed artifacts.
- Registry namespaces and consumers.
- Deployment environments and runtime workloads.
- Other identities sharing the same credentials or permissions.

When a runner is compromised, trace all jobs run on that instance/pool, shared caches/workspaces, and tokens issued during the time window.

### Evidence and Containment

The inventory should reference:

- Identity audits and token issuances.
- Runner lifecycles and job assignments.
- Integration permission snapshots.
- Registry activity and digests.
- Deployment histories and runtime inventories.
- Owners/on-call contacts and revocation runbooks.

Do not treat the inventory as proof of historical events. It shows potential access and relationships; logs and audits establish actual activity.

### Post-Incident

- Update trust tiers and criticality if prior assumptions proved wrong.
- Add overlooked assets, identities, or integrations.
- Record revoked/rotated credentials.
- Mark quarantined runners/images.
- Update consumers and dependencies.
- Add detections for shadow pipelines.
- Assign owners and due dates for remediation.

## 15. Vendor Management and Shared Responsibility

### Vendor-Managed Runners or Integrations

Document clearly:

- What the vendor/operator is responsible for.
- Which configs and permissions the organization manages.
- Data flows and data residency.
- Tenant isolation and runner isolation.
- Identity/credential boundaries.
- Log/evidence access.
- Patch/vulnerability response.
- Incident notification and escalation.
- Retention/deletion.
- Exit/offboarding processes.

Never assume that because a vendor manages runners, the organization does not need to know which runners execute workflows or which identities are granted.

### Assurance and Evidence

Collect appropriate evidence:

- Security assessments/attestations.
- Configuration documentation.
- Access and audit reports.
- Incident notification commitments.
- Vulnerability/patch SLAs.
- Subprocessor lists.
- Data deletion/retention terms.
- Integration permission snapshots.

Evaluate internal configurations as well. Even a well-assured service can be over-privileged within your tenant.

### Vendor Offboarding

Upon terminating an integration:

- Revoke app installations and OAuth grants.
- Rotate/revoke credentials.
- Remove webhooks and trust relationships.
- Deregister runners.
- Export evidence needed for retention.
- Verify data deletion per agreement.
- Update inventory and owners.
- Confirm no route/API access remains.

## 16. Governance, Auditing, and Metrics

### Inventory Audit Records

Store:

- Discovery source and collection timestamp.
- Item ID/type and raw source reference.
- Owner attestations.
- Permission snapshots and scopes.
- Configuration versions/digests.
- Change/approval references.
- Reconciliation outcomes.
- Exceptions/risk acceptances.
- Reviewer and review date.
- Lifecycle transitions and revocation evidence.

Audits must establish where an item came from, who attested to it, and who modified it and when.

### Coverage and Quality Metrics

Track:

- Percentage of repositories with owners and workflow inventories.
- Percentage of machine identities with owners, purposes, and expiry.
- Percentage of integrations with scopes and last-used tracking.
- Percentage of runner pools with trust tiers, image digests, and owners.
- Percentage of privileged identities completing access reviews.
- Count of orphaned/unknown assets.
- Count of excess privileges and non-expiring credentials.
- Percentage of items exceeding freshness thresholds.
- Number of shadow pipelines detected.
- Time from discovery to owner assignment.
- Time from drift alert to remediation.
- Percentage of retired items with all access revoked.

Do not measure merely total item counts. Measure accuracy, freshness, relationship coverage, and effective-permission evidence.

### Review Governance

Review the inventory when:

- Adding repositories, workflows, or runner pools.
- Adding integrations or vendors.
- Modifying identity federation or roles.
- Changing registries, caches, or signing services.
- Opening new deployment paths.
- Experiencing incidents or near misses.
- Reorganizing teams or changing service ownership.
- Access reviews surface unowned principals.

## 17. Example: Inventorying a Service Release Path

Suppose Service A has a source repository, a build workflow, a reusable release workflow, hosted runners for tests, and self-hosted ephemeral runners for releases. The build job uses a workload identity to read a dependency proxy; the publisher writes candidates; scanners and verifiers evaluate digests; a promotion service copies artifacts to a release registry; and a GitOps controller deploys to production.

The inventory should contain records for:

| Record | Owner | Scope/permission | Evidence |
|---|---|---|---|
| Source repository | Service owner | Source, workflows, and branch policies | Repository settings snapshot |
| Build workflow | Development | Read source, create candidates | Workflow revision/run history |
| Reusable release workflow | Platform | Trusted release orchestration | Pinned revision and review |
| Test runner pool | Platform | Untrusted/test workloads | Image and isolation report |
| Release runner pool | Platform | Trusted release jobs only | Runner config and assignment |
| Build identity | Platform/IAM owner | Read dependencies, write candidates | Effective permission snapshot |
| Scanner identity | Security/platform owner | Read artifacts, write reports | Scan service audit |
| Promotion identity | Release platform owner | Copy approved digests | Registry policy and audit |
| GitOps identity | Operations/platform owner | Reconcile scoped production resources | Role binding and sync history |
| Registry integration | Platform owner | Scoped package access | App installation and ACLs |
| Production deployment | Operations owner | Apply approved manifests | Approval and deployment records |

Relationships must show that the build identity cannot deploy to production; the scanner identity cannot alter artifacts; the promotion identity cannot change registry ACLs; and the GitOps identity reconciles only permitted namespaces. If any permission exceeds scope, the inventory opens a finding for the owner to resolve.

### Coverage Checks

- Every workflow has a repository owner and triggers.
- Every job has a runner class and identity.
- Every machine identity has a purpose, owner, and effective permissions.
- Every integration has a permission scope and last-used timestamp.
- Every artifact has a producer, digest, and consumers.
- Every deployment path has a controller, targets, and approvals/gates.
- Every runner pool has a trust tier, image digest, and lifecycle.
- Every shared service has a provider owner and consumer list.

## 18. Inventory and Relationship Register Templates

### Machine Identity Template

~~~yaml
machine_identity:
  id: "ci-service-a-build"
  provider: "workload-identity"
  type: "oidc"
  owner_team: "service-a"
  platform_owner: "identity-platform"
  purpose: "Build candidate artifact"
  trust:
    issuer: "https://issuer.example"
    subject: "repo:org/service-a:ref:refs/heads/main"
    audience: "artifact-registry"
  permissions:
    - resource: "candidate/service-a"
      actions: ["read", "write"]
  consumers:
    - "workflow/service-a/build"
  credential:
    mode: "short-lived"
    max_ttl: "15m"
  lifecycle:
    state: "active"
    last_used_at: "2026-12-14T10:00:00Z"
    review_due_at: "2027-01-14T00:00:00Z"
  evidence_refs:
    - "iam-effective-access"
    - "token-issuance-audit"
~~~

### Integration Template

~~~yaml
integration:
  id: "scm-ci-app-service-a"
  vendor: "ci-platform"
  app_installation_id: "installation-ref"
  owner_team: "ci-platform"
  business_purpose: "Trigger and report CI workflows"
  scope:
    organization: "example-org"
    repositories:
      - "service-a"
  permissions:
    - "repository:read"
    - "checks:write"
  credential_ref: "secret-manager://integration/scm-ci"
  lifecycle:
    state: "active"
    last_used_at: "2026-12-14T10:00:00Z"
    review_due_at: "2027-01-14T00:00:00Z"
  evidence_refs:
    - "app-installation-snapshot"
    - "permission-review"
~~~

### Runner Pool Template

~~~yaml
runner_pool:
  id: "runner-prod-release"
  owner_team: "ci-platform"
  trust_tier: "trusted-release"
  execution:
    hosted: false
    ephemeral: true
    image_digest: "sha256:..."
    os_arch: "linux-amd64"
    network_profile: "release-egress"
  allowed_workloads:
    repositories:
      - "service-a"
    workflows:
      - "release"
  permissions:
    secrets: "brokered-short-lived"
    registry: ["candidate:read", "release:write"]
    production: "none"
  lifecycle:
    state: "active"
    last_patch_at: "2026-12-01T00:00:00Z"
    last_review_at: "2026-12-10T00:00:00Z"
  evidence_refs:
    - "runner-hardening-report"
    - "ephemeral-cleanup-test"
~~~

### Relationship Template

~~~yaml
relationship:
  from_id: "workflow-service-a-release"
  relation: "runs_on"
  to_id: "runner-prod-release"
  scope:
    repository: "service-a"
    environment: "release"
  permissions_used:
    - "candidate:read"
    - "release:write"
  evidence_ref: "ci-run-assignment"
  observed_at: "2026-12-14T10:00:00Z"
~~~

These templates are illustrative. Standardize schemas, validate references, and control read access to inventories. Never store secret values, tokens, or private keys.

## 19. Testing Inventory Completeness and Accuracy

### Discovery Testing

| Scenario | Expected Outcome |
|---|---|
| Create new repository with workflow | Inventory detects repository/workflow and missing owner |
| Create scheduled workflow with no recent runs | Still discovered from control plane |
| Add reusable workflow reference | Dependency relationship updated |
| Grant new role to machine identity | Effective permission snapshot updates |
| Install integration on new repository | Scope and owner updated |
| Spin up runner instance outside standard pool | Drift alert emitted |
| Ephemeral runner not destroyed | Lifecycle finding opened |
| Secret accessed by unknown principal | Access event correlated with inventory |
| Registry publisher unlinked to any build | Orphan publisher finding |
| Deployment event lacking approval reference | Shadow deployment finding |
| Owning team deleted/renamed | Ownership record marked for verification |
| Credential expired yet integration still operates | Lifecycle mismatch alerted |
| Unused integration retains write access | Review/revoke action opened |
| Runner switches to persistent | Trust tier and risk assessment re-evaluated |
| Cache used across trust tiers | Policy/test flags invalid consumer |

### Relationship and Blast-Radius Checks

- Query which repositories can assume a given machine identity.
- Query all jobs allowed to run on a runner pool.
- Query integrations holding write/delete permissions.
- Query artifacts lacking producers/provenance.
- Query deployments lacking gates/approvals.
- Query identities able to reach secrets or signing.
- Query services sharing runners/caches/registries.
- Query critical assets lacking owners or backups.

### Acceptance Criteria

- Pipelines, workflows, and jobs are inventoried from source control and CI control planes.
- Machine identities record owners, purposes, scopes, and effective permissions.
- Integrations record installation scopes, permissions, last-used timestamps, and offboarding owners.
- Runner pools/instances record trust tiers, images, lifecycles, networks, and job links.
- Artifacts and deployments link to producers, digests, gates, and consumers.
- Secrets appear only as references/metadata without values.
- Relationship graphs support blast-radius queries.
- Discovery records include timestamps, sources, and confidence.
- Drift and shadow pipelines are detected, assigned owners, and tracked.
- Access reviews and lifecycle reviews produce evidence.
- Retired items have revoked identities, integrations, and permissions.
- Negative tests confirm discovery catches new items, new privileges, and out-of-catalog deploy paths.

## 20. Inventory Operations Checklist

- [ ] Scope covers source, pipelines, workflows, jobs, and triggers.
- [ ] Reusable workflows, actions, plugins, and external integrations are recorded.
- [ ] Machine identities record ID, owner, purpose, issuer/subject/audience, and permissions.
- [ ] Credentials contain only references, TTL, expiry, and last-used metadata.
- [ ] Integrations record app installation ID, permission scope, consumers, and vendor owner.
- [ ] Runner pools and instances record trust tiers, image digests, networks, and lifecycles.
- [ ] Hosted/self-hosted and ephemeral/persistent classifications are recorded.
- [ ] Caches, workspaces, and dependency sources record owners and trust contexts.
- [ ] Registries record publisher/puller/admin scopes and immutability policies.
- [ ] Signing, scanners, verifiers, policy engines, and deployment controllers are inventoried.
- [ ] Effective permissions are reconciled against IAM and resource policies.
- [ ] Producer-consumer relationships and dependencies are stored as graphs.
- [ ] Every record includes source of truth, last-seen timestamp, and review date.
- [ ] Owner attestations never overwrite raw discovery evidence.
- [ ] Orphaned identities, integrations, and runners are detected.
- [ ] Drift and shadow pipelines have alerts, owners, and remediation.
- [ ] Offboarding revokes credentials, app grants, runner registrations, and access.
- [ ] Vendor/shared responsibilities maintain evidence and exit plans.
- [ ] Incident response can query the inventory to determine blast radius.
- [ ] Metrics measure coverage, freshness, ownership, and remediation.
- [ ] Tests cover discovery, permission drift, orphans, and alternate deploy paths.

Inventorying pipelines, machine accounts, integrations, and runners establishes an auditable picture of how software is built and deployed. Inventories must bind assets to owners, purposes, effective permissions, trust tiers, lifecycles, and dependency graphs; automated discovery must reconcile with owner attestations and control-plane evidence. When kept current, with drift surfaced, obsolete identities/integrations revoked, and every release path cataloged, organizations can accurately evaluate blast radius, enforce least privilege, and respond decisively to incidents.
