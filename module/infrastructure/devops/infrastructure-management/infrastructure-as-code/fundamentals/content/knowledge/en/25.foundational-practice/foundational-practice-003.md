# Comparing Declarative Descriptions with Command Sequences for the Same Goal

When managing infrastructure, the same outcome can be achieved by describing the desired end state or by writing a sequence of commands specifying each action. These two approaches differ in where they place focus: a declarative description states the outcome to maintain, while an imperative command sequence states the steps to execute to reach that outcome.

In Infrastructure as Code (IaC), the declarative approach allows storing desired state in code, reviewing changes, building a dependency graph, and reconciling actual infrastructure against configuration. Command sequences remain useful for one-off tasks, bootstrapping, diagnostics, or specific operational jobs, though the author must manually manage ordering, current state, error handling, re-execution, and drift detection.

For a fair comparison, examine the same goal and the same output requirements. This lesson uses the example of creating an S3 bucket to store artifacts, enabling versioning, enabling server-side encryption, and attaching ownership tags. It then compares the Terraform declarative description with an AWS CLI command sequence.

## 1. Two Ways to Express One Goal

Suppose the requirements are:

- Have an S3 bucket named per the environment configuration.
- Enable versioning on the bucket to retain object versions.
- Enable server-side encryption using SSE-S3.
- Tag the bucket with `owner`, `environment`, and `purpose`.
- Configuration can be inspected, deployed repeatably, and handed over to operations.

In the declarative approach, we describe the required attributes. The IaC tool compares that description with state and the target system to calculate the necessary actions.

In the imperative approach, we write operations such as creating the bucket, enabling versioning, configuring encryption, and setting tags in the right order. The script must know whether the resource already exists and decide what to do in each case.

```mermaid
flowchart TD
    A[Goal: bucket with versioning, encryption, and tags] --> B{Approach}
    B --> C[Declarative description]
    B --> D[Imperative command sequence]
    C --> E[Terraform reads config, state, and API]
    E --> F[Plan required actions]
    F --> G[Apply and update state]
    D --> H[Script runs each operation in order]
    H --> I[Script checks state, handles errors, and supports re-runs]
    G --> J[Verify post-deployment state]
    I --> J
```

## 2. Declarative Approach with Terraform

Terraform describes the bucket and related settings as resources. The example below assumes the AWS provider is configured and the region is `us-east-1` so the CLI comparison in the next section uses identical conditions:

```hcl
variable "bucket_name" {
  description = "Unique name for the artifact bucket"
  type        = string
  nullable    = false
}

variable "owner" {
  type     = string
  nullable = false
}

variable "environment" {
  type     = string
  nullable = false
}

variable "purpose" {
  type     = string
  nullable = false
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  tags = {
    owner       = var.owner
    environment = var.environment
    purpose     = var.purpose
  }
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

The code describes three related resources: the bucket, the versioning configuration, and the encryption configuration. The reference `aws_s3_bucket.artifacts.id` creates an implicit dependency. Terraform knows the bucket must exist before configuring versioning and encryption, so the author does not have to pass the bucket ID manually between steps.

To deploy, the team can run:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

`terraform plan` shows what Terraform intends to create or change. After review, `terraform apply` executes the necessary actions and updates state. In team environments, state should be stored in a protected remote backend with appropriate locking.

This is a declarative description because the code states that the bucket must have versioning and encryption Enabled. It does not require the operator to invoke a specific command to toggle each attribute on every deployment.

## 3. Imperative Approach with AWS CLI

With the AWS CLI, the operator instructs each operation step by step. The following example uses Bash and region `us-east-1`:

```bash
set -euo pipefail

: "${BUCKET_NAME:?BUCKET_NAME is required}"

aws s3api create-bucket \
  --bucket "$BUCKET_NAME" \
  --region us-east-1

aws s3api put-bucket-versioning \
  --bucket "$BUCKET_NAME" \
  --versioning-configuration Status=Enabled

aws s3api put-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      }
    }]
  }'

aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging '{
    "TagSet": [
      {"Key":"owner","Value":"team-platform"},
      {"Key":"environment","Value":"prod"},
      {"Key":"purpose","Value":"artifact-storage"}
    ]
  }'
