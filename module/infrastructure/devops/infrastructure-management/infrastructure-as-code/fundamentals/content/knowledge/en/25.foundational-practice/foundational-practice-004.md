# Practicing Validate, Preview, Apply, and Verify in an Isolated Environment

A reliable Infrastructure as Code (IaC) workflow moves through multiple steps: checking code, previewing changes, applying to the appropriate environment, and verifying results on the actual platform. A successful `terraform apply` command only indicates that the provider completed the operations requested by the tool; it does not prove that resources sit in the right environment, connectivity works, or the application meets requirements.

This lab builds a repeatable deployment lifecycle in an isolated test environment. Learners will confirm identity and scope, validate configuration, generate a plan, review changes, apply the exact previewed plan, inspect resources via API and read/write behavior, assess post-deployment state, and tear down the environment. The goal is to build evidence-based habits at every step and ensure experimental actions never affect production.

## 1. Objectives and Expected Outcomes

After this lab, learners can:

- Prepare a dedicated account/project, backend, and identity for testing.
- Confirm the tool is targeting the right account, region, workspace, and state.
- Run formatting, validation, testing, and policy checks before creating resources.
- Generate a saved plan and distinguish create, update, replace, and delete actions.
- Spot unexpected changes before applying.
- Apply the exact reviewed plan.
- Inspect resource configuration via API and verify real operational flows.
- Run a second plan to verify convergence.
- Tear down resources, verify cleanup, and store evidence.

The expected outcome is a run traceable from commit and inputs to plan, execution identity, created resources, verification results, and cleanup status.

## 2. Lab Scope and Assumptions

The example uses Terraform and AWS S3 to illustrate a resource verifiable through both control-plane APIs and data operations. Equivalent services on another cloud can be substituted while preserving isolation and verification principles.

The environment requires:

- An approved sandbox or test AWS account.
- An approved region.
- A temporary identity with scoped permissions to create, read, and delete lab resources.
- Terraform CLI and AWS CLI installed.
- Providers and modules pinned to versions in the repository.
- A dedicated backend/state key for the lab if using remote state.
- A budget or cost limit appropriate for test resources.

Do not use production accounts, production backends, production credentials, or real data. Do not rely on Terraform workspaces as the sole security boundary: verify separate accounts/projects and backends. If your organization only permits practicing in simulated environments, substitute cloud API calls with mock APIs or an equivalent local environment.

## 3. Preparing Identity and Isolated Environment

Before running Terraform, verify the tool's active identity:

~~~bash
aws sts get-caller-identity
aws configure list
terraform version
~~~

Cross-check the account ID, role or principal, region, and tool version against the assigned sandbox details. Do not proceed if the CLI is using a production profile or role.

For pipelines, prefer short-lived credentials via OIDC/workload identity. For manual operations, use SSO or time-bound role sessions. Never write access keys, secret keys, or session tokens into `.tf`, `.tfvars`, shell scripts, or the repository.

The test identity should only hold permissions needed for the lab. If the exercise creates a bucket, the role needs permissions to manage buckets within sandbox scope; do not grant full account administrator privileges just to avoid permission errors.

## 4. Separating State and Locking Deployment Scope

State links resource addresses in configuration to real resources. Using a dedicated state prevents lab exercises from impacting other environments.

Before running init, confirm:

- Backend and bucket/container storing state.
- Dedicated state key or path for the lab.
- Workspace or environment label.
- State locking mechanism if supported by the backend.
- State read/write permissions for the execution identity.
- Backup, versioning, and retention policies.

Example dedicated state key:

~~~text
training/iac-lab/foundational-practice-004/terraform.tfstate
~~~

The backend should be configured via a secret-free config file or SDK credential mechanisms. If using a local backend for a personal exercise, ensure state is not committed and the directory containing state stays outside public shares.

Never delete state manually without verifying resources. After destroy, state may still exist with zero managed resources; retaining or deleting empty state follows team backend policies and procedures.

## 5. Organizing the Practice Directory

A simple structure:

~~~text
iac-lab/
├── versions.tf
├── provider.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .terraform.lock.hcl
└── tests/
    └── checks.tftest.hcl
~~~

Never commit `terraform.tfstate`, plan files, credentials, or variable files containing secrets. Add these paths to `.gitignore` per repository policy:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
terraform.tfvars
~~~

`.terraform.lock.hcl` should be committed to pin provider selection and checksums. Do not commit the `.terraform/` directory or local state to the repository.

## 6. Declaring Sample Infrastructure with Account Verification

