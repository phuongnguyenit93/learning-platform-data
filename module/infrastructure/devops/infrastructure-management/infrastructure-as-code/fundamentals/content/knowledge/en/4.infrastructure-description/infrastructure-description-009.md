# Example of the Same Infrastructure Requirement Using Two Description Approaches

An infrastructure requirement can be expressed in multiple ways. With an imperative description, the operator specifies the operations to execute and the order in which to execute them. With a declarative description, the author specifies the desired state of resources; the IaC tool analyzes the current state, identifies the difference, and plans how to achieve that outcome.

Both approaches can arrive at the same result. The difference lies in how intent is expressed, how state is tracked, and how changes to the environment are handled. This lesson takes one concrete requirement and expresses it first using AWS CLI as an operational sequence, and then using Terraform as a desired state. Through this example, learners can see when step-by-step control is needed and when infrastructure should be managed as lifecycle-controlled configuration.

## 1. Shared Infrastructure Requirement

Suppose the order-service development team needs an Amazon S3 bucket to store backups. The team specifies these requirements:

- Create a bucket with a name provisioned specifically for the system.
- Place the bucket in the AWS Singapore region (`ap-southeast-1`).
- Block all forms of public access at the bucket level.
- Enable versioning to preserve object versions.
- Enable default server-side encryption using SSE-S3 (AES256).
- Attach metadata identifying the environment, system, purpose, and management method.

The following table describes the target state:

| Attribute | Desired State |
|---|---|
| Bucket name | Globally unique name provisioned for the order service |
| Region | `ap-southeast-1` |
| Public access | All four Block Public Access settings enabled |
| Versioning | Enabled |
| Default encryption | SSE-S3, `AES256` algorithm |
| Tags | `Environment=prod`, `System=orders`, `Purpose=backups`, `ManagedBy=IaC` |

In this example, the bucket is assumed to be a new resource and its name has already been verified for uniqueness under S3 rules. The "block public access" requirement focuses on Block Public Access settings. User and application access permissions still need to be controlled with appropriate IAM and bucket policies; enabling Block Public Access does not replace least-privilege permission design.

## 2. First Approach: Imperative Description with AWS CLI

The imperative description specifies the exact operations the operator wants AWS to perform. The implementer breaks the requirement into steps: create the bucket, configure public access blocking, enable versioning, configure encryption, and attach tags.

The example below uses Bash and the AWS CLI. Input variables are declared first:

```bash
BUCKET_NAME="orders-backup-example-unique"
AWS_REGION="ap-southeast-1"
```

**Step 1: create the bucket**

```bash
aws s3api create-bucket \
  --bucket "$BUCKET_NAME" \
  --region "$AWS_REGION" \
  --create-bucket-configuration "LocationConstraint=$AWS_REGION"
```

This command instructs AWS to create the bucket in the chosen region. S3 bucket names must follow naming rules and be globally unique. In a real workflow, the team must check the name prior to creation and handle cases where the bucket already exists or the name is used by another account.

**Step 2: block public access**

```bash
aws s3api put-public-access-block \
  --bucket "$BUCKET_NAME" \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

These four settings help prevent ACLs or bucket policies from granting public access through mechanisms controlled by S3 Block Public Access. Organizations still need to review IAM policies and internal access permissions.

**Step 3: enable versioning**

```bash
aws s3api put-bucket-versioning \
  --bucket "$BUCKET_NAME" \
  --versioning-configuration Status=Enabled
```

When versioning is enabled, object overwrites can create new versions, supporting recovery of prior versions in certain situations. Versioning does not replace an independent backup strategy or retention policy; teams still need to manage version lifecycles and storage costs.

**Step 4: enable default encryption**

```bash
aws s3api put-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

This setting instructs S3 to encrypt new objects by default with SSE-S3. If the organization requires customer-managed keys or finer-grained key usage policies, SSE-KMS with appropriate AWS KMS permissions can be considered.

**Step 5: attach tags**

```bash
aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging 'TagSet=[{Key=Environment,Value=prod},{Key=System,Value=orders},{Key=Purpose,Value=backups},{Key=ManagedBy,Value=IaC}]'
```

Tags help teams search and categorize buckets in governance reports. Both approaches apply the same required tag set: `Environment=prod`, `System=orders`, `Purpose=backups`, and `ManagedBy=IaC`; these values indicate the resource is managed under an Infrastructure as Code workflow.

**Step 6: verify results**

After running the commands, the operator must query the actual configuration:

