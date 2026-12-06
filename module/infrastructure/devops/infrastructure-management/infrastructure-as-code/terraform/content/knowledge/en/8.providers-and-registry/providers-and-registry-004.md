# Configuring Providers and Separating Configuration from Credentials

## Providers Connect Terraform to Platforms

Terraform uses providers to communicate with the APIs of the platforms or services managed by the configuration. Providers supply resource types to create, update, read, and delete resources, as well as data sources to query information. For example, the AWS provider interacts with AWS services; the Kubernetes provider interacts with the Kubernetes API; a DNS provider can manage records with a DNS vendor.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, a provider serves as the bridge between HCL configuration and actual infrastructure. When declaring a provider, distinguish between two categories of information: operational configuration such as region, endpoint, or target project; and credentials proving Terraform is authorized to access them. Separating these two categories enables the same configuration to run on developer machines, CI/CD pipelines, and production environments without embedding secrets in source code.

A provider configuration is typically placed in the root module:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  description = "AWS region used to deploy resources."
  type        = string
}

provider "aws" {
  region = var.aws_region
}
```

The `required_providers` block declares which provider to install and its source and version. The `provider "aws"` block configures how the provider operates, in this example specifying the region. The two blocks have distinct roles: `required_providers` identifies the plugin; `provider` supplies configuration parameters to that plugin.

## Distinguishing Provider Configuration and Credentials

Not every attribute inside a provider block is a secret. They can be divided into two groups:

| Group | Examples | Appropriate Management Method |
|---|---|---|
| Operational parameters | Region, project ID, endpoint, namespace, default tags | Declare in HCL or pass via input variables per environment |
| Credentials | Access keys, secret keys, tokens, passwords, service-account key contents | Obtain from credential chain, workload identity, secret store, or protected runtime environment |

For example, `region = "ap-southeast-1"` is generally not a secret. It specifies where the provider operates. Conversely, `secret_access_key` or a bearer token is a credential; it should not be written directly into the provider block, `.tfvars` files, committed configuration files, or commands that might be recorded in shell history.

An unsafe way to write this is:

```hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA..."
  secret_key = "plain-text-secret"
}
```

This code risks exposing secrets in Git history, repository clones, code reviews, logs, and configuration backups. Deleting the secret from the latest version of the file does not remove it from committed history. If a key has been exposed, revoke or rotate it through the IAM system and check where the secret may have been copied.

## Letting the Provider Discover Credentials Automatically

Many providers rely on standard platform SDKs or authentication mechanisms. When credentials are not passed directly in HCL, the provider can locate them from the runtime environment, user profiles, temporary tokens, or workload-attached identities. Exact behavior depends on the provider and SDK; consult the documentation for the provider you use.

With the AWS provider, a minimal configuration may declare only the region:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Terraform does not need access keys inside the configuration. When running on a local workstation, the AWS SDK can use a profile configured via the AWS CLI or environment variables supplied to the process. Inside AWS environments, the provider can obtain identity from an IAM role attached to an EC2 instance or ECS task. In CI/CD, OIDC or workload identity mechanisms can be used to obtain temporary credentials.

### Using Named Profiles for Local Development

A named profile allows developers to choose an account or role configured in the AWS CLI. HCL references only the profile name and contains no access keys:

```hcl
variable "aws_profile" {
  description = "AWS profile name configured on the developer workstation."
  type        = string
  default     = "dev"
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile
}
```

Profile credentials are stored outside the repository using the AWS CLI's mechanism, typically in the user's configuration directory. Do not commit personal credential files. In pipelines, do not assume a workstation profile exists; configure runner identity using the mechanism intended for CI.

You can set `AWS_PROFILE` in the runtime environment to choose which profile the SDK uses. If HCL already specifies `profile`, understand how the provider and SDK prioritize settings; avoid setting multiple conflicting configuration sources that make identity resolution unpredictable.

## Using Environment Variables and Secret Stores

When a provider supports reading credentials from environment variables, CI systems or secret management tools can inject credentials into the Terraform process at runtime. For the AWS SDK, common variables include `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN` for temporary credentials. Variable names and precedence rules may vary across providers.

Example where the provider still contains no secrets:

```hcl
provider "aws" {
  region = var.aws_region
}
```

In development environments, users can set environment variables in their terminal session or use an AWS CLI profile. In CI/CD, the pipeline platform's secret store can supply credentials to the job. Do not print variable values to logs, and do not enable debug modes that output authentication headers unless log storage and read access are secured.

Do not confuse provider environment variables with Terraform input variables. `TF_VAR_name` assigns a value to an input variable named `name`; whereas `AWS_ACCESS_KEY_ID` or equivalent variables are mechanisms the AWS SDK/provider reads for authentication. Both mechanisms can coexist, serving different purposes.

If a secret must be passed via an input variable, set `sensitive = true` so Terraform masks the value in certain outputs:

```hcl
variable "api_token" {
  description = "Token used to authenticate with an external service."
  type        = string
  sensitive   = true
}
```

The `sensitive` attribute only controls how Terraform displays the value in certain UIs and messages. It does not encrypt the variable, does not prevent the value from being written into state or plan files, and does not replace a secret manager. Prefer letting the provider obtain credentials from the environment's authentication mechanism rather than passing secrets via configuration variables whenever the provider supports it.

## Prefer Temporary Identities and Workload Identity

Long-lived keys typically have a broad blast radius and must be protected and rotated periodically. Where supported by the system, prefer short-lived identities bound to users or workloads:

- **Developer machines:** users sign in via SSO tools or the platform CLI, after which the provider uses a profile or short-lived token.
- **VMs or containers running in the cloud:** attach an IAM role or workload identity to the workload, grant only required permissions, and let the SDK fetch temporary credentials.
- **CI/CD:** use OIDC federation or an equivalent mechanism so the runner exchanges a job token for temporary cloud permissions. Avoid storing long-lived access keys as static secrets whenever possible.

Example AWS provider assuming a deployment role:

```hcl
variable "deployment_role_arn" {
  description = "Role ARN that the current identity is allowed to assume."
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.deployment_role_arn
    session_name = "terraform-deployment"
  }
}
```

In this example, `role_arn` and `session_name` are routing and session-identification details, not secrets. The provider still needs a valid source identity from a profile, environment, or workload identity to be permitted to assume the role. The target role needs a trust policy allowing the source identity to assume it, and the role's policy should grant only permissions required for the deployment scope.

OIDC does not mean Terraform creates an identity on its own. The CI platform issues a token to the job, the cloud verifies the issuer, audience, and claims against the trust policy, and then issues temporary credentials. Restrict which repositories, branches, environments, or workflows are allowed to obtain permissions; do not grant production access to every pipeline or branch.

## Configuring Multiple Accounts or Regions with Aliases

A root module may need multiple configurations of the same provider, such as deploying to two regions or two accounts. Use `alias` to create separate provider configurations:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "secondary" {
  provider = aws.secondary
  bucket   = var.secondary_bucket_name
}
```