```

This command sequence shows explicit steps and ordering: create bucket, enable versioning, configure encryption, then attach tags. It illustrates the same goal, though it is not yet a complete production script. S3 bucket names must be globally unique; creating a bucket in a region other than `us-east-1` requires adding appropriate location configuration.

The script uses `set -e` to stop when a command fails. However, if the bucket is created successfully and the versioning command fails, the bucket remains in a partial state. On a re-run, `create-bucket` may report that the bucket already exists. The script needs extra logic to verify ownership, read current state, handle pre-existing resources, and resume safely.

`put-bucket-tagging` replaces the bucket's current tag set with the submitted TagSet. If another system manages certain tags, the script could accidentally delete them. Either establish a single owner for the tag set or read and merge tags before updating.

## 4. Comparing the Mindsets

| Aspect | Declarative description | Imperative command sequence |
|---|---|---|
| Focus | End state to maintain | Operations to execute |
| Ordering | Tool infers from dependency graph | Author specifies order |
| Current state | Compares config, state, and target system | Script must check or assume state |
| Re-running | Tool computes missing or corrective actions | Script must implement existence checks and repeatability |
| Drift | Plan/refresh can detect differences within managed scope | Must write custom read and comparison steps |
| Partial failure | State and plan help resume evaluation | Script must handle partially completed operations |
| Review | Plan previews proposed changes | Reviewers must read each command's logic and branches |
| Dependencies | Expressible via resource references | Typically requires manual ID passing and ordering |
| Audit | State, plan, and pipeline history support traceability | Must manually store logs, inputs, outputs, and metadata |
| Best suited for | Long-lived infrastructure lifecycle management | One-off tasks, bootstrapping, diagnostics, or specialized operations |

The core difference is where state management logic resides. With the declarative approach, the IaC tool handles much of the reconciliation and planning work. With the imperative approach, most of that logic lives in scripts and operational procedures built by the team.

## 5. Dependencies and Execution Order

When creating a bucket and configuring versioning and encryption, the subsequent configurations depend on the bucket already existing.

In Terraform, the reference:

```hcl
bucket = aws_s3_bucket.artifacts.id
```

tells Terraform that the configuration resource requires the bucket. Terraform builds a dependency graph and executes operations in the appropriate order. When multiple resources are independent, the tool can run them in parallel within configured limits.

In an imperative script, the author must:

1. Call the command to create the bucket.
2. Capture and pass the right bucket name to subsequent commands.
3. Wait for asynchronous operations to finish if required by the service.
4. Handle errors before running dependent steps.
5. Avoid running dependent steps in parallel unless safety is guaranteed.

Command sequences work well when operation order is the main goal or when calling an API not yet supported by a provider. Yet as the number of resources and dependencies grows, the script must manage an increasingly complex dependency graph on its own.

## 6. Idempotency and Re-runnability

Idempotency is the property where applying the same request multiple times leaves the final state identical to the first successful run. This is a critical property for infrastructure automation.

With the declarative approach, Terraform reads state and resource status, then computes needed actions. If the bucket already exists and attributes match, a normal plan reports no changes. If versioning is disabled outside Terraform, the plan can propose re-enabling it per configuration.

With command sequences, some `put-*` commands set configuration to a specific value and can thus be re-run with the same result. However, `create-bucket` does not automatically become safe to re-run; the script must verify the bucket belongs to the right account and serves the right purpose. Operations like creating new resources, granting permissions, or appending records can create duplicates without checks.

Therefore, do not assume all imperative commands are inherently non-idempotent. Idempotent scripts can be written, but the author must manually build and test state-reading, comparison, update, conflict-handling, and recovery steps.

## 7. Detecting and Handling Drift

Suppose an operator disables versioning directly in the AWS Console.

With Terraform, running `terraform plan` refreshes managed resources and compares results against configuration. If the provider can read the versioning attribute and state/resource declarations are proper, the plan will propose re-enabling versioning. The team can review and apply it.

With an AWS CLI script, the initial creation sequence does not automatically detect subsequent changes. Additional read steps must be written:

```bash
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

The script or operator must parse responses, compare them against desired values, and decide whether to invoke corrective commands. To run this periodically, the team must also maintain parsers, comparison rules, missing-state handling, permission error handling, and API schema changes.

Terraform also has limits: it only observes resources within state/configuration scope, attributes supported by the provider, and granted read permissions. It does not automatically inventory every resource in an account. Both approaches require defining management scope and ownership.

