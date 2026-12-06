# Documenting Execution Prerequisites, Access Permissions, and Ownership

An Infrastructure as Code (IaC) repository needs to do more than describe the resources to be created. Operators also need to know where code runs, what connections and tools are required, which identities are permitted to read or modify resources, where state is stored, and who is accountable for each part of the configuration.

If this information lives only in the memory of a few engineers, newcomers struggle to run the project, incidents are hard to hand off, and access permissions easily become overly broad or go unrevoked. Operational documentation needs to answer three questions: **what prerequisites must exist to run IaC, who is allowed to do what, and who is accountable for the outcome**.

Documentation should live inside the repository or in a versioned location clearly linked to the repository. When code, pipelines, permissions, or infrastructure change, the corresponding guidance must also be reviewed and updated in the same workflow.

## 1. What Should Documentation Help Readers Accomplish?

A good documentation set needs to serve at least four reader groups:

- **IaC developers:** need to know how to set up environments, format, validate, generate plans, and test changes.
- **Reviewers:** need to know resource scope, risks, required permissions, and who has authority to approve.
- **Operators or release engineers:** need to know runners, state backends, deployment identities, execution order, and post-apply verification steps.
- **Incident responders or administrators:** need to know who owns the system, how to contact them, how to grant/revoke permissions, and emergency procedures.

There is no need to write one massive document for all audiences. It can be split into a README, developer guides, deployment runbooks, permission matrices, and ownership lists. What matters is having a starting page indicating which document serves which task and which information is the official source.

### Minimum Questions to Answer

| Information Group | Questions to Answer |
|---|---|
| Scope | Which accounts, subscriptions, projects, regions, and environments does the repository manage? |
| Prerequisites | Which Terraform, provider, CLI, runtime, and tool versions are required? |
| Network | Which endpoints must runners reach, via which DNS, routes, firewalls, or proxies? |
| Identity | How do local users and pipelines authenticate? |
| Permissions | Who can read state, generate plans, apply, import, or destroy resources? |
| State | Where are the backend, workspace/key, locking, backups, and recovery procedures? |
| Ownership | Who is responsible for engineering, reviews, approvals, and incident handling? |
| Operations | What are the plan/apply steps, post-deployment checks, and error handling procedures? |

## 2. Clearly Document Scope and Management Boundaries

Before describing how to run code, tell readers what the repository is responsible for managing. A repository may manage a shared platform, an application, a cloud account, or a single environment.

Clearly document:

- Name of the managed system or service.
- Target cloud account, subscription, project, or tenant.
- Allowed deployment regions or locations.
- Environments in scope: development, staging, production, or equivalent names.
- Root module directories and corresponding states.
- Resources outside the repository's scope.
- Dependent repositories or systems.
- Owning teams for each resource domain.

Example scope table:

| Root Configuration | Environment | Primary Scope | State Identifier |
|---|---|---|---|
| live/dev | Development | Experimental networking and compute | iac/dev/network |
| live/staging | Staging | Pre-production testing platform | iac/staging/platform |
| live/prod | Production | User-facing resources | iac/prod/platform |

The values above merely illustrate how to document scope. In real projects, replace them with actual environment names, backend keys, and scopes; do not put internal endpoints or sensitive identifiers in public documentation if policy prohibits it.

The scope section should clarify which resource types the repository is allowed to create and decommission. For example, a repository managing networking and virtual machines might not own database schemas, application releases, or business data. This boundary prevents an IaC pipeline from accidentally performing tasks belonging to another workflow.

## 3. Execution Prerequisites and Tool Versions

Documentation must specify supported execution environments. Personal laptops, containers, and CI runners can have different tool versions or setups; these differences lead to inconsistent plans or provider initialization errors.

A prerequisites section should record:

- Supported Terraform or OpenTofu versions.
- Provider versions and lockfile management.
- Runner OS version or container image.
- Supporting tools such as Git, cloud CLI, jq, make, or testing tools.
- How to install and verify versions.
- Tool download sources and checksum/signature verification if required by the organization.
- How to configure plugin caches or provider mirrors in Internet-restricted environments.

Example:

~~~text
Prerequisites
- Terraform: version constrained by required_version in the root module
- Provider versions: constrained in required_providers
- Dependency lock file: .terraform.lock.hcl is committed
- Git: supported organization-managed version
- Cloud CLI: optional for identity diagnostics
- Network: access to provider APIs, state backend and approved registry
~~~

