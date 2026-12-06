# Managing Remote State and Choosing Where Terraform Executes

When multiple people and pipelines manage infrastructure together, state needs to be stored somewhere with access control, versioning, and locking; plan/apply must also run in an environment with suitable credentials and network connectivity. HCP Terraform and Terraform Enterprise provide a centralized control plane to manage workspaces, state, runs, access permissions, and deployment workflows. Operators can choose to run Terraform on the remote platform, on their own machines/runners, or via agents inside a private network.

Two decisions must be separated clearly: **where state is stored** and **where Terraform executes**. Using remote state does not require using remote execution. A workspace can store state on HCP Terraform while running Terraform CLI on a local machine or CI runner. Conversely, remote execution can run on an HCP Terraform-managed worker or an organization-operated agent while state remains in the centralized workspace.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson belongs to the **HCP Terraform and Enterprise** chapter and focuses on organizing workspaces, managing remote state, locking and state versions, choosing remote/local/agent execution, configuring CLI and VCS workflows, access permissions, migration, and safe operations.

## 1. Distinguishing remote state from execution mode

Terraform has two independent parts:

- **State location:** where state snapshots are stored and where history, locking, and access controls are managed.
- **Execution location:** where Terraform CLI runs, downloads providers/modules, calls cloud APIs, and produces plan/apply.

HCP Terraform can handle both, though it is not mandatory. Choosing where to store state does not automatically dictate where Terraform commands run.

| Model | Where is state stored? | Where does Terraform run? | Common use case |
|---|---|---|---|
| Local state + local execution | State file on machine/runner | Local machine or CI runner | Personal labs, small experiments |
| HCP/TFE remote state + remote execution | Workspace on HCP Terraform/TFE | Platform-managed worker | Teams wanting centralized runs, state, and governance |
| HCP/TFE remote state + local execution | Workspace on HCP Terraform/TFE | Local machine or CI runner | Need centralized state while controlling the runner |
| HCP/TFE remote state + agent execution | Workspace on HCP Terraform/TFE | Organization-operated agent | Resources live in a private network or need dedicated egress |

Remote state lets team members share a controlled state source. Execution mode determines which machine needs Terraform CLI, provider binaries, credentials, and connectivity to target APIs.

### 1.1. HCP Terraform and Terraform Enterprise

**HCP Terraform** is the Terraform service operated by HashiCorp as a SaaS platform. Organizations use the managed control plane, create organizations/projects/workspaces, and configure VCS, variables, permissions, and runs.

**Terraform Enterprise (TFE)** is the self-managed edition for organizations that deploy and operate the platform in their own infrastructure. The organization takes more responsibility for deployment, upgrades, backups, availability, networking, and system operations.

Both products share many concepts around workspaces, remote state, and run workflows, though specific features, limits, and integration options may differ by version and service tier. When designing, check documentation and entitlements for the exact HCP Terraform or TFE environment in use.

### 1.2. Control plane and execution environment

The control plane manages organizations, projects, workspaces, run queues, policies, permissions, and metadata. The execution environment is where Terraform CLI actually runs and calls providers.

Separating these two concepts helps establish proper network and security boundaries:

- The control plane must be reachable to create runs, upload configurations, and submit results.
- The execution environment needs access to registry/provider sources, module sources, backends, and cloud APIs.
- With agent mode, the agent typically initiates outbound connections to the control plane; do not open inbound access from HCP Terraform into internal networks by default.
- Credentials must be provided to the execution environment through an appropriate mechanism and scoped per workspace/run.

## 2. Workspaces as state management boundaries

In HCP Terraform and TFE, a workspace is the central unit for an executed Terraform configuration. A workspace holds current state and state history, run history, variables, settings, and associated permissions.

A workspace usually represents a single stack and management lifecycle. For example:

- Production networking.
- Staging networking.
- Production database.
- Development cluster.
- One application in one environment.

Avoid creating workspaces for every temporary branch without a cleanup and isolation process. Also avoid merging stacks with different lifecycles, permissions, or deployment cadences into one state merely to reduce workspace count.

### 2.1. Workspace and project

Projects group workspaces by application, owning team, or environment. The workspace remains the concrete state and run boundary.

One possible structure:

```text
Organization: acme-platform
├── Project: shared-network
│   ├── Workspace: network-dev
│   ├── Workspace: network-staging
│   └── Workspace: network-prod
└── Project: payments
    ├── Workspace: payments-dev
    ├── Workspace: payments-staging
    └── Workspace: payments-prod
```

