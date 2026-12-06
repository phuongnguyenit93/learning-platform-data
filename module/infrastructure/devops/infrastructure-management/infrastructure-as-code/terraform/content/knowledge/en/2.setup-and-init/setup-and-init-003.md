# Choosing a Practice Provider and Preparing Required Credentials

When working with Terraform, a provider is the component that connects Terraform to the API of a platform or service. A provider offers resources to create and manage objects, along with data sources to read existing information. Choosing the right provider and preparing the right access identity allow the configuration to initialize, plan, and deploy within a well-defined environment.

Within the scope of infrastructure management with Terraform, providers must be distinguished from backends. A provider interacts with target resources such as networks, virtual machines, DNS, or storage services. A backend determines where Terraform stores state and how runs access that state. A project can use the AWS provider while storing state in a remote backend; these two configurations address two separate responsibilities.

## Objectives

After this lesson, learners will be able to:

- Choose a provider based on the practice platform, accessibility, documentation, and version requirements.
- Declare the provider source and version constraints in a Terraform configuration.
- Prepare appropriate credentials for personal environments or CI/CD.
- Verify identity and account scope before running `terraform plan`.
- Protect credentials and state while working.

## 1. Identifying the right provider

Each provider has its own source address, publisher, documentation, and set of resources/data sources. For example, the AWS provider has the address `hashicorp/aws`; the Azure Resource Manager provider has the address `hashicorp/azurerm`; the Google Cloud provider has the address `hashicorp/google`. The full source address typically takes the form `namespace/type` and tells Terraform which plugin to download.

Before choosing, check the following factors:

| Criterion | What to Verify |
| --- | --- |
| Lab objective | Does the provider manage the types of resources you need to learn? |
| Environment | Does the learner have a test account, subscription, or project with appropriate access permissions? |
| Documentation | Is there official documentation for provider configuration, resources, data sources, and authentication? |
| Publisher source | Are the namespace and publisher trustworthy and aligned with the intended platform? |
| Version | Is the provider compatible with the Terraform version and modules being used? |
| Cost and limits | What charges, quotas, or regional limits might test resources incur? |
| Repeatability | Can versions be locked and the same environment reproduced on another machine or in CI? |

Prefer providers maintained by the platform vendor or a reputable organization. Read the documentation page for the exact provider and exact version before using a resource. Resource names can sometimes look similar, yet attributes, resource replacement behavior, and authentication methods can differ across providers.

If the goal is solely to practice syntax or test a small change on a personal machine, you can choose a provider that works with local resources or mock data. This avoids creating a cloud account and limits costs, though it does not replace hands-on practice with IAM permissions, networking, or resource lifecycles on the cloud. When learning real-world infrastructure deployment, choose the platform your team or course uses and use a dedicated sandbox account.

In the following examples, AWS is used for illustration. With Azure or Google Cloud, the workflow remains similar: choose the exact provider, pin the version, prepare an identity with appropriate permissions, verify the target account, and only then plan changes.

## 2. Declaring the provider and locking versions

Terraform declares required providers inside the `terraform` block, within `required_providers`. The `provider` block configures how the provider connects to the platform, such as the deployment region or authentication profile.

Example AWS configuration:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "aws_region" {
  description = "AWS region used for the practice environment"
  type        = string
  default     = "ap-southeast-1"
}

