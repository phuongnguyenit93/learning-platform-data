# Checking a Plan by Environment, Account, Region, and Resource Scope

## Objectives

A `terraform plan` can be syntactically valid yet still dangerous if generated in the wrong workspace, using the wrong backend, authenticating into another cloud account, deploying to the wrong region, or affecting more resources than expected. Before approving, reviewers must verify the deployment context and scope of changes, then evaluate each proposed Terraform action.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches practical infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. This lesson focuses on how to confirm environment, cloud account, region, and resource scope before approving a plan.

Upon completion, you can:

- Identify the root module, working directory, workspace, and backend currently in use.
- Verify the cloud account and role that the provider actually uses.
- Confirm the region and provider alias for each resource group.
- Check variable files and input values by environment.
- Read resource scope, module addresses, and create/update/delete/replace actions in a plan.
- Recognize risks when using `-target` or reusing a saved plan out of context.
- Design a review checklist so plans stay bound to the right commit, environment, and approval.

## Why Check Context Before Reading the Diff?

Terraform pulls information from several independent components. Workspace and backend determine which state is read; provider configuration determines the API, account, and region where resources are managed; input variables set configuration values; resource blocks and module calls define resource scope.

If one component is wrong, the same configuration can impact an unintended environment. For example, `prod.tfvars` may be right, yet the AWS provider assumes a role in the staging account; or the provider uses the right account, yet the backend points to another system's state key.

Verify these layers in order:

| Layer | What to Confirm | Review Question |
|---|---|---|
| Source and working directory | Repository, commit, root module, execution directory | Was the plan generated from the right config version and root module? |
| Backend and workspace | Backend type, bucket/container, key/path, workspace | Which environment's state is Terraform reading? |
| Input variables | `.tfvars` files, environment variables, CLI flags | Do values match the target environment and approved sources? |
| Provider identity | Account, subscription/project, role, credentials | Does the provider have access to the right target account? |
| Region/location | Region or deployment location of each provider alias | Are resources created in the right region? |
| Resource scope | Resource addresses, modules, count/for_each keys | Does the plan only affect expected resources? |
| Saved plan and approval | Commit, state snapshot, artifact, approver | Is the artifact the exact plan that was reviewed? |

Do not approve merely by looking at the `Plan: ...` summary line. That line does not reveal the full account, backend, region, or meaning of each resource address.

## Confirming Root Module and Working Directory

Terraform reads `.tf` files in the current directory to form the root module. Before planning, verify that the terminal or CI job is in the right project directory:

```shell
pwd
terraform version
git rev-parse HEAD
```

`pwd` prints the working directory, `terraform version` shows the running CLI, and `git rev-parse HEAD` identifies the current commit in a Git repository. Git commands apply only if the project is managed with Git. When reviewing a plan, match the commit against the approved pull request or change request.

If a repository contains multiple root modules—such as `network/`, `database/`, and `application/`—run plan from the right directory or use the exact `-chdir` defined by the pipeline. Running the wrong root module can produce an entirely valid plan that is unrelated to the change request.

## Confirming Workspace and Backend

A workspace is a logical state scope within a backend. Check the current workspace:

```shell
terraform workspace show
terraform workspace list
```

The workspace name helps identify which state is used, but workspaces are not security boundaries and do not automatically choose cloud accounts. Two workspaces may still share the same provider credentials; access control and environment isolation must be designed separately.

The backend defines where state is stored. Example S3 backend configuration:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}
```

During review, inspect the backend type, bucket, key, region, and workspace key used for that environment. With the S3 backend, `key` defines the state location; if using a workspace other than `default`, the backend creates a dedicated state path according to the backend's workspace convention. You must know the exact state being read before planning.

Backend credentials can differ from provider credentials. For example, Terraform might read state from a bucket in a platform account, then assume a role into an application account to create resources. Verify both permission flows separately. Do not print credentials or state contents into logs to prove which backend is used.

Do not run `terraform workspace select` or switch backends just to make a plan match a screenshot. If you need to switch environments, identify the target state, access permissions, and migration process before making changes.

## Confirming Environment-Specific Input Variables

Variable files must reflect the environment under review. Example:

`prod.tfvars`:

```hcl
environment         = "prod"
aws_region          = "ap-southeast-1"
instance_count      = 3
deployment_role_arn = "arn:aws:iam::111122223333:role/terraform-deploy"
```

When generating a plan, explicitly specify the variable file:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
```