The actual structure should reflect ownership and change boundaries. If two stacks need independent deployments, separate states reduce contention and limit a run's blast radius.

### 2.2. One workspace corresponds to one state lifecycle

A workspace is not just a source code folder. It contains the stack's state and run history. When selecting a workspace, verify:

- Which organization and project the workspace belongs to.
- Which repository, branch, or working directory it is linked to.
- Whether the state matches the intended stack and environment.
- Who has permission to plan, apply, read state, and change variables.
- Which execution mode the workspace uses.
- Whether the workspace has queued runs or runs awaiting approval.

Clear workspace names help operators recognize environments, but names are not a security mechanism. Access control must be configured with team/project/workspace permissions.

## 3. Configuring HCP Terraform in Terraform CLI

For newer configurations, use the `cloud` block inside the `terraform` block to connect the CLI to HCP Terraform or TFE.

Example configuring a specific workspace:

```hcl
terraform {
  required_version = ">= 1.1.0"

  cloud {
    organization = "acme-platform"

    workspaces {
      name = "network-prod"
    }
  }
}
```

When running `terraform init`, Terraform identifies the configured organization and workspace. Login credentials are supplied via CLI credentials or the platform's authentication flow.

The `cloud` block and `backend` block cannot both be declared in the same root module configuration. For older repositories using a remote backend, read the existing configuration and plan the transition before changing blocks.

### 3.1. Mapping workspaces with tags

When one root configuration serves multiple workspaces following the same pattern, you can use tags instead of specifying a single workspace name, if your organization's workspace model supports it.