variable "aws_profile" {
  description = "Authenticated AWS CLI profile name"
  type        = string
  default     = "terraform-lab"
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile
}
```

In the example, `source` specifies the provider to download. The constraint `~> 6.0` allows compatible releases in the 6.x branch while avoiding automatic upgrades to major version 7.x. Choose constraints matching the versions tested by your team and supported in provider documentation; do not blindly copy version numbers from another project.

When running `terraform init`, Terraform downloads the provider matching the constraint and creates or updates `.terraform.lock.hcl` to record the selected version along with package verification hashes. Commit `.terraform.lock.hcl` to version control so machines and pipelines use the same provider selection. Only use `terraform init -upgrade` when intentionally updating providers and ready to review changes introduced by the new version.

Values such as region and profile name are not secrets, so they can be placed in configuration variables or appropriate variable files. Credentials must be supplied through the platform's authentication mechanism or a secret store, never written directly into the `provider` block.

## 3. Preparing identity and access permissions

Terraform executes actions using the identity configured for the provider. Therefore, before initializing or planning, clearly determine:

1. **Target account:** which account, subscription, or project will receive the resources.
2. **Execution identity:** which user, role, service principal, or service account will run Terraform.
3. **Required permissions:** whether the identity has sufficient permissions to read the current state and perform the planned operations.
4. **Credential lifetime:** whether credentials expire and how they are refreshed.
5. **Execution environment:** whether a personal machine, CI runner, or cloud workload needs a specific authentication mechanism.

Apply the principle of least privilege: grant only the permissions required for the lab's scope, restrict them to a sandbox account or project, and avoid using full administrator accounts. Separate practice identities from personal administrative identities for easier control and revocation.

### AWS

On a personal machine, AWS IAM Identity Center (SSO) is usually more convenient than creating long-lived access keys. Configure a dedicated profile for the lab:

```bash
aws configure sso --profile terraform-lab
aws sso login --profile terraform-lab
aws sts get-caller-identity --profile terraform-lab
```

The last command returns the account and ARN of the active identity. Verify that the output matches the sandbox account and intended role before running Terraform. The `provider "aws"` block above uses the `terraform-lab` profile; the AWS SDK retrieves the login session from the AWS CLI configuration.

If the environment already sets a default profile, you can omit the `profile` attribute and rely on the standard AWS credential resolution chain. In pipelines, prefer short-lived identities through OIDC or a role assigned to the workload. When access keys are unavoidable, store them in the CI system's secret store with least-privilege permissions; never put key values in source code.

### Azure

On a personal machine, you can log in with the Azure CLI and select the right subscription:

```bash
az login
az account set --subscription "<subscription-id>"
az account show --output table
```

Inspect the output of `az account show` to confirm the tenant and subscription. The `azurerm` provider can use the Azure CLI login session for local development. With AzureRM 4.x, the target subscription must be specified using the `subscription_id` attribute or the `ARM_SUBSCRIPTION_ID` environment variable; for example:

```hcl
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
```

A Subscription ID is not a secret, yet it still needs verification to avoid modifying the wrong environment. In pipelines, prefer workload identity federation or managed identities when supported by the runner platform. If a service principal with a secret must be used, pass the required values via protected environment variables or a secret store; never store secrets in HCL files or the source repository.

### Google Cloud

On a personal machine, you can set up Application Default Credentials (ADC) and the working project:

```bash
gcloud auth application-default login
gcloud config set project "<project-id>"
gcloud config get-value project
```

Verify that the returned project matches the sandbox environment. The Google provider can use ADC to locate credentials. Declare the project and region explicitly in the provider so the configuration directly shows the deployment target:

```hcl
provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}
```

In CI/CD, prefer Workload Identity Federation or service account impersonation. Avoid creating and downloading long-lived JSON keys when federated identity can be used.

Environment variable names, provider attributes, and login workflows can change depending on the provider version or runtime environment. When your configuration differs from the examples, consult the authentication documentation for the exact provider and version locked in your project.

## 4. Protecting credentials and state

Credentials authorize actions on a cloud account. A single leaked access key, client secret, or service account key can lead to unauthorized resource creation, data exposure, or unexpected charges. Follow these principles:

- Never write secrets directly in `.tf` files, committed variable files, or code examples.
- Never pass secrets in command-line arguments where shell history, logs, or process lists can capture those values.
- Use short-lived credentials, SSO, OIDC, or workload identity whenever supported by the platform.
- Store necessary secrets in a secret manager or CI/CD secret store; restrict which people and jobs can read them.
- Revoke or rotate credentials if exposure is suspected or when they are no longer needed.
- Protect state because state can contain sensitive resource attributes and output values.

The `sensitive = true` attribute instructs Terraform to mask values in certain CLI outputs, but it does not encrypt or remove those values from state. Therefore, enforce state access permissions, enable encryption at rest, and use appropriate state locking when multiple people or pipelines operate concurrently.

Minimal `.gitignore` example for a practice directory:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfvars
*.tfplan
```

