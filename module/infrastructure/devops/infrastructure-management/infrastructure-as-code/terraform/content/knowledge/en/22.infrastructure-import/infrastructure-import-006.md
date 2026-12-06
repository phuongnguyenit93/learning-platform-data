# Using Config Generation When Appropriate and Reviewing the Output

## Objectives

When taking over existing infrastructure, teams often know which real resources are running but lack complete HCL for Terraform to manage them. Writing all configuration manually can be time-consuming and prone to missing important attributes. Terraform supports generating initial configuration for certain imported resources, giving operators a starting point from data read by the provider. The generated configuration still needs to be inspected, standardized, and checked against the desired architecture before applying.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module guides practical infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. Within the `Infrastructure Import` chapter, this lesson focuses on config generation in the import workflow and how to review the output so the final configuration accurately reflects ownership, security, and operational conventions.

After completing this lesson, you can:

- Explain how config generation supports onboarding existing resources.
- Distinguish between `import` blocks, `terraform import`, and `terraform plan -generate-config-out`.
- Identify prerequisites before asking Terraform to generate HCL.
- Generate initial configuration for imported resources using Terraform 1.5 and later.
- Read and edit Terraform-generated HCL to match team module standards.
- Spot hardcoded values, redundant attributes, sensitive data, and incorrect references.
- Verify the plan after review to avoid unintended creations, replacements, or deletions.
- Plan safe imports into the right backend, workspace, and state owner.

## What problem does config generation solve?

Import brings a real resource into Terraform state so Terraform starts tracking it. However, state and HCL are two different components:

- State stores the mapping between a resource address and a real resource along with attributes recorded by the provider.
- HCL describes the desired state and the attributes Terraform should manage in subsequent plan runs.

If you only import a resource without a corresponding resource block, state may know the resource ID, but the configuration does not yet describe it. With Terraform versions that support config generation, you can combine an `import` block with `terraform plan -generate-config-out=...` so Terraform reads resource information from the provider and produces initial HCL.

The generated HCL is a draft based on data returned by the provider and the resource schema. It reduces manual typing, but does not know full architectural intent, naming conventions, module boundaries, or organizational policies. Operators must review and edit it before using it as standard configuration.

## Distinguishing the three import mechanisms

| Mechanism | Role | Generates HCL? | When to use? |
|---|---|---|---|
| `import` block | Declares the resource address and ID to import in configuration | Does not auto-generate HCL if the resource block already exists; can combine with `-generate-config-out` when no block exists yet | Declarative import workflows in HCL, reviewable via plan/apply |
| `terraform import` CLI | Writes an existing resource mapping into state | No | When the resource block is already written and you need to import directly into state |
| `terraform plan -generate-config-out=FILE` | Generates resource configuration for import targets lacking HCL | Yes | When you need Terraform to create an initial HCL draft from provider data |

The `terraform import` CLI does not automatically create resource blocks. Conversely, `-generate-config-out` is a `terraform plan` option that requires an `import` block specifying the target and ID so Terraform knows which resource to read and generate configuration for.

## Version prerequisites and limitations

Config generation via `-generate-config-out` is available starting in Terraform 1.5.0. The configuration must use a provider and resource type that support import. The provider must know how to read the resource by import ID and return the attributes needed to build configuration.

Before starting, check:

1. Terraform CLI version meets the requirement, at least 1.5.0 for this workflow.
2. Provider source and version constraint match the resources to import.
3. Provider documentation confirms the resource type supports import and a valid ID format.
4. Credentials have read permissions on the resource and point to the right account/region.
5. The resource is not already managed by another state, or an ownership transfer plan is in place.
6. The current backend/workspace is where the state owner expects to manage the resource.
7. State is backed up and the team can prevent concurrent changes during the import window.

Not every provider resource supports import in the same way. Some resources use a single ID, while others use a composite ID made of multiple components. Do not guess the ID format from the resource name; look up the import documentation for the exact pinned provider version.

## Preparing the root module and backend

Example root module using the AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0"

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

