# Understanding Managed Platform Workspaces vs. CLI Workspaces

In HCP Terraform, a workspace is the unit for managing an infrastructure deployment: it ties a Terraform configuration to state, run history, variables, access permissions, and operational settings. A platform workspace therefore plays a much broader role than just a state name.

Terraform CLI also has a workspace concept, but a CLI workspace primarily creates multiple independent states from the same root module and backend. It does not create a dedicated management space with VCS connections, variable sets, run history, or RBAC. Understanding both concepts accurately helps you choose the right way to organize environments, assign permissions, and orchestrate plan/apply workflows.

## 1. Learning objectives

After this lesson, learners can:

- Explain how an HCP Terraform workspace serves as the management unit for configurations, state, and run workflows.
- Distinguish an HCP Terraform workspace from a Terraform CLI workspace.
- Understand the relationship among organization, project, and workspace.
- Identify ways to trigger runs via VCS, CLI, and API.
- Distinguish remote, agent, and local execution modes.
- Manage workspace variables, environment variables, and variable sets.
- Design workspace access permissions by team and responsibility.
- Understand state versions, locking, run queues, and workspace locking.
- Share data between workspaces and coordinate cross-workspace changes.
- Select a workspace model suited to environments, ownership, and security boundaries.

## 2. What is a workspace in HCP Terraform?

### 2.1. A deployment management unit

An HCP Terraform workspace represents an infrastructure scope managed by a Terraform configuration and its corresponding state. A workspace brings together multiple operational details:

- Source configuration: VCS repository and working directory, or configuration uploaded via CLI/API.
- Current state and previous state versions.
- Run history: plans, policy checks, applies, and results.
- Terraform version and provider dependency lock file according to workflow.
- Terraform variables and environment variables.
- Variable sets applied to the workspace.
- Execution mode, agent pool, and run settings.
- Team/user permissions and related policies/settings.

A workspace helps teams manage the lifecycle of a slice of infrastructure from a unified interface and API.

### 2.2. A workspace typically manages one state

For example, an organization has these workspaces:

```text
Organization: acme-platform
  Project: production
    Workspace: network-prod
    Workspace: orders-prod
    Workspace: identity-prod
  Project: nonproduction
    Workspace: network-dev
    Workspace: orders-dev
    Workspace: preview-branch-42
```

Each workspace has its own state. `orders-prod` and `orders-dev` can use the same module source while tracking different resource instances, with separate variables, credentials, and access permissions.

Projects help group related workspaces. They do not merge those workspaces' states into a single shared state.

### 2.3. A workspace is not a source code directory

A workspace can point to a repository and working directory, but the workspace itself is not a copy of a folder on a developer's machine. Multiple workspaces can use the same repository and the same working directory, differing only in variables, credentials, execution settings, or state.

Conversely, a single repository can contain multiple root modules. Different workspaces can point to different working directories if the deployment design requires it.

### 2.4. A workspace is not a cloud account

Creating a `prod` workspace does not automatically create an AWS account, Azure subscription, or Google Cloud project. Cloud identity and permissions come from credentials, workload identity, or roles configured for the run.

To establish a clear security boundary for production, you must combine workspace permissions, backend/state access, provider identity, project/team access, and approval policies.

## 3. Organization, project, and workspace hierarchy

### 3.1. Organization

An organization is the top-level administrative boundary in HCP Terraform. It contains projects, workspaces, teams, variable sets, policies, and shared settings according to the service plan's capabilities.

An organization typically reflects a business unit or governance boundary. Organization-level permissions can affect many workspaces and should be granted deliberately.

### 3.2. Project

A project groups workspaces by product, environment, owning team, or domain. For example:

- `network-platform`: workspaces managing shared networking.
- `commerce`: workspaces for the commerce system.
- `sandbox`: short-lived experimental workspaces.

Projects help organize inventory and apply certain settings or permissions at a group level. They do not replace the separate state of each workspace.

### 3.3. Workspace

A workspace is where a specific deployment is configured: source, variables, state, run settings, permissions, and history. It is typically the unit used to track who planned/applied which infrastructure and which inputs that run used.

### 3.4. Comparison table