Check critical values such as environment, region, account/role identifier, CIDR, cluster name, replica count, and resource naming prefix. If the same variable could be set via `terraform.tfvars`, `*.auto.tfvars`, `TF_VAR_`, or `-var`, determine which source wins under Terraform's precedence rules. Avoid letting a production value be silently overridden by a runner environment variable.

Do not put secrets into committed variable files. Credentials should be provided from a secret store or workload identity. Even if a sensitive variable is marked `sensitive`, the value can still appear in state or saved plans; artifacts must be protected.

## Confirming Provider Cloud Account and Role

One of the most dangerous mistakes is a provider connecting to the right service in the wrong account. You can use provider data sources to surface the identity the provider actually uses in the plan:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

output "review_aws_account_id" {
  description = "Account ID currently used by the AWS provider."
  value       = data.aws_caller_identity.current.account_id
}

output "review_aws_region" {
  description = "Region currently used by the AWS provider."
  value       = data.aws_region.current.name
}
```

These outputs place the provider-determined account ID and region into plan data for reviewers or policies to inspect. In text output, outputs usually print when they change; in pipelines, you can inspect `planned_values` in the JSON plan to automatically verify even unchanged values. `aws_caller_identity` reflects the credentials used by the AWS provider; `aws_region` reflects the region of that provider configuration. This is more direct evidence than looking solely at an `aws_region` variable or a user-supplied `account_id` variable.

The AWS account ID in the example is illustrative. In practice, compare it against your organization's approved account list. Do not treat an account ID in a `.tfvars` file as proof that the provider actually assumed a role in that account.

You can quickly inspect the AWS CLI credential chain with:

```shell
aws sts get-caller-identity
```

This command shows the current AWS CLI identity. However, its output only proves the AWS CLI credentials, not necessarily the credentials Terraform's provider uses if the provider defines `assume_role`, a profile, or its own settings. When verifying provider identity, prefer data sources bound to the exact provider configuration.

## Checking Provider Aliases and Multiple Accounts

A root module can use multiple provider configurations to manage resources across regions or accounts. Each alias must be reviewed independently:

```hcl
provider "aws" {
  alias  = "prod"
  region = "ap-southeast-1"

  assume_role {
    role_arn = var.prod_role_arn
  }
}

provider "aws" {
  alias  = "shared"
  region = "ap-southeast-2"

  assume_role {
    role_arn = var.shared_role_arn
  }
}

data "aws_caller_identity" "prod" {
  provider = aws.prod
}

data "aws_region" "prod" {
  provider = aws.prod
}

data "aws_caller_identity" "shared" {
  provider = aws.shared
}

data "aws_region" "shared" {
  provider = aws.shared
}
```

A resource can specify a provider alias:

```hcl
resource "aws_s3_bucket" "application_logs" {
  provider = aws.prod
  bucket   = var.application_logs_bucket_name
}
```

When calling a child module, pass the appropriate provider configurations:

```hcl
module "shared_dns" {
  source = "./modules/dns"

  providers = {
    aws = aws.shared
  }
}
```

When reviewing a plan with multiple provider aliases, identify which provider, account, and region each resource belongs to. Do not assume every resource in the root module uses the default provider. If a module needs multiple aliases, check the `providers` mapping and `configuration_aliases` declared by the child module.

## Confirming Region or Deployment Location

Regions can be configured in a provider block, selected via an alias, or received from an input variable. Verify the actual region of every provider configuration rather than checking just a single environment variable.

In AWS, the `aws_region` data source confirms the region of the provider attached to it. In Azure or Google Cloud, use the appropriate provider data sources/identities to verify subscription/project and location. For resources with their own region/location attribute, verify that attribute in the plan as well because some services allow specifying location at the resource level.

A single plan can span multiple regions if the configuration uses multiple provider aliases. In that case, document the mapping `resource → provider alias → account/project → region` in the review notes. If your organization permits only specific regions, check against policy and the approved region list.

## Reading Resource Scope in the Plan

After verifying context, inspect the full plan overview:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
terraform show -no-color "prod.tfplan"
```

