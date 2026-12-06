# Separating Accounts, Projects, Network Zones, and Access Permissions

An organization typically maintains multiple environments for the same system: development (dev), testing (staging or test), pre-production, and production. Each environment has a different purpose, data, criticality level, and user group. If environments share accounts, networks, state, and access permissions without clear boundaries, an experimental action can impact production; a leaked credential can open a path to multiple systems; or test data can be accessed from inappropriate workloads.

**Environment isolation** is the practice of designing boundaries to limit where a change can take effect, who is allowed to make changes, and what data can cross between environments. With Infrastructure as Code (IaC), these boundaries must be reflected consistently across account or project structure, networking, identity, state, secrets, pipelines, and deployment configurations.

There is no single separation model that fits every organization. The level of isolation should match the risk level, compliance requirements, operational scale, and management cost. The goal is to ensure that a mistake or compromised credential in a less critical environment cannot easily spread to a more critical one.

## Why Isolate Environments?

### Limiting blast radius

Development teams often need to create and delete resources quickly to experiment. Production requires stability, reviewed changes, and more restricted permissions. If two environments share an account and broad administrative roles, applying to the wrong workspace or passing an incorrect input variable can modify resources serving real users.

Separating accounts, projects, or subscriptions creates a clearer administrative boundary. When a dev role only has permissions in the dev account, an error in a dev pipeline is less likely to directly affect production resources. This boundary does not replace controls at other layers, but it reduces the blast radius when one layer is misconfigured.

### Protecting data and secrets

Production data may contain customer information, transactions, or sensitive operational data. This data should not be automatically copied to dev or staging environments. Separate accounts, networks, and permissions help control who can read data, where data is stored, and how services access secrets.

When representative data is needed for testing, use synthetic data or data anonymized according to policy. If a copy of real data must be used, enforce an approval process, restrict access, encrypt it, set retention limits, and ensure secure deletion.

### Controlling costs and accountability

Separate accounts or projects help allocate costs by environment, team, and workload. Teams can set different budgets, quotas, alerts, and cleanup policies. For example, dev can automatically stop machines outside working hours or delete temporary test environments; production needs redundancy and long-term storage mechanisms.

### Meeting security and compliance requirements

Some systems must restrict data storage locations, administrative access, network flows, or Internet reachability. Environment isolation helps apply policies suited to the sensitivity level and demonstrate control scope during audits.

## Isolation Layers That Must Work Together

Effective environment isolation is more than giving resources different names. Multiple layers should be considered together:

| Layer | Boundary to Establish | Example |
| --- | --- | --- |
| Account and governance | Resource scope, policies, and budgets | Separate cloud accounts for dev, staging, prod |
| Project or subscription | Workload ownership and authorization unit | Separate project per application or service group |
| Network | Address space, routing, and access flows | Separate VPC/VNet, subnets, firewalls, and security groups |
| Identity and permissions | Who or which workload can read, modify, and deploy | Staging apply role distinct from production apply role |
| IaC state | Who can read or update managed state | Separate backend and state locks per environment |
| Secrets and data | Storage location, read permissions, lifecycle, and sharing | Separate secret store, anonymized test data |
| Pipeline | Who can trigger, approve, and apply changes | Production requires approval and protected pipelines |
| Observability and audit | Where logs are written and how actions are traced | Centralized logs with read permissions scoped by responsibility |

If you only separate networks while sharing a role with administrative access across all accounts, the boundary remains weak. If you separate accounts while sharing state with broad read permissions, data and configuration details can still be exposed. Evaluate the actual paths of permissions and data across all layers.

## Choosing Account, Project, or Subscription Boundaries

### Separate account per environment

This is usually a strong boundary in cloud platforms that follow an account model. Each environment has its own account, roles, network, quotas, and policies.

```text
Cloud organization
├── Dev account
│   ├── Dev deployment role
│   ├── Dev network
│   └── Dev state
├── Staging account
│   ├── Staging deployment role
│   ├── Staging network
│   └── Staging state
└── Production account
    ├── Production plan role
    ├── Production apply role
    ├── Production network
    └── Production state
```