```bash
aws s3api get-public-access-block --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

These commands verify each configuration section. If a step fails, the operator must read the error, determine which steps completed, and resume or remediate based on actual state. A complete script typically needs input validation, permission verification, error handling, logging, and a mechanism to detect existing resources.

### Characteristics of the Imperative Description

In this example, the author describes **how to execute**: call the API to create the bucket first, then call APIs to update settings. The operation order is expressed directly in the command sequence.

This approach has the advantage of clarity when performing a small task, investigating an incident, or invoking a specific API. The operator controls each step and can observe the response immediately after each command.

However, the command sequence does not natively describe the entire desired lifecycle of the bucket. If someone changes settings in the AWS console, the script does not automatically detect it or plan how to bring the resource back to the standard state. When rerunning, the operator needs to know which commands can be safely repeated, which require prior condition checks, and whether any operation might overwrite current settings. Individual commands may vary in repeatability, yet the workflow as a whole does not automatically become a state reconciler merely because it is stored in a script.

## 3. Second Approach: Declarative Description with Terraform

With a declarative description, the author describes the resources and attributes the system must maintain. Terraform reads the configuration, compares it against state and provider information, and creates a change plan.

The same requirement above can be expressed as follows:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

variable "bucket_name" {
  description = "Globally unique name for the orders backup bucket"
  type        = string
}

locals {
  common_tags = {
    Environment = "prod"
    System      = "orders"
    Purpose     = "backups"
    ManagedBy   = "IaC"
  }
}

resource "aws_s3_bucket" "backups" {
  bucket = var.bucket_name
  tags   = local.common_tags
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket = aws_s3_bucket.backups.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "backups" {
  bucket = aws_s3_bucket.backups.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

The configuration above describes a bucket along with three accompanying setting groups. Tags are declared directly inside the bucket resource. The public access, versioning, and encryption resources reference `aws_s3_bucket.backups.id`.

This reference has an important effect: Terraform infers that the bucket must exist before applying configurations that depend on it. The author does not have to manually order creation and update commands in a script. The tool constructs a dependency graph from configuration references to determine the proper execution order.

### 3.1. Validating and Applying the Configuration

A basic workflow may consist of:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

- `terraform init` initializes the working directory and downloads required providers.
- `terraform fmt -check` checks code formatting.
- `terraform validate` checks configuration structure and validity.
- `terraform plan` creates a change plan based on configuration, state, and status read from the provider.
- `terraform show` displays the plan for reviewers to evaluate.
- `terraform apply` executes the reviewed plan.

The bucket name is passed via an input variable, such as through a variable file or command-line parameter. The actual value must comply with S3 naming rules and be managed per environment.

In a CI/CD pipeline, the team can run formatting, validation, policy checks, and plan generation for pull requests. Authorized reviewers inspect which resources will be created, updated, or replaced before the pipeline applies changes. Plan files can contain sensitive information, so storage location, access permissions, and retention time must be controlled.

### 3.2. Role of State

Terraform uses state to store the mapping between resource addresses in configuration, such as `aws_s3_bucket.backups`, and actual resource identifiers assigned by AWS. State helps the tool identify which resources it manages and compare them against the desired configuration.

In a team environment, state should be stored in a shared backend with access controls, encryption, and concurrent-update locking where supported by the backend. State can contain sensitive data and must be protected as a critical asset. Do not commit state or plan files to public source repositories.

If the bucket was previously created manually, the team must bring that resource under Terraform management using an appropriate import procedure and verify the current configuration before applying. Simply writing a resource block with the same bucket name does not automatically grant Terraform management over an existing resource.

## 4. Comparing Both Approaches on the Same Requirement

Both approaches can produce a bucket meeting the requirement, yet how intent is expressed and how management operates differ.

| Aspect | Imperative with AWS CLI | Declarative with Terraform |
|---|---|---|
| Description content | Sequence of operations/APIs to execute | Resources and desired state |
| Ordering | Author specifies command order | Tool infers order from dependencies |
| Scope | Individual operations invoked | Declared and managed set of resources |
| State tracking | Requires querying and checking via commands or scripts | Uses state combined with provider data |
| Out-of-band changes | Must actively detect and investigate | Can be detected during refresh/plan depending on configuration and provider capabilities |
| Reusability | Can be packaged into scripts and functions | Can be packaged into modules and input variables |
| Change review | Review scripts and individual commands | Review configuration alongside the change plan |
| Dependency management | Author orders or handles manually in script | Dependency graph inferred from references |
| Suitable for | Specific tasks, investigation actions, API integration | Managing infrastructure lifecycles across multiple changes |

Note that this table describes the usage shown in the example. AWS CLI calls can be wrapped in scripts with checks, error handling, and idempotent logic; Terraform can also execute an incorrect plan if configuration or review decisions are flawed. Operational quality depends on workflow design and access controls, not only on tool names.

## 5. What Happens When Requirements Change?

Suppose the team wants to change the bucket's purpose from general backups to production backups and add a tag `DataClass=internal`.

With the imperative approach, the operator writes and runs an additional tag update command. The team must know what tags currently exist, because replacing the tag set can drop existing tags if the full set of values to retain is not resubmitted. The implementer must also update the original script so future runs reproduce the same configuration.

With Terraform, the author updates `local.common_tags` in configuration. Running plan displays the expected metadata change on the bucket. Reviewers confirm the impact and then apply. The configuration remains the place expressing the desired tag set for subsequent management runs.

Another scenario is someone re-enabling a public access setting through the management console. This is an out-of-band change outside the IaC workflow. With a basic CLI script, the team needs separate checks or monitoring to detect it. With Terraform, the next refresh/plan can reveal the difference and propose actions to restore the resource to declared configuration. Exact behavior depends on the provider, read permissions, attribute types, and how plans are run; post-deployment observation and checks remain necessary.

## 6. Reading the Change Plan and Assessing Impact

When using a declarative tool, the change plan is the critical checkpoint between description and execution. Reviewers need to understand:

- Which resources will be newly created?
- Which attributes will be updated in place?
- Which resources might be replaced or deleted?
- Do any changes affect access permissions, encryption, retention, or data?
- Are any resources outside the expected scope impacted via dependencies?

In the bucket example, enabling versioning or updating tags is usually an in-place configuration change on the existing resource. Even so, the team must read the actual plan rather than guessing from attribute names. Changing a bucket name or an attribute requiring replacement can result in a high-impact action. Deleting and recreating a bucket can impact stored data, referencing applications, and retention policies.

Do not automatically approve every plan simply because `validate` passed. Validation checks configuration validity; planning shows intended changes; review evaluates whether those changes match intent and are acceptable.

## 7. When to Choose Each Description Approach

Imperative descriptions fit when operators need to perform a specific action, test an API, investigate an incident, or handle a small-scope task. They are also useful in operational support scripts, provided scripts validate inputs, handle errors, write logs, and verify results.

Declarative descriptions fit when teams need to manage long-lived resources, reproduce environments, control changes via Git, track state, and detect drift. Configurations can be split into modules, shared across environments, and integrated into CI/CD pipelines.

In practice, both can coexist. A team can use Terraform to manage buckets and long-lived settings while using the AWS CLI to query status, investigate incidents, or execute approved out-of-band actions. When manual changes occur, the team must record them and synchronize the canonical configuration to prevent prolonged drift.

## 8. Turning a Manual Procedure into an IaC Description

When transitioning from ad-hoc commands to declarative configuration, teams should proceed step by step:

1. **Document requirements:** define resources, attributes, access permissions, deployment regions, metadata, and required policies.
2. **Inventory current state:** identify which resources already exist, who is using them, and which dependencies must be preserved.
3. **Choose management scope:** decide which resources will be brought into IaC and determine how to import existing ones.
4. **Describe desired state:** write resource blocks, input variables, common tags, and dependency relationships.
5. **Validate and plan:** run validate and plan, and review create, update, replace, or delete actions.
6. **Apply with controls:** use least-privilege permissions, environment-appropriate approvals, and a suitable state backend.
7. **Verify after applying:** query actual configuration, test applications, and set up drift monitoring.

Do not transition a data-bearing production resource by deleting and recreating it merely to bring it under IaC. Teams should choose an appropriate import or ownership-transfer procedure, back up data when necessary, and assess impact before applying.

## 9. Key Takeaways from the Example

The requirement to create a backup bucket can be expressed as a sequence of AWS CLI commands or as a Terraform configuration. The command sequence expresses the actions an operator asks the system to execute. The Terraform configuration expresses the resources and attributes the team wants to maintain.

As infrastructure grows, differences in state, dependencies, reviewability, and drift handling become significant. Declarative descriptions bring these aspects into a repeatable management workflow. However, tools do not replace understanding requirements, checking plans, protecting state, managing secrets, and verifying outcomes.

## Conclusion

The same infrastructure requirement can be described imperatively or declaratively. AWS CLI illustrates specifying individual operations to create and configure a bucket; Terraform illustrates declaring a bucket alongside the security, versioning, encryption, and metadata state to maintain. Understanding the difference helps teams choose the right representation while combining direct operational tasks with a controlled IaC workflow across the infrastructure lifecycle.