Do not ignore `.terraform.lock.hcl`: this file enables reproducible provider versions. If you need to share variable structure, you can commit a template file such as `terraform.tfvars.example` with non-sensitive illustrative values, but never commit variable files containing real credentials.

## 5. Checks before planning

Perform the following steps in the root module directory:

1. Log in using the chosen identity and verify the target account, subscription, or project using the platform CLI.
2. Check the profile or authentication mechanism the provider will use. Ensure the login session is still valid.
3. Run `terraform init` to download providers and set up the working directory.
4. Run `terraform fmt -check` and `terraform validate` to detect formatting or configuration errors.
5. Run `terraform plan` and carefully review the actions Terraform proposes.

With AWS, you can verify identity right before planning using:

```bash
aws sts get-caller-identity --profile terraform-lab
terraform init
terraform fmt -check
terraform validate
terraform plan
```

If using Azure or Google Cloud, replace the identity verification step with the corresponding CLI command. Do not proceed simply because login succeeded: confirm both the right account and the right permission scope. When a plan shows unexpected deletions, replacements, or modifications, stop to inspect the configuration, workspace, input variables, and active identity. Only apply after the plan has been reviewed and approved according to the environment's workflow.

## 6. Recognizing common authentication errors

| Symptom | Possible Cause | How to Check and Resolve |
| --- | --- | --- |
| Credentials not found | Not logged in, wrong profile, or provider cannot read the credential source | Check the profile name, log in again, and verify with the platform CLI. |
| Login session expired | SSO or short-lived token has expired | Refresh the login session, then re-run the identity verification command. |
| Access denied or permission denied | Identity is authenticated but lacks permissions for the required action | Verify the role and permission policies; add only the permissions needed for the lab. |
| Resources appear in the wrong region or wrong account | Selected profile, region, subscription, or project is incorrect | Re-check the identity, input variables, and provider configuration before running plan. |
| Failed to download provider | Invalid source address, version constraint, or restricted connectivity to the registry | Check `required_providers`, lock file, proxy settings, and registry access. |

Do not resolve errors by arbitrarily escalating permissions to administrator or deleting the lock file. First determine whether the error belongs to identity, permissions, provider configuration, or plugin download; then fix the root cause and re-run the checks.

## 7. Practice exercise

Suppose you are tasked with preparing an AWS sandbox environment in the Singapore region (`ap-southeast-1`). Complete the following requirements:

1. Confirm the AWS sandbox account and role assigned for this lesson.
2. Create a `terraform-lab` profile using AWS IAM Identity Center, log in, and verify with `aws sts get-caller-identity`.
3. Declare the `hashicorp/aws` provider, set a version constraint, and configure the `ap-southeast-1` region.
4. Run `terraform init`, inspect `.terraform.lock.hcl`, and ensure this file is tracked by Git.
5. Run `terraform fmt -check`, `terraform validate`, and `terraform plan`.
6. Record the account, role, region, provider version, and plan output; do not include tokens or secrets in the report.

If you do not have an AWS sandbox account, complete the provider declaration using a platform you have access to, or use a local provider to practice the `init` and `validate` workflow. Explicitly note your environment's limitations so others do not mistake syntax validation results for cloud access verification.

## Self-check

- How do a provider and a backend differ in responsibility?
- Why is it necessary to declare `source` and a version constraint inside `required_providers`?
- What role does `.terraform.lock.hcl` play when multiple machines run the same project?
- Before running `terraform plan`, what information about identity and target account must be verified?
- Why is `sensitive = true` insufficient to protect secrets and state?