Before importing, verify the provider is accessing the right account and region. With multiple provider aliases, the import block can specify the corresponding provider configuration:

```hcl
import {
  to       = aws_instance.legacy_api
  id       = "i-0123456789abcdef0"
  provider = aws.production
}
```

The example above assumes the root module has declared the `aws.production` provider alias. If `provider` is omitted, the import block uses the appropriate default provider configuration. Do not rely solely on an alias name to conclude the account is right; verify identity and region using the provider's verification mechanism.

The backend must be where the owner expects to manage the resource. If using a remote backend, verify the key, workspace, access permissions, and locking. Avoid importing into a temporary local state and then forgetting to migrate state to the official backend.

## Workflow for generating configuration with an import block

Suppose an EC2 instance already exists with ID `i-0123456789abcdef0`, but the root module does not yet have a resource block describing it.

### Step 1: Declare the import block

In an HCL file, add:

```hcl
import {
  to = aws_instance.legacy_api
  id = "i-0123456789abcdef0"
}
```

`to` is the resource address Terraform will manage after import. The address must be valid for the root module structure and may include a module path or instance key/index when importing into a specific instance. `id` is the import ID as defined by the provider.

Example importing into a module:

```hcl
import {
  to = module.application.aws_instance.api
  id = "i-0123456789abcdef0"
}
```

The target module must exist in the configuration and the resource address must match the resource type/name inside the module. If the module uses `count` or `for_each`, the target address must specify the corresponding instance.

### Step 2: Generate configuration

Run from the root module:

```shell
terraform init
terraform plan -generate-config-out=generated.tf
```

Terraform reads the import block, queries the provider, and writes HCL for import targets without a resource configuration into `generated.tf`. The output path must point to a file that does not already exist; if a file already exists, choose a new filename to avoid overwriting existing content.

The plan command also displays the import plan and expected Terraform changes. Generating the configuration file does not apply the import and does not recreate cloud resources. Read the generated file before deciding on the next step.

### Step 3: Read and standardize HCL

Open `generated.tf` and compare it against the real resource. Check resource type, provider, resource name, required arguments, optional arguments, and values read by the provider. Convert appropriate values into input variables or locals if reuse is needed.

Do not assume every attribute in the generated file should stay as-is. Some values are defaults, computed, environment-specific, or misaligned with team configuration standards. Conversely, do not delete important attributes just to make the file shorter; changes can cause the plan to propose updating or replacing the resource.

### Step 4: Re-run plan after editing

After standardizing the configuration, run again:

```shell
terraform fmt -recursive
terraform validate
terraform plan
```

Carefully read the final plan. The goal of import is to bring the existing resource into state and have the configuration describe the desired state accurately. If the plan proposes creating another resource, changing unwanted attributes, replacing, or destroying, stop to find the root cause before applying.

### Step 5: Apply to complete the import

Once the plan is reviewed and approved, run:

```shell
terraform apply
```

Terraform executes the import per the import block and updates state. The real resource is not recreated simply from being imported; however, if the plan contains other update or replacement actions, they can still be executed on apply. Ensure the final plan contains only approved actions.

After apply, inspect state and create a fresh plan to confirm configuration and state have converged. The import block can be retained as declarative history or removed after import completes, depending on repository convention; the resource block must remain so Terraform continues managing the resource.

## Example generated configuration and how to review it

Suppose the provider reads an existing EC2 instance. The generated HCL might contain attributes similar to:

```hcl
resource "aws_instance" "legacy_api" {
  ami                         = "ami-0123456789abcdef0"
  instance_type               = "t3.small"
  subnet_id                   = "subnet-0123456789abcdef0"
  vpc_security_group_ids      = ["sg-0123456789abcdef0"]
  associate_public_ip_address = false

  tags = {
    Environment = "prod"
    Name        = "legacy-api"
    Owner       = "platform"
  }
}
```

This is an illustrative example; actual configuration is generated by the provider and may have many other attributes depending on the resource/provider version. During review, it can be standardized into:

