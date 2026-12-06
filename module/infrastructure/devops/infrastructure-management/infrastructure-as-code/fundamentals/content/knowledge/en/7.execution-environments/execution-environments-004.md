# Execution Identity, Target Account, and Deployment Region

An Infrastructure as Code (IaC) configuration can be syntactically valid yet still deploy to the wrong place or with inappropriate permissions. For example, an engineer intends to modify the testing environment while the terminal is signed in to the production account; a pipeline runs the right source code but uses a role with organization-wide administrative permissions; or a provider connects to the right account but targets the wrong deployment region.

For an IaC run to be predictable and controlled, it is essential to define **who is executing**, **what that identity is permitted to do**, **which account or project the resources will be managed in**, and **which region the resources are created in**. Together, these details form the execution context. This context must remain consistent across initialization, planning, approval, and applying changes.

## What Does the Execution Context Consist Of?

An IaC run typically depends on the following components:

| Component | Question to clarify | Example |
| --- | --- | --- |
| Execution identity | Who or which workload is calling the API? | Engineer, service account, or role assumed by a CI runner |
| Access permissions | What is the identity allowed to read, create, update, and delete? | A role permitted only to manage networks and VMs in one project |
| Target account | Which account, project, or subscription do the resources belong to? | Cloud account dedicated to the staging environment |
| Deployment region | Where are regional resources created? | `ap-southeast-1` or `asia-southeast1` |
| Execution environment | Which machine and toolchain run the command? | Development workstation, container, or CI runner |
| State backend | Where is state read and written, and by which identity? | State bucket and separate state locking mechanism |
| Deployment inputs | Which code, variables, workspace, and provider versions are used? | Reviewed commit, `prod.tfvars`, pinned provider |

These components may use different identities or scopes. For instance, the identity used to read and write the state backend is not necessarily the identity granted permission to create resources in the cloud account. Identify each connection separately rather than assuming a single login covers every component.

## Authentication Identity and Granted Permissions

### Authentication and Authorization

Authentication answers the question "who is this?". Authorization answers the question "which actions is this identity allowed to perform on which resources?". A successful authentication does not guarantee the identity has sufficient permissions to deploy.

For example, a CI runner may authenticate successfully to a cloud account but only have read permissions on resources. A `plan` command may work to a certain extent, whereas `apply` fails when creating or updating resources is needed. Conversely, an overly broad identity can perform every operation but increases the blast radius if the pipeline or credentials are compromised.

Permissions should be granted according to the principle of least privilege: grant only the actions and scopes required for the task. Scope can be restricted by account, project, subscription, resource group, region, resource type, or policy conditions. Separate read permissions for planning from write permissions for applying when supported by the platform and workflow.

### Human Identities and Workload Identities

Human identities are typically managed via centralized identity systems, multi-factor authentication, and role-based access control. Engineers can use personal identities for development, reviewing plans, or performing approved operations.

Workload identities are used by pipelines, virtual machines, containers, or automated services. Each workload should have a dedicated identity per function and environment. Avoid sharing an engineer's personal account for long-lived pipelines, as ownership, lifecycle, and permission revocation become difficult to control.

Example separation of duties:

| Identity | Purpose | Appropriate permissions |
| --- | --- | --- |
| Development engineer | Run local checks and inspect resources | Read permissions or experimentation permissions in a sandbox |
| CI plan | Initialize providers, read state, and generate plans | Resource read permissions and required backend read permissions |
| CI apply staging | Apply approved staging changes | Write permissions scoped to the staging account/project |
| CI apply production | Production deployment | Dedicated role, narrow scope, requiring approval and stricter controls |
| Audit service | Collect state or logs | Read permissions scoped to the monitored boundary |

Not every organization needs the exact identities in this table. What matters is being able to trace an operation to a specific person or workload, and being able to revoke its permissions without disrupting unrelated systems.

## Long-Lived vs. Short-Lived Credentials

### Risks of Long-Lived Access Keys

Static access keys typically persist for a long time and can be copied into many places. If stored in source code, `.tfvars` files, terminal history, CI logs, or personal laptops, keys can leak and continue to be used after a user leaves the project.

If long-lived keys cannot yet be eliminated, store them in a secret manager or CI secret store, restrict read access, rotate them periodically, monitor usage, and revoke immediately on suspicion of exposure. Never write secret values directly into provider configurations or backend files committed to the repository.

### Temporary Identities and Identity Federation

Prefer short-lived credentials when supported by the platform. A CI runner can obtain an identity token from the CI system and then use identity federation to assume a role in the cloud. Temporary tokens or credentials have short lifetimes and are issued based on workload conditions.

