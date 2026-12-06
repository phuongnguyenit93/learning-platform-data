# Verifying Service Plan Eligibility, Feature Scope, and Operational Responsibilities

When choosing HCP Terraform or Terraform Enterprise, three things must be verified before designing deployment workflows: **whether your service plan or license entitles you to the required features, at what scope each feature applies, and which party is responsible for operating each component**. Seeing a feature documented in product guides does not mean every organization, workspace, or installation is entitled to use it. Likewise, having UI access does not mean a user has permission to configure or execute that feature.

Eligibility can depend on plan/edition, contracts, product versions, organization settings, team permissions, execution modes, and resource limits. HCP Terraform is a SaaS service operated by HashiCorp; Terraform Enterprise is a self-managed platform deployed and operated by the organization. Both models offer many similar capabilities, yet responsibilities, licensing models, upgrade cadences, and infrastructure controls differ.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson belongs to the **HCP Terraform and Enterprise** chapter. It guides how to verify entitlements, determine feature scope, distinguish features from quotas and usage, evaluate SaaS vs. self-managed responsibilities, and establish a verification workflow before committing to an architecture or cost model.

## 1. Why verify service plans and feature scopes?

HCP Terraform and Terraform Enterprise provide a platform for managing workspaces, runs, state, policies, permissions, and Terraform execution. However, features can differ by service plan, license, version, or enabled configuration.

For example, a team might want to:

- Connect VCS and automatically generate plans when pull requests open.
- Use remote execution or agent pools inside a private network.
- Enforce policy-as-code prior to apply.
- Run tasks to integrate security checks.
- Use a private module registry.
- Provision dynamic provider credentials via workload identity/OIDC.
- Enforce SSO, SCIM, audit logs, or granular access permissions.
- Manage costs, drift, or run/workspace limits.

Before incorporating these capabilities into a design, determine:

1. Is the feature included in the current plan or license?
2. Does it need to be enabled at the organization, project, or workspace level?
3. Does it require administrative roles or special permissions?
4. Are there limits on count, capacity, concurrency, or usage?
5. Are minimum Terraform CLI, provider, agent, or platform versions required?
6. Are supporting components or external integrations required?
7. Who is responsible for configuring, operating, monitoring, and supporting it?

Skipping verification risks designing pipelines around unentitled features, miscalculating costs, or misassigning operational ownership.

### 1.1. Distinguishing key concepts

| Concept | Meaning | Where to verify |
|---|---|---|
| Plan or subscription | SaaS service tier and included benefits | Subscription, order form, billing/admin portal |
| Edition or license | Right to use self-managed software and contract terms | License agreement, license file/portal, contract |
| Entitlement | Right to use a capability or feature group | Feature matrix, contract, tenant/organization settings |
| Feature availability | Feature exists in the product and version running | Product documentation and release notes |
| Configuration | Feature is enabled and configured for a tenant/scope | Organization, project, workspace, or admin settings |
| Permission | User or team authorized to use/configure the feature | RBAC, team permissions, workspace/project roles |
| Quota or limit | Technical cap or maximum allowed usage | Product limits, usage page, contract |
| Billable usage | Metric used for billing under current terms | Billing/usage reports and order form |

These concepts are not interchangeable. A feature may exist in the running version yet fall outside the current entitlement; or it may be entitled yet disabled, unconfigured, or inaccessible due to user permissions.

### 1.2. Do not infer entitlement from plan names or UI screenshots

Plan names, editions, feature bundles, and usage calculations can change over time. An old tutorial or screenshot from another organization does not prove your organization's current rights.

Consult sources in this order:

- Active contracts, order forms, licenses, and addenda.
- Subscriptions or entitlements shown in your tenant's admin portal.
- Feature matrices and product documentation matching your product/version.
- Release notes and usage-limit documentation.
- Written confirmation from your account team or support when terms are unclear.

Public pricing pages are useful for orientation, but they do not override custom terms, negotiated pricing, add-ons, or contractual entitlements.

## 2. Identifying the exact product, version, and environment

Before checking features, confirm whether you are working with HCP Terraform SaaS or self-managed Terraform Enterprise.

### 2.1. HCP Terraform

HCP Terraform is a SaaS service. HashiCorp operates the control plane and service infrastructure under the contract, operational documentation, and customer subscription plan.

The organization must still manage:

- Organizations, projects, workspaces, and teams.
- VCS connections, variables, and credentials.
- Policies, approvals, and access permissions.
- Provider permissions and cloud accounts.
- Agent pools if using agent execution.
- State access, state sharing, and recovery workflows per service capabilities.
- Pipelines, repositories, and change processes.

Do not assume SaaS means the vendor is responsible for every security configuration, IAM permission, or infrastructure change on the customer's behalf.

### 2.2. Terraform Enterprise

Terraform Enterprise is a self-managed product. The organization deploys the platform inside infrastructure it controls and takes responsibility for far more operational components.

Record:

- Running TFE version and corresponding license.
- Deployment architecture and dependent components.
- Compute, database, object storage, or storage backend infrastructure.
- TLS certificates, DNS, load balancers, and networking.
- Backups, restores, disaster recovery, and retention.
- Monitoring, logging, capacity, and upgrades.
- Agent pools and execution environments if used.
- Support, escalation, and maintenance procedures.

Available features can depend on both edition/license and installed version. Do not assume every feature in HCP Terraform SaaS works the same way or carries the same conditions in TFE.

### 2.3. Recording environment details

Create an environment profile so reviewers know exactly what is being verified:

| Field | Example values to record |
|---|---|
| Product | HCP Terraform or Terraform Enterprise |
| Organization/tenant | Name of the organization or tenant under review |
| Project/workspace | Relevant workspace scope |
| Plan/edition | Plan or edition name shown in an authoritative source |
| License/subscription | Internal reference ID or term |
| Product version | TFE version if self-managed |
| Terraform CLI | Version used in runs |
| Agent version | Agent version if used |
| Region/deployment | SaaS region or TFE location |
| Verified at | Verification timestamp |
| Confirmed by | Admin, procurement, platform owner, or account team |

Never write tokens, license secrets, or credentials into inventory docs. Store only identifiers and secure references to authorized records.

## 3. Verifying entitlements from authoritative sources

A verification process must cross-check both commercial rights and technical readiness.

### 3.1. Checking subscriptions or licenses

For HCP Terraform:

- Confirm which organization/tenant you are logged into.
- Check the subscription/plan shown in the appropriate admin or billing page.
- Cross-check effective dates, renewal dates, and add-ons in the contract.
- Confirm which organizations are covered by the subscription.
- Check whether trials, evaluations, or feature previews are active.

For Terraform Enterprise:

- Confirm the exact deployment and version.
- Check the active license and expiration date.
- Cross-check edition, entitlements, and contract terms.
- Confirm which deployments or environments the license permits.
- Check release documentation to see which features require specific versions or licenses.

If the UI does not show sufficient detail, ask an admin or account team to confirm. Never guess from whether a menu item appears or disappears.

### 3.2. Checking feature matrices and release notes

For each capability, document:

- Supported products: HCP Terraform, TFE, or both.
- Plan/edition/license requirements.
- Minimum version or preview/deprecated status.
- Scope of application: organization, project, workspace, run, or agent pool.
- Configuration or integration prerequisites.
- Permissions needed to enable and use.
- Limits, dependencies, and network conditions.
- Behavior when a feature is disabled or entitlement expires.

If documentation spans multiple versions, consult the version matching your deployment. Release notes may highlight new features, changed defaults, or updated limits.

### 3.3. Verifying with non-disruptive testing

After gathering entitlement evidence, test inside a sandbox organization/project/workspace:

1. Use an account with an appropriate role.
2. Enable the capability within test scope.
3. Run a minimal workflow.
4. Verify outputs and logs.
5. Check quota/usage impact if applicable.
6. Document configuration and permission requirements.
7. Disable or clean up test configuration per process.

Never test features by altering production workspaces or enabling capabilities that could incur charges without confirmation from an accountable owner.

## 4. Feature scopes: organization, project, workspace, run, and agent

A capability may be entitled at the subscription level yet configured and consumed at a specific scope. Know each setting's scope.

### 4.1. Organization scope

Organization-level settings typically affect multiple projects/workspaces, such as:

- Authentication and SSO.
- Team memberships or SCIM provisioning.
- Shared policy sets.
- Broadly scoped variable sets.
- Private registries or shared settings.
- Auditing and governance integrations.
- Agent pools or global settings depending on product.

Organization-level changes carry wide impact. Grant admin rights only to responsible platform/security teams and require reviews before making changes.

### 4.2. Project scope

Projects group workspaces by team, application, or administrative boundary. Depending on product capabilities and entitlements, certain permissions, policies, variable sets, or settings can be attached at the project level.