## 8. Partial Failure Handling and Recovery

Suppose bucket creation succeeds, but encryption configuration fails due to insufficient credentials.

With a command sequence:

- The bucket already exists even though the script exited with an error code.
- The operator must determine the last step that succeeded.
- Re-running the script must recognize the bucket belongs to the right account, avoid duplicate creation, and resume missing configuration.
- If an operation overwrites other configuration, pre- and post-edit checks are needed.

With Terraform:

- The provider and Terraform update state with the recorded operation results.
- The next plan reads state and refreshes resources to assess what already completed.
- The tool can propose creating/configuring only the remaining parts.
- The operator still must review the plan, especially when operations timed out or APIs complete asynchronously.

Neither approach completely eliminates partial failures. The difference is that Terraform provides a state and planning model to continue converging; scripts must build their own progress tracking and reconciliation mechanisms.

## 9. State and Authoritative Source of Truth

Terraform uses state to map resource addresses, such as `aws_s3_bucket.artifacts`, to the actual bucket. State supports planning, attribute tracking, and lifecycle management.

AWS CLI command sequences do not inherently maintain an equivalent state graph. If the organization needs to know which resources belong to which script, who owns them, and what previous runs did, it must maintain separate metadata or inventory, such as:

- Resource ID and account/region.
- Repository and commit that created the resource.
- Owner and purpose.
- Completed steps and API outcomes.
- Creation, update, and last-check timestamps.

Do not let Terraform and an independent script manage the same bucket concurrently. Two systems can overwrite each other's tags or settings, causing continuous drift and obscuring the authoritative source. If a script must perform a special operation on a Terraform-managed resource, define clear boundaries, avoid modifying attributes owned by Terraform, and update code when changes need to persist.

## 10. Review and Change Control

A major advantage of declarative IaC is the ability to generate a plan before making changes. Reviewers can see which resources will be created, updated, replaced, or deleted, then approve for the right environment and state.

With a command sequence, reviewers must read the entire script and understand:

- Which commands create, modify, or delete resources.
- Actual environment variables and input values.
- Which conditional branches might skip or alter steps.
- How the script handles pre-existing resources.
- Whether any operation overwrites current settings.
- Whether rollback or recovery mechanisms exist when later steps fail.

A `--dry-run` mode or read-only checks can be added to scripts, though effectiveness depends on implementation. A custom dry-run may not accurately reflect real API impact. `terraform plan` provides a more consistent planning model for provider-managed resources, though it still requires reviewing sensitive data and understanding plan limitations.

## 11. When to Choose the Declarative Approach

The declarative approach is typically well suited when:

- Infrastructure is long-lived and modified repeatedly.
- Multiple environments must adhere to the same configuration standard.
- Many resources have clear dependencies.
- Plan review and approval are needed before applying.
- Drift detection and maintaining desired state are required.
- Multiple team members or pipelines operate concurrently.
- State, change history, and deployment evidence must be retained.

Examples: VPC networks, subnets, IAM roles, databases, clusters, load balancers, storage, and long-lived foundational components.

## 12. When Imperative Command Sequences Fit

Command sequences remain a sensible choice in several cases:

- Bootstrapping a backend or deployment identity before IaC can manage them.
- Diagnostics, reading status, or gathering data from APIs.
- Executing temporary operational tasks with clear scope and approval.
- Calling an API or feature not yet supported by a provider.
- Running migrations or cutover operations requiring a specific sequence.
- Cleaning up test data or temporary resources after verification.

For write operations on Terraform-managed resources, assess the risk of creating drift. If a change needs to persist long-term, update IaC configuration and review the change so code remains the authoritative description.

## 13. Combining Both Approaches

In practice, a workflow can use both declarative IaC and imperative commands, provided boundaries are defined:

1. Use bootstrap scripts to create required identities or backends.
2. Use Terraform to manage long-lived resources and configurations.
3. Use read-only commands for status checks, information gathering, or diagnostics.
4. If emergency write commands are needed, record the actor, timestamp, and impact.
5. Assess drift and update IaC configuration if the change should persist.
6. Generate a new plan, review, and apply through the standard process.

The key principle is that a resource or attribute must have one clear management source. Do not let scripts and Terraform alter the same piece of configuration without an ownership contract.

## 14. Comparison Criteria Before Choosing

When choosing an implementation approach for a task, evaluate:

| Question | If the answer is yes |
|---|---|
| Will the resource live long-term and be edited repeatedly? | Prefer declarative description and state management |
| Are there many interdependent resources? | Use a dependency graph or controlled dependency model |
| Do you need impact previews and approvals? | Choose a workflow with clear plan/diff |
| Is periodic drift detection needed? | Use a tool capable of reading and reconciling state |
| Is it just a diagnostic or query operation? | Imperative commands can be simple and appropriate |
| Does the API/provider lack support for a special operation? | Scripts can supplement, with ownership boundaries and audit |
| Can the script re-run safely after partial failure? | Design idempotency, checkpoints, and recovery upfront |

Do not choose a tool based solely on line count. Consider the total cost of maintaining logic, error handling, reviews, access controls, and operational accountability.

## 15. Real-World Scenario

A platform team needed to create an artifact bucket for production. Initially, an engineer ran four AWS CLI commands to create the bucket, enable versioning, enable encryption, and attach tags. This was fast for initial testing.

Months later, the team had buckets across dev, staging, and production. One bucket had versioning manually disabled; another lacked an owner tag; one script run failed right after creating the bucket. The team had to inspect each configuration, dig up old logs, and patch the script to recognize different states.

When moving to Terraform, the team modeled the bucket and dependent settings as resources, passed environment-specific values, stored state in a dedicated backend, and reviewed plans before applying. Periodic plans detected when versioning was turned off or tags diverged from config. The team investigated the cause, then applied to return resources to the approved state.

The team still keeps AWS CLI `get-*` commands for diagnostics and verification. Whenever an emergency CLI change is necessary, they log the event and update IaC afterward to prevent lingering drift.

## 16. Common Mistakes

- **Assuming declarative means automatic:** Terraform still requires providers, permissions, state, review, and apply.
- **Assuming command sequences can never be re-run:** scripts can be idempotent if state checks and handling are explicit.
- **Ignoring current state:** creation commands can fail or create duplicates on re-runs.
- **Failing to handle partial errors:** scripts halt mid-way without recording completed steps.
- **Letting multiple tools own one resource:** Terraform and scripts can overwrite each other's settings.
- **Believing a plan covers everything:** a plan reflects only state scope, config, provider, and observable data.
- **Fixing via CLI without updating IaC:** drift reappears on the next apply.
- **Using incomplete dry-runs:** simulated output may not reflect real API impact.
- **Failing to store evidence:** hard to determine who changed what and from which inputs.

## 17. Practice Exercise

With the goal of creating an artifact bucket with versioning, encryption, and tags, perform the following:

1. Write Terraform configuration describing the desired state.
2. Write an AWS CLI command sequence implementing the same attributes.
3. List dependencies and required ordering in each approach.
4. Simulate a scenario where the bucket already exists without encryption enabled.
5. Simulate a failure after enabling versioning but before attaching tags.
6. Describe how each approach detects and handles partial state.
7. Try modifying tags directly outside IaC and identify how drift is detected.
8. Propose an authoritative management source and review workflow for production.

When done, compare not just command counts or lines of code, but also re-runnability, drift detection, recovery, reviewability, and handoff.

## 18. Key Takeaways

- Declarative descriptions specify desired state; imperative command sequences specify each operation.
- With declarative IaC, the tool builds the dependency graph and computes required actions from configuration, state, and read status.
- With command sequences, the author manages ordering, existing state, partial failures, re-runs, and reconciliation.
- Idempotency can be designed into both approaches, though scripts must self-implement more mechanisms.
- Plans aid change review; scripts must provide equivalent previews and evidence when needed.
- Terraform has state and refresh to aid drift detection within managed scope; CLI scripts must read and compare manually.
- Do not let multiple tools manage the same resource or attribute without clear boundaries.
- Imperative commands fit bootstrapping, diagnostics, and specialized tasks; long-term changes should be reflected in IaC.
- Combining both approaches works as long as ownership, auditing, and the authoritative configuration source are established.

Comparing declarative descriptions with command sequences helps select the right management approach for each infrastructure goal. When resources are long-lived, have multiple dependencies, and must stay consistent, describing state with IaC provides a solid foundation for review, reconciliation, and reproducibility. Command sequences retain a role in bootstrapping and specialized operations, provided the team controls state, re-runnability, and impact on managed resources.