This model limits permissions and impact per account. In return, the organization must manage multiple accounts, federated networking, logging, quotas, identities, and bootstrap workflows. Shared services such as DNS, artifact registries, or audit systems require clearly designed access paths.

### Separate project or subscription

On other platforms, a project or subscription may be the primary isolation unit. They can have separate IAM, quotas, networks, and billing. For example, one Google Cloud project for staging and another for production; or Azure subscriptions managed under the same tenant with different policies and role assignments.

Do not assume a project or subscription is always strictly equivalent to an account on another provider. Check IAM inheritance scopes, organization policies, shared networks, global services, and how resources are shared.

### Multiple environments in one account or project

For small systems or low-cost development environments, multiple environments can be placed in the same account/project and separated via resource groups, namespaces, VPCs/VNets, subnets, tags/labels, and scoped roles. This reduces administrative overhead, though the boundary is typically weaker than separate accounts.

When sharing an account, enforce naming conventions and mandatory tags, scope permissions narrowly, avoid roles that can modify all environments, and carefully inspect resources with global scope. Do not share a single broad credential simply because environments reside in the same account.

### Organize by environment or by workload?

An organization may choose to split by environment, by workload, or combine both. For example, a production account can be further divided into projects by business unit; or each workload can have its own account containing its environments.

When choosing, consider:

- The sensitivity and criticality of the workload.
- Which team is responsible for operations and approvals.
- How much networking, data, or shared services must be shared.
- Resource scale and quota limits.
- Cost allocation and reporting requirements.
- Self-service capability for development teams.
- The degree of independence needed during an incident or credential revocation.

A good model is one where governance boundaries reflect ownership and blast radius. Creating too many accounts/projects increases operational burden; creating too few makes permissions and data hard to isolate.

## Network Isolation Between Environments

### Separate networks and address ranges

Each environment can use a separate VPC, VNet, or virtual network with non-overlapping CIDR ranges. For example:

| Environment | Illustrative Network Range | Purpose |
| --- | --- | --- |
| dev | `10.10.0.0/16` | Development machines and test services |
| staging | `10.20.0.0/16` | Integration and acceptance testing |
| production | `10.30.0.0/16` | Services serving real users |

The ranges above are examples only. When choosing CIDRs, account for office networks, VPNs, partner networks, other cloud regions, and room for growth. Overlapping address ranges cause difficulties when configuring peering, VPNs, or inter-environment routing.

### Subnet segmentation and traffic flows

Within each network, subnets can be divided by role and exposure level:

```text
VPC / VNet of an environment
├── Public subnet
│   └── Load balancers or controlled entry points
├── Application subnet
│   └── Servers and application workloads
└── Data subnet
    └── Databases and private data services
```

Subnets are only one layer of segmentation. Combine them with route tables, security groups, network ACLs, firewalls, private endpoints, and DNS policies to restrict actual flows. For instance, a database should only accept connections from authorized application groups; do not open database ports to the entire network range for testing convenience.

### Controlling cross-environment connectivity

Typically, dev does not need direct connectivity to the production database. If cross-environment access is required, define the purpose, source, destination, protocol, port, duration, and owner. Traffic should pass through a control point such as a VPN, firewall, private link, or authenticated, logged proxy.

Some systems need production to send logs or metrics to a shared observability platform. This flow should be restricted to the necessary direction and protocol; do not open broad bidirectional connectivity between networks just for monitoring needs.

### Shared services

DNS, identity providers, artifact registries, logging, monitoring, and CI runners can be shared. Shared services need their own permission boundaries, explicit endpoints, and per-environment access policies. For example, a production pipeline may pull images from a shared registry, but should only read signed or approved artifacts.

Do not place shared services in a network zone with broad access and use that as a reason to skip segmentation. Define which workloads may connect and how permissions are revoked if one environment is compromised.

## Identity and Access Isolation

### Separate roles per environment

Each environment should have its own role or service account for plan and apply operations. The dev role only has permissions within dev; the staging role is limited to staging; production uses a separate role with stricter conditions.