With OpenID Connect (OIDC), the cloud provider trusts the CI system's issuer and evaluates claims in the token, such as repository, organization, branch, or deployment environment. Trust policies should explicitly restrict which workloads are allowed to assume the role. Checking only the issuer without restricting claims could grant permissions to a broader set of pipelines than intended.

High-level flow:

```text
CI runner starts job
        |
        v
Receives OIDC token from CI system
        |
        v
Cloud verifies issuer and claims
        |
        v
Assumes permitted role
        |
        v
Receives temporary credentials
        |
        v
Terraform calls APIs within role scope
```

OIDC tokens and temporary credentials remain sensitive data. Do not print them in logs, save them in artifacts, or pass them to jobs that do not need them.

### Example Using a Role with the AWS Provider

The following example illustrates a provider assuming a deployment role using initial credentials supplied by the environment:

```hcl
variable "deployment_role_arn" {
  type        = string
  description = "ARN of the deployment role in the target account"
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Initial credentials are retrieved by the AWS provider from the credential chain or authentication mechanism configured for the execution environment, such as OIDC federation in CI. `deployment_role_arn` identifies the role in the target account. The role must have a trust policy allowing the exact source identity to assume it and a permissions policy matching the resources to be managed.

This HCL snippet does not automatically configure trust between CI and AWS. OIDC trust, role permissions, state backend permissions, and pipeline conditions must be configured separately. Exact syntax may vary by provider version and CI platform.

## Separating Accounts by Environment and Scope of Responsibility

### Why Separate Environments?

An account, project, or subscription is a critical boundary for isolating resources, permissions, and costs. Organizations may use separate accounts for dev, staging, and production, or separate projects per workload or business unit.

Separating environments limits the blast radius of incidents. If a testing pipeline is misconfigured, its permissions should only affect the designated environment. Production may require different roles, different approvers, stricter network policies, and a separate state backend.

A conceptual model:

```text
Cloud organization
├── Development account (dev)
│   └── Dev deployment role
├── Staging account (staging)
│   └── Staging deployment role
└── Production account (prod)
    ├── Prod plan role
    └── Prod apply role (requires approval)
```

This is an illustrative organizational structure. Some organizations split by workload, business unit, or sensitivity level rather than solely by environment. Regardless of the structure chosen, permissions and deployment workflows must accurately reflect those boundaries.

### Distinguishing the Execution Account from the Target Account

The machine running Terraform does not necessarily belong to the cloud account being managed. A runner may operate inside a shared tooling account and then assume roles across multiple target accounts. Therefore, do not infer the target account from where the runner runs or from a default login account.

Before applying, verify the current identity and target account. In AWS, the `aws_caller_identity` data source can display the account ID and ARN currently used by the provider:

```hcl
data "aws_caller_identity" "current" {}

output "deployment_identity" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    arn        = data.aws_caller_identity.current.arn
  }
}
```

This information is useful when reviewing logs and plan outputs. The pipeline should also compare the actual account ID against the expected account ID from environment configuration or policy checks. If the account does not match, stop before applying changes.

### Account-Level vs. Resource-Level Permissions

A role can be granted permissions at the account, project, or resource-group level. The broader the scope, the greater the potential impact if misused. Where supported by the tool, restrict permissions by action type, ARN, resource group, label, or policy conditions.

Some operations require elevated privileges, such as creating roles, attaching policies, modifying foundational networking, or configuring audit services. Separate these into a controlled bootstrap workflow rather than granting global administrative permissions to every application pipeline.

## Deployment Region and Resource Location

### Region as Part of Configuration

The region determines the geographical or service area where regional resources are created. Region selection affects latency, data residency, availability, supported services, cost, and compliance requirements.

Do not let the region depend implicitly on default settings on a personal workstation or runner. Explicitly declare the region as a controlled input, validate its value, and pass it consistently to the provider.

```hcl
variable "environment" {
  type = string
}

variable "region_by_environment" {
  type = map(string)
  default = {
    dev     = "ap-southeast-1"
    staging = "ap-southeast-1"
    prod    = "ap-southeast-1"
  }
}

locals {
  deployment_region = lookup(
    var.region_by_environment,
    var.environment,
    null
  )
}