```hcl
variable "api_ami_id" {
  description = "Approved AMI for the API."
  type        = string
}

variable "private_subnet_id" {
  description = "Private subnet dedicated to the API."
  type        = string
}

resource "aws_instance" "legacy_api" {
  ami                         = var.api_ami_id
  instance_type               = "t3.small"
  subnet_id                   = var.private_subnet_id
  associate_public_ip_address = false

  vpc_security_group_ids = [aws_security_group.api.id]

  tags = {
    Environment = var.environment
    Name        = "legacy-api"
    Owner       = "platform"
  }
}
```

In the standardized configuration, the subnet ID is replaced with an input variable and the security group ID is replaced with a reference to a resource managed in the same root module. Only make such substitutions when the referenced values genuinely represent the exact same existing resources. If `aws_security_group.api` is not yet imported or properly created, the plan may propose creating a new one and altering the instance's connectivity.

## Checklist for reviewing generated configuration

### 1. Resource address and identity

- Does the resource type match the real resource type?
- Does the resource name follow naming conventions?
- Are the module path, `count` index, or `for_each` key accurate?
- Does the import ID point to the right resource in the expected account/region?
- Is the resource already managed by another state?

### 2. Provider and environment

- Are the provider source and version correct?
- Does the provider configuration/alias point to the right account, project, or subscription?
- Is the region/location correct?
- Are the backend, state key, and workspace the official state owner?
- Does the identity have sufficient permissions to read the resource and write state?

### 3. Generated attributes

- Do required attributes have values?
- Which values are merely defaults returned by the provider/API?
- Are there computed-only attributes or ones that should not be declared directly?
- Should any IDs, ARNs, subnets, security groups, or references be turned into resource/data source references?
- Should any environment-specific attributes become variables/locals?
- Does any configuration conflict with current security or architectural standards?

### 4. Security and sensitive data

- Does the generated HCL contain passwords, tokens, private keys, or connection strings?
- Are any sensitive outputs or variables exposed in plans/logs?
- Should a secret manager or workload identity be used instead of hardcoded values?
- Are state and saved plans stored in a backend with appropriate encryption and access control?
- Does the generated file accidentally contain data that should not be committed?

### 5. Lifecycle and plan impact

- Does any attribute force the resource to be replaced?
- Are there changes to networking, IAM, encryption, backups, or public exposure?
- Are any `ignore_changes` or `prevent_destroy` rules added, and is the reason clear?
- Does the plan propose destroying or creating other resources beyond the import targets?
- Are dependencies properly expressed using references?

## When should you use config generation?

This feature is helpful when:

- Multiple resources of the same type need onboarding and writing initial HCL manually is time-consuming.
- The provider returns enough attributes to produce a reviewable initial configuration draft.
- The team lacks HCL yet has verified the exact resource addresses and import IDs.
- You need to inventory existing resources and gradually standardize them into modules.
- You want to reduce typos when copying attributes or IDs from the cloud console.

Do not rely entirely on generated configuration when:

- The resource/provider has limited import support or cannot read back critical attributes.
- The resource has complex dependencies and needs module design before importing.
- Generated HCL contains many unsuitable environment-specific values or sensitive data.
- The team has not established ownership or the resource is managed by another tool/state.
- You need a minimal configuration adhering to internal standards that provider output cannot reflect.

In such cases, you can use the generated output as reference material, or write resource blocks according to a reviewed design and import using import blocks or CLI.

## Comparing import blocks with the terraform import CLI