In Terraform, `required_version` and `required_providers` in code serve as verifiable version contracts. Operational docs should explain how to install exact versions and perform controlled updates. Do not state one version in the README while configuration requires another.

Provide basic verification commands:

~~~bash
terraform version
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

`terraform init -backend=false` is suitable for certain configuration validation steps that do not need backend initialization, but does not replace full initialization when real state access is required. Documentation must distinguish local check commands from commands that can read or alter remote resources.

## 4. Describing Execution Environments and Connectivity Paths

Not everyone runs IaC from a laptop. Production is typically deployed from controlled runners located in appropriate networks using dedicated identities.

Documentation needs to state:

- Whether the runner is a hosted runner, self-hosted runner, container, or remote execution agent.
- Which network or region the runner executes in.
- Required endpoints: provider APIs, state backend, registries, Git, secrets manager, and targets.
- DNS resolvers, proxies, and internal CAs if present.
- Private connectivity such as VPNs, private endpoints, bastions, or peering.
- How to test connectivity from the exact execution context.

Example table:

| Source | Destination | Common Protocol | Purpose |
|---|---|---|---|
| IaC runner | Cloud provider API | HTTPS/TCP 443 | Read and manage resources |
| IaC runner | State backend | HTTPS/TCP 443 | Read/write state and locking |
| IaC runner | Provider/module registry | HTTPS/TCP 443 | Download dependencies |
| IaC runner | Secrets manager | HTTPS/TCP 443 | Retrieve required credentials or secrets |
| IaC runner | Linux target | SSH/TCP 22 if using Ansible | Machine configuration management |
| IaC runner | Kubernetes API | HTTPS, cluster-configured port | Manage cluster resources |

The ports in the table are common examples. Official documentation must list actual endpoints and ports per architecture and explain how to request network access. Do not store proxy passwords, private keys, or tokens in this table.

If local execution lacks connectivity to production, state this clearly and instruct users to use approved pipelines or runners. That prevents newcomers from trying to open direct connections from personal laptops to run apply.

## 5. Identities and Authentication Methods

Documentation must explain **which identities** are used when calling providers, backends, and target systems. Do not merely write "log into cloud before running" as that fails to specify whether to use user accounts, temporary roles, workload identities, or long-lived stored credentials.

Common mechanisms:

- **SSO and temporary roles:** users authenticate via organizational identity systems and receive time-bound sessions.
- **OIDC workload identity:** pipelines exchange tokens with identity providers for cloud permissions without storing long-lived access keys in repositories.
- **Managed identity/service account:** workloads or runners are attached to platform-managed identities.
- **Short-lived credentials:** tokens or session credentials issued for a single job that expire after a preset duration.
- **Client certificates or SSH certificates:** used in environments requiring machine or administrative channel authentication.

Documentation must clarify how to select profiles, roles, or identities per environment; how to verify current identity; session duration; where to obtain credentials; and how to handle expired tokens.

For example, with AWS CLI, you can check the current identity with:

~~~bash
aws sts get-caller-identity
~~~

With Azure or Google Cloud, use the corresponding account/project verification commands per organizational procedure. Do not put output containing internal details into public docs if it can identify accounts or systems.

### Local Identity vs. Pipeline Identity

Engineers' local identities should generally only have read, validate, or plan permissions within allowed scopes. Plan pipelines can use read-only roles plus state read access. Apply pipelines use a dedicated identity permitted to modify only the managed resources.

If the same credential is shared among all engineers and pipelines, tracing who performed an action becomes difficult and selectively revoking credentials becomes hard. Each actor should have a distinct identity or clearly identified workload identity.

## 6. Access Permission Matrix

Permissions must be described by action and scope, not just generic group names. For instance, "DevOps access" does not tell whether a user can read production state, modify IAM, or delete databases.

A permission matrix can include:

| Role | Read Code & Plan | Read State | Apply Development | Apply Production | Manage IAM/Backend |
|---|---:|---:|---:|---:|---:|
| Developer | Yes | As needed | Per workflow | Not by default | No |
| Reviewer | Yes | As needed | Not by default | No | No |
| CI plan identity | Yes | Yes | No | No | No |
| CI apply identity | Yes | Yes | Per pipeline | Per approval | Only needed perms |
| Platform/IaC owner | Yes | Yes | Yes | Per workflow | Per responsibility |
| Security/IAM administrator | As needed | As needed | Not by default | Not by default | Yes |
| Break-glass operator | Per incident | Controlled | Per emergency approval | Per emergency approval | Restricted & audited |