Read both the summary line and every resource address. Common symbols:

| Symbol | Action | Review Meaning |
|---|---|---|
| `+` | Create | Create a new resource |
| `~` | Update in-place | Modify attributes on an existing resource |
| `-` | Destroy | Delete a resource |
| `-/+` | Destroy then create | Replace a resource; may cause disruption |
| `+/-` | Create then destroy | Create replacement before deleting old resource if lifecycle and dependencies allow |
| `<=` | Read data source | Read data from provider; not creating a managed resource |

Check full addresses such as `module.network.aws_subnet.private["app-a"]` or `aws_instance.app[0]`. The address indicates module, resource type, resource name, and instance key or index. Cross-check against the change request to catch out-of-scope resources.

Ask:

- Are these the requested modules and resources?
- Are any resources destroyed or replaced? What is the reason?
- Do the counts of created/deleted instances match the desired change?
- Does any resource use the wrong provider alias or region?
- Does any data source query the wrong account or region?
- Do sensitive attributes, network exposure, IAM policies, encryption, or backups change?
- Do unrelated resources appear in the plan? If so, why?

The `Plan: x to add, y to change, z to destroy` line is only a summary. A single replacement is usually counted in both add and destroy; read each block to understand exact impact and lifecycle order.

## Understanding Module Scope and Resource Addresses

Resource scope can span multiple modules. Example:

```text
module.network.aws_vpc.this
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.api[0]
module.database.aws_db_instance.primary
```

When a change request only asks to add a subnet for an application, a plan creating one subnet and updating one output may be reasonable. If the plan simultaneously replaces a database or deletes a VPC, stop the review and investigate why.

For resources using `count`, addresses have numeric indices such as `[0]`, `[1]`. For `for_each`, addresses contain keys such as `["app-a"]`. Changing list order can shift `count`-indexed addresses; changing `for_each` keys may be treated as destroying the old instance and creating a new one unless a `moved` mapping exists. When many addresses change, inspect input collections and mappings before approving.

## Be Careful with `-target`

`-target` restricts a plan to a specific resource address and its required dependencies. It is designed for recovery or special operations, not as a routine way to make a plan smaller:

```shell
terraform plan -target=aws_instance.app[0]
```

A targeted plan can omit changes in the rest of the configuration. Therefore, it does not represent the complete desired state of the root module and must not be used as proof that the whole environment was reviewed. If an operational need forces targeting, record the reason, resource addresses, pulled-in dependencies, and plan to run a full plan afterward.

Do not confuse `-target` with checking resource scope. To review scope, read the full plan and examine every proposed resource change; do not trim unwanted parts just to make the output look cleaner.

## Saved Plans Must Bind to the Exact Context

So reviewers and the apply job use the exact same plan, create a saved plan:

```shell
terraform plan -input=false -var-file="prod.tfvars" -out="prod.tfplan"
terraform show -no-color "prod.tfplan"
```

The review artifact should be tied to:

- The commit ID or pull request that generated the plan.
- Root module and working directory.
- Backend, state key, and workspace.
- Environment and variable files used.
- Provider account/role and region.
- Timestamp when the plan was created and the person/job that created it.
- Review result, approval, and the person authorizing apply.

Once approved, apply that exact saved plan:

```shell
terraform apply -input=false "prod.tfplan"
```

Do not regenerate a new plan in the apply job and apply a result different from the reviewed artifact. If configuration, state, or environment context changes and invalidates the saved plan, generate a new plan and review it again.

Saved plans can contain sensitive values. Protect artifacts with appropriate access controls, retention limits, and secure transfer channels; do not commit plan files or attach them to public logs. Do not share raw JSON plans broadly because sensitive data may appear inside them.

