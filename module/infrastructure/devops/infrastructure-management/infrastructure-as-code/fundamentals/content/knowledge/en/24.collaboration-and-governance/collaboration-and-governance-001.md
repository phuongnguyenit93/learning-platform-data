# Defining Ownership for Code, State, and Resources

In an Infrastructure as Code (IaC) system, source code may be modified by multiple teams, state may be used by multiple pipelines, and cloud resources may serve multiple applications. Without clearly defining who is responsible for each part, teams can easily run into issues such as two pipelines modifying the same state concurrently, resources having no one to handle incidents, pull requests being abandoned, or resources continuing to exist after a service has been decommissioned.

IaC governance must clarify three related but distinct types of ownership: **code and module ownership**, **state and deployment workflow ownership**, and **resource or service ownership**. In addition, it is necessary to define the statuses of changes and resources, the authoritative source of truth for each status, and the handover process when responsibilities change.

## 1. Why Is Defining Ownership Necessary?

Ownership indicates who is responsible for ensuring a component is properly maintained, modified, and operated. In IaC, ownership helps answer:

- Who reviews and approves changes in a repository or module?
- Who is responsible for the state backend, state locking, and recovery?
- Who decides which resources are created, replaced, or deleted?
- Who receives alerts when a resource or service encounters an incident?
- Who updates the configuration when drift occurs or requirements change?
- Who confirms that a resource can be decommissioned and deleted?
- Who takes over responsibility when a team, application, or project is handed over?

If ownership is unclear, a change may be merged without anyone understanding its impact; a resource may be neglected because the team writing the module thinks the application team manages it, while the application team assumes it is the platform's responsibility.

Ownership does not necessarily mean one person performs every operation directly. One team may own the service, a platform team may operate shared modules, a security team may define guardrails, and finance may manage cost centers. What matters is that decision-making, execution, support, and approval responsibilities are clearly documented.

## 2. Distinguishing Types of Ownership

| Scope | Primary Responsible Owner | Example Responsibilities |
|---|---|---|
| Repository or IaC code | Code owner / maintainer | Review, quality, structure, dependencies, and code releases |
| Shared module | Module owner | Interface, versioning, compatibility, and usage documentation |
| Root module or environment | Environment owner / deployment owner | Environment configuration, plan, apply, and environment-specific changes |
| State and backend | State owner / platform operator | Access permissions, locking, backup, versioning, and restore |
| Cloud resource | Resource owner | Configuration, security, lifecycle, cost, and incident handling |
| Service or workload | Service owner | SLOs, operations, dependencies, data, and user experience |
| Policy | Policy owner / governance owner | Rules, exceptions, testing, and policy updates |

A resource may involve multiple parties, but a single ultimate point of accountability must be identified for each decision. For example, the platform team owns the shared network module, while the application team owns the workload using the subnets created by that module.

Do not use a single `owner` field to represent all roles. The code owner, state owner, resource operator, and cost center may differ. If needed, use separate fields such as `code_owner`, `service_owner`, `resource_owner`, `managed_by`, and `cost_center`.

## 3. Defining Owners for Repositories and IaC Directories

An IaC repository needs clear maintainers. For large repositories, ownership can be divided by directory or component group:

```text
infrastructure/
  modules/
    network/             # platform team
    database/            # data platform team
    application/         # application platform team
  environments/
    dev/                 # development environment owners
    staging/              # release engineering
    production/           # production operations
  policies/               # security governance
```

The example above only illustrates one way to divide scope. An organization must choose boundaries that fit its repository structure and how teams actually operate.

GitHub's `CODEOWNERS` file or an equivalent mechanism on a Git platform can assign review teams to specific paths:

```text
# Shared infrastructure modules
/infrastructure/modules/network/       @org/platform-network
/infrastructure/modules/database/      @org/data-platform

# Environment roots
/infrastructure/environments/production/ @org/production-ops

# Security and governance policies
/infrastructure/policies/              @org/security-governance
```

CODEOWNERS helps automatically request reviews from the appropriate groups, but it does not replace branch protection, merge permissions, or deployment approval workflows. The Git platform must be configured so that required reviews are enforced and cannot be bypassed by unauthorized users.

Owners should be reviewed when teams are renamed, repositories move across organizations, or modules are handed over. A CODEOWNERS file pointing to a disbanded team no longer establishes real accountability.

## 4. Shared Module Ownership

Shared modules affect multiple environments or multiple teams. Module owners must be responsible for:

- Purpose, scope, and cases the module does not support.
- Interfaces including inputs, outputs, data types, validations, and defaults.
- Supported Terraform and provider versions.
- Dependency locks, module sources, and release processes.
- Testing, security reviews, and migration documentation.
- Backward compatibility and deprecation timelines for old interfaces.
- Support channels and how breaking changes are announced.

Teams consuming a module are responsible for providing appropriate inputs, reviewing the impact on their workloads, and updating versions according to the process. Module owners should not unilaterally apply changes to every consuming environment without agreed-upon permissions and deployment procedures.

Immutable versions or refs should be used for released modules. Referencing a moving branch such as `main` can cause the same configuration to pull different content at different times. When a module releases a new version, callers must proactively upgrade the version and generate a new plan.

## 5. State and Backend Ownership

State is critical operational data. State ownership must define who manages the backend, who has read/write permissions, who is authorized to perform recovery, and who is responsible when a state lock or state corruption occurs.

Responsibilities that must be assigned:

- Managing the bucket/container or backend service.
- Configuring encryption, KMS keys, or equivalent mechanisms.
- Assigning read, write, list, delete, and restore permissions.
- State locking and handling abandoned locks.
- Versioning, backup, retention, and restore testing.
- Migrating state when changing backends or splitting/merging management scopes.
- Audit logging and investigating anomalous access.

The state owner is typically the platform or infrastructure operations team. Application teams may be granted permission to run pipelines against their own service's state, but do not necessarily need backend administration permissions or read access to other teams' states.

### A Resource Should Have Only One Authoritative State Owner

If two independent states manage the same resource, both may produce conflicting plans, overwrite configurations, or attempt to delete a resource that the other side still uses. It is essential to define which state is the authoritative management source for each resource.

When moving a resource between two states is necessary, use supported migration procedures, coordinate halting writes, back up the state, move the resource address, and verify the plan after handover. Do not allow both states to manage the same object over an extended period.

## 6. Resource and Service Ownership

The resource owner is responsible for a resource throughout its entire lifecycle, from creation to decommissioning. Typical responsibilities include:

- Defining the resource's purpose and criticality.
- Maintaining configuration, patches, and security requirements.
- Monitoring health, capacity, backups, and recovery.
- Handling drift or out-of-band changes.
- Managing costs and optimizing utilization.
- Updating the owner when a service transfers teams.
- Approving decommissioning and confirming deletion.

The resource owner is not necessarily the person with direct administrative permissions on the cloud. Operational permissions may be restricted to pipelines or the platform team; the owner remains responsible for defining required changes and confirming outcomes.

For production services, there should be a service owner accountable overall for quality and operations. Resources such as databases, networking, compute, and logging may have separate operators, but agreements on escalation and responsibility boundaries must be in place.

## 7. RACI Model for IaC Changes

RACI helps clarify roles in an activity:

- **Responsible (R):** the person or group directly performing the work.
- **Accountable (A):** the person or group holding ultimate accountability and decision-making authority.
- **Consulted (C):** parties that need to be consulted.
- **Informed (I):** parties that need to be notified.

Example matrix for a production network module change:

| Activity | Module owner | Application owner | Platform operations | Security |
|---|---|---|---|---|
| Design module change | A/R | C | C | C |
| Check caller compatibility | R | A/R | C | I |
| Review security policy | C | I | C | A/R |
| Generate production plan | C | A | R | I |
| Approve production impact | C | A | R | C |
| Apply and monitor | I | A | R | I |
| Confirm service post-deployment | C | A/R | R | I |

An actual matrix must designate one clear Accountable role for each activity. There should never be multiple parties each assuming the other is the final decision-maker.

## 8. Code and Change Statuses

Change statuses should indicate which stage a change is in and what conditions are required to transition to the next step. Status names depend on the organization's workflow, but can be modeled as follows:

| Status | Meaning | Common Transition Conditions |
|---|---|---|
| Draft | Being prepared | Author finishes content and performs self-checks |
| In review | Awaiting review | Pull request is opened, owners are assigned |
| Changes requested | Requires edits based on review | Author updates and re-requests review |
| Approved | Meets review requirements | Required reviewers and gates have approved |
| Planned | Plan generated for specific target | Plan is tied to exact commit, state, and environment |
| Applied | Change has been applied | Apply succeeds and results are recorded |
| Verified | Verified post-deployment | Health checks, smoke tests, and required gates pass |
| Rejected / Canceled | Change rejected or canceled | Reason recorded and workflow closed |

Review status and deployment status are two different dimensions. A pull request can be approved but not yet applied; an apply can succeed while verification has not yet passed. Do not merge everything into a single `status` field if independent tracking is needed.