This is a design template, not a default permission configuration. Adjust to fit organizational models, separation of duties, and security policies. Do not grant production permissions simply because someone can review code.

### Permissions by Resource Layer

Beyond roles, documentation should specify permissions across layers:

- **Repository:** read, create branches, open pull requests, approve, merge, and manage CODEOWNERS.
- **CI/CD:** run workflows, edit environment variables, manage secrets, approve deployment environments.
- **Provider/API:** create, read, update, and delete resource types within needed scope.
- **State backend:** read/write state, acquire locks, view versions, and restore backups.
- **Secrets manager:** read exact needed secret paths or versions.
- **Target system:** SSH, WinRM, Kubernetes RBAC, or equivalent admin permissions.

A pipeline permitted to apply resources without permission to write state will fail or create hard-to-manage situations. Conversely, permission to write state does not mean permission to modify all cloud resources. Document these two permission scopes separately.

## 7. Least Privilege and Plan/Apply Separation

The least-privilege principle requires each identity to have only the minimum permissions needed to complete its task. In IaC, this typically means:

- Engineers do not need account-wide admin permissions to generate plans.
- Validate jobs do not need cloud credentials.
- Plan jobs only hold read permissions for necessary resources and state.
- Apply jobs hold write permissions scoped to assigned root modules or environments.
- IAM, policy, and backend management permissions are separated when risk is high.
- Production permissions are granted only via pipelines or controlled procedures.
- Secret access is scoped by path, environment, and duration.

Separate plan and apply when reviews are required. Plan artifacts must bind to verified commits, environments, workspaces, and inputs. When applying, pipelines must ensure they apply the exact reviewed plan or regenerate plans per defined workflows; do not apply an old plan after state or inputs have changed without re-checking.

Some pipelines may use the same identity for plan and apply due to platform or provider constraints. If so, documentation must explain why, compensating controls, and how who can trigger the apply step is restricted.

## 8. State Backend, Locking, and Data Permissions

State is critical operational data. It maps configurations to real resources and can contain sensitive attributes. Documentation must point out:

- Which backend is used and how to identify the right environment/state key.
- How locking is enabled and behavior when a lock is held.
- Who can read, write, or restore state.
- Encryption, versioning, and backup mechanisms.
- How to handle corrupted state or broken resource links.
- Procedures to import or move state.
- How to prevent multiple root modules from managing the same resource.

Do not paste state contents into READMEs, tickets, or logs. Do not instruct users to download production state to personal machines without a valid need and approved authorization.

State inspection commands carry different impacts. `terraform state list` reads the list of resource addresses; `terraform state pull` can dump the entire state to output and must be handled as sensitive data. Documentation must warn appropriately and state how to store data securely if recovery operations are necessary.

## 9. Owners and Accountability

Every repository or resource scope needs someone technically accountable. Owners are not merely the original authors of the code; they must know how to accept changes, review, handle incidents, and maintain documentation.

An ownership record should list:

- Primary owning team or role.
- Backup person/team when the owner is unavailable.
- Authority for reviewing sensitive changes.
- Related IAM, network, security, or cloud platform administration teams.
- Internal contact channels or request intake procedures.
- On-call hours or escalation paths if applicable.
- Scope the owner is responsible for and parts handed off to other teams.

Example responsibility matrix:

| Activity | IaC Owner | Platform Team | Security/IAM | Service Owner |
|---|---|---|---|---|
| Maintain modules and root configs | Responsible | Consulted | Consulted | Consulted |
| Maintain runners and backends | Consulted | Responsible | Consulted | Informed |
| Approve sensitive IAM permissions | Consulted | Consulted | Accountable | Informed |
| Confirm service impact | Consulted | Consulted | Consulted | Accountable |
| Handle infrastructure drift | Responsible | Consulted | Consulted when permissions involved | Informed |
| Update runbooks | Responsible | Consulted | Consulted | Consulted |

A RACI matrix or variant is only meaningful when each task has a clear final accountable owner. Do not list multiple groups as Accountable for a single decision unless workflows define who makes the final call.

### CODEOWNERS and Automated Reviews