| Component | Role | Typical scope |
|---|---|---|
| Organization | Top-level governance boundary | Teams, policies, projects, workspaces |
| Project | Group of related workspaces | Domain, product, or environment |
| Workspace | Unit managing one deployment configuration and state | Runs, variables, state, permissions, settings |
| Root module | The Terraform configuration being executed | HCL, modules, providers, resources |
| CLI workspace | One state instance within a root module/backend | State context selected via Terraform CLI |

## 4. How does an HCP Terraform workspace differ from a CLI workspace?

### 4.1. CLI workspace

Terraform CLI workspaces create multiple states within the same root module and backend. The workspaces share the HCL source and provider configuration; input values can be supplied differently.

```bash
terraform workspace list
terraform workspace new dev
terraform workspace select prod
terraform workspace show
```

CLI workspaces primarily solve separating state for copies of the same configuration. They do not natively provide independent RBAC, VCS integration, a run queue, or variable sets.

### 4.2. HCP Terraform workspace

An HCP Terraform workspace is a platform object. Beyond state, it can manage:

- VCS connection and working directory.
- Variables and variable sets.
- Run history, plan logs, and apply approvals.
- Execution mode and agent pool.
- Team permissions.
- Run triggers, auto-apply, and other workspace settings.

Therefore, two HCP workspaces can use the same HCL while having separate permissions, credentials, state, and approval workflows.

### 4.3. Direct comparison

| Criterion | Terraform CLI workspace | HCP Terraform workspace |
|---|---|---|
| Nature | State context within a working directory/backend | Administrative object on the platform |
| State | One separate state per CLI workspace | Workspace's own state and state history |
| HCL | Shares root module | Can share repo/working directory or have its own configuration |
| Variables | Supplied via tfvars, environment, or CLI | Workspace variables, variable sets, and environment |
| VCS integration | Not self-managed | Can connect to a repo and trigger runs on commits |
| Run history | Primarily in external terminal/CI | Platform-hosted run history and results |
| Permissions | Depends on filesystem/backend/cloud credentials | Workspace/project/team permissions |
| Approval/policy | Self-organized in CI or external processes | Workflow approvals/policies per configuration and service tier |
| Execution | CLI runs where the user invokes commands | Remote, agent, or local execution modes |

### 4.4. An HCP workspace is not synonymous with a CLI workspace

An HCP Terraform workspace is a management unit. A CLI workspace is a Terraform CLI concept. When using remote backend/cloud integration, the CLI can map a workspace context to a workspace on HCP Terraform according to the backend or `cloud` block configuration.

That mapping does not make the two concepts identical. Access permissions, run history, and settings still belong to the HCP workspace; the CLI workspace remains the way Terraform CLI selects a state context.

## 5. Configuring the HCP Terraform connection

### 5.1. Using the `cloud` block

A root module can specify an organization and a specific workspace:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      name = "orders-prod"
    }
  }
}
```

In this model, the root module configuration is linked to the `orders-prod` workspace in the `acme-platform` organization.

### 5.2. Mapping with a workspace prefix

When using the same root configuration with multiple HCP workspaces sharing a prefix, you can use the prefix form:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      prefix = "orders-"
    }
  }
}
```

The CLI workspace context can be mapped to an HCP workspace whose name starts with the prefix according to the cloud integration rules. Verify the target workspace name before running; do not guess the mapping from environment names.

### 5.3. Do not mix backend and cloud blocks

The `cloud` block is the way to configure HCP Terraform integration in supported CLI versions. `backend "remote"` is a different backend configuration method. Do not declare both backend configurations for the same root module.

When migrating from a local backend or another backend to HCP Terraform, follow the `terraform init` and migration workflow documented for your CLI version. Back up state before migrating.

### 5.4. HCP workspaces are configured on the platform

Beyond HCL, a workspace has settings managed via UI/API such as VCS repository, working directory, variables, execution mode, and permissions. Clearly define which settings have Git as the source of truth and which are managed by administrators on the platform.

## 6. Ways to trigger runs

### 6.1. VCS-driven workflow

The workspace is connected to a repository. On matching commits or pull requests, HCP Terraform can create a run to plan the corresponding configuration.

Typical workflow:

1. Developer opens a pull request.
2. VCS sends a webhook to HCP Terraform.
3. Workspace creates a speculative plan or run per configuration.
4. Team reviews the plan and policy results.
5. After merging, the workspace creates a confirmed run.
6. Apply proceeds via auto-apply or approval.

A VCS-driven workflow links commits, plans, and applies. It fits when Git is the primary place where HCL changes are managed.