Statuses must have an authoritative data source. For example, review status comes from the Git platform, job status from CI/CD, and resource status from cloud APIs or a configuration management system. Do not maintain a manual table separate from these sources without a synchronization mechanism.

## 9. Resource Lifecycle Statuses

Resources also have their own lifecycle. A model like the following can be used:

1. **Requested:** a request exists and an owner is identified.
2. **Provisioning:** the pipeline is creating the resource.
3. **Active:** the resource is in use and has an owner.
4. **Degraded:** the resource still exists but has health or capacity issues.
5. **Maintenance:** undergoing planned maintenance or changes.
6. **Retiring:** a decision to decommission has been made; dependencies and data are being handled.
7. **Retired:** stopped serving traffic and completed required retention steps.
8. **Deleted:** the resource has been deleted and verified to no longer exist within the managed scope.

Not every platform exposes these statuses as a standard field. These may serve as governance statuses in a service catalog or CMDB, updated from pipelines, inventory, and change workflows.

Never infer that a resource has been deleted solely because it no longer appears in a plan or a single API read. Verify the actual state, the IaC state, and the authoritative management source.

## 10. Metadata for Tracking Ownership

Tags or labels help attach ownership and operational information to resources. A metadata set may include:

| Key | Purpose | Example |
|---|---|---|
| `owner` | Team responsible for the resource | `team-commerce` |
| `service` | Service using the resource | `checkout-api` |
| `environment` | Environment | `prod` |
| `managed_by` | Management tool or process | `terraform` |
| `repository` | Authoritative code source | `platform/checkout-infra` |
| `cost_center` | Budget unit | `CC-2040` |
| `lifecycle` | Governance status or lifecycle | `persistent` |

Not all platforms support every tag, and not all resources inherit metadata from parent resources. Mandatory labels must be defined per resource type, checked by policy, and reconciled against inventory.

Resource metadata does not replace a service catalog or ownership registry. Tags can become stale if a team changes its name or responsibility transfers without updating the resource. An authoritative source for owners should be defined, with labels synchronized from that source.

Do not put personal emails, tokens, passwords, or sensitive data in tags. Prefer stable team codes and service identifiers.

## 11. Access Permissions Must Reflect Ownership

Ownership must be backed by appropriate access permissions. A common model:

- Module owners have permissions to review and release modules in the repository.
- Application owners have permissions to request changes and give business approvals within their service scope.
- CI plan jobs have permissions to read state and query necessary resources.
- CI apply jobs have permissions to write state and modify resources after approval.
- State administrators manage backends, backups, locks, and restores.
- Security or governance owners manage policies and review exceptions.
- Auditors have read permissions for necessary evidence without needing permissions to modify infrastructure.

Apply least privilege and separation of duties. Those who can modify code do not necessarily need production apply permissions; those with apply permissions do not necessarily need permissions to modify policies or delete state backups.

Use workload identity or short-lived credentials whenever possible. Periodically review group memberships and pipeline permissions, especially when personnel or service ownership changes.

## 12. Ownership Handover Process

When a module, service, or resource transfers from one team to another, the handover requires evidence and an effective timestamp. A basic workflow:

1. Define the handover scope: repositories, modules, states, resources, accounts, dashboards, alerts, and documentation.
2. Identify the current owner and the receiving owner.
3. Inventory existing resources and dependencies.
4. Verify the state backend, access permissions, backups, and restore procedures.
5. Transfer repository, pipeline, secret, alert routing, and service catalog permissions.
6. Update CODEOWNERS, tags, the owner registry, and runbooks.
7. Agree on the responsibility transfer time and how in-flight changes are handled.
8. Verify new permissions, run a read-only plan, or check inventory.
9. Confirm the new owner can operate, handle alerts, and deploy changes.
10. Revoke old permissions once handover is complete and archive the handover record.

Do not merely change the `owner` tag and consider the handover done. The new owner needs the permissions, knowledge, documentation, and ability to perform required operations. For state, ensure no two pipelines are writing concurrently during the permission transfer.

## 13. Managing Shared Resources

Some resources serve multiple services or teams, such as VPCs, transit gateways, DNS zones, logging platforms, artifact registries, or Kubernetes clusters. Shared resources require a clear platform owner and rules for how consumers use them.

An ownership agreement should define:

- The platform owner is responsible for foundational infrastructure, security, and capacity.
- Consumer owners are responsible for workloads and configurations within their scope.
- Who approves changes affecting multiple consumers.
- How maintenance, outages, and breaking changes are communicated.
- How costs are allocated and quotas are handled.
- The process for requesting new resources or permission changes.