### Import block

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-existing-logs"
}
```

Then generate a plan and apply following the standard workflow. Import blocks can be reviewed in pull requests, support multiple imports in a single configuration, and can be combined with HCL generation when resource blocks do not yet exist.

### CLI import

```shell
terraform import aws_s3_bucket.logs company-existing-logs
```

The CLI command writes the resource into state at the specified address. The resource block must exist in the configuration beforehand. This command does not generate HCL and does not run a full review plan before writing state. After importing, run plan to check whether the configuration matches actual state.

Neither approach creates real resources. Both require the right provider, account, region, backend, and import ID. Import blocks are generally more convenient for reviewed change workflows and automation; CLI import can suit special operational tasks or controlled migration workflows.

## Mistakes to avoid

### Applying generated configuration immediately

Generated HCL reflects the state read by the provider, but may include defaults or settings misaligned with current standards. Applying immediately without review can cause Terraform to update real resources to the generated values.

### Confusing import with resource creation

Import only records an existing resource into state. If the plan includes unintended create/update/replace/destroy actions, review configuration and dependencies. Do not use import as a substitute for provisioning workflows.

### Importing the same resource into multiple states

A resource should have one state owner. Importing the same ID into two states can cause two root modules to manage one resource and produce conflicting plans. Check ownership before importing.

### Believing generated configuration is already optimal

The provider does not know your organization's module conventions, naming, variables, tagging, security policies, or state boundaries. Generated HCL is only a starting point; reviewers must standardize it to match architecture and operational responsibilities.

### Deleting attributes without checking the plan

An attribute that looks redundant may cause the provider to apply a different default or alter the resource lifecycle. After each HCL edit, run plan and examine the diff carefully before applying.

## Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `-generate-config-out` does not create a file | No eligible import block or the resource already has configuration | Check `import.to`, resource address, and existing HCL status |
| Terraform reports output file already exists | `-generate-config-out` path points to an existing file | Pick a new filename; do not overwrite configuration under review |
| Invalid import ID | Wrong ID format or wrong resource type | Look up import docs for the exact provider version |
| Provider cannot read resource | Wrong account/region, missing permissions, or API lacks read support | Verify identity, region, IAM, and provider import capability |
| Generated config has many hardcoded values | Provider returned specific values from the resource | Convert environment values to variables/locals and review references |
| Plan proposes replace after generating HCL | Generated config mismatches immutable attributes or normalized values are wrong | Stop apply, cross-check provider schema and actual state |
| Plan proposes creating a new resource | Wrong resource address, mismatched import block, or resource missing from state | Check `to`, import ID, backend/workspace, and ownership |
| Resource already managed by another state | Duplicate ownership import | Stop; plan a state transfer/handover before importing |
| Secrets appear in file or logs | Provider returned sensitive data or raw outputs | Limit storage/display, use secret managers, and protect artifacts/state |

## Import and review workflow in CI/CD

A controlled automated workflow may include:

1. A pull request declares the import block and rationale for onboarding the resource.
2. The pipeline initializes the right backend/workspace and provider identity.
3. A job generates a plan with `-generate-config-out` if the resource lacks HCL.
4. Generated configuration is saved as an artifact or added to the pull request for review per team workflow.
5. Reviewers standardize HCL, verify resource addresses, IDs, accounts, regions, and security attributes.
6. The pipeline re-runs `fmt`, `validate`, and plan after edits.
7. An approval gate verifies there are no changes outside the import scope.
8. Apply the exact reviewed plan to complete the import and write state.
9. Run a verification plan after apply; document the state owner and remove temporary generated files if no longer needed.

Do not let the pipeline auto-apply on the initial config generation run. Plan artifacts, state, and generated files may contain sensitive information; restrict read access and retention duration. If committing generated files, review contents first and do not push raw artifacts containing secrets into the repository.

## Self-check

1. Does the `terraform import` CLI automatically generate resource blocks?
2. What information does `terraform plan -generate-config-out=...` need from an import block?
3. Why should the output file for `-generate-config-out` be a file that does not already exist?
4. Which attributes in generated HCL must be reviewed before applying?
5. Why is it necessary to verify backend, workspace, provider identity, and import ID before importing?
6. What can happen if you apply generated configuration without checking the plan?
7. Why should you not import the same resource into two states?
8. After editing generated configuration, which verification steps should you re-run?

You complete this lesson when you can choose the right import workflow, generate configuration when appropriate, review and standardize HCL, and prove via plan that Terraform will take ownership of existing resources without introducing unintended changes.

In the Terraform module, config generation accelerates the initial phase of infrastructure onboarding, yet final configuration quality still depends on review. Verify the right resource and state owner, generate HCL as a draft, standardize to module contracts and organizational policies, and only apply when the plan reflects the exact approved actions.