## Automating Context Checks in CI/CD

Pipelines can expose review values in outputs so approvers see the account and region the provider actually uses. For automated checks, the pipeline can read `planned_values` from the JSON plan to verify these outputs even when they produce no visible diff in the text plan. Combined with policy-as-code, this can reject a plan if the account ID, region, workspace, or resource scope is not on the approved list; protect the JSON plan because it may contain sensitive data.

A production pipeline should separate stages clearly:

1. Check out the exact commit and root module.
2. Select backend/workspace according to controlled environment configuration.
3. Inject production identity and variable files from trusted sources.
4. Initialize providers/modules, validate, and create a saved plan.
5. Verify account, region, resource scope, and destructive/replacement actions.
6. Publish the artifact to secure storage and wait for approval.
7. Apply the exact saved plan using an identity granted deployment permissions.
8. Record results, outputs, and audit trail.

Do not rely on a single `ENV=prod` variable as the sole control. Cross-check backend, workspace, provider identity, region, and variable files simultaneously; these layers are independent, and one layer can be configured properly while another points to the wrong target.

## Common Issues and Remediation

| Symptom | Common Cause | Remediation |
|---|---|---|
| Production plan shows staging account ID | Wrong provider credentials or assumed role | Halt apply; check role ARN and provider identity data source |
| Right variable file yet resources are in wrong region | Provider alias or region override differs from expected variable | Check each provider configuration and region data source |
| Workspace name looks right yet state is wrong | Backend key or working directory points to another state | Verify backend type, bucket/key/path, and workspace mapping |
| Plan includes many unexpected resources | Changed inputs, module dependencies, or shifted resource addresses | Read full diff, check `count`/`for_each` keys and module inputs |
| Critical resource replaced | Modified ForceNew attribute or changed instance address | Determine cause, downtime, backups, and lifecycle before approval |
| Targeted plan looks clean yet full plan has changes | `-target` covers only part of the graph | Generate a full plan and review the entire configuration |
| Apply reports saved plan is stale | State or configuration changed after plan creation | Generate a new plan, review, and re-approve |
| AWS CLI identity differs from Terraform provider | Provider uses its own profile, assume role, or credential chain | Verify via `aws_caller_identity` bound to the exact provider config |

## Checklist Before Approving a Plan

- [ ] Correct repository, commit, root module, and working directory.
- [ ] Correct backend type, state key/path, and workspace.
- [ ] Correct variable files and environment values.
- [ ] Provider uses the right account/subscription/project and role.
- [ ] Each provider alias uses the right region/location.
- [ ] Resource addresses and module scope fall within the change request.
- [ ] Create/update/destroy/replace counts are explained.
- [ ] No unexpected destroys or replacements.
- [ ] IAM, network, encryption, backup, and data changes have been reviewed.
- [ ] `-target` is not used to hide remaining changes.
- [ ] Saved plan is bound to the exact commit, backend, workspace, and environment.
- [ ] Artifacts, state, and logs are protected; approval is recorded.

## Self-Check Exercises

1. Why is checking the `prod.tfvars` file insufficient to prove a plan targets production?
2. How do a workspace and a backend differ? Is a workspace a security boundary?
3. Which AWS provider data sources help confirm the account ID and region used by the provider?
4. Why can `aws sts get-caller-identity` output differ from the Terraform provider's identity?
5. When a plan contains resource addresses outside the change request scope, what should you inspect?
6. Why does a targeted plan not replace a full plan in normal reviews?
7. What metadata should be bound to a saved plan to ensure the artifact is applied in the right context?

You have completed this lesson when you can independently verify backend/workspace, input variables, provider identity, region, and resource scope; explain each action in a plan; and confirm that the reviewed saved plan is bound to the right commit and environment before applying.

In the Terraform module, plan review is an operational control gate. Verify context first, read resource scope next, and then assess impact and approve. This workflow reduces the risk of a valid configuration accidentally modifying the wrong account, region, or resources serving another environment.