Verify whether a setting inherits down to workspaces or applies strictly to the project. Do not assume every feature shares the same inheritance model.

### 4.3. Workspace scope

Workspaces typically bind a stack to its state, run history, variables, VCS connection, and execution settings.

When verifying features at the workspace level, check:

- Does the workspace belong to the right organization/project?
- Does it point to the right VCS repository, branch, and working directory?
- Is the run mode remote, local, or agent?
- Are policies, variable sets, or agent pools assigned?
- Which teams can read state, view plans, apply, or edit settings?
- Are there workspace-specific quotas or limits?

### 4.4. Run and agent pool scope

Some features apply only when a run meets specific criteria or a workspace uses an appropriate agent pool. For instance, remote execution, run tasks, policy checks, or dynamic credentials can carry per-run/per-workspace configuration requirements.

An agent pool can act as a network and execution boundary. Check which workspaces are allowed to use the pool, whether agents have adequate health/capacity, and who can edit the mapping.

## 5. Verifying capabilities by category

Do not rely on a single blanket checkbox for the whole product. Categorize needs and check requirements per category.

| Capability group | Questions to verify |
|---|---|
| Workspaces and remote state | How many workspaces/stacks are managed? Are there state sharing limits or conditions? |
| Remote execution | Are remote runs and compatible CLI versions supported? |
| Agent execution | Are agent pools, agent counts, or related features entitled? |
| VCS integration | Are the required VCS provider, repo connections, and triggers supported? |
| Private registry | Can private modules and providers be published/consumed as needed? |
| Policy-as-code | Are the required policy framework, policy sets, and enforcement modes supported? |
| Run tasks | Can external checks be integrated into the run lifecycle? |
| Cost estimation | Are the capability and provider pricing data needed for estimates supported? |
| Dynamic credentials | Is OIDC/workload identity integration supported for your cloud providers? |
| SSO/SCIM/RBAC | Are the desired identity provider, group sync, and permission models supported? |
| Audit and reporting | Do logs, exports, or retention meet audit requirements? |
| Private networking | Are agents or connectivity models suitable for private endpoints available? |

These groups serve as a requirements checklist, not a claim that all belong to one plan. Feature matrices, contracts, and deployed versions remain the authoritative verification source.

### 5.1. Policy-as-code and governance

If policy-as-code is required, verify:

- Which policy frameworks are supported and how policies are managed.
- Which organizations/projects/workspaces policies can target.
- Whether appropriate advisory and enforcement modes exist.
- Whether exceptions or overrides are possible and who holds override rights.
- Whether policy evaluations appear in run history/audits.
- Whether limits exist on policy counts, execution duration, or integrations.

Do not merely check that a policy engine exists. Test both a passing policy and a failing policy in a test workspace to prove enforcement behaves properly.

### 5.2. Run tasks and external integrations

If pipelines need security scanning, quality checks, or external calls during the run lifecycle, verify:

- At which stages run tasks are invoked.
- Whether tasks can block runs or only report results.
- Whether endpoints are reachable from the execution environment.
- Where integration authentication and secrets are stored.
- What timeouts, retries, and failure behaviors apply.
- Whether invocation limits or per-workspace configuration limits exist.

An integration can be entitled yet still fail due to networking, TLS, tokens, timeouts, or incompatible endpoints.

### 5.3. SSO, SCIM, RBAC, and auditing

For enterprise governance requirements, verify specifically:

- Supported identity providers and SSO protocols.
- Whether SCIM automatically creates, updates, and revokes memberships.
- Whether team mappings attach to organizations/projects/workspaces.
- Whether state read permissions can be separated from apply permissions.
- Which event types audit logs cover.
- Whether log retention and exports meet internal compliance needs.
- How admin and break-glass access are controlled.

Having SSO does not automatically mean SCIM, audit exports, or granular RBAC are included. Verify each requirement independently.

## 6. Distinguishing feature availability, quotas, limits, and usage

An entitled feature does not mean unlimited usage. Separate four concepts:

- **Availability:** capability exists in the product/tier.
- **Quota:** allocated resource volume or cap per contract/account.
- **Technical limit:** system limits such as sizes, concurrency, timeouts, or rate limits.
- **Usage/billing metric:** quantity tracked or used for billing.

For example, an organization may be allowed agent execution while still needing to manage agent capacity, concurrency, or runner resources. Similarly, having permission to create workspaces does not mean any number of workspaces falls under the same fee.

### 6.1. Building a usage inventory

List metrics actually relevant to the current product and contract:

- Managed resources or resource count if used as a billing metric.
- User/seat count if billed per user.
- Workspace, project, or organization limits if any.
- Concurrent runs or execution capacity.
- Agent pools and agent capacity.
- Storage, state versions, or artifact retention if capped.
- API requests, run tasks, or integrated services if subject to quotas.
- Support tier, add-ons, and license term.

Do not assume every metric above is billable. Some are purely technical limits; some apply only to certain plans; some may not exist in your organization's contract.

### 6.2. Tracking usage and alerts

Establish owners and thresholds using actual data:

1. Identify the authoritative usage source.
2. Record measurement periods and units.
3. Track baselines and trends.
4. Set alert thresholds before hitting quotas or limits.
5. Forecast usage when onboarding new workspaces.
6. Review unused resources/workspaces.
7. Confirm costs with procurement/finance before scaling up.

Do not rely on estimates from an outdated UI or reports from a different organization as committed numbers.

## 7. Operational responsibilities with HCP Terraform SaaS

In the SaaS model, HashiCorp operates the service platform according to the contract and service documentation. Customers remain responsible for how they use the platform and the infrastructure Terraform manages.

### 7.1. What the vendor operates

Exact scope follows the active contract and service terms, typically including operating the control plane and SaaS infrastructure, service maintenance, platform updates, and resolving issues within the vendor-managed service.

Do not assume the vendor will:

- Design cloud account IAM policies for your organization.
- Ensure your HCL will not delete resources.
- Manage your VCS repositories or branch protections.
- Manage your workload credentials.
- Fix customer policies, modules, or provider configurations.
- Investigate all application or cloud API errors.

### 7.2. What the customer operates

Organizations typically remain responsible for:

- Organization, project, workspace, and team configurations.
- VCS connections, branch protections, and reviews.
- Cloud IAM, provider credentials, and dynamic credential trusts.
- Variables, secret handling, and rotation.
- Policy sets, approvals, and run tasks.
- Agent pools if used.
- Resources, state sharing, and cross-stack dependencies.
- Quota/usage monitoring and cost management.
- Incident response for configurations and resources under their management.

### 7.3. Checking SLA, support, and data handling

Before putting the platform into production, confirm:

- SLA and availability definitions.
- Support channels, severities, and response targets.
- Maintenance windows and change notifications.
- Data residency or data processing regions.
- Encryption and key management provided by the service.
- Backup, retention, and restore procedures.
- Security/compliance reports required by the organization.
- Incident notification procedures and post-termination data handling.

Specific commitments must come from active contracts and service documentation. Never infer SLAs or support response times solely from a plan name.

## 8. Operational responsibilities with self-managed Terraform Enterprise

With self-managed TFE, the organization is responsible for operating the platform application alongside its underlying infrastructure components.

### 8.1. Infrastructure and availability

The platform team must design and operate:

- Compute and capacity for application services.
- Databases and storage following supported architectures.
- Object storage or configured storage locations for state/artifacts.
- Load balancers, DNS, and TLS certificates.
- Networks, firewalls, proxies, and outbound access.
- Backups, restores, and disaster recovery.
- Monitoring, log collection, and alerting.
- Scaling and capacity planning.

Exact architecture depends on the TFE version and supported deployment modes. Never alter databases, storage, or topology outside product guidance.

### 8.2. Upgrades and compatibility

The organization must schedule:

- Reading release notes and upgrade paths.
- Checking compatible Terraform CLI versions.
- Checking agent versions and provider/module behavior.
- Testing upgrades in a staging environment.
- Backing up and verifying restore capability.
- Assessing downtime or run interruptions.
- Preparing rollback/recovery plans if an upgrade fails.

Do not upgrade production merely because a new version exists. Verify compatibility and transition steps from the version's official documentation.

### 8.3. Security and system operations

TFE operators must manage:

- Admin access and break-glass accounts.
- TLS certificates, secrets, and encryption keys.
- Network segmentation and egress.
- Host/container hardening per deployment model.
- Database credentials and backup access.
- Agent tokens and execution isolation.
- Audit logs and log retention.
- Vulnerability/patch management.
- Incident response and support escalation.

Running TFE inside a private network does not automatically make it secure. Control who can reach the control plane, runners, state, logs, and databases.

## 9. Responsibility assignment matrix

A simple RACI matrix helps prevent items from lacking an owner. Adapt the RACI to your organization and contract.

