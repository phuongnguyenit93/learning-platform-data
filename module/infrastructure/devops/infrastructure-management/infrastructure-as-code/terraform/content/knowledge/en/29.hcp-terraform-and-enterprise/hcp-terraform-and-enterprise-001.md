# Distinguishing Terraform CLI, HCP Terraform, and Terraform Enterprise

**Chapter: HCP Terraform and Enterprise**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. When deploying Terraform across a team or organization, it is important to distinguish the tool that runs Terraform from the collaborative orchestration platform. Terraform CLI, HCP Terraform, and Terraform Enterprise are closely related, yet they address different layers of needs.

Terraform CLI is the command-line tool for initializing configurations, resolving providers/modules, creating plans, applying changes, managing state, and performing related operations. HCP Terraform is a SaaS service that provides a collaborative work environment, workspace/state management, run orchestration, and governance capabilities. Terraform Enterprise is the self-managed edition for organizations that need to deploy the Terraform collaboration platform within infrastructure they control.

These three components should not be viewed as three directly interchangeable versions of Terraform. The CLI is the tool and operational interface; HCP Terraform and Terraform Enterprise provide the platform for managing Terraform workflows at team and organization scale. This lesson compares the scope, execution modes, workspaces, state, security, governance, and selection criteria for each option.

## 1. The three components sit at different layers

You can visualize the architecture in three layers:

~~~text
Operators / CI-CD / VCS
            |
            v
       Terraform CLI
            |
            | local execution or send run request
            v
   HCP Terraform or Terraform Enterprise
            |
            | workspace, state, policy, run orchestration
            v
      Terraform providers
            |
            v
  Cloud APIs / infrastructure platforms
~~~

Terraform CLI can run standalone on a developer's machine or CI runner and use a suitable backend to store state. When connected to HCP Terraform or Terraform Enterprise, the CLI remains the familiar interface for initializing, planning, applying, and operating configurations; the platform manages workspaces and can execute runs in a remote environment.

HCP Terraform and Terraform Enterprise do not eliminate the role of providers. Providers are still the components that communicate with the APIs of AWS, Azure, Google Cloud, Kubernetes, or other services. The collaboration platform orchestrates runs, state, and access control around that workflow.

## 2. What is Terraform CLI?

Terraform CLI is the command-line program that operators use to work with Terraform configurations. Common commands include:

~~~bash
terraform init
terraform fmt
terraform validate
terraform plan
terraform apply
terraform destroy
terraform state list
terraform import
terraform test
~~~

The CLI is responsible for reading HCL configurations, downloading required providers/modules, building the dependency graph, generating an execution plan, and coordinating operations with providers. The CLI also provides commands for managing state, local workspaces, and testing.

In the local execution model, the CLI runs on the user's machine or a CI runner. The backend determines where state is stored and how state locking works. With a local backend, state typically resides in the working directory; with a remote backend, state is stored in an external service such as object storage or a Terraform-supporting platform.

Terraform CLI can be used without HCP Terraform or Terraform Enterprise. However, when using only the CLI and a basic backend, the team must build many surrounding processes themselves, such as access control, plan review, run coordination, auditing, artifact storage, and credential management.

## 3. Local execution workflow with Terraform CLI

In local execution, operators work directly on a machine or runner:

1. Check out the repository containing HCL.
2. Select the right Terraform version and provider lock file.
3. Initialize the configuration with init.
4. Provide variables and credentials.
5. Run plan and review changes.
6. Apply the approved plan.
7. Verify state and resources after deployment.

~~~bash
terraform init
terraform plan -out=production.tfplan
terraform show production.tfplan
terraform apply production.tfplan
~~~

The example above illustrates the workflow of saving a plan and then applying the exact reviewed artifact. A plan file can contain sensitive data, so access permissions, retention time, and file transfer locations must be restricted.

In this model, the organization must ensure on its own that:

- The person running commands uses the right account, subscription, project, and region.
- State is stored securely and has an appropriate locking mechanism.
- Two pipelines do not unintentionally write to the same state concurrently.
- The plan is reviewed before apply.
- Credentials are not written to the repository, logs, or artifacts.
- An audit trail exists for critical changes.

The CLI provides the technical mechanism to perform the operations; organizational processes must be built on top using CI/CD, backends, IAM/RBAC, and governance tools.

## 4. What is HCP Terraform?

**HCP Terraform** is HashiCorp's SaaS service, formerly known as Terraform Cloud. The service provides a collaborative platform for multiple people and pipelines to jointly manage Terraform workspaces, state, and runs.

Instead of each developer managing state and coordinating the plan/apply workflow individually, an organization can use HCP Terraform to:

- Store and manage state centrally by workspace.
- Orchestrate runs from VCS, CLI, or API.
- Execute plan/apply according to the configured execution mode.
- Manage variables, environment variables, and credentials per workspace.
- Control access by organization, team, and workspace.
- Review, approve, and monitor runs.
- Share modules via a private registry.
- Enforce policies and check steps based on the service plan's capabilities.
- Track run history and state versions.

HCP Terraform is operated by the vendor as a service. The organization manages configurations, workspaces, permissions, repositories, and usage workflows; the vendor is responsible for operating the SaaS platform according to the service agreement and subscription plan.

HCP Terraform still uses the Terraform CLI engine and providers to plan and execute configurations. The difference lies in where orchestration happens, where runs execute, where state is managed, and the surrounding collaboration capabilities.

## 5. What is Terraform Enterprise?

**Terraform Enterprise** is the self-managed edition of the Terraform collaboration platform for organizations that need to deploy it in an environment they manage themselves. The organization can operate the platform within infrastructure controlled according to internal networking, security, governance, and architectural requirements.

Terraform Enterprise provides Terraform collaboration and orchestration capabilities similar to the feature set of HCP Terraform, with the exact scope depending on the version, license, and deployment configuration.

Organizations choosing Terraform Enterprise typically need to:

- Control where the platform and operational data are deployed.
- Connect to private networks, internal systems, or services accessible only from the organization's environment.
- Integrate with internal identity systems, certificates, logging, and operations.
- Proactively manage upgrade schedules and platform change processes.
- Meet architectural, governance, or compliance requirements that mandate a self-managed model.

In return, the organization takes responsibility for operating the platform: capacity, availability, backup, disaster recovery, certificates, DNS, network connectivity, upgrades, monitoring, and incident handling. Self-managed does not mean maintenance-free; it shifts platform operational responsibility onto the organization.

## 6. Overview comparison table

| Criterion | Terraform CLI | HCP Terraform | Terraform Enterprise |
|---|---|---|---|
| Primary role | Command-line tool | Collaborative SaaS platform | Self-managed collaboration platform |
| Where it runs | Developer machine or CI runner | Service operated by HashiCorp | Infrastructure operated by the organization |
| Plan/apply execution | Usually local; can connect to a remote platform | Local, remote, or agent depending on configuration | Local, remote, or agent depending on version/configuration |
| State management | Configured backend | Centralized workspace state | Workspace state within the Enterprise deployment |
| Team collaboration | Requires assembling additional tools/processes | Built-in collaboration features | Collaboration features integrated in a self-managed environment |
| Run queue and review | Designed by the organization | Includes run workflow and review mechanisms | Includes run workflow and review mechanisms |
| Access governance | IAM/backend/CI and external processes | Organization, team, workspace, and service-plan features | Integrates with identity systems and permissions per deployment |
| Private networking | Depends on the machine/runner executing commands | Can use agents to access private networks | Can be deployed inside internal networks and use agents as supported |
| Platform operations | Manage CLI/backend/runners | Vendor operates the SaaS | Organization operates the platform |
| Best suited for | Developers, simple pipelines, or environments needing direct CLI | Teams wanting a centrally managed service | Organizations requiring self-managed control |