### 6.2. CLI-driven workflow

Developers or CI use Terraform CLI to trigger runs against a configured HCP workspace:

```bash
terraform init
terraform plan
terraform apply
```

With remote execution, the CLI sends the configuration and run request to HCP Terraform; the platform performs plan/apply according to the execution mode. Invoking the commands looks like a local workflow, while run logs, state, and policies are managed centrally.

### 6.3. API-driven workflow

Pipelines or automation systems can call the HCP Terraform API to create a configuration version, upload configuration, and trigger a run.

API-driven fits when configurations are generated by another system or need integration with a release orchestrator. API tokens must be protected, scoped, and rotated according to policy.

### 6.4. Choosing a workflow

| Workflow | Trigger source | Suitable when |
|---|---|---|
| VCS-driven | Commit, branch, or pull request | Git is the configuration source of truth |
| CLI-driven | User or CI invokes Terraform CLI | You want the CLI experience with HCP managing runs/state |
| API-driven | Release system or platform API | Deep integration with automation systems is required |

Avoid allowing multiple workflows to apply to the same workspace without clear ownership and concurrency rules.

## 7. Execution modes

HCP Terraform supports different execution models. Names and details may vary by product/version, but the three common modes are remote, agent, and local.

### 7.1. Remote execution

With remote execution, HCP Terraform runs Terraform in a platform-managed execution environment.

Advantages:

- The CLI and developer machines do not need to maintain the entire apply environment.
- Run logs, state, and workflows are centralized.
- Easy to combine with policies, approvals, and run history.
- Terraform version and variables can be standardized per workspace.

Ensure the remote runner has network access to provider APIs and dependent services.

### 7.2. Agent execution

Agent execution uses an organization-operated agent to run Terraform inside a private network. This is the choice when runners need to access private endpoints, private cloud APIs, or services reachable only from internal networks.

Agents must be kept updated, monitored, and granted least-privilege access. Agent pools should be associated with appropriate workspaces/projects; avoid using one all-privileged agent identity for every environment unnecessarily.

### 7.3. Local execution

Local execution runs Terraform on a user- or CI-managed machine or runner. HCP Terraform can still manage state and workspace metadata, while the runtime environment, network, binary, and credentials depend on the local runner.

Local execution requires credential and log protection procedures similar to traditional CI. Avoid giving developer laptops permission to apply production if policy requires centralized applies.

### 7.4. Choosing an execution mode by network and trust

| Requirement | Typical mode to consider |
|---|---|
| Public APIs, want HCP to manage runners | Remote |
| Need private network access from the organization's environment | Agent |
| Have specialized CI runners and want execution there | Local |

The execution mode does not decide cloud permissions on its own. Provider identity and backend/state access must still be configured separately.

## 8. Workspace variables and variable sets

### 8.1. Terraform variables