| Activity | HCP Terraform vendor | Customer platform team | Cloud/app team | Security/procurement |
|---|---|---|---|---|
| Operate SaaS control plane | R/A per service | C | I | I |
| Manage organization/workspaces | I | R/A | C | C |
| Cloud IAM and provider roles | I | C | R/A | C |
| HCL, modules, and resource design | I | C | R/A | C |
| VCS and pipelines | I | R/A | R/C | C |
| Policies and approvals | I | R | R/C | A/C |
| Agent hosts/networks if used | I | R/A | C | C |
| TFE infrastructure/DB/backups | N/A for SaaS | R/A | I | C |
| License/subscription and renewals | C | C | I | R/A |
| Platform-related support cases | R per support agreement | R/C | C | I |

In the table, R is Responsible, A is Accountable, C is Consulted, and I is Informed. With HCP Terraform, the vendor is responsible only within the scope of the service and contract. With TFE, platform operational responsibility belongs primarily to the deploying organization.

## 10. Evaluating suitability by scenario

Select products and capabilities based on actual needs rather than the longest feature checklist.

| Need | Decision question | Evaluation direction |
|---|---|---|
| Want to reduce control plane ops | Are SaaS and data handling terms acceptable? | Evaluate HCP Terraform |
| Need a self-managed control plane | Is there a team to run DB, storage, backups, upgrades, and HA? | Evaluate Terraform Enterprise |
| Resources reside in a private network | Do SaaS workers have appropriate routes? | Evaluate agent execution or TFE network placement |
| Need policy enforcement | Does the policy framework have needed entitlements, scopes, and enforcement modes? | Verify policy capabilities and test in sandbox |
| Need SSO/SCIM | Are identity provider and joiner/mover/leaver workflows supported? | Verify entitlements, configuration, and RBAC |
| Need audit exports | Do log event coverage and retention satisfy audits? | Check plan, configuration, and integrations |
| Need dynamic credentials | Are providers and identity provider compatible? | Test OIDC in a test workspace |
| Want private registry | Do module/provider scope and consumer permissions fit? | Verify registry entitlement and access |
| Have cost constraints | Are usage metrics and quotas defined in the contract? | Use usage reports and procurement review |

A solid decision records benefits, costs, limits, risks, operational responsibilities, and alternatives.

## 11. Pre-production verification workflow

Use the following workflow for each capability or platform requirement:

1. **Describe the need:** state clearly what workflow or control is required and why.
2. **Identify the product:** HCP Terraform or Terraform Enterprise; note the organization or deployment.
3. **Verify the contract:** cross-check plan/edition, entitlements, add-ons, terms, and conditions.
4. **Verify versions:** check product version, Terraform CLI, providers, and agents.
5. **Define scope:** organization, project, workspace, run, or agent pool.
6. **Check permissions:** identify who can enable, configure, use, and view data.
7. **Check limits/usage:** identify quotas, technical limits, and billable metrics.
8. **Check dependencies:** VCS, identity provider, networking, private registries, and external services.
9. **Test in sandbox:** run a minimal workflow, capture logs and outcomes.
10. **Assign operations:** record owners for configuration, security, backups, upgrades, support, and cost.
11. **Production approval:** platform, security, procurement, and application owners review within scope.
12. **Schedule reviews:** periodically inspect entitlements, usage, license expiry, and feature changes.

### 11.1. Capability verification table template

| Field | Information to record |
|---|---|
| Capability | Name of the feature or control |
| Business requirement | Need the capability addresses |
| Product | HCP Terraform or Terraform Enterprise |
| Plan/edition/license | Entitlement source and term |
| Product version | Required version |
| Scope | Organization/project/workspace/run/agent |
| Permission owner | Team/role authorized to configure |
| Dependencies | VCS, identity, networking, APIs, or add-ons |
| Limits/usage | Quotas, technical limits, billable metrics |
| Test evidence | Run ID, logs, screenshots, or test results |
| Operational owner | Team responsible for operations |
| Support path | Escalation channel and related contract |
| Review date | Next verification date |

### 11.2. Criteria to mark as verified

Mark a capability as VERIFIED only when:

- An authoritative entitlement or license source exists.
- Product and version are confirmed.
- Scope and permissions are defined.
- Relevant limits/usage are verified.
- Sandbox workflow achieves expected results.
- Operational owner and support path exist.
- No unverified assumptions remain that affect production.

If any condition is unclear, mark status as PENDING or NEEDS-CONFIRMATION with an accountable owner and due date. Never mark VERIFIED merely because a feature appears in a menu.