provider "aws" {
  region = local.deployment_region
}
```

This example shows how to map an environment to a region. In real configurations, validate that `environment` exists in the map and that the chosen region is in an allowed list. Avoid arbitrary fallback defaults when a mapping is missing, as falling back to another region could deploy to the wrong location.

### Distinguishing Region, Zone, and Global Scope

A region typically contains multiple availability zones or zones. A resource may be created at the region level, pinned to a zone, or scoped globally depending on the service. Not every resource has a region attribute, and global services do not behave identically across every platform.

When designing configurations, verify the actual scope of each resource in vendor documentation. For example, a subnet typically belongs to a specific region and zone, whereas some identity or DNS services have broader scope. Misassuming scope can cause configurations to create duplicate resources or misreference resources across regions.

### Multi-Region Deployment

Some systems require deployment across multiple regions to improve availability, reduce latency, or satisfy data residency requirements. Terraform can declare multiple provider configurations, each targeting a different region or account.

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "secondary_region" {
  type    = string
  default = "ap-northeast-1"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_s3_bucket" "primary_logs" {
  bucket = "example-primary-audit-logs"
}

resource "aws_s3_bucket" "secondary_logs" {
  provider = aws.secondary
  bucket   = "example-secondary-audit-logs"
}
```

The default provider creates resources in the primary region; resources with `provider = aws.secondary` use the aliased configuration. Bucket names in this example are illustrative and must be replaced with valid unique names. For child modules needing provider aliases, the module must declare `configuration_aliases` and the calling module must pass the appropriate providers via `providers`.

When deploying across multiple regions, also consider:

- Which resources must exist in every region and which have only a single shared instance.
- Whether data is replicated or created independently, and what synchronization and recovery mechanisms apply.
- Whether the role has the right permissions in each account/region.
- Whether resource names are globally unique or only regionally unique.
- How a change in the primary region could affect the standby region.
- Whether the plan creates or deletes resources in the exact expected regions.

## Providers and State Backends Can Use Two Different Identities

Terraform needs to connect to providers to manage resources and to a backend to read and write state. These two connections serve two distinct purposes.

**Provider credentials** are used to call infrastructure platform APIs, such as creating networks, servers, or buckets. **Backend credentials** are used to access state storage, acquire state locks, and write new state versions. The backend may reside in a dedicated tooling account while the provider targets a workload account.

For example, a pipeline may use one identity to read/write the state bucket and assume a different role to deploy resources in the production account. Grant separate permissions for each purpose and ensure the state backend has appropriate encryption, access controls, versioning, and concurrency locking.

Do not embed access keys, secret keys, or tokens directly into the `backend` block or committed configuration files. Backends are typically initialized before providers are configured, so do not assume provider authentication will automatically grant backend access. Use supported backend authentication mechanisms, protected environment variables, or appropriate workload identities.

State can contain sensitive values even when variables are marked `sensitive`. Consequently, read permissions for state typically need to be restricted as tightly as, or more tightly than, source code read permissions. Plan logs and saved plan files must also be protected.

## Execution Environments: Personal Machine, Container, and CI Runner

### Local Development Machine

Personal workstations are convenient for writing code, running `fmt`, `validate`, and generating experimental plans. However, machine setups can vary across engineers: Terraform versions, provider plugins, environment variables, login profiles, proxies, or internal certificates.

Do not rely on implicit configuration present on only one machine. Explicitly specify the Terraform version, provider version constraints, save `.terraform.lock.hcl`, standardize input variables, and document authentication steps. Files containing credentials or sensitive environment variables must remain outside the repository and be protected according to policy.

### Containers and Standardized Execution Environments

Version-managed containers or tool images help standardize the execution environment. Teams can package the Terraform CLI, checking tools, internal CA certificates, and required utilities into a vetted image.

Images should be pinned by version or digest so runs execute the exact same contents. Do not bake secrets into images at build time; supply credentials at runtime via secure mechanisms. Containers standardize tooling, but do not automatically resolve cloud permissions, backend permissions, or state security.

### CI Runners

CI runners are usually where plans and applies execute in team workflows. Runners may be shared machines, dedicated machines, or ephemeral runners. Control who can trigger pipelines, which jobs can access secrets, which artifacts are stored, and how runners are destroyed or reused.

With shared runners, prevent credentials or configuration files from a previous job from persisting and being read by a subsequent job. Ephemeral runners reduce leftover risk, though network egress, repository permissions, CI tokens, and logs still require control.

### Keeping Context Consistent Between Plan and Apply

A plan is generated under a specific context: code commit, input variables, workspace, providers, account, region, and state. If apply uses a different context, the result may no longer match what reviewers approved.

A sound pipeline should:

1. Select a reviewed commit and pinned tool versions.
2. Select the right environment, workspace, and variable files.
3. Verify the execution identity, target account, and region.
4. Initialize the backend and providers using the intended authentication mechanism.
5. Generate a plan and store the artifact under access controls.
6. Require environment-appropriate review/approval.
7. Apply the exact approved plan, with the corresponding state and context.
8. Verify results and retain execution audit trails.