```text
CI identity
   |
   +--> assume role: iac-dev       --> dev account
   |
   +--> assume role: iac-staging  --> staging account
   |
   +--> assume role: iac-prod     --> production account
                                  (approval + short-lived credential)
```

The diagram illustrates how a pipeline can assume different roles per environment. Trust policies must restrict which repository, branch, tag, workflow, or deployment environment is allowed to request the role. Checking only the generic CI identity without restricting job context can grant production permissions to unintended pipelines.

### Separating plan and apply permissions

Where the platform allows, use a read role to generate plans and a write role to apply. Read permissions still need to be sufficient for the provider to query state and the backend to read state; write permissions are granted only to approved jobs. Separating roles does not replace reviewing the plan, but it reduces the chance that a read-only check job accidentally modifies resources.

### Principle of least privilege

Permissions should be restricted by action, resource, and scope. Avoid granting `Administrator` or owner permissions to every pipeline for configuration convenience. Some bootstrap tasks may require higher privileges, but they should run through a dedicated, approved, and logged workflow.

Human access must also be separated. Engineers may be allowed to view production logs and plans without necessarily having direct apply permissions. Approvers should be independent from the change author when workflows require two-person control.

### Short-lived credentials and revocation

Prefer workload identity or federation such as OIDC to issue temporary credentials to pipelines. Avoid storing long-lived access keys in repositories, `.tfvars` files, container images, or unprotected CI variables.

When personnel change teams, pipelines are decommissioned, or credentials are at risk of exposure, revoke the corresponding permissions. Because roles are separated per environment, an organization can revoke dev or staging permissions without rotating all production credentials.

## Separating State and IaC Code Structure

### Separate state per environment

Terraform state stores the mapping between resource addresses in configuration and real-world objects. State can contain IDs, endpoints, internal attributes, and sensitive data. Therefore, each environment should have its own state to limit update scope and access permissions.

For example, an S3 backend structure can use different keys:

```text
s3://company-iac-state/
├── dev/platform/terraform.tfstate
├── staging/platform/terraform.tfstate
└── prod/platform/terraform.tfstate
```

Separate keys are only part of isolation. Use IAM policies to restrict the dev role to reading/writing only dev state, and allow only production roles to access production state. The backend should enable encryption, versioning, state locking or supported concurrency locks, and access auditing.

Do not store secrets in state if avoidable. If a provider forces sensitive values into state, treat state as sensitive data and restrict read access. Marking a variable or output `sensitive` only masks display in certain contexts; it does not encrypt state.

### Organizing directories by environment

A common pattern is separating root modules by environment while sharing child modules:

```text
infrastructure/
├── modules/
│   ├── network/
│   ├── application/
│   └── database/
└── environments/
    ├── dev/
    ├── staging/
    └── prod/
```

Each environment directory can hold its own root configuration, backend config, and variables. Shared modules contain reusable logic; environments pass appropriate values via inputs. Directory structure organizes code, but it does not automatically create permission or state boundaries. Backends, roles, accounts, and pipelines must be configured separately to match.

Another organizational pattern is a separate repository per environment or workload. This can help separate repository permissions and review workflows, though it increases the number of places where modules and policies must stay synchronized. Choose a structure based on ownership boundaries, not just directory conventions.

### Workspaces are not a strong security boundary

Terraform CLI workspaces allow a single configuration to use multiple states within the same backend. Workspaces are convenient when environments share a nearly identical structure and are managed by the same team. However, workspaces do not automatically create separate accounts, roles, networks, or separate state access permissions.

If the same identity can select both the `prod` and `dev` workspaces, that identity can still affect both. Backend permissions are also commonly granted at the backend or bucket level depending on the design. For environments requiring strong isolation, consider separate root modules/backends, separate accounts/projects, and separate roles. If using workspaces, verify the target workspace and account before plan/apply.

## Isolating Data and Secrets

### Data by environment

Each environment should have data and storage resources suited to its purpose. Dev can use a small database with synthetic data; staging can use an anonymized dataset to test business flows; production holds real data under retention and access policies.

Do not share a single database between dev and production just to cut costs. If a dev application has write access to production data, a test bug or cleanup script can corrupt real data.