The following example creates a private S3 bucket, enables server-side encryption, and blocks public access. The bucket is uniquely named using `random_id`. A precondition checks whether the current account matches the declared sandbox account.

`versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
~~~

`provider.tf`:

~~~hcl
provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

resource "random_id" "suffix" {
  byte_length = 4
}
~~~

`variables.tf`:

~~~hcl
variable "aws_region" {
  description = "AWS region for sandbox"
  type        = string
}

variable "sandbox_account_id" {
  description = "Approved Account ID for the lab"
  type        = string
}

variable "owner" {
  description = "Team responsible for test resources"
  type        = string
}
~~~

`main.tf`:

~~~hcl
resource "aws_s3_bucket" "lab" {
  bucket = format("iac-lab-%s", random_id.suffix.hex)

  tags = {
    Name        = "iac-foundational-practice"
    Environment = "sandbox"
    Owner       = var.owner
    ManagedBy   = "terraform"
    Exercise    = "foundational-practice-004"
  }

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.sandbox_account_id
      error_message = "The active AWS account is not the approved sandbox account."
    }
  }
}

resource "aws_s3_bucket_public_access_block" "lab" {
  bucket = aws_s3_bucket.lab.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lab" {
  bucket = aws_s3_bucket.lab.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
~~~

`outputs.tf`:

~~~hcl
output "bucket_name" {
  description = "Test bucket name"
  value       = aws_s3_bucket.lab.bucket
}

output "bucket_arn" {
  description = "Test bucket ARN"
  value       = aws_s3_bucket.lab.arn
}
~~~

`terraform.tfvars.example`:

~~~hcl
aws_region         = "ap-southeast-1"
sandbox_account_id = "111122223333"
owner              = "platform-training"
~~~

Replace the account ID with the assigned sandbox value. The `.example` file contains no credentials. Values can be passed via pipeline variables or a properly managed separate `tfvars` file.

Preconditions are an extra guardrail. They do not replace confirming the account prior to running and do not guarantee every resource in a configuration is restricted to the sandbox.

## 7. Checking Code Before Initialization

Run format and validate:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

`terraform fmt -check` detects formatting issues without modifying files. `terraform init -backend=false` downloads and initializes required providers/modules without initializing the declared backend. Once the configuration is valid, the pipeline or operator initializes with the sandbox-dedicated backend.

If the repository has unit tests, Terraform tests, policy-as-code, or security scanning, run them before creating resources. Check at least:

- No unintended public access.
- Required encryption is enabled.
- Owner, environment, and purpose tags are present.
- Providers and modules use approved versions.
- No secrets are hardcoded in code or variables.
- Resources reside in approved regions and accounts.

Do not continue if formatting, validation, tests, or policy checks fail. Understand the errors and fix the configuration before accessing the backend or calling APIs to create resources.

## 8. Initializing the Backend and Verifying State

After checking code, initialize Terraform with the test backend:

~~~bash
terraform init -backend-config=backend-sandbox.hcl
terraform workspace show
terraform state list
~~~

`backend-sandbox.hcl` only contains non-secret configuration such as bucket, key, region, or container name depending on the backend. Credentials should be supplied via CLI/SDK identity.

Verify:

- The backend points to the sandbox-dedicated location.
- The state key does not collide with any other environment.
- The workspace is the expected workspace.
- State does not contain production resources or resources from another lab.
- State locking functions when concurrent processes run.

If the state key already holds unexpected resources, stop and verify their origin before planning. Never switch keys or delete state simply to force a run to start blank.

## 9. Previewing Changes with Plan

Generate a saved plan:

~~~bash
terraform plan -var-file="sandbox.tfvars" -out="sandbox.tfplan"
~~~

Inspect the plan:

~~~bash
terraform show sandbox.tfplan
~~~

The plan should show the resources expected to be created and contain no out-of-scope deletions or replacements. For this example, the bucket, public access block, and encryption configuration should be created.

Before accepting the plan, check:

1. Account, region, backend, and workspace match the sandbox.
2. Bucket name and tags clearly indicate test resources.
3. No resources outside the lab are modified or deleted.
4. Public access block is fully enabled.
5. Server-side encryption is configured.
6. No secrets or sensitive values are exposed in the plan.
7. Quotas, budget, and lifetime are appropriate.

If the plan contains unexpected replacements, deletions, or permission changes, do not apply. Determine the cause, check state and configuration, then generate a new plan.

A saved plan is a sensitive artifact. Store it in an access-controlled location, tie it to the commit SHA and run, set an appropriate retention period, and never commit it to Git. If source code, state, or inputs change after the plan is generated, regenerate the plan and review from scratch.

## 10. Distinguishing Plan Results from Execution Errors

When using `terraform plan -detailed-exitcode`, exit codes mean:

| Exit code | Meaning |
|---:|---|
| 0 | Plan succeeded with no changes |
| 1 | Error generating plan |
| 2 | Plan succeeded with changes |

Pipelines must handle exit code 2 as a plan with changes, not confuse it with an error. Exit code 1 requires stopping and investigating.

A plan with no changes indicates configuration has converged according to the data the provider could read at that time. It does not prove the application functions properly or all dependent services are healthy.

## 11. Applying the Exact Previewed Plan

Once the plan is reviewed and approved, apply the saved plan:

~~~bash
terraform apply sandbox.tfplan
~~~

Using a saved plan ensures apply executes the reviewed actions. If Terraform reports the plan is stale or state has changed, do not force an apply; generate a new plan and review again.

In pipelines, associate the plan artifact with:

- Commit SHA and repository.
- Pipeline run ID.
- Backend, workspace, and account/project.
- Region and identity generating the plan.
- Creation timestamp and artifact digest.
- Reviewer/approver.

The apply job must verify the artifact is the exact approved artifact. Never use a plan from an untrusted pull request or another run sharing the same filename.

## 12. Verifying Resources via Terraform Outputs and API

After apply, read outputs:

~~~bash
terraform output
terraform output -raw bucket_name
terraform output -raw bucket_arn
~~~

Verify identity is still the sandbox:

~~~bash
aws sts get-caller-identity
~~~

Then inspect actual configuration via API:

~~~bash
BUCKET_NAME="$(terraform output -raw bucket_name)"

aws s3api get-public-access-block --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-location --bucket "$BUCKET_NAME"
~~~

Cross-check results against requirements:

- All four public access block attributes are enabled.
- Bucket has server-side encryption with the desired algorithm.
- Bucket resides in the expected region.
- Tags and resource name identify test purpose.

Outputs show the values Terraform manages and exposes. APIs verify actual control-plane status. Both sources should be cross-checked to catch provider bugs, wrong accounts, or configuration discrepancies.

## 13. Testing Actual Read/Write Behavior

A properly configured resource still needs verification from the client's perspective. For the test bucket, create a text file containing no sensitive data:

~~~bash
printf "IaC integration probe\n" > integration-probe.txt

BUCKET_NAME="$(terraform output -raw bucket_name)"

aws s3api put-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt \
  --body integration-probe.txt

aws s3api get-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt \
  downloaded-probe.txt

cmp integration-probe.txt downloaded-probe.txt

aws s3api delete-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt
~~~

These steps verify the test identity can write, read, and delete objects. If an application needs read-only or write-only permissions, test using the application's actual runtime role rather than a broad deployment role.

Test prohibited actions as well where appropriate—for example, confirming the runtime identity cannot delete the bucket or alter the bucket policy. Never perform destructive tests on shared resources.

If a lab enables versioning, both object versions and delete markers must be deleted before destroying the bucket. The example above disables versioning to keep cleanup simple.

## 14. Verifying Post-Deployment Convergence

After API and behavior verification, run plan again:

~~~bash
terraform plan -var-file="sandbox.tfvars" -detailed-exitcode
~~~

The expected result is exit code 0, meaning no further changes are needed under current configuration and provider-read status.

If changes still appear:

- Identify which attributes differ.
- Classify true drift, computed values, dynamic values, or API normalization.
- Check if another controller manages those attributes.
- Check if the provider reads status consistently.
- Do not add `ignore_changes` solely to produce an empty plan.

A converged environment is one where configuration and managed state agree under defined ownership. It does not mean every operational metric or dynamic value must remain static.

## 15. Practicing Controlled Drift Detection

If your organization permits drift testing in the sandbox, choose a low-risk, reversible attribute such as a descriptive tag. Record the original value, change it via test API or console, then run:

~~~bash
terraform plan -refresh-only
~~~

This command shows how state needs to be updated to reflect the status just read from the platform; it does not restore the resource to the code configuration.

Next, run a normal plan to see what Terraform proposes to bring actual state back to declared configuration. If the manual change is accepted, update the source code through the review workflow and generate a new plan. If unapproved, restore configuration using a reviewed plan.

Never perform drift tests by opening public access, modifying admin IAM, deleting data, or editing out-of-scope resources. If you lack permissions for drift testing, simply read a refresh-only plan and analyze any existing discrepancies.

## 16. Handling Apply or Check Failures

An apply can stop mid-way due to timeouts, throttling, quotas, API errors, or lost connections. Some operations may have succeeded before the tool reported an error.

Handling procedure:

1. Save the error, exit code, timestamp, and pipeline run ID.
2. Check current state and resource status via API.
3. Determine which operations completed and which did not.
4. Do not recreate resources manually without verifying whether they exist.
5. Generate a new plan to reconcile configuration, state, and reality.
6. Review remaining actions before proceeding.
7. If orphaned resources exist, import or decommission them through a controlled workflow.

If behavioral tests fail while resource configuration is correct, investigate networking, IAM, endpoints, DNS, or runtime identity. Do not conclude IaC is wrong from a single application bug; nor mark success simply because apply completed.

## 17. Tearing Down the Environment and Verifying Cleanup

After completing tests, delete test resources. Before destroying:

- Confirm the right account, backend, workspace, and state key.
- Verify the bucket contains no objects or versions to keep.
- Read the destroy plan to know exactly which resources will be deleted.
- Ensure no shared or production resources appear in the plan.

Create and preview the destroy plan:

~~~bash
terraform plan -destroy -var-file="sandbox.tfvars" -out="destroy.tfplan"
terraform show destroy.tfplan
~~~

If the scope is right, apply the plan:

~~~bash
terraform apply destroy.tfplan
~~~

Then check state:

~~~bash
terraform state list
~~~

For a root module containing only lab resources, the managed resource list should be empty. Check inventory/API further to confirm the bucket has been deleted:

~~~bash
aws s3api list-buckets \
  --query "Buckets[?starts_with(Name, 'iac-lab-')].Name" \
  --output text
~~~

If the account holds other lab buckets, filter by the exact bucket name saved from output before destroy. Do not bulk-delete by prefix if that prefix is shared.

If cleanup fails, retain state and evidence to continue handling it. Never delete state before verifying which resources remain. Once resources are confirmed decommissioned, handle state and artifacts per team retention policy.

## 18. Storing Lab Run Evidence

A brief report should record:

| Evidence | Contents |
|---|---|
| Source | Repository, commit SHA, and module versions |
| Environment | Account ID, region, workspace, and test backend key |
| Identity | Execution role/principal, without storing tokens |
| Toolchain | Terraform CLI, providers, and lock file |
| Preflight | Format, validate, test, and policy results |
| Plan | Plan summary, digest, reviewer, and approval |
| Apply | Timestamp, exit code, and created resources |
| Verification | API checks, read/write behavior, and convergence results |
| Cleanup | Destroy plan, destroy outcome, and verification of zero remaining resources |

Do not put raw state, credentials, secrets, or sensitive plans into public reports. Store links to protected artifacts instead of copying raw contents.

## 19. Completion Criteria

Mark the lab complete when all applicable conditions are met:

- [ ] Account, role, region, and environment are verified as sandbox.
- [ ] Dedicated backend/state key and workspace are correct.
- [ ] Format, validate, test, and policy checks pass.
- [ ] Plan contains only expected changes and has been reviewed.
- [ ] Saved plan is linked to commit and run.
- [ ] Apply used the exact reviewed plan.
- [ ] API confirms resource configuration is correct.
- [ ] Real read/write checks pass under desired permissions.
- [ ] Second plan shows no unexpected changes.
- [ ] Destroy plan affects only test resources.
- [ ] Cleanup is complete and resources are verified decommissioned.
- [ ] Evidence is stored securely without secrets.

If a step has not passed, note its status and cause; do not mark the entire lab successful just because several commands finished.

## 20. Practice Principles

- Always verify identity, account/project, region, and backend before planning/applying.
- Separate sandbox state and access permissions from production.
- Check code, dependencies, and policies before creating resources.
- Read plans and clearly identify create, update, replace, and delete actions before applying.
- Apply reviewed saved plans and regenerate plans if inputs or state change.
- Verify both configuration via API and behavior from the client perspective.
- Run a second plan to verify convergence.
- Handle failed applies by reading state and actual status before continuing.
- Destroy within exact scope, verify cleanup, and only then handle state/artifacts.
- Store traceable evidence without exposing sensitive information.

Practicing validate, preview, apply, and verify in an isolated environment forms a controllable IaC loop. When every step has clear scope, identity, evidence, and completion criteria, teams can catch errors before release and reduce the risk of unintended changes on live infrastructure.