Terraform variables are inputs declared in HCL via `variable` blocks. Values can be provided at the workspace level or through other mechanisms.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}
```

A workspace can store Terraform variable values to supply to runs in that workspace.

### 8.2. Environment variables

Environment variables are set in Terraform's execution environment. They can be used for provider authentication, Terraform CLI behavior, or tools invoked during a run.

For example, a provider may receive credentials from environment variables provided by workload identity or secret integration. Never commit credentials into HCL or variable files.

### 8.3. Sensitive variables

Workspace variables can be marked sensitive to mask values in the UI and logs according to platform capabilities. The sensitive flag is not an encryption mechanism that replaces backend security; protect read permissions, state, plans, and outputs.

Do not use workspace variables to share secrets across multiple workspaces if doing so creates broader access than required. Use a secret manager or dynamic credentials when appropriate.

### 8.4. Variable sets

A variable set allows reusing a group of Terraform variables or environment variables across multiple workspaces within a designated scope.

For example, one variable set can hold default regions, naming prefixes, or shared non-sensitive settings. Another variable set can hold credentials/dynamic identity configuration per organizational policy.

Variable sets avoid re-entering the same values in every workspace, but they can also widen blast radius when updated. Before attaching a set to multiple workspaces, clarify the owner, scope, and how duplicate variable names are handled.

### 8.5. Managing precedence

When the same variable is set in multiple places, the final value depends on HCP Terraform precedence rules and the type of variable set/workspace variable used. Do not rely on assumed ordering without verifying the current version's documentation.

Maintain a single authoritative source for each critical variable. Avoid declaring the same secret in the organization, project, workspace, and CI environment without a clear reason.

### 8.6. Shared vs. dedicated variables

| Data type | Appropriate place |
|---|---|
| Shared region or naming convention | Variable set with an appropriate scope |
| Application-specific instance size | Workspace variable or tfvars |
| Environment name | Workspace variable or pipeline input |
| Short-lived secret | Dynamic credentials/workload identity |
| Mandatory static secret | Secret integration or protected sensitive variable |

## 9. Permissions and RBAC

### 9.1. Permissions should be designed by role

Not everyone who needs access to a workspace needs apply permissions. Separate roles:

- Viewer: read workspace metadata, run history, or allowed outputs.
- Planner: initiate and view plans, without necessarily having apply rights.
- Applier: authorized to approve/execute changes per workflow.
- Workspace administrator: manage variables, settings, and permissions.
- Organization/project administrator: manage structure and permissions at a broader scope.

Exact permission names depend on token type, team access, and features/service tiers. Design around required actions rather than granting broad access by job title.

### 9.2. Team access

Teams can be granted permissions on an organization, project, or workspace according to the governance model. Prefer assigning permissions via teams rather than adding individual users if the organization manages membership centrally.

Periodically review team members, workspace permissions, and long-lived tokens. When someone changes teams or leaves the organization, revoke permissions in sync.

### 9.3. Separating dev and prod permissions

Example:

| Team | Dev workspace | Prod workspace |
|---|---|---|
| Application developers | Plan and manage dev per policy | Limited read/plan or no access |
| Production operators | Read/plan | Apply with approval |
| Platform administrators | Admin within platform scope | Controlled admin |
| Security auditors | Read-only/audit | Read-only/audit |

Production needs protected workflows, approvals, and separate provider identities. Naming a workspace `prod` does not enforce these protections by itself.

### 9.4. API tokens

User, team, and organization tokens have different scopes and lifecycles. Use the right token type for automation, limit permissions, set expiration/rotation, and store in a secret store.

Never place tokens in repositories, command-line history, or logs. Prefer workload identity or authentication mechanisms that do not require long-lived tokens when supported.

## 10. State, state versions, and locking in HCP Terraform

### 10.1. State versions

HCP Terraform stores state version history for a workspace. History helps track changes and supports recovery according to platform capabilities.

State versions can contain secrets and internal topology. Permission to view state versions must be restricted similarly to backend state read access.

### 10.2. State locking and run queue

The workspace coordinates runs to prevent concurrent operations from causing conflicting state writes. Runs may wait in the queue or be canceled depending on workflow status/settings.

Locking does not replace access control. Users without apply rights should still not be able to modify state; users with state read access still need separate controls.

### 10.3. Workspace locking

A workspace can be locked to prevent new runs during maintenance or migrations. A workspace lock is an operational mechanism at the workspace level, distinct from backend state locking.

Before locking, notify the team and identify active runs. When unlocking, inspect state status and the run queue to avoid triggering a wave of unreviewed changes.

### 10.4. State recovery

When recovery is needed, identify the exact workspace and state version, evaluate applies that occurred after that version, and coordinate with the owner. Do not mechanically restore an old snapshot if remote infrastructure has changed since the backup.

State recovery requires an audit trail and approval per organizational policy.

## 11. Run lifecycle and approvals

### 11.1. A run is one configuration evaluation

A run typically moves through stages such as:

1. Receive configuration/commit and input variables.
2. Initialize Terraform environment and provider plugins.
3. Refresh state and generate a plan.
4. Run policy checks or cost estimation if configured.
5. Wait for review/approval if the workflow requires it.
6. Apply the plan.
7. Record the state version and run result.

Stage details depend on execution mode, workspace settings, and enabled features.

### 11.2. Speculative plan

A speculative plan is commonly used to inspect the impact of a change before merging or applying. It helps reviewers assess resource changes without executing an apply.

Plans can contain sensitive data; do not share logs or plan artifacts outside authorized groups.

### 11.3. Auto-apply

Auto-apply lets a workspace apply after the plan and related checks pass configured conditions. Enable it only for workspaces with appropriate risk profiles, policies, and clear permissions.

Production usually requires explicit approval so responsible owners review the plan, policy results, and impact before applying.

### 11.4. Policy checks

An organization can apply policies to evaluate plans—for example, allowed regions, encryption, public exposure, or instance types. Policy enforcement can be advisory or mandatory depending on platform/configuration.

Do not treat policy checks as a replacement for all in-module validation. Variable validation and pre/postconditions are still needed for module contracts; policies focus on cross-workspace requirements.

## 12. Run triggers and cross-workspace dependencies

### 12.1. Run trigger

A run trigger can start a run in a consumer workspace after a producer workspace has changes applied, depending on configuration and platform capabilities.

For example, after `network-prod` finishes applying, it can trigger a plan in `orders-prod` to evaluate network output changes.

### 12.2. Run triggers are not cross-workspace transactions

Run triggers do not turn multiple workspaces into a single state or an atomic transaction. The producer may have applied while the consumer plan fails; each workspace still maintains its own state and run lifecycle.

Pipelines must handle ordering, retries, approvals, and output compatibility. Do not assume triggers guarantee the entire system deploys successfully at once.

### 12.3. Remote state and output sharing

Consumers can use `terraform_remote_state` to read a producer's root outputs when backend permissions allow. However, state read permission may be broader than the outputs needed.

When sharing only a few non-sensitive values, consider Parameter Store, DNS, a service registry, or an API contract with narrower read permissions. Do not pass secret values through state outputs.

### 12.4. Avoiding circular dependencies

Do not design workspace A to require new outputs from B while B requires new outputs from A to apply. Split contracts unidirectionally, create a bootstrap layer, or use an independent registry to avoid dependency cycles.

## 13. Choosing a workspace model for multiple environments

### 13.1. One HCP workspace per environment

This model is typically easier to control when each environment needs:

- Its own state.
- Separate variables or credentials.
- Different team permissions and approvals.
- Independent run history and auditing.
- Different lifecycles or deployment schedules.

For example, `orders-dev`, `orders-staging`, and `orders-prod` can share the same source repository while each workspace has its own variables, identity, and state.

### 13.2. One workspace with CLI workspaces

CLI workspaces can fit when multiple copies share a root configuration, the same permission model, and the same operational workflow; the main differences are state and input values.

If environments need independent RBAC, approvals, VCS settings, or provider identities, separating only by CLI workspace may be insufficient.

### 13.3. Splitting root modules and workspaces

You can use separate root modules for networking, identity, databases, and applications, each managed by its own HCP workspace. Reusable modules can still be shared via a registry or repository.

This design establishes clearer ownership boundaries but increases the number of workspaces, pipelines, and contracts to manage. Only split when lifecycles, permissions, or blast radius truly differ.

### 13.4. Selection matrix

| Criterion | CLI workspaces | Separate HCP workspaces |
|---|---|---|
| Same HCL and same permissions | Suitable | Usable, though more administration |
| Different credentials | Must configure and protect manually | Configurable per workspace |
| Different approvals | Organized outside CLI workspaces | Separate workflow configurable |
| Separate run history on platform | Not built-in | Built-in |
| Separate VCS integration | Not built-in | Built-in |
| Different team permissions | Not built-in | Built-in |
| Separate state | Yes | Yes |

## 14. Workspace creation and operations workflow

### Step 1: define owner and scope

Identify which resources the workspace manages, which team is responsible, which environment it targets, and which provider identity will be used.

### Step 2: choose project and naming

Place the workspace in the appropriate project. Use names that reflect domain, environment, or service for easy search and auditing.

Example:

```text
network-prod
orders-dev
orders-staging
orders-prod
```

### Step 3: configure source

Select the VCS repository and working directory, or choose the CLI/API workflow. Verify the correct root module and allowed branch/commit.

### Step 4: configure Terraform version and execution mode

Pin a Terraform CLI version compatible with the module. Choose remote, agent, or local mode based on network access and trust requirements.

### Step 5: configure variables and credentials

Set Terraform variables, environment variables, and variable sets. Put secrets into a secret integration or dynamic credential mechanism; avoid storing secrets in `.tf` files or repos.

### Step 6: configure permissions and approvals

Grant plan/apply/admin permissions only to teams that need them. Production should have separate approvals and identity.

### Step 7: run plan and review

Check workspace name, source commit, working directory, variables, provider account, and plan actions. Do not apply until state and identity are verified.

### Step 8: apply and monitor

Apply following the workflow, monitoring logs, state version, and results. After apply, verify outputs/contracts needed by consumers.

### Step 9: manage lifecycle

When decommissioning an environment, clarify resource ownership and destroy policy. Deleting a workspace should not be assumed to automatically delete infrastructure; check destroy/state retention procedures per configuration and policy.

## 15. Troubleshooting

| Symptom | Possible cause | Check / resolution |
|---|---|---|
| Run does not trigger | Incorrect VCS connection, token, or configuration version | Check source integration and repository permissions |
| Workspace uses wrong configuration | Wrong working directory or branch | Verify workspace settings and commit |
| Plan uses unexpected variable values | Duplicate variable key or variable set scope | Check variable sources and precedence |
| Provider authentication fails | Credential/role absent in execution environment | Inspect identity, trust, and permission policy |
| Agent does not connect | Agent pool/network or token issue | Check agent health and network access |
| Run waits too long | Queue, lock, approval, or concurrency | Check active runs and workspace state |
| Consumer does not see new output | Producer has not applied or contract not published | Check state version, outputs, and run triggers |
| CLI selects wrong workspace | Wrong name/prefix mapping or CLI context | Check cloud/backend config and workspace name |
| No apply permission | Team/token only has plan/read access | Check project/workspace permissions and approvals |

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing HCP workspace with CLI workspace | Misdesigned state and permission boundaries | Keep platform workspace and CLI state context distinct |
| Using CLI workspaces as an RBAC boundary | Users with backend/provider rights can still affect other environments | Use HCP permissions, backend policies, and separate identities |
| Sharing one workspace across independent owners | Run queue and state ownership conflicts | Split workspaces by ownership/lifecycle |
| Creating a separate workspace for every tiny resource | Excessive states and cross-workspace dependencies | Group by domain and lifecycle |
| Giving admin tokens to every CI job | Over-privileged access | Separate plan/apply identities and token scopes |
| Storing secrets in outputs | Secrets leak into state/consumers | Publish secret references and use a secret manager |
| Auto-applying production without review | High-risk changes deploy immediately | Protected workflow and approval |
| Treating run triggers as transactions | Consumer can fail after producer already applied | Design retries, compatibility, and rollback |
| Not pinning Terraform version | Plan/apply behavior can drift | Pin version and upgrade under control |

## 17. Workspace review checklist

- [ ] Workspace has a clear owner, purpose, and project.
- [ ] Workspace manages the correct root module and working directory.
- [ ] VCS/CLI/API workflow is chosen deliberately.
- [ ] Terraform CLI version and provider lock file are managed.
- [ ] Execution mode matches network and trust boundaries.
- [ ] Agent pool has only necessary permissions if using agent execution.
- [ ] Workspace variables and variable sets have clear scopes/owners.
- [ ] Secrets are not in the repository or root outputs.
- [ ] Team permissions separate plan, apply, and administration.
- [ ] Production has its own provider identity and approval.
- [ ] State versions, locking, and recovery are clearly understood.
- [ ] Run queue and concurrency are monitored.
- [ ] Run triggers are not mistaken for cross-workspace transactions.
- [ ] Consumers receive only needed outputs through an appropriate contract.
- [ ] Workspace naming reflects domain/environment.
- [ ] Decommission and state retention procedures are documented.

## 18. Self-assessment questions

1. Which components does an HCP Terraform workspace manage beyond state?
2. How does a CLI workspace differ from an HCP workspace in purpose and governance capability?
3. What is the hierarchical relationship between organization, project, and workspace?
4. Can an HCP workspace use the same repository as another workspace?
5. How do VCS-driven, CLI-driven, and API-driven workflows differ?
6. When should you use remote, agent, or local execution mode?
7. What problem do variable sets solve and what precedence risks exist?
8. Why does a workspace name not create a cloud account or security boundary by itself?
9. How do the run queue, state locking, and workspace locking differ?
10. Does a run trigger create an atomic transaction between two workspaces?
11. When are CLI workspaces sufficient and when should separate HCP workspaces be created?
12. What must be verified before applying a production run?

Learners are ready to design workspaces in HCP Terraform when they can distinguish the CLI's state context from the platform's management unit, organize workspaces by ownership and lifecycle, scope variables/permissions properly, and coordinate runs across workspaces without assuming they share a single state or transaction.