Example:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      tags = ["network", "production"]
    }
  }
}
```

Workspace matching must be designed so that it selects only the intended workspace. Avoid broad tags that could match multiple unexpected workspaces. Check workspace selection before plan/apply.

### 3.2. Remote backend block in legacy configurations

Some configurations use the remote backend:

```hcl
terraform {
  backend "remote" {
    organization = "acme-platform"

    workspaces {
      name = "network-prod"
    }
  }
}
```

The remote backend is the historical way to integrate with Terraform Cloud/HCP Terraform. For new configurations, the `cloud` block is generally the more direct choice. When maintaining legacy systems, do not change backends solely for syntax differences; consider CLI version, current workflows, and migration guides.

### 3.3. CLI authentication

Terraform CLI must authenticate to access the organization/workspace. Users can log in interactively with the CLI per platform guidance; CI should use tokens or dynamic credentials as appropriate.

Never commit tokens into repositories, HCL, or variable files. Scope token permissions to what is needed, store in a CI secret store if required, and prefer workload identity/OIDC when supported by the platform.

## 4. Remote state management, locking, and state versions

State maps resource addresses in configuration to remote objects and stores attributes observed by providers. If multiple people modify one state without locking, one write can overwrite another's results.

HCP Terraform and TFE store state centrally per workspace and manage state version history. The platform also coordinates runs to reduce the risk of concurrent operations modifying the same workspace.

### 4.1. State locking and run queue

Locking prevents multiple Terraform processes from writing to the same state concurrently when supported by the backend. The workspace run queue serializes runs sent to the platform.

Distinguish clearly:

- **State lock:** protects state operations over a given period.
- **Run queue:** orders runs within a workspace.
- **CI concurrency:** limits how many pipeline jobs run concurrently.
- **Cloud API control:** permissions and synchronization mechanisms of the cloud platform itself.

State locking does not prevent users from modifying resources directly in the cloud console or via controllers outside Terraform. CI concurrency also does not replace backend locking. Use appropriate layers for each scope.

### 4.2. State versions and traceability

State versions let you inspect state history after applies or recorded platform operations. They help investigate when state changed and which run produced a given version.

Operational procedures should:

- Define who has permission to view and download state.
- Retain state version history according to an appropriate retention policy.
- Record run ID, commit, workspace, and initiator.
- Protect state downloads and backups as sensitive data.
- Inspect state versions before performing recovery actions.
- Avoid editing state directly without a plan and review.

State versions do not replace platform-wide backup and recovery plans, especially for self-managed Terraform Enterprise.

### 4.3. State contains sensitive data

State can contain passwords, tokens, or values read by providers, even when HCL marks variables as `sensitive`. Therefore:

- Restrict state read permissions at the organization/project/workspace level.
- Never share state files via chat, tickets, or repositories.
- Do not treat `sensitive` as encryption or a mechanism that strips data from state.
- Enable encryption, TLS, and backups per platform capabilities.
- Review outputs and data sources that could expose data.
- Use a secret manager and runtime identity to avoid passing secret values through Terraform when possible.

## 5. Choosing where Terraform executes

HCP Terraform and TFE support different execution models. The choice should consider networking, permissions, dependencies, runner control, and operational needs.

### 5.1. Remote execution

In remote execution, Terraform CLI runs on workers provided by HCP Terraform/TFE. Users or CI submit runs to the workspace; the platform prepares configuration, providers, variables, and executes plan/apply.

Suitable when:

- Runners do not need direct access to the organization's private networks.
- You want centralized run history, logs, approvals, and state.
- Dynamic credentials or platform-managed variables can be used.
- Providers and module sources can be downloaded from registries or permitted sources.
- The organization wants to reduce operating dedicated runners.

Items to verify:

- Whether workers can reach cloud API endpoints.
- Whether provider/module sources are reachable or require a private registry/mirror.
- Whether credentials are issued to the right workspace with appropriate lifetimes.
- Whether provider versions and Terraform CLI versions are pinned properly.
- Whether outbound network policies meet requirements.

### 5.2. Local execution with remote state

In local execution, Terraform CLI runs on a developer machine or CI runner while state continues to be stored on HCP Terraform/TFE.

This model fits when:

- The organization already has managed CI runners.
- Runners need specialized toolchains or networking.
- You want control over the OS, binaries, or pre/post-processing steps.
- Full execution cannot yet move to remote workers.

Local execution means the execution environment is responsible for Terraform CLI, provider cache, module downloads, credentials, and networking. Ensure runners target the right workspace and do not create unexpected local state.

Remote state remains centralized, yet anyone with access to the runner may be able to interact with state or artifacts depending on credentials. Protect runners and logs as part of the trust boundary.

### 5.3. Agent execution

Agent execution runs Terraform on an organization-operated agent associated with an agent pool. Agents usually reside inside a private network and connect outbound to HCP Terraform/TFE to pick up jobs and return results.

Suitable when:

- Resources live in private subnets or behind private endpoints.
- Target APIs are unreachable from SaaS workers.
- Access to a private module/provider mirror is required.
- Controlled egress IPs or network routes are needed.
- Connectivity to internal systems is required.

Operate agents as high-privilege execution runners:

- Run agents in an isolated environment.
- Keep the agent and operating system patched.
- Restrict outbound networking.
- Do not run untrusted workloads on the same host.
- Issue short-lived credentials per job/workspace.
- Protect the agent token and do not share it across environments.
- Monitor agent health, capacity, and job logs.
- Avoid leaving secrets or state persistently on the agent filesystem.

An agent pool is a shared resource requiring governance. Attach workspaces only to appropriate pools and limit who can modify pool settings.

## 6. Comparing remote, local, and agent execution

| Criterion | Remote | Local | Agent |
|---|---|---|---|
| Where Terraform runs | Worker managed by HCP/TFE | Local machine or CI runner | Organization-managed agent |
| State | Remote workspace | Remote workspace | Remote workspace |
| Private network access | Requires suitable connectivity setup; SaaS workers cannot enter private networks directly | Runner must have route | Agent placed in a network with routes |
| Runner operations | Platform-managed | Organization manages runners | Organization manages agents |
| Toolchain | Per platform execution environment | Directly controlled | Controlled on the agent |
| Credentials | Dynamic credentials/run variables | Runner credentials | Credentials issued to agent/run |
| Suitable use case | Infrastructure with endpoints reachable by workers | Existing CI runners or specialized toolchains | Private APIs, private networks, or dedicated egress |

There is no single best execution mode for every workspace. An organization might use remote execution for public cloud stacks, agent execution for internal stacks, and local execution for specific specialized workflows.

## 7. VCS-driven and CLI-driven workflows

HCP Terraform/TFE can receive configurations from VCS or via Terraform CLI/API.

### 7.1. VCS-driven workflow

The workspace connects to a repository and branch. On commits or pull requests, the platform can trigger runs according to VCS settings.

A common flow:

1. Developer opens a pull request.
2. HCP Terraform/TFE creates a speculative plan for review.
3. Reviewers inspect the plan and policy results.
4. The pull request is merged according to process.
5. The workspace creates a confirmed run.
6. Apply proceeds once approval conditions are satisfied.

A VCS-driven workflow ties infrastructure changes to commits and pull requests. Protect branches, review permissions to alter workspace settings, and restrict who can trigger applies.

### 7.2. CLI-driven workflow

In a CLI-driven workflow, a user or pipeline runs Terraform CLI to send configuration/runs to a workspace.

This model fits repositories with custom pipelines or when integrating external orchestration tools. Bind runs to the right commit, workspace, and artifacts; avoid running from dirty working trees or unreviewed sources.

### 7.3. Speculative plans and apply runs

A speculative plan is usually for review and is not an apply command. An apply run is an execution that can modify infrastructure under workspace policies.

Do not treat speculative plan results as a guarantee that a subsequent apply will have identical contents. State or remote infrastructure can change while waiting. Let the platform generate a fresh confirmed plan and require re-review if actions differ significantly.

## 8. Variables, variable sets, and dynamic credentials

Workspaces can contain Terraform variables and environment variables. Variable sets help share configuration across multiple workspaces—such as region, naming conventions, or appropriate credential configurations.

### 8.1. Distinguishing Terraform variables and environment variables

- Terraform variables supply inputs to HCL, such as CIDR, instance size, or feature flags.
- Environment variables influence Terraform CLI, provider SDKs, or runtime execution, such as provider-supported authentication variables.
- Sensitive variables are masked by the platform in some UI views, though values can still be written into state or plans if passed into stored resource arguments.

Do not place secrets in an organization-wide variable set if only one workspace needs them. Restrict who can read, edit, or assign variable sets.

### 8.2. Dynamic provider credentials

If supported by the platform and provider, temporary credentials can be issued per run instead of storing long-lived access keys.

Design requirements:

- Bind the right workspace/project to the identity role.
- Restrict audience, subject, and trust claims.
- Grant plan and apply permissions according to need.
- Limit credential lifetime.
- Never print tokens in run logs.
- Revoke access when a workspace or role is no longer used.

Dynamic credentials reduce the number of stored static secrets, yet trust policies and IAM permissions must still be tightly designed.

## 9. RBAC and access control

HCP Terraform/TFE provides permission levels across organization, project, and workspace. Organizations should grant permissions by responsibility rather than adding everyone to administrative groups.

Example role breakdown:

| Role | Responsibilities |
|---|---|
| Organization admin | Manage organization, authentication, and top-level settings |
| Project admin | Manage workspaces and permissions within the project |
| Workspace admin | Manage configuration, variables, execution mode, and workspace permissions |
| Operator | Trigger/review runs and apply per granted permissions |
| Reviewer | Read plans, policy results, and run outputs within scope |
| Read-only user | Monitor status, runs, and allowed outputs |

Exact names and permission levels may vary by version/service tier. Use team permissions and project/workspace scopes to restrict access; check who can read state, edit variables, change VCS connections, or switch execution modes.

### 9.1. API tokens and service identities

User, team, or workspace tokens have different scopes depending on token type and platform. Use an appropriate automation token, restrict scope, store in a secret store, and rotate per policy.

Avoid using an administrator's personal token for long-term CI if team/workspace tokens or OIDC are available. When personnel leave the team or pipelines change, revoke unnecessary tokens.

## 10. Sharing data across workspaces

One stack may need outputs from another workspace—for example, a compute module needing subnet IDs managed by a network workspace.

The `terraform_remote_state` data source can be used when backend and access permissions allow. However, understand the security risk: users or identities allowed to read remote state for outputs often gain access to the state snapshot itself, which may hold far more sensitive attributes than the published outputs.

Example:

```hcl
data "terraform_remote_state" "network" {
  backend = "remote"

  config = {
    organization = "acme-platform"

    workspaces = {
      name = "network-prod"
    }
  }
}