Specific features of HCP Terraform and Terraform Enterprise vary by version, service plan, and configuration. When designing for real deployments, verify current product documentation and contracts rather than assuming every feature is included in every tier.

## 7. Workspaces in Terraform CLI and HCP Terraform are different

A common misconception is treating CLI workspaces and HCP Terraform workspaces as the same concept.

### 7.1. CLI workspace

A CLI workspace is a mechanism for managing multiple state instances for the same working directory and configuration. Users can create, list, and switch workspaces:

~~~bash
terraform workspace list
terraform workspace new staging
terraform workspace select production
terraform workspace show
~~~

Each CLI workspace has its own state according to the backend's rules. A CLI workspace does not itself provide team permissions, a run queue, VCS integration, or governance.

### 7.2. HCP Terraform workspace

An HCP Terraform workspace is the unit for managing configuration and the run workflow within an organization. A workspace is typically associated with:

- A root configuration or repository working directory.
- State and state history.
- Terraform version and provider execution context.
- Input variables and environment variables.
- Execution mode and agent pool if used.
- VCS/API/CLI workflow.
- Access permissions and run history.
- Policies, run tasks, or governance steps depending on configuration.

Therefore, an HCP Terraform workspace is broader than a CLI workspace. It is an operational and collaboration boundary, not merely a state name.

## 8. Connecting Terraform CLI to HCP Terraform or Enterprise

Terraform CLI can connect to the platform using the `cloud` configuration inside the `terraform` block.

HCP Terraform example:

~~~hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

With Terraform Enterprise, you can specify the hostname of the self-managed instance:

~~~hcl
terraform {
  cloud {
    hostname     = "tfe.example.internal"
    organization = "platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

The organization and workspace names in the examples are illustrative only. In actual runs, the hostname, organization, and workspace must match the organization's configuration.

After configuring, the CLI can initialize the connection and execute familiar commands. Runs are processed according to the workspace's execution mode. If the workspace uses remote execution, plan/apply runs in the platform's environment instead of directly on the developer's machine.

The `cloud` block is the way to configure the HCP Terraform/Terraform Enterprise connection. Do not declare both a `cloud` block and a `backend` block in the same root configuration as two independent backend mechanisms.

## 9. Common execution modes

HCP Terraform and Terraform Enterprise support different ways of organizing where runs execute, depending on the product and configuration.

### 9.1. Local execution

Terraform CLI runs plan/apply on the developer's machine or CI runner. The platform can manage state and workspace, while the Terraform process runs in the local environment.

This fits when the runner needs to use tools, networks, or credentials already controlled at the execution site. The organization still needs to manage runners and protect the local environment.

### 9.2. Remote execution

The platform receives the run request and executes plan/apply in an execution environment managed by the service. Results, logs, and run status are displayed in the workspace.

Remote execution standardizes the Terraform version, provider cache, variables, and runtime environment according to workspace settings. Developers can trigger runs via CLI or VCS without needing the entire provider environment installed on their personal machines.

### 9.3. Agent-based execution

Agents allow runs to be orchestrated by the platform while executing inside a private environment with access to internal networks. An agent typically makes an outbound connection to the platform, picks up work, and executes within a network boundary prepared by the organization.

Agents fit when providers need to access private APIs, private endpoints, on-premises systems, or services not exposed to the public internet.

An agent does not grant access permissions on its own. The agent environment still needs appropriate network routes, DNS, credentials, provider permissions, patching, and monitoring.

## 10. VCS-driven workflow and CLI/API-driven workflows

HCP Terraform and Terraform Enterprise can organize runs in several ways.

**VCS-driven workflow** links a workspace to a repository. A pull request change can trigger a speculative plan for review. When the change is merged, the platform can trigger a confirmed run according to workspace settings and the approval process.

**CLI-driven workflow** starts from Terraform CLI commands. The CLI sends a request to the workspace, and the platform executes the run according to the selected execution mode.

**API-driven workflow** allows CI/CD systems or internal tooling to create, read, and orchestrate runs via the API.

A typical VCS-driven flow:

~~~text
Developer creates branch
        |
        v
Pull request / merge request
        |
        v
Speculative plan
        |
        v
Review diff and policy result
        |
        v
Merge approved change
        |
        v
Confirmed run
        |
        v
Approval (if required)
        |
        v
Apply and write state
~~~

This workflow ties infrastructure changes to commits, reviews, and run history. However, the organization still needs to design branch protection, reviewers, apply permissions, and rules for handling emergency changes.

## 11. Centralized state management

State is sensitive data and the source of truth Terraform uses to map resource addresses to real resources. HCP Terraform and Terraform Enterprise provide per-workspace state management, including version history and platform-controlled access.

Benefits of centralized state management:

- Team members do not have to exchange state files manually.
- State is tied to the corresponding workspace and runs.
- State version history is available for inspection or recovery according to process.
- Access permissions can be controlled through team/workspace permissions.
- The run queue and locking help coordinate state write operations.

State can still contain passwords, tokens, connection strings, or sensitive attributes. Do not grant state read permissions more broadly than necessary. Protect saved plans, logs, variables, and backups with the same security mindset.

If using the CLI with a standalone remote backend, the team must verify that the backend supports the desired locking, versioning, encryption, auditing, and access controls. Do not assume every backend provides the same level of capability.

## 12. Run queue and change coordination

Multiple people or pipelines may want to modify the same workspace at once. If two applies run concurrently against the same state, they can conflict or produce unpredictable results.

The collaboration platform can coordinate runs per workspace and apply queuing, canceling older runs, or rejecting runs depending on status. Details depend on the workflow and configuration.

The run queue addresses coordinating Terraform runs on a workspace. It does not lock out direct changes via cloud APIs. An administrator can still modify resources outside Terraform if IAM permits.

To reduce conflicts:

- Each workspace should have clear ownership.
- Limit multiple pipelines from applying to the same state.
- Distinguish speculative plans from apply runs.
- Use concurrency controls for external CI/CD workflows.
- Have procedures for emergency changes and drift reconciliation.

## 13. Managing variables and credentials

HCP Terraform and Terraform Enterprise allow managing input variables and environment variables per workspace or appropriate scope. This helps reduce passing sensitive values on the command line or committing variable files into repositories.

Key principles:

- Do not commit access keys, passwords, or tokens to the repository.
- Mark sensitive variables according to platform capabilities, while still treating state and logs as data that may contain secrets.
- Use workload identity or short-lived credentials when supported by the provider.
- Separate backend/platform identity from provider identity if permissions need to be scoped separately.
- Restrict who can read or modify workspace variables.
- Rotate credentials and revoke access when team members or pipelines change.

The local CLI can also use environment variables, credential helpers, or workload identity. Moving to a collaboration platform does not automatically make credentials safe if a workspace is granted overly broad permissions or secrets are printed to logs.

## 14. Teams, RBAC, and access permissions

When multiple teams use Terraform together, permissions must be assigned by responsibility.

Example roles:

| Role | Typical responsibilities |
|---|---|
| Workspace owner/admin | Manage workspace configuration, permissions, and variables |
| Developer | Author HCL changes and propose runs |
| Reviewer | Evaluate plans, policies, and risks |
| Operator | Apply approved changes |
| Platform administrator | Administer the organization or platform |
| Auditor | View history and evidence according to granted permissions |

Actual role names and permissions depend on the product, version, and service plan. Design for least privilege, separate proposers from approvers when risk demands it, and review permissions periodically.

Plain CLI does not have a built-in team/RBAC system across repositories and backends in general. Organizations must combine permissions across the Git provider, CI/CD, cloud IAM, and backend. HCP Terraform and Enterprise provide a more centralized governance layer, though it still must be configured properly.

## 15. Policy as code and governance

Policy as code helps enforce organizational rules before infrastructure is deployed. For example:

- Production cannot create public resources outside an allowlist.
- Databases must have encryption and backups enabled.
- Resources must have owner and environment tags.
- IAM policies cannot grant wildcard actions/resources outside approved exceptions.
- Regions must belong to the organization's approved list.
- Resource sizes or types must stay within cost limits.

HCP Terraform and Terraform Enterprise include policy/governance capabilities such as policy sets and policy engine integrations depending on product, tier, and version. Organizations can use Sentinel or OPA integration options based on current capabilities.

Policy checks can be configured at warning or enforcement levels depending on the mechanism. Make sure to understand which policies block runs, which only warn, and who has override permissions.

If using CLI alone, you can integrate OPA/Conftest, Checkov, TFLint, or other scanners in CI/CD. What matters is that policies run consistently and results are tied to the right commit/plan.

## 16. Private module registry and configuration reuse

A module registry helps teams share versioned modules with clear documentation. HCP Terraform and Terraform Enterprise can provide a private registry for organizations to publish internal modules.

Benefits:

- Consumers discover and invoke modules by clear source/version.
- Platform teams manage shared modules.
- Releases, documentation, and examples can be attached to modules.
- Reduces HCL duplication across repositories.
- Makes managing contract changes via versions easier.

A private registry does not replace module review. Before using a module in production, inspect its input/output contract, provider requirements, state implications, changelog, and compatibility.

With plain CLI, modules can be fetched from public registries, Git repositories, or other supported sources. Teams must organize access control, versioning, and internal module release workflows themselves if not using a centrally managed registry.

## 17. Run tasks, cost estimation, and additional control steps

The collaboration platform can support integrating external checks into the run lifecycle. Run tasks can call external systems to evaluate a plan or perform checks according to the configured workflow.

Common use cases:

- Security scanning.
- Internal policy checks.
- Compliance assessment.
- Ticket or change record verification.
- Cost estimation.
- Configuration verification against platform engineering standards.

Availability of cost estimation and run tasks depends on tier, version, and integrations. Do not assume every run automatically includes every type of check.

If using plain CLI, these steps can be wired into a CI pipeline. Whether placed in the platform or CI, check results must be bound to the exact plan artifact, commit, and workspace.

## 18. Private networks and agents

Some providers need to reach APIs accessible only from internal networks, such as a private Kubernetes API, private cloud endpoints, or on-premises systems.

With HCP Terraform SaaS, an agent can run inside a network controlled by the organization and receive runs from the service. This keeps internal API connections within the organization's network boundary while workspace/run orchestration still happens through the SaaS platform.

With self-managed Terraform Enterprise, the organization can deploy the platform inside its internal network or a managed cloud environment. Placement must satisfy connectivity requirements from the platform or agents to provider APIs, registries, VCS, and supporting services.

With local CLI, the developer or CI runner must have a direct network route to the required APIs. This can be simple in small environments, but hard to standardize across many teams using different machines and runners.

Whichever approach you choose, verify DNS, proxies, firewalls, certificates, egress rules, and provider permissions. An agent or self-hosted platform does not automatically solve every connectivity issue.

## 19. Security and auditing

An organization-scale Terraform platform needs to protect multiple types of data:

- State and state versions.
- Saved plans and plan JSON.
- Workspace variables and environment variables.
- API tokens and credentials.
- Run logs and audit records.
- Module sources and provider packages.
- VCS connections and webhook secrets.

Recommended controls:

1. SSO and MFA according to identity policy.
2. Team/workspace permissions following least privilege.
3. Appropriately scoped and time-bounded tokens.
4. Workload identity or short-lived credentials where available.
5. Audit logs for permission, variable, and run changes.
6. Protecting state/plans/logs as sensitive data.
7. Token revocation and offboarding procedures.
8. Periodic access reviews.

HCP Terraform provides a service managed under the SaaS model; Terraform Enterprise places additional platform operation and protection responsibilities on the organization. Both require proper identity, permission, and network configuration.

## 20. Availability, backup, and recovery

When using Terraform CLI with a self-managed backend, the organization is responsible for checking backend backup, versioning, encryption, locking, and disaster recovery.

HCP Terraform manages state and history as part of the service. Organizations still need to understand how to access state versions, restore permissions, and workspace recovery procedures based on product capabilities.

Self-managed Terraform Enterprise requires a platform operations plan, including:

- Backing up platform data and configuration.
- Testing restores periodically.
- Monitoring health and capacity.
- Planning upgrades.
- Managing certificates, DNS, and secrets.
- Disaster recovery planning.
- Procedures for handling storage, database, or agent failures.

Do not confuse Terraform state backups with application data backups. State helps Terraform track resources; it does not contain a full copy of data inside databases, object storage, or volumes.

## 21. Choosing an option based on organizational needs

### Use standalone Terraform CLI when:

- A single developer or small team needs to run simple configurations.
- The CI/CD workflow already has solid controls for plan, approval, and apply.
- The backend/state service is properly managed.
- The organization accepts building most collaboration and governance themselves.
- A centralized run management platform is not needed.

### Use HCP Terraform when:

- Multiple teams need one place to manage workspaces and state.
- You want run workflows tied to VCS, CLI, or API.
- You need centralized review, approval, run queue, and history.
- You want to reduce the operational burden of a self-managed platform.
- You can use SaaS and meet the organization's network, security, and data requirements.

### Use Terraform Enterprise when:

- There is a requirement to deploy a self-managed platform.
- You need control over where the platform is operated and how it connects to networks.
- You have internal systems or architectural requirements difficult to meet with SaaS.
- The organization has an operations team to manage availability, backups, upgrades, and security.
- Governance or compliance requirements mandate a dedicated deployment model.

Do not select a product based solely on workspace count. Evaluate team size, governance level, networking, identity, data handling, platform operations, and total cost of ownership as a whole.

## 22. Questions to clarify before choosing

| Question group | Aspects to evaluate |
|---|---|
| Scale | How many teams, workspaces, runs, and provider configurations are there? |
| Workflow | Will you use VCS-driven, CLI-driven, or API-driven? |
| Execution | Do runs need to execute locally, remotely, or inside a private network via agents? |
| State | Who can read state, who can restore it, and how long are state versions retained? |
| Identity | Are SSO, SCIM, workload identity, and credential rotation needed? |
| Governance | What level of policy enforcement, approval, cost checks, and auditing is required? |
| Network | Do provider APIs use private endpoints or require on-prem connectivity? |
| Operations | Who is responsible for upgrades, backups, monitoring, and disaster recovery? |
| Compliance | Are there data residency or self-managed environment control requirements? |
| Cost | What is the total cost of licensing, operations, runners, agents, and support? |

These questions help avoid choosing an overly complex platform for small needs or picking a SaaS model when organizational requirements demand self-managed control.

## 23. Roadmap for migrating from standalone CLI to a collaboration platform

Once a team has root modules running via CLI, they can migrate incrementally to HCP Terraform or Terraform Enterprise.

A reference roadmap:

1. Inventory repositories, root modules, backends, workspaces, and provider versions.
2. Identify owners for each state and resource.
3. Standardize Terraform CLI versions, lock files, and input variables.
4. Create the corresponding organization/projects and workspaces.
5. Design team permissions, variables, execution modes, and credentials.
6. Define the VCS-driven, CLI-driven, or API-driven workflow.
7. Test state migration on a non-critical workspace.
8. Use the Terraform-supported backend migration workflow and review all prompts/results.
9. Run `plan` to confirm state and configuration still converge.
10. Transition pipelines and approval workflows.
11. Monitor initial runs, audits, and state history.
12. Roll out team by team after the process stabilizes.

When switching backends, Terraform CLI supports state migration via `init` with the appropriate options. Never run a migration directly on production without backups, clear ownership, a change window, and a recovery plan.

Do not combine multiple independent states into one workspace just to reduce workspace count. Keep state boundaries aligned with ownership, lifecycle, and trust boundaries.

## 24. Example HCP Terraform configuration for a workspace

The following example illustrates a root module configuration connecting to an HCP Terraform workspace:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-staging"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"

  tags = {
    Name        = "network-staging"
    Environment = "staging"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

In this configuration, the `cloud` block links the root module to the organization and workspace. The AWS provider is still used to call the AWS API. When the workspace is configured for remote execution, CLI commands can trigger runs on the platform and the provider executes in the selected run environment.

This example only illustrates how to connect. In a real environment, configure variables, credentials, workspace permissions, provider identity, and execution mode according to organizational policy. Do not put tokens or secrets directly into HCL.

## 25. Common misconceptions

| Misconception | Reality | Correct perspective |
|---|---|---|
| HCP Terraform replaces Terraform CLI | CLI remains the tool for working with configurations and runs | CLI can connect to the platform |
| Terraform Enterprise is a provider | It is a self-managed collaboration platform | Providers still communicate with target APIs |
| CLI workspace is the same as HCP workspace | CLI workspaces mainly separate state in a working directory | HCP workspaces also manage runs, variables, and permissions |
| Remote execution means no provider is needed | Providers still perform API operations | The platform provides the execution environment |
| Agents grant access to private networks automatically | Agents are only a runtime inside an already configured network | Routes, DNS, credentials, and IAM are still required |
| HCP Terraform automatically makes every change safe | Permissions, policies, and approvals must be configured | The platform supports governance; it does not replace process design |
| Enterprise does not need an operations team | Self-managed requires upgrades, backups, and monitoring | Operational responsibility belongs to the organization |
| State contains no secrets because sensitive is marked | Sensitive mainly controls display | Still protect state, plans, and logs |
| Run queue prevents all cloud changes | Run queue coordinates runs within the workspace | IAM and auditing control out-of-band changes |
| All features are identical across every tier | Features vary by plan and version | Verify current documentation/contracts |

## 26. Terraform platform evaluation checklist

- [ ] Distinguished CLI tool needs from collaboration platform needs.
- [ ] Identified execution mode for each group of workspaces.
- [ ] Distinguished CLI workspaces from HCP/Enterprise workspaces.
- [ ] State has clear ownership, read permissions, and a restore procedure.
- [ ] Terraform version and provider versions are pinned.
- [ ] VCS, CLI, or API workflow has appropriate review and approval.
- [ ] Run queue/concurrency is configured per state identity.
- [ ] Team permissions follow least privilege.
- [ ] Credentials are securely managed and rotated.
- [ ] Private networking and agent requirements have been evaluated.
- [ ] Policies, security scans, and cost checks have clear scope.
- [ ] Saved plans, state, and run logs are protected.
- [ ] Audit trail and emergency change process are in place.
- [ ] If using Enterprise, operational owner, backup, upgrade, and disaster recovery are established.
- [ ] Features verified against product, version, and service plan.

## 27. Conclusion

Terraform CLI is the tool for executing and managing Terraform configurations. HCP Terraform is the SaaS platform that helps organizations centrally manage workspaces, state, runs, and collaboration. Terraform Enterprise provides a self-managed model for organizations needing to run the platform in infrastructure they control.

The CLI can work standalone or connect to HCP Terraform/Enterprise. When using a collaboration platform, the workspace becomes the unit for managing runs, state, variables, and permissions; execution can run locally, remotely, or via agents depending on configuration. Capabilities such as VCS workflows, policies, private registries, run tasks, and cost estimation help standardize workflows, but support scope must be checked against the tier and version.

Choose based on collaboration needs, governance, networking, identity, data handling, and operational responsibility. Whether using CLI, HCP Terraform, or Terraform Enterprise, the core principles remain secure state, least-privilege permissions, reviewed plans, controlled applies, and clear ownership for each piece of infrastructure.