## 12. Common mistakes when assessing service plans and responsibilities

| Symptom | Cause | Resolution |
|---|---|---|
| Feature appears in docs but cannot be used | Lacks entitlement, disabled, or missing permissions | Cross-check contract, settings, and RBAC |
| Admin can use it but teams cannot | Scope permissions not granted | Inspect team/project/workspace roles |
| Works in sandbox but fails in production | Differing workspace, agent pool, network, or permissions | Compare settings and scope between environments |
| Feature enabled yet exceeds quota | Confusing availability with unlimited usage | Check quotas, usage reports, and contract |
| Billed higher than expected | Confusing technical limits with billable metrics | Cross-check usage definitions and billing periods |
| HCP Terraform cannot reach private endpoints | Remote workers lack appropriate network routes | Consider agent execution or alternative network architecture |
| TFE lacks a feature from SaaS docs | Different version, license, or deployment model | Check TFE release notes and license |
| SaaS vendor expected to manage customer IAM | Confusing vendor responsibilities with customer duties | Assign a clear cloud IAM owner |
| TFE backup fails to restore | Restores never tested or dependencies missing | Practice recovery per supported architecture |
| License nearing expiration | No owner tracking renewals | Set renewal alerts and assign procurement owner |
| Preview feature used in production | Failing to distinguish preview from GA/contractual support | Verify release status and support terms |
| Unclear who owns a failed run | Missing RACI and escalation path | Assign owners across platform, cloud, app, and vendor support |

## 13. Managing entitlement and feature changes over time

Entitlements and feature availability are not static. Plans can be upgraded or downgraded, licenses renewed, features renamed, terms modified, deprecated, or moved to new billing models.

Establish a change management process:

- Follow product announcements and release notes.
- Review contracts before renewals or subscription changes.
- Check whether workspaces and policies depend on changing features.
- Assess impacts on VCS, agents, registries, dynamic credentials, and pipelines.
- Test in sandbox before TFE upgrades or major configuration changes.
- Update RACI, runbooks, and usage forecasts.
- Archive evidence confirming new entitlements.
- Define contingencies if a feature loses entitlement or a license expires.

Never assume a plan downgrade merely hides a menu item. It can affect workflows, resource counts, access permissions, or governance capabilities. Before altering subscriptions/licenses, confirm impacts and transition plans.

## 14. Plan, feature, and responsibility verification checklist

- [ ] Clearly identified HCP Terraform SaaS vs. self-managed Terraform Enterprise.
- [ ] Confirmed exact organization/tenant or deployment.
- [ ] Plan/edition/license cross-checked against contract or official admin portal.
- [ ] Effective dates, expiration, and add-ons verified.
- [ ] Feature matrix matches active product and version.
- [ ] Distinguished entitlement, configuration, permission, quota, and usage.
- [ ] Identified whether capability applies at organization, project, workspace, run, or agent scope.
- [ ] Verified VCS, policies, run tasks, registry, agents, SSO/SCIM, audit, and dynamic credentials per needs.
- [ ] Identified actual technical limits and billable metrics.
- [ ] Tested capabilities in a sandbox.
- [ ] Separate RACI established for HCP SaaS vs. TFE operational responsibilities.
- [ ] Owners assigned for IAM, VCS, variables, policies, agents, and state.
- [ ] TFE has owners for infrastructure, database, storage, backups, upgrades, and monitoring.
- [ ] SLA, support, data handling, and escalation verified against contract.
- [ ] Usage monitoring and license/subscription review schedule in place.
- [ ] Unverified capabilities marked PENDING/NEEDS-CONFIRMATION.
- [ ] Process established to evaluate impacts when entitlements, plans, or versions change.

## References

- [HCP Terraform documentation](https://developer.hashicorp.com/terraform/cloud-docs)
- [Terraform Enterprise documentation](https://developer.hashicorp.com/terraform/enterprise)
- [HCP Terraform: Workspaces](https://developer.hashicorp.com/terraform/cloud-docs/workspaces)
- [HCP Terraform: Teams and Permissions](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/permissions)
- [HCP Terraform: Agents](https://developer.hashicorp.com/terraform/cloud-docs/agents)
- [HCP Terraform: Policy Enforcement](https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement)
- [HCP Terraform: Run Tasks](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/run-tasks)
- [HCP Terraform: Dynamic Provider Credentials](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials)
- [HashiCorp Product Pricing](https://www.hashicorp.com/pricing)