For repositories supporting CODEOWNERS, reviewers or teams can be assigned by path. GitHub syntax example:

~~~text
# Example CODEOWNERS
/live/prod/          @org/platform-iac
/modules/network/    @org/network-team
/modules/iam/        @org/security-iam
/.github/workflows/  @org/devops-platform
~~~

The `@org/...` names are placeholders. Replace them with real teams and verify repository permissions. CODEOWNERS assists with review routing, but does not replace production approval workflows, policy checks, or apply permissions.

If the repository uses another platform, use the equivalent mechanism and clearly document where it is configured. Documentation must indicate which sensitive paths require mandatory owner review.

## 10. Granting, Reviewing, and Revoking Access

Access permissions must have a lifecycle. Granting access should be task-based and time-bound; stale permissions must be reviewed and revoked when roles change.

A basic workflow:

1. A user or team requests permissions, stating the environment and task to perform.
2. The repository or resource owner confirms the scope.
3. Security/IAM or platform administration approves sensitive permissions.
4. Administrators grant appropriate roles/groups, preferring temporary permissions.
5. The recipient verifies identity and follows the documented procedure.
6. Permissions are reviewed periodically or upon role changes.
7. When a user leaves the team or the task ends, permissions are revoked and related sessions/credentials are invalidated.

Record grant timestamp, approver, scope, duration, and review owner. Do not send access keys or private keys over regular chat or email.

## 11. Plan, Review, and Apply Workflow

Documentation should establish a standard deployment flow so everyone operates the same way. An example:

~~~mermaid
flowchart TD
    A["Create branch and modify IaC"] --> B["Format, validate, and test"]
    B --> C["Open pull request"]
    C --> D["CODEOWNERS and policy review"]
    D --> E["CI generates plan per environment"]
    E --> F{"Plan accepted?"}
    F -->|No| G["Adjust code or inputs"]
    G --> B
    F -->|Yes| H["Approve deployment environment"]
    H --> I["Apply using CI identity"]
    I --> J["Check resource and service status"]
    J --> K["Save results, commit, and audit trail"]
~~~

Runbooks should record:

- Root module or working directory to run.
- Workspace/backend key or environment selection mechanism.
- Mandatory input variables and their sources.
- Check and plan commands.
- Required reviewers/teams.
- Conditions permitting apply.
- How to verify post-apply.
- How to handle partial apply failures or state locks.
- How to cancel or halt workflows safely.

Example local commands used only when workflow permits:

~~~bash
terraform fmt -check -recursive
terraform init
terraform validate
terraform plan -out=tfplan
~~~

Documentation must explicitly state whether `terraform apply tfplan` is permitted locally or only within CI. For production, require apply solely via approved workflows to maintain audit trails and restrict identities.

## 12. Break-Glass and Emergency Changes

Incidents may require immediate changes even when normal workflows cannot complete in time. Clear break-glass procedures are needed, yet emergency privileges must never become everyday accounts.

Documentation must specify:

- Conditions triggering emergency privileges.
- Who can approve or confirm when owners are unreachable.
- How to obtain temporary credentials and their validity window.
- Permitted scope of actions.
- How to log commands and changes executed.
- How to notify owners and security.
- How to check for drift post-incident.
- How to bring valid changes back into source code or revert them.
- How to revoke credentials and terminate emergency access.

After out-of-band IaC actions, run plan and cross-check audit logs. If changes must remain, update code via pull request and review. If changes were only temporary mitigations, set a timeline and owner responsible for reverting them.

## 13. Suggested Documentation Structure in the Repository

A simple structure can look like:

~~~text
.
├── README.md
├── docs/
│   ├── architecture.md
│   ├── prerequisites.md
│   ├── access-and-identity.md
│   ├── ownership.md
│   └── runbooks/
│       ├── plan-and-apply.md
│       ├── state-recovery.md
│       └── break-glass.md
├── live/
│   ├── dev/
│   ├── staging/
│   └── prod/
├── modules/
└── .github/
    └── CODEOWNERS
~~~

`README` should act as the entry point, stating repository purpose, scope, support status, and links to deeper docs. `prerequisites.md` describes versions, runners, networking, and dependencies. `access-and-identity.md` describes identities and permissions. `ownership.md` lists responsible teams and escalation paths. Runbooks describe individual operational tasks.

There is no need to create every file if the repository is small. Content can be combined when brief, while keeping sections easy to find and avoiding burying critical instructions inside one long document.