Do not change variables, providers, accounts, or regions between plan and apply without generating a new plan and re-reviewing. If credentials expire, the pipeline must re-authenticate using the right workload identity and re-verify the target identity before proceeding.

## Example Selecting Account and Region by Environment

The following example illustrates mapping an environment to a role and region. The ARNs are hypothetical placeholder inputs; organizations must substitute real roles and corresponding trust policies.

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "deployment_roles" {
  type = map(string)
  default = {
    dev     = "arn:aws:iam::111111111111:role/iac-dev"
    staging = "arn:aws:iam::222222222222:role/iac-staging"
    prod    = "arn:aws:iam::333333333333:role/iac-prod"
  }
}

variable "deployment_regions" {
  type = map(string)
  default = {
    dev     = "ap-southeast-1"
    staging = "ap-southeast-1"
    prod    = "ap-southeast-1"
  }
}

locals {
  target_role_arn = var.deployment_roles[var.environment]
  target_region   = var.deployment_regions[var.environment]
}

provider "aws" {
  region = local.target_region

  assume_role {
    role_arn = local.target_role_arn
  }
}

data "aws_caller_identity" "current" {}

output "execution_context" {
  value = {
    environment = var.environment
    account_id  = data.aws_caller_identity.current.account_id
    caller_arn  = data.aws_caller_identity.current.arn
    region      = local.target_region
  }
}
```

This configuration selects the role and region by environment while surfacing the identity the provider is actually using. The account IDs in the example are hypothetical numbers to illustrate structure. In real environments, manage mappings from a reviewed source and prevent callers from arbitrarily overriding a production role with another role.

Exporting `execution_context` helps reviewers identify the account and role in execution outputs. However, outputs do not automatically block deploying to the wrong account. Pipeline checks or organizational policies are still needed to compare the actual account ID/role against allowed values before applying.

## Diagnosing Execution Context Errors

When Terraform cannot access the platform or creates resources in the wrong location, check in this order:

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| `AccessDenied` or similar error | Identity authenticated but lacks permissions or trust policy forbids assuming the role | Check caller identity, role ARN, trust relationship, and policies attached to the role |
| Login succeeds but wrong account | Default credentials, profile, or role assumption points to a different account | Call the identity verification API and compare account ID against the environment |
| Resources appear in unexpected region | Provider picks up region from environment variables or a different default config | Check provider blocks, aliases, region variables, and plan logs |
| Backend unreachable while provider works | Backend uses different credentials or permissions than the provider | Check backend auth config, bucket/state permissions, and state lock |
| Works on local machine but fails in CI | Runner lacks token, OIDC trust claims mismatch, missing CA/proxy, or different tool version | Compare environment, versions, OIDC claims, and network settings without printing secrets |
| Apply differs from reviewed plan | Inputs, commit, provider, workspace, state, or auth context changed | Compare plan artifact, commit, variables, workspace, and target identity |
| Credentials expire mid-job | Short-lived token timed out or job ran too long | Check token TTL, refresh mechanism, and how the pipeline re-authenticates |

With the AWS CLI, `aws sts get-caller-identity` confirms the account ID and ARN of the current credentials. This command is a diagnostic check for the credentials used by the AWS CLI; the Terraform provider may use a different configuration or credential chain. When needed, compare against the provider's `aws_caller_identity` output to verify Terraform's exact identity.

Do not enable debug logging that exposes credentials or tokens for troubleshooting without redaction controls. Never copy secrets into tickets, chats, or shared logs. When credential exposure is suspected, revoke or rotate them according to the organization's identity management procedure.

## Checklist Before Running Plan or Apply

Before every deployment, review these questions:

- Which user or workload identity is running? Is it traceable?
- Are credentials temporary or long-lived? If long-lived, where are they stored and rotated?
- Does the role have the right trust policy and only the necessary permissions?
- Does the target account, project, or subscription match the selected environment?
- Is the deployment region explicitly declared and within the allowed list?
- Do the default provider and any provider aliases target the intended account/region?
- Does the state backend use an appropriate separate identity and permissions?
- Do local machines or CI runners have consistent Terraform, provider, and module versions?
- Do plan and apply share the exact same commit, variables, workspace, state, and target context?
- Are logs, plan files, state, and outputs protected against sensitive data exposure?
- Are appropriate approvals required before production or broad-impact changes?

Execution identity, target account, and deployment region are the three foundational elements of a safe IaC run. By defining them explicitly, granting permissions by responsibility, using appropriate credentials, and keeping context consistent between plan and apply, teams can limit blast radius, reproduce environments consistently, and trace changes during investigations.
