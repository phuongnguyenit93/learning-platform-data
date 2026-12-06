# Separating State and Execution Identities Between Environments

A system typically has multiple environments such as development, staging, and production. They may use the same IaC module, but they must manage their own resources, state data, and deployment permissions. If a staging pipeline accidentally uses production's state or identity, a change reviewed for staging could affect production resources.

Environment separation therefore needs to be implemented across multiple layers: **state and backend**, **cloud account or project**, **execution identity and permissions**, **configuration inputs**, and **deployment pipelines**. Simply naming a workspace `production` or declaring a variable `environment=prod` is not enough to create a protective boundary.

This lesson uses Terraform on AWS to illustrate how to organize independent environments. The same principles apply to Azure subscriptions, Google Cloud projects, Pulumi stacks, and other IaC tools.

## 1. Why Separate Environments?

Development, staging, and production have different purposes, data, and criticality levels:

| Environment | Purpose | Operational Characteristics |
|---|---|---|
| Development | Feature development and early experimentation | Frequent changes, resources may be short-lived |
| Staging | Integration testing and pre-release validation | Configuration close to production, uses controlled test data |
| Production | Serving real users | Strict permissions, approved changes, high availability and recovery requirements |

If environments share state or overly broad identities, a mistaken action can exceed its intended scope. Some common risks:

- A staging plan accidentally reads production state and proposes changes to production resources.
- A pipeline targets the wrong AWS account, Azure subscription, or GCP project.
- A role used for development has write permissions in production.
- Production secrets and configuration data leak into logs or artifacts of another environment.
- Concurrent runs overwrite or conflict on state.
- Test resources are created in production, incurring costs or disrupting services.
- The team cannot clearly determine who has permission to deploy to critical environments.

Environment separation reduces the blast radius of mistakes, clarifies ownership, and enables applying approval levels suited to each environment.

## 2. Layers That Need Separation

An environment should not be treated as just a value in a variable file. A complete design must address multiple layers:

| Layer | How to Separate | Question to Answer |
|---|---|---|
| Cloud boundary | Separate account, subscription, or project | Which cloud scope do the resources belong to? |
| State | Separate backend and key/container | Which resources is Terraform tracking? |
| Identity | Separate role, service principal, or service account | Whose permissions is the pipeline executing with? |
| Configuration | Separate variable files and secrets | Which inputs are used for this environment? |
| Pipeline | Separate workflows, approvals, and protected environments | Who is allowed to run plan and apply? |
| Network and data | Separate VPC/VNet, subnets, databases, and data | Are traffic and data mixed across environments? |

The degree of separation depends on organizational requirements. For small systems, a single account can be used while separating roles, state, and pipelines. For critical production systems, separate accounts or projects usually provide clearer boundaries because policies and permissions are controlled independently.

## 3. Separating State and Backends by Environment

Terraform state stores the mapping between resources in configuration and actual resources. Each environment should have its own state so that a plan or apply only affects the set of resources belonging to that environment.

For example, the same application module is deployed three times, each with a different backend key:

| Environment | Backend Bucket | State Key |
|---|---|---|
| Development | `org-iac-state` | `orders/dev/terraform.tfstate` |
| Staging | `org-iac-state` | `orders/staging/terraform.tfstate` |
| Production | `org-iac-state` | `orders/prod/terraform.tfstate` |

You can use a single protected bucket with separate keys per environment, or separate buckets/backends when stronger permission boundaries are needed. Either way, enforce appropriate read/write permissions, state locking, encryption, and backups.

### 3.1. Declaring the backend

In the root module, you can declare an S3 backend without hardcoding credentials:

```hcl
terraform {
  backend "s3" {}
}
```

Each environment provides its own backend configuration file. For example, `backend/dev.s3.tfbackend`:

```hcl
bucket       = "org-iac-state"
key          = "orders/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

The `backend/staging.s3.tfbackend` file uses key `orders/staging/terraform.tfstate`; `backend/prod.s3.tfbackend` uses key `orders/prod/terraform.tfstate`. These files contain only non-sensitive backend routing details and can be managed in Git after review. Do not place access keys, secret keys, or session tokens in backend configurations.

The S3 lockfile example requires a Terraform version and backend that support the `use_lockfile` attribute. If your organization uses another locking mechanism, configure it according to the approved backend and ensure state writes are serialized.

### 3.2. Initializing the right backend

From the development environment's root module directory:

```bash
terraform init -backend-config=backend/dev.s3.tfbackend
```

For staging or production, the pipeline must pass the corresponding backend file. Do not rely on leftover backend configurations on the runner from a previous run.

Changing a backend is an operation that affects state. If state must move from an old backend or key to a new one, plan it, back it up, verify the source and destination, and follow a controlled migration workflow. Do not arbitrarily run `terraform init -reconfigure` or `-migrate-state` just to make a pipeline pass initialization errors.

### 3.3. Protecting state

State should be treated as sensitive data:

- Enable encryption at rest and in transit according to backend capabilities.
- Restrict read and write permissions per environment.
- Enable locking to prevent multiple processes from updating concurrently.
- Enable versioning or backups per recovery policy.
- Log backend access and changes.
- Do not commit state to Git or attach state to pull requests.
- Avoid printing state or sensitive values to pipeline logs.

If using the same bucket for multiple environments, IAM policies should restrict each environment's role to its exact prefix or object key. For example, the staging role should not have permission to read or write `orders/prod/*`.

## 4. Separating Cloud Accounts, Subscriptions, or Projects

Separating state divides Terraform's management scope. Separating cloud accounts or projects also creates resource and policy boundaries at the platform level.

A common AWS model:

| Environment | AWS Account | Role |
|---|---|---|
| Development | Development account | Test resources and data |
| Staging | Pre-production account | Integration and release testing |
| Production | Production account | Real user services |

Each account has its own VPC, databases, IAM policies, logs, and quotas. This reduces the risk of a delete or change operation in the development account directly impacting production.

On Azure, separate subscriptions can be used per environment or workload group. On Google Cloud, separate projects can be placed in appropriate folders and under organization policies. The exact structure should follow the organization's cloud governance model.

Separating accounts/projects does not eliminate all risks. Environments may still share DNS, identity providers, image registries, artifact repositories, or platform services. Shared connections must be clearly defined, granted least privilege, and inspected in plans.

## 5. Separating Identities and Execution Permissions

Each environment should have its own deployment identity. For example, the staging pipeline uses role `iac-staging-deployer`, while production uses `iac-production-deployer`. The production role is granted only to protected workflows with appropriate approvals.

### 5.1. Least privilege

Each environment's role should only have the permissions needed to manage resources within that scope:

- The development role manages only development resources.
- The staging role manages only staging resources.
- The production role is used only by approved production pipelines.
- State read permissions and resource modification permissions are granted as needed.
- Administrative permissions for IAM, KMS, networking, or sensitive policies must be separated and more tightly controlled.

Do not use a single access key or organization-wide admin role across all environments. If credentials leak or a pipeline is misconfigured, overly broad permissions amplify the impact.

### 5.2. Using short-lived identities

For CI/CD, prefer federation or OIDC so runners receive short-lived credentials instead of storing long-lived access keys in secret variables. Trust policies should restrict which repository, branch, workflow, or protected environment is allowed to assume the role.

A conceptual deployment flow:

```mermaid
flowchart TD
    A["Pipeline triggered"] --> B["Verify repository and branch"]
    B --> C["OIDC token"]
    C --> D["Assume environment role"]
    D --> E["Verify account and role"]
    E --> F["Plan with environment-specific state"]
    F --> G["Review and approval"]
    G --> H["Apply with granted permissions"]
```

The identity used to access backend state may differ from the provider identity used to create resources. Terraform initializes the backend and providers using separate authentication configurations; verify both. Do not assume that checking the provider's account also proves the backend is using the right account or role.

## 6. Configuring Providers to Constrain the Environment

With the AWS provider, you can declare the region, expected account ID, and role to assume:

```hcl
variable "aws_region" {
  type = string
}

variable "expected_account_id" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

`allowed_account_ids` causes the provider to refuse to operate if the effective account is not in the allowlist. Role ARNs and account IDs must be passed from protected and reviewed environment configurations.

The development variable file might contain:

```hcl
aws_region          = "ap-southeast-1"
expected_account_id = "111122223333"
deployment_role_arn = "arn:aws:iam::111122223333:role/iac-dev-deployer"
```

Staging and production files hold corresponding values. Account IDs and role ARNs are usually not secrets, but they are still configurations that affect deployment scope and must be managed under control. Do not store actual credentials in variable files.

If providers have aliases or a module uses multiple providers, check every provider configuration. A secondary provider could point to another account, so a single check on the default provider is not sufficient.

## 7. Organizing Root Modules and Environment Configurations

A simple organizational pattern is sharing modules while maintaining separate root modules per environment:

```text
infrastructure/
├── modules/
│   └── orders-service/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── backend.s3.tfbackend
    │   └── environment.tfvars
    ├── staging/
    │   ├── main.tf
    │   ├── backend.s3.tfbackend
    │   └── environment.tfvars
    └── prod/
        ├── main.tf
        ├── backend.s3.tfbackend
        └── environment.tfvars
```

Each `main.tf` calls the same module with separate inputs. The backend config determines the state key; the provider config determines the account, region, and role. This structure helps the pipeline select the right directory before running Terraform.

There is no need to copy all module code between environments. Only values that vary by environment such as CIDRs, instance sizes, replica counts, and account IDs should be supplied via variables. Critical platform policies can be shared and enforced with policy as code.

## 8. Are Workspaces Enough to Separate Environments?

Terraform workspaces create multiple separate states for the same working configuration. Workspaces can be useful when deployments share similar structures and ownership. However, workspaces do not automatically create security boundaries at the cloud account, IAM role, backend permission, or pipeline level.

| Criterion | Separate Workspaces | Separate Root Modules/Backends/Identities |
|---|---|---|
| State | Can separate state by workspace | Separated by backend key or backend |
| Cloud account | Not separated automatically | Can configure separate accounts/projects |
| Identity | Not separated automatically | Can use separate roles |
| Access permissions | Often depends on shared backend and pipeline | Easy to restrict per environment |
| Operational boundary | Suitable for simple environments, same owner | Suitable for environments requiring strong isolation |

If using workspaces, the pipeline must verify the current workspace before plan/apply. However, for production, consider separate root modules, backends, accounts, and roles to reduce the chance of selecting the wrong state or using the wrong permissions.

A command like `terraform workspace select prod` only selects the state with that name in the current backend. It does not verify the account, role, region, or the runner's permissions.

## 9. Environment-Specific Secrets and Configuration Data

Each environment may need different database passwords, API tokens, certificates, or encryption keys. Secrets should not be shared across dev, staging, and production when they can be separated.

Appropriate management practices:

- Store secrets in a secret manager or key management service.
- Grant secret read permissions scoped to the environment's role.
- Use short-lived credentials and rotate according to policy.
- Do not put secrets in Git, committed tfvars, public plan artifacts, or logs.
- Restrict sensitive outputs and protect state because secret values may be stored in state.
- Use synthetic or anonymized data in development and staging; do not copy production data arbitrarily.

If a staging application needs access to staging secrets, the staging role should only read the corresponding path or secret. Do not grant read access to the entire production secret namespace.

## 10. Pre-Plan and Pre-Apply Verification Gates

Before Terraform modifies infrastructure, the pipeline should check at a minimum:

1. Is the selected environment valid and allowed to deploy from the current branch/workflow?
2. Does the backend bucket, key, or workspace match the environment?
3. Does the account, subscription, or project match the expected ID?
4. Which identities are the provider and backend using?
5. Is the role the environment's correct deployment role with least privilege?
6. Do the region and variable file match the environment?
7. Does the plan affect only resources within the intended scope?

Abbreviated AWS preflight example:

```bash
set -euo pipefail

: "${EXPECTED_ACCOUNT_ID:?missing expected account}"
: "${EXPECTED_ROLE_NAME:?missing expected role}"
: "${EXPECTED_REGION:?missing expected region}"

IDENTITY="$(aws sts get-caller-identity)"
ACCOUNT_ID="$(printf '%s' "$IDENTITY" | jq -r '.Account')"
CALLER_ARN="$(printf '%s' "$IDENTITY" | jq -r '.Arn')"

if [ "$ACCOUNT_ID" != "$EXPECTED_ACCOUNT_ID" ]; then
  echo "Wrong AWS account for selected environment" >&2
  exit 1
fi

case "$CALLER_ARN" in
  *":assumed-role/$EXPECTED_ROLE_NAME/"*) ;;
  *)
    echo "Wrong deployment role for selected environment" >&2
    exit 1
    ;;
esac

if [ "$AWS_REGION" != "$EXPECTED_REGION" ]; then
  echo "Wrong AWS region for selected environment" >&2
  exit 1
fi

terraform init -backend-config="$BACKEND_CONFIG"
terraform validate
terraform plan -var-file="$ENVIRONMENT_TFVARS" -out=tfplan
```

The script assumes the runner has received credentials securely, `jq` is installed, and the expected variables come from a protected environment or reviewed pipeline configuration. `BACKEND_CONFIG` and `ENVIRONMENT_TFVARS` must be selected for the same environment. In systems with a separate backend role or provider assume-role, verify the identity and scope of each part independently.

A plan should only be applied after a reviewer confirms the account, state, role, and scope of changes. If inputs, state, or configuration change after the plan is generated, create and review a new plan.

## 11. Dedicated Pipelines and Approvals for Production

Pipelines can use the same validation steps while enforcing different conditions per environment:

| Step | Development | Staging | Production |
|---|---|---|---|
| Trigger | Pull request or development branch | Merge to release branch | Release or protected workflow |
| Credentials | Dev role | Staging role | Short-lived production role |
| Plan | Automatic | Automatic and reviewed | Automatic, mandatory review |
| Approval | May not be needed for minor changes | Per policy | Authorized approver |
| Apply | After CI checks | After review | After approval and within deployment window if needed |
| Post-check | Basic functional checks | Integration tests | Smoke tests, health checks, and close observation |

Production jobs should use the CI/CD platform's protected environments, branch protection, and approval rules. Approvers need to inspect the actual plan, including create, modify, replace, and delete actions. Do not use a free-form input variable to allow any workflow to assume the production role.

## 12. When Moving or Changing Resources Between Environments

Environment separation does not mean you can copy state from dev to production. Each environment has its own resources, IDs, secrets, data, and lifecycle.

When creating a new environment, the typical process is:

1. Create the account/project or confirm the assigned cloud scope.
2. Provision dedicated roles and policies for the environment.
3. Create a new backend and state with dedicated access permissions.
4. Initialize the root module with reviewed input configurations.
5. Generate a plan and confirm resources will be created in the right scope.
6. Apply and verify actual state.
7. Set up monitoring, backups, and recovery procedures.

If a resource must be migrated from one environment to another, evaluate data and dependencies. Typically, new resources are created in the target environment and data is migrated through application procedures. Do not use a single state to manage two independent copies of resources simultaneously, and do not copy state as a way to clone environments.

## 13. Common Pitfalls

- **Only changing the environment variable:** setting `environment=prod` does not stop a provider or backend from pointing elsewhere.
- **Sharing state:** environments can affect the same set of resources or collide during parallel runs.
- **Sharing administrative roles:** a dev pipeline may have write permissions to production.
- **Believing workspaces are a security boundary:** workspaces primarily separate state, not accounts or permissions.
- **Ignoring backend identity:** the provider might use the right account while the backend reads state from another scope.
- **Storing credentials in backend configs or tfvars:** secrets may be committed or appear in logs.
- **Not checking provider aliases:** a secondary provider may deploy to an unintended account.
- **Applying stale plans:** a plan created with previous state and inputs may no longer be valid.
- **Missing production approvals:** an automated apply can bypass change controls.
- **Copying production data to lower environments:** can expose data and unnecessarily broaden access.

## Conclusion

Separating state and execution identities is foundational for safely managing IaC across multiple environments. Each environment needs clearly defined state/backend, account or project, role, inputs, and pipeline controls. Terraform workspaces can assist in organizing state, but they do not replace cloud and access boundaries. When pipelines verify the correct backend, account, role, region, and variables before plan/apply—while enforcing least privilege and production approvals—teams reduce the risk of deploying to the wrong environment and contain the blast radius of incidents.