### Separate secret stores or permission partitioning

Secrets can be stored in a cloud secret management system or dedicated platform. Separate namespaces, projects, vaults, or policies by environment. The dev role should only read dev secrets; the production role should only read needed production secrets.

Do not reuse the same database passwords, API tokens, or encryption keys across environments. When a dev secret leaks, the damage is contained if that secret is not reused in production.

### Encryption and data lifecycle

Encrypt data in transit and at rest, managing keys per environment or appropriate sensitivity level. Decryption permissions must also be controlled; having an encryption key does not mean every workload should be allowed to use it.

Define retention periods for logs, backups, snapshots, and data copies. Dev environments can have short retention; production requires appropriate backup and recovery policies. When deleting a test environment, also clean up leftover snapshots, volumes, object storage, and secrets.

## Safe IaC Deployment Across Environments

A change is typically tested in dev first, then promoted through staging before reaching production. Configurations and modules can be shared, but each environment needs its own inputs, identity, state, and permissions.

```text
Commit / Pull Request
        |
        v
Format, validate, and policy checks
        |
        v
Plan dev -> Review -> Apply dev
        |
        v
Integration testing
        |
        v
Plan staging -> Approval -> Apply staging
        |
        v
Acceptance testing
        |
        v
Plan production -> Independent approval -> Apply production
        |
        v
Post-deployment health check and observability
```

Not every change must follow the exact same chain if there is a hotfix or emergency change procedure. However, any exception requires an accountable owner, a clear scope, an audit trail, and post-change verification.

### Keeping the same source code, separating inputs

You can use the same module and Terraform logic across multiple environments, then pass different variables:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Dev and production variable files can supply appropriate resource sizes, CIDRs, replica counts, and features. Do not let variable files freely decide which account ID or role can be deployed to; target identities must be verified by policies and the pipeline.

### Verifying environment and account before apply

The pipeline should confirm all of the following together:

- The commit or artifact has been reviewed.
- The selected environment and corresponding variable file match.
- The workspace or root module is correct.
- The backend and state key are correct.
- The execution identity and target account/project/subscription are correct.
- The region and provider aliases are correct.
- The plan contains no changes outside the expected scope.

On AWS, `aws_caller_identity` can be used to output the account ID and ARN for verification; on Azure or Google Cloud, use the corresponding mechanism to confirm the subscription or project. The pipeline should compare the actual identity against an allowlist and stop if they do not match.

### Protecting production approvals

Production should have a protected deployment environment, required approvals, branch protection, and a dedicated apply role. The person generating the plan may differ from the approver or the apply executor depending on organizational policy. Do not allow an arbitrary input variable in a pull request to switch a job to the production role.

### Drift detection and post-deployment checks

Run plans periodically to detect drift in each environment. Results must be tied to the right state, account, and region. When out-of-band changes are detected, identify the attribute owner before reverting state to the declared configuration; do not automatically overwrite intentional operational changes.

After apply, inspect actual resources, endpoints, health checks, logs, and metrics. A successful Terraform apply only confirms that provider operations completed according to API responses; it does not prove the application is functioning properly.

## Example Provider Configuration per Environment

The example below illustrates selecting a role and region by environment. Account IDs and ARNs are placeholder values and must be replaced with your organization's values.

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

locals {
  deployment = {
    dev = {
      account_id = "111111111111"
      role_name  = "iac-dev"
      region     = "ap-southeast-1"
    }
    staging = {
      account_id = "222222222222"
      role_name  = "iac-staging"
      region     = "ap-southeast-1"
    }
    prod = {
      account_id = "333333333333"
      role_name  = "iac-prod"
      region     = "ap-southeast-1"
    }
  }

  target = local.deployment[var.environment]
}

provider "aws" {
  region = local.target.region

  assume_role {
    role_arn = "arn:aws:iam::${local.target.account_id}:role/${local.target.role_name}"
  }
}

data "aws_caller_identity" "current" {}