Do not allow multiple teams to directly modify the same shared resource through independent states. There should be one authoritative module or state managing the resource; consumers receive information via outputs, data sources, or published service interfaces.

## 14. Handling Ownership During Drift or Incidents

When drift is detected, the pipeline should create a finding or ticket containing the resource, environment, timestamp, impact level, and owner. The owner is responsible for determining whether the change was approved; operators or the platform team assist in evaluation and remediation.

During a production incident:

1. Identify the service owner and incident commander.
2. Identify the resource owner, state owner, and relevant platform operations teams.
3. Pause pipelines that could write to the same state if needed.
4. Collect the plan, state versions, audit logs, and change evidence.
5. Agree on the decision-maker for mitigation or rollback.
6. After remediation, update the IaC code if the new state needs to be retained.
7. Verify service health and close the incident according to procedure.

Do not allow multiple teams to run apply concurrently to "try fixes" during an incident. A single change coordinator and a single authoritative state source are required.

## 15. Example Ownership Registry

A simple registry can describe modules, states, and services:

```yaml
components:
  network-module:
    repository: platform/infrastructure
    path: modules/network
    code_owner: team-platform-network
    module_version: "2.4.1"
    support_channel: platform-network-ops

  checkout-production:
    repository: platform/checkout-infra
    path: environments/production
    code_owner: team-commerce
    service_owner: team-commerce
    state_owner: team-platform-operations
    state_reference: production/checkout
    resource_owner: team-commerce
    environment: prod
    managed_by: terraform
    runbook: services/checkout/production
```

This is an example of a registry structure; the actual data source may be an organization-managed service catalog, CMDB, or metadata repository. Do not create a manual registry file if the organization already has an authoritative system and synchronization mechanism.

The registry needs an owner for the registry data itself, an update process, and periodic audits. A stale record can route alerts to the wrong team or leave access permissions unrevoked.

## 16. Common Pitfalls

- **Unclear owner:** repositories or resources have no accountable team.
- **Using one owner for every scope:** confusing code owner, service owner, state owner, and cost owner.
- **Relying solely on CODEOWNERS:** having review teams without corresponding branch protection or apply workflows.
- **Two states managing the same resource:** creating conflicting plans and risk of overwriting or deleting resources.
- **Using personal accounts as owners:** accountability is lost when personnel change.
- **Statuses without a source of truth:** manual tables out of sync with Git, CI/CD, or cloud inventory.
- **Failing to hand over state and permissions:** the new team cannot deploy or recover the service.
- **Stale owner tags:** reports and alerts are sent to the wrong team.
- **Shared resources without a platform owner:** small changes can impact multiple consumers.
- **Multiple teams running apply during an incident:** increasing race condition risk and loss of control.

## 17. Ownership Governance Checklist

For each repository, module, state, or service, verify:

- An active team owner and point of contact exist.
- Scope of responsibility and boundaries with other teams are clearly documented.
- CODEOWNERS or an equivalent review mechanism is configured.
- Branch protection and production approvals are enforced.
- Modules have maintainers, versions, and a support process.
- State has an owner, backend, permissions, locking, backups, and a restore procedure.
- Each resource has only one authoritative managing state.
- Service owners and resource owners are recorded in a registry or catalog.
- Change statuses and resource lifecycles have definitions and authoritative data sources.
- Tags/labels reflect ownership and are periodically audited.
- Shared resources have a platform owner and change process.
- Handovers have a checklist, permission verification, and an effective timestamp.
- Incidents and drift have an escalation process to the right owner.

## 18. Key Takeaways

- Ownership must be defined separately for code, modules, state, resources, services, and policies.
- A scope may involve multiple parties, but requires a clear accountable point of contact.
- CODEOWNERS supports review assignment; branch protection and deployment permissions enforce control.
- State requires one authoritative management source; avoid two independent states managing the same resource.
- Review status, deployment status, and resource lifecycle are distinct dimensions.
- Tags support traceability but do not replace an ownership registry or service catalog.
- Least privilege and separation of duties must reflect assigned responsibilities.
- Handovers must transfer code, state, permissions, secrets, alerts, runbooks, and operational knowledge.
- Shared resources require a platform owner, consumer contracts, and clear change workflows.
- During drift or incidents, a single coordinator must control changes and remediation decisions.

Effective IaC governance requires that every piece of code, state, and resource have an accountable owner and verifiable status. When ownership, access permissions, reviews, metadata, and handover workflows are linked, teams reduce conflicting changes, shorten incident resolution times, and maintain a clear infrastructure lifecycle.