## 14. Keeping Documentation Synced with Code and Workflows

Operational documentation can become outdated faster than code if not updated alongside changes. For instance, a pipeline switches to a new runner yet the README still instructs running from a laptop; a backend changes keys yet the runbook still points to the old path; an owning team changes yet CODEOWNERS is not updated.

Apply these principles:

- Changes to execution requirements, permissions, backends, runners, or owners must update relevant docs in the same pull request.
- Use CODEOWNERS or appropriate reviewers to check sensitive content.
- Tie documentation to module/provider versions or commits it describes when necessary.
- Maintain review dates or review cadences for permissions, owners, and endpoints.
- Use stable internal links rather than copying the same instructions across multiple places.
- Validate links and command examples in CI if possible.
- Clearly mark which docs apply to production and which apply only to test environments.

A documentation update checklist table can be used in pull requests:

| Code/Workflow Change | Documentation to Review |
|---|---|
| Change Terraform/provider version | Prerequisites |
| Change runner, container image, or network | Prerequisites and access |
| Change backend or state key | Architecture and state runbook |
| Add resource type or environment | Scope and permissions |
| Change role or policy | Access and identity |
| Change owner or reviewer | Ownership and CODEOWNERS |
| Change deploy or recovery steps | Runbook |
| Add secret or certificate | Access and identity, secrets procedure |

## 15. Onboarding Checklist for Repository Newcomers

Before running any command that can access or modify infrastructure, newcomers should confirm:

- [ ] Read repository scope and exact root module.
- [ ] Selected exact environment, account/subscription/project, and region.
- [ ] Installed exact Terraform/provider versions per configuration and lockfile.
- [ ] Understood required runners and connectivity paths.
- [ ] Verified current identity.
- [ ] Granted appropriate permissions for the intended action.
- [ ] Identified corresponding backend, state key, and workspace.
- [ ] Identified owners and reviewers for the change scope.
- [ ] Verified input variables and secret sources.
- [ ] Ran format, validate, and plan.
- [ ] Inspected create, update, replace, and destroy operations.
- [ ] Obtained necessary approvals before apply.
- [ ] Known how to verify outcomes and where to view logs/audits.

This checklist is an onboarding aid. Formal approval steps and execution permissions must still be enforced by IAM, repository, and CI/CD systems; documentation alone cannot prevent an overly privileged identity from executing actions.

## 16. Common Mistakes

**Listing commands without listing prerequisites.** Readers may run the right command using the wrong version, account, or backend. Explicitly list tools, identities, environments, and connectivity before giving operational instructions.

**Using one shared identity for everyone and pipelines.** This reduces traceability and makes revoking permissions difficult. Separate user, plan, and apply identities by responsibility.

**Writing "contact DevOps" without a named owner.** When incidents occur, nobody knows which team makes decisions. Record primary teams, backup teams, contact channels, and escalation workflows.

**Documenting permissions using generic group names.** "Admin", "Developer", or "DevOps" does not describe actual scope. List the actions and resources each role is permitted to access.

**Putting credentials or state contents into docs.** Docs are widely read and long-lived. Only describe where to fetch secrets and how to use them; never write secret values.

**Allowing uncontrolled production apply from personal laptops.** If the organization requires CI-based deployment, documentation must state this clearly and IAM permissions must enforce that rule.

**Failing to update owners and CODEOWNERS.** Pull requests may get reviewed by teams no longer responsible. Include ownership updates in change workflows and periodic reviews.

**Lacking a break-glass workflow.** During incidents, engineers might use personal accounts or uncontrolled credentials. Prepare time-bound, audited emergency workflows with post-incident reviews.

**Documentation and code describing two different workflows.** Outdated guides can cause operators to pick the wrong workspace or apply to the wrong environment. Update docs in the same pull request as operational changes.

## 17. Key Takeaways

Documenting execution prerequisites, access permissions, and ownership makes an IaC repository adoptable and safe to operate. Readers need to know resource scope, tool versions, runner environments, connectivity paths, identities, state and provider permissions, reviewers, and apply workflows.

Describe permissions by action and scope, apply least privilege, separate plan/apply when appropriate, assign owners and reviewers for each part of the code, and clearly document permission grant/revoke and break-glass procedures. Keep documentation versioned alongside actual code, pipelines, and configurations so guidance always reflects how the system is operated.