output "deployment_context" {
  value = {
    environment       = var.environment
    expected_account  = local.target.account_id
    actual_account    = data.aws_caller_identity.current.account_id
    actual_caller_arn = data.aws_caller_identity.current.arn
    region            = local.target.region
  }
}
```

This example selects the role and region based on the environment variable while displaying the actual account ID used by the provider. In a real environment, add a check to compare `actual_account` with `expected_account` and halt the pipeline if they differ. The role's trust policy must allow only the exact workload identity; the production role requires narrow permissions and separate approval conditions.

Do not treat the `environment` variable as a security mechanism. Anyone allowed to modify variables can still select another environment if roles and pipelines are not enforced. Real boundaries come from IAM, accounts/projects, backend permissions, network policies, and pipeline modification permissions.

## Separation Practices That Create a False Sense of Security

| Practice | Remaining Issue | How to Improve |
| --- | --- | --- |
| Only adding a `dev` or `prod` suffix to resource names | Names do not restrict permissions or blast radius | Separate accounts/projects or authorize by resource scope |
| Using separate workspaces with the same admin role | One identity can still select the production workspace | Use separate roles and backend permissions; verify workspace before apply |
| Using separate VPCs while a role has org-wide permissions | Role holders can modify networks or resources in other environments | Restrict roles by account and resource scope |
| Separating accounts while sharing state with broad read access | Dev users can read production state data | Separate state/backends and per-environment IAM policies |
| Sharing secrets between dev and prod | Leaking a dev secret can grant access to production | Separate secrets, short-lived credentials, and rotation |
| Having approvals while jobs can self-select the prod role | Approvals can be bypassed via another workflow | Protect environments, branches, workflows, and trust policies |
| Blocking network traffic while sharing data via uncontrolled snapshots | Data can still cross via storage channels | Control backups, snapshots, exports, and restore permissions |
| Separating environments without post-apply checks | Configurations may be partially correct or drifted | Full plans, health checks, and per-environment observability |

## Environment Isolation Design Review Process

When designing a new architecture or evaluating an existing one, you can follow this sequence:

1. **Classify environments and data:** identify dev, staging, production, sensitive data, and criticality levels.
2. **Choose governance boundaries:** decide which accounts, projects, subscriptions, or resource groups need to be separated.
3. **Design networking:** allocate non-overlapping CIDRs, subnets, routes, firewalls, and necessary connection flows.
4. **Design identities:** create separate per-environment roles, plan/apply permissions, trust policies, and short-lived credential mechanisms.
5. **Separate state and secrets:** define backends, keys, locking, encryption, read/write permissions, and secret stores for each environment.
6. **Organize IaC code:** use shared modules, root modules, or repositories as appropriate; manage variables and providers per environment.
7. **Configure pipelines:** restrict triggers, artifacts, approvals, and assumable roles.
8. **Test boundaries:** verify dev cannot read state, secrets, or modify production resources outside granted permissions.
9. **Verify observability:** centralize logs and audit trails while still restricting read permissions and data flows.
10. **Review periodically:** check for excessive permissions, unnecessary network connections, orphaned state/secrets, and out-of-band IaC changes.

## Pre-Production Environment Checklist

- Does each environment have a clear purpose, owner, and criticality level?
- Are account/project/subscription boundaries appropriate for the risk level?
- Do CIDR ranges avoid overlap and leave room for growth?
- Do cross-environment network flows have a justification, owner, and logging?
- Are human and workload roles separated per environment?
- Do credentials have appropriate lifetimes and a revocation process?
- Does the state backend separate read/write permissions, enable encryption, and support concurrent locking?
- Are secrets, data, backups, and snapshots partitioned according to policy?
- Does the pipeline verify the commit, environment, account, region, workspace, and state before apply?
- Does production have approvals and a dedicated apply role?
- Are drift checks, health checks, and post-deployment audits in place?
- Has it been tested that a dev mistake or credential cannot easily spread to production?

Separating accounts, projects, network zones, and access permissions forms complementary layers of defense. When boundaries are reflected across IaC code, state, identities, secrets, and pipelines, each environment can evolve with appropriate autonomy while the blast radius of mistakes and changes remains clearly bounded.