A provider without an alias is the default configuration. A resource uses the default configuration if `provider` is omitted; the `secondary` resource explicitly selects `aws.secondary`. An alias only specifies which provider configuration is used—it does not create a new provider plugin and does not change the provider source address in `required_providers`.

Across multiple accounts, each alias can assume a different role:

```hcl
provider "aws" {
  region = var.primary_region

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias  = "security"
  region = var.security_region

  assume_role {
    role_arn = var.security_role_arn
  }
}
```

Role ARNs can be passed through environment-specific variables; source credentials are still provided by a profile, environment, or workload identity. Carefully review which resources belong to which account and region to avoid creating resources in an unintended environment.

## Passing Provider Configurations to Child Modules

Typically, the root module declares and owns provider configurations and passes them down to child modules. A child module declares the providers it requires in `required_providers`; it should not manage its own credentials or embed authentication details inside module code.

Example child module `modules/storage` using only the default AWS provider:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_s3_bucket" "this" {
  bucket = var.bucket_name
}
```

The root module passes the configured provider:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws = aws
  }

  bucket_name = var.bucket_name
}
```

When a child module needs multiple configurations of the same provider type, it declares `configuration_aliases` in `required_providers`, and the root module maps each alias through the `providers` argument. Explicit passing lets the parent module decide the account, region, and identity used for each child module.

Do not place access keys or tokens inside child module source code. Modules may be reused across teams and environments; receiving provider configurations from the calling module allows each environment to apply its own authentication mechanism without editing module code.

## Provider Configuration Must Be Available Before Creating Resources

Terraform requires provider configuration to read data sources and plan resources. Therefore, provider configuration parameters must be available during the phase when Terraform initializes and evaluates providers. You cannot take an attribute created only by a resource during the same `apply` and use it to configure the provider needed for that very `apply`.

For example, the region should come from an input variable or environment configuration:

```hcl
variable "aws_region" {
  type = string
}

provider "aws" {
  region = var.aws_region
}
```

Do not design a provider based on `aws_ssm_parameter.region.value` if that data source or resource can only be read after the AWS provider itself has been configured. Supply required routing parameters as root module inputs or split the workflow into clearly configured stages/modules.

## Controlling Permissions and Credential Scope

Separating credentials from HCL is only one part of security. The identity used by the provider still needs appropriate permissions:

- Grant least privilege for the resource and data source operations actually needed.
- Separate read-only roles, deployment roles, and administrative roles; avoid using one full-admin credential for all pipelines.
- Scope assume-role trust policies by allowed source identity, account, repository, branch, or environment.
- Rotate and revoke credentials if compromise is suspected; prefer short-lived tokens over long-lived keys.
- Monitor platform audit logs to see which identity executed operations and when.
- Do not share personal profiles or user credentials across a team.

If a provider uses multiple authentication sources, verify the final identity Terraform is actually using. You can verify via platform CLI commands or identity tools before running `terraform plan`. This is especially important when developer machines have multiple profiles or runners have a default attached role.

## Protecting State, Plans, and Logs

Provider credentials are usually pulled from the environment or SDK, yet other sensitive values read or generated by providers can still be stored in state. Plan files can also contain configuration data and sensitive values. Marking a value `sensitive` does not remove it from these artifacts.

Therefore, when operating Terraform:

- Use a remote backend with encryption and access control; enable state locking if the backend supports it.
- Restrict read permissions on state, plan files, and pipeline artifacts according to least privilege.
- Do not commit `terraform.tfstate`, state backups, plan files, credential files, or tokens.
- Do not print environment variables containing credentials or enable debug logging in environments with live data unless logs are protected.
- Delete or expire artifacts containing sensitive data per organizational retention policies.
- Check outputs, error messages, and external program logs as well; they can inadvertently include tokens or account details.

## Practical Workflow for Verifying Provider Configuration

A sound workflow for a project can include:

1. Declare `required_providers` with the chosen source address and version constraint.
2. Put non-secret parameters such as region or project into per-environment input variables.
3. Declare providers in the root module and use credential chains, profiles, or workload identity for authentication.
4. For multi-account or multi-region environments, create aliases and pass providers explicitly to child modules.
5. Verify the current identity using the platform CLI before running Terraform.
6. Run `terraform init`, `terraform fmt -check`, `terraform validate`, and `terraform plan`.
7. Review target account, region, permissions, and planned changes; apply only through approved pipelines or approval workflows.

Example general verification commands:

```bash
terraform init
terraform fmt -check
terraform validate
terraform providers
terraform plan
```

These commands do not by themselves prove the credentials have permission to perform every operation. `plan` may need API access to refresh state or read data sources; missing permissions will surface as provider/API errors. Verify identity and permissions in the target environment before approving `apply`.

## Common Errors and How to Handle Them

**Provider cannot find credentials.** Check profiles, environment variables, CLI login sessions, or runner workload identity. Confirm the Terraform process actually receives that credential source and no incorrect profile setting is present.

**Provider authenticates to the wrong account.** Check the selected profile, assumed role, and current identity with the platform CLI. In multi-alias setups, confirm each alias points to the right role and region.

**Access denied during plan or apply.** Identify the denied API and action, then grant the minimum necessary permissions to the corresponding role. Do not resolve the error by granting full administrator privileges without clear justification.

**Credential exposed in Git or logs.** Revoke or rotate the credential immediately, inspect repository history and related artifacts/logs, then switch to a secret store or temporary identity. Simply deleting the secret line in a new commit is not enough.

**Child module does not receive the provider alias.** Check whether the child module declared `configuration_aliases` and whether the root module mapped configurations correctly via the `providers` argument.

**Provider cannot use a value from a new resource.** The provider must be configured before Terraform creates resources. Supply needed parameters via variables or split deployment into stages with explicit inputs.

## Conclusion

The `provider` block configures how Terraform connects to a platform, while credentials should be supplied by profiles, credential chains, secret stores, or temporary runtime identities. Region, endpoint, and project are operational parameters that can be declared via HCL or input variables; access keys, tokens, and passwords must be protected outside source code. The root module should own provider configurations and pass them down to child modules, using aliases when multiple accounts or regions are required. Combining least privilege, protected state, reviewed plans, and verified identities keeps Terraform infrastructure deployments controlled on both developer workstations and CI/CD.