locals {
  private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Use this only when the consumer is genuinely authorized to access the producer's state. If the consumer only needs a few values, consider narrower output/service discovery mechanisms such as Parameter Store, Secret Manager, DNS, a registry, or an internal API.

Do not use remote state to pass secret values across workspaces. Secrets should live in a secret manager retrieved by workloads with appropriate identities.

### 10.1. Managing cross-workspace dependencies

Separate workspaces create state boundaries, yet dependencies between them still require orchestration. For example, networking must be ready before compute.

You can:

- Use pipeline orchestration to deploy in sequence.
- Publish versioned, owned output contracts.
- Use data sources/service discovery for consumers.
- Define procedures when a producer changes outputs or is destroyed.
- Avoid circular workspace dependency chains.

Cross-workspace dependencies do not replace the dependency graph inside a single root module.

## 11. Migrating state from local to HCP Terraform/TFE

Moving state is a critical operation because state contains resource mappings and sensitive data. Before migrating, verify the exact target workspace and ensure no other pipeline or operator is applying.

Recommended procedure:

1. Select the target organization, project, and workspace.
2. Verify the target workspace does not already contain another stack's state.
3. Pause pipelines and Terraform operations on the source state.
4. Back up the current state in a secure location.
5. Add the appropriate `cloud` or remote backend configuration.
6. Run `terraform init -migrate-state` following CLI prompts.
7. Carefully inspect the migration confirmation and selected workspace.
8. Verify the new state has the right resource addresses and lineage.
9. Run `plan` to confirm Terraform does not propose unexpected recreations or deletions.
10. Re-enable pipelines only after the migration is verified.

Never use a workspace already holding another stack's state as a migration target. Do not delete the source state file or backup immediately after migrating; retain them per recovery and retention policies.

### 11.1. Changing execution mode after migration

Once state is in HCP Terraform/TFE, execution mode can be switched as needed without necessarily moving state again. Still, verify:

- Provider credentials are available in the new execution environment.
- Network paths reach cloud APIs and private endpoints.
- Provider/module versions and the lock file.
- Environment variables and Terraform variables.
- Agent pool or runner capacity.
- Backend permissions and apply rights.
- Pending or active runs.

Run a verification plan after changing execution mode and review output before applying.

## 12. Choosing HCP Terraform or Terraform Enterprise

The decision depends on operational, networking, compliance, and platform-administration capabilities.

| Criterion | HCP Terraform | Terraform Enterprise |
|---|---|---|
| Deployment model | SaaS operated by HashiCorp | Self-managed |
| Control plane operations | Vendor manages most of the platform | Organization manages deployment and upgrades |
| Private network connectivity | Can use agents or supported integrations | Can place platform and execution inside private networks |
| Backup/availability | Per service and plan | Organization designs and operates per architecture |
| Environment control | Per service capabilities and configuration | Deeper control over deployment infrastructure |
| Operational responsibility | Administer org/workspaces/policies | Adds application, database, storage, backup, and capacity duties |

Do not choose TFE solely because you need agents; HCP Terraform also supports agent execution according to service capabilities. Conversely, data residency, network isolation, or self-managed operational requirements may make TFE a better fit. Verify features and terms for the current version/tier.

## 13. Operations, monitoring, and troubleshooting

A centralized Terraform management platform still needs clear operational procedures.

Monitor:

- Which workspaces have runs queued, planning, policy checking, awaiting approval, or applying.
- Which runs failed due to credentials, providers, quotas, networking, or state locks.
- Latest state version and the run that created it.
- Whether agent pools have sufficient capacity and healthy agents.
- Whether workspaces point to the right VCS branch, directory, and execution mode.
- Whether variable sets or credentials have expired or changed.
- Whether state and workspace access permissions belong to the right teams.
- Whether API tokens and dynamic credentials are rotated/revoked on schedule.

### 13.1. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| CLI cannot find workspace | Wrong organization, workspace name, or tag mapping | Check `cloud`/backend block and workspace |
| Cannot initialize HCP Terraform | Missing or expired CLI credential | Re-authenticate using an approved mechanism |
| Run queued for a long time | Another run active or queue blocked | Inspect active runs and apply permissions |
| Remote worker cannot reach API | Network endpoint, egress, or provider endpoint blocked | Inspect networking and execution environment credentials |
| Agent does not receive runs | Agent offline, wrong token, or pool not linked to workspace | Check agent health, token, and pool assignment |
| Local execution uses wrong state | CLI selected wrong workspace or cloud configuration | Verify current workspace before plan/apply |
| Apply fails to write state | Backend permission or interrupted run | Inspect run logs, state version, and backend health |
| Consumer cannot read remote state | Workspace state sharing not enabled or lacks permissions | Check state sharing and IAM/RBAC |
| Remote state data source exposes too much data | Consumer granted read access to full state snapshot | Reduce permissions; use a narrower output channel |
| Plan changes while awaiting approval | State or remote infrastructure changed | Create a new plan and re-review |
| Migration proposes recreating resources | Wrong workspace/state selected or mismatched mapping | Stop apply; inspect backups, lineage, and resource addresses |
| Agent host retains temporary data | Insufficient cleanup or isolation | Review filesystem, logs, caches, and cleanup procedures |

### 13.2. Incident response when state mismatch is suspected

If a workspace displays wrong resources or an abnormal plan:

1. Stop applies and prevent new pipelines from running against the workspace.
2. Confirm organization, project, workspace, and execution mode.
3. Inspect the most recent run and corresponding state version.
4. Confirm backend mapping and root module configuration.
5. Check resource addresses and provider account/project.
6. Download state only if the investigator is authorized and store it in a secure location.
7. Identify root cause before using state push, force unlock, or re-migrating.
8. Generate a fresh plan after state and configuration are confirmed.

Never use manual state writes just to make a plan diff disappear. Every state repair requires backups, a reviewer, and an audit record.

## 14. Process for designing state and execution models

You can proceed in this order:

1. **Decompose stacks:** identify which resources have distinct lifecycles and owners.
2. **Choose workspace boundaries:** one state per stack/environment with a clear lifecycle.
3. **Choose state location:** HCP Terraform/TFE remote workspace or another supported backend.
4. **Design permissions:** team/project/workspace RBAC, state access, and token scopes.
5. **Select execution mode:** remote, local, or agent based on networking, toolchain, and operations.
6. **Provision credentials:** use dynamic credentials or short-lived tokens per workspace/run.
7. **Configure workflow:** VCS-driven or CLI-driven; define speculative plans, approvals, and applies.
8. **Design state sharing:** publish only needed outputs and control consumer permissions.
9. **Migrate with backup:** move local state to the right workspace and verify the plan.
10. **Set up monitoring:** run queues, state versions, agent health, tokens, and auditing.
11. **Practice recovery:** handle stale plans, abnormal state versions, offline agents, and expired credentials.
12. **Review periodically:** workspace ownership, RBAC, execution mode, state retention, and dependencies.

## Checklist

- [ ] Distinguished state location from execution location.
- [ ] Determined whether HCP Terraform or Terraform Enterprise fits operational needs.
- [ ] Workspaces split by stack, lifecycle, and environment.
- [ ] Verified organization, project, workspace, and repository mappings.
- [ ] Used `cloud` block or remote backend per configuration and version.
- [ ] Did not declare both `cloud` block and `backend` block simultaneously.
- [ ] State stored centrally with locking and state version history.
- [ ] State read access restricted and state treated as sensitive data.
- [ ] Remote/local/agent execution mode selected according to network and toolchain.
- [ ] Agent pool isolated, patched, and monitored if used.
- [ ] Provider credentials short-lived and bound to the right workspace/run.
- [ ] VCS/CLI workflow has clear review, approval, and apply rules.
- [ ] Saved plans and run metadata protected.
- [ ] Remote state sharing granted only to consumers that truly need it.
- [ ] Migration backed up, concurrent applies halted, and post-migration plan verified.
- [ ] Procedures in place for stale plans, run queue, agent failures, and state recovery.
- [ ] RBAC, API tokens, and variable sets reviewed periodically.
- [ ] Never apply before workspace, state, and provider account are verified.

## References

- [HCP Terraform: Workspaces](https://developer.hashicorp.com/terraform/cloud-docs/workspaces)
- [HCP Terraform: Remote Operations](https://developer.hashicorp.com/terraform/cloud-docs/run/remote-operations)
- [Terraform: The cloud Block](https://developer.hashicorp.com/terraform/language/terraform)
- [Terraform: Remote Backend](https://developer.hashicorp.com/terraform/language/backend/remote)
- [Terraform: State](https://developer.hashicorp.com/terraform/language/state)
- [Terraform: State Locking](https://developer.hashicorp.com/terraform/language/state/locking)
- [HCP Terraform: Agents](https://developer.hashicorp.com/terraform/cloud-docs/agents)
- [HCP Terraform: VCS-driven Workflow](https://developer.hashicorp.com/terraform/cloud-docs/run/ui)
- [HCP Terraform: Variable Sets](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables)
- [Terraform Enterprise](https://developer.hashicorp.com/terraform/enterprise)
