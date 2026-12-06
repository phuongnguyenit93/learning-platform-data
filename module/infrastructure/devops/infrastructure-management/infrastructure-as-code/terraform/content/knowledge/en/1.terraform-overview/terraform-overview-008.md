# Prerequisites and Safe Terraform Practice Roadmap

Terraform helps describe infrastructure in code and bring it to a desired state in a repeatable manner. To use the tool safely, learners need to understand how Terraform reads HCL configurations, invokes providers, builds a dependency graph, plans changes, and stores resource mappings in state. Practice workflows must also control access identities, backends, state locking, and approval steps before applying changes.

This lesson covers the required knowledge and tools to prepare, then guides you along a roadmap from your first configuration to a controlled team workflow.

## 1. Learning Outcomes

After completing this lesson, learners can:

- Explain the roles of the Terraform CLI, HCL, providers, resources, modules, state, and backends.
- Prepare a practice environment with clearly managed tool versions, providers, and credentials.
- Read `terraform plan` output and identify resource create, update, replace, and delete actions.
- Execute a controlled `init`, `validate`, `plan`, review, and `apply` workflow.
- Explain why state must be protected and locked when multiple people collaborate.
- Detect drift, choose an appropriate synchronization method, and test changes before deployment.
- Propose a CI/CD pipeline with verification checks, secure plan storage, and approvals prior to apply.

## 2. Knowledge and Tools to Prepare

### 2.1. Foundational Knowledge

Learners should be comfortable with the command line, directories, and environment variables. Tasks such as changing directories, reading environment variables, managing files, and checking command exit codes appear regularly when working with Terraform.

Basic familiarity with JSON, YAML, and data structures is also helpful because HCL uses blocks, arguments, expressions, lists, and maps to describe configurations. You do not need to master a programming language, but you must distinguish declarative configuration from a procedural sequence of commands: authors describe the desired state, and Terraform computes the operations required to reach that state.

Finally, introductory knowledge of the target infrastructure is required. For example, when managing cloud networks, learners should know what subnets, routing, firewalls, and deployment regions are. When managing servers, you need to understand machines, disks, network addresses, and access permissions. Terraform does not replace knowledge of the services it configures.

### 2.2. Tools and Accounts

Prepare the following items:

- **Terraform CLI:** install a version supported by your organization or project. Check with `terraform version` and specify the minimum version in configuration.
- **Editor:** use an editor with HCL support, syntax highlighting, and formatting diagnostics.
- **Git:** store change history, review configurations via pull requests, and revert to known versions when needed.
- **Required providers:** Terraform downloads provider plugins when running `terraform init`. Verify the right provider and publisher source before using it.
- **Sandbox account:** prefer an isolated test account or project with restricted permissions and budget limits. Never start on a production account.
- **Credentials:** use the platform's login mechanism, local profiles, or short-lived CI identities. Never put access keys, passwords, or tokens directly into `.tf` files or Git.

Before creating resources, check your current identity and its permission scope. Practice accounts should only hold permissions needed for the exercises. An apply command can create billable resources, alter network connectivity, or delete data; overly broad permissions amplify the impact of misconfigurations.

### 2.3. Version Control and Pinning

The Terraform CLI and providers are independently versioned components. Declaring version constraints helps teams avoid each machine downloading incompatible versions. The example below illustrates locking Terraform and AWS provider ranges; select exact versions according to your project's support matrix:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The `~> 5.0` constraint allows compatible releases within the 5.x branch following Terraform's pessimistic constraint rules. After initialization, `.terraform.lock.hcl` records the selected provider versions and checksums. Commit this file to Git so machines and pipelines use the same set of providers. Only run `terraform init -upgrade` when intentionally upgrading and after reviewing the impact.

## 3. Understanding Components Before Deploying

### 3.1. Configuration, Providers, and Resources

`.tf` files contain HCL configuration. Terraform reads files in the current working directory as a unified configuration. A provider is a plugin communicating with a platform or service, such as AWS, Azure, Google Cloud, or another API. A resource describes an object a provider can manage, such as a network, virtual machine, bucket, or DNS record.

The abbreviated example below describes a log storage bucket and enables basic measures to block public access, enable versioning, and enable server-side encryption. This is an educational example; bucket names must be globally unique and learners must use a sandbox account before applying.

```hcl
variable "aws_region" {
  type        = string
  description = "Region for resource deployment"
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  type        = string
  description = "Globally unique bucket name"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Purpose     = "application-logs"
    Environment = "sandbox"
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "logs" {
  bucket = aws_s3_bucket.logs.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

In this example, `aws_s3_bucket` is the resource type, and `logs` is the local identifier in the configuration. The expression `aws_s3_bucket.logs.id` references the bucket declared in the first resource. Terraform understands this reference and builds dependency relationships among the related resources.

### 3.2. Data Sources, Variables, and Outputs

Resources represent objects whose lifecycles Terraform manages. Data sources read details of existing objects or provider-supplied data not owned by the current configuration. Use data sources when lookups are needed, such as retrieving the ID of an existing network to attach new resources to it.

Input variables enable reusing configurations with different values per environment. Outputs expose useful values from a module, such as a network ID or service address. Declare `type`, `description`, and validation rules where possible to catch invalid inputs early. Sensitive values can be marked `sensitive = true` to restrict display in some outputs, though that does not automatically encrypt state or make the value a secure secret.

### 3.3. Modules

A module is a collection of Terraform files managed together. The directory where Terraform commands are executed is the root module; modules called from it are child modules. Modules package a group of resources into an interface consisting of input variables and outputs.

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}
```

Start using a module when a group of configurations has clear boundaries or needs reuse. Give inputs and outputs clear names, document input constraints clearly, and avoid creating a module merely to wrap a single resource without adding value. For modules sourced from a registry or Git, pin reviewed versions or revisions so future runs do not silently pull new content.

### 3.4. Dependency Graph

From references between resources, Terraform constructs a dependency graph to determine execution order. If one resource uses the ID of another resource, Terraform usually infers that relationship automatically. `depends_on` is for cases where a real dependency exists that cannot be expressed through a direct data reference; overusing it makes the graph harder to understand and reduces parallelism.

During creation, Terraform generally processes the prerequisite resource before the dependent resource. During deletion, the order is reversed to avoid removing foundational objects while dependent objects still exist. If the graph contains a cycle, Terraform cannot determine a valid ordering and will report an error. When encountering this error, review resource boundaries and references instead of arbitrarily adding `depends_on`.

## 4. Preparing a Practice Project

Each lab exercise should have its own working directory, a clear objective, and a defined target environment. A simple layout might look like:

```text
terraform-lab/
  versions.tf
  providers.tf
  variables.tf
  main.tf
  outputs.tf
  terraform.tfvars.example
  .gitignore
```

Separating files by responsibility makes configurations easier for readers to navigate, though Terraform does not enforce specific filenames for resources. `.tf` files in the same directory are combined into a single configuration. As a project grows, you can add a `modules/` directory, README documentation, and environment-specific configurations.

Never commit `.terraform/`, local state, plan files, crash logs, or variable files containing secrets. A basic `.gitignore` can include:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
*.tfvars
!terraform.tfvars.example
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

The `.terraform.lock.hcl` file should be committed. `terraform.tfvars.example` should only contain non-sensitive sample values; each environment supplies real values through appropriate variable and secret management mechanisms.

## 5. Safe Practice Workflow

### Step 1: Confirm Directory, Version, and Identity

Navigate to the right root module directory. Check `terraform version`, the active logged-in account or role, and the target environment. Confirm the region, project, subscription, or account ID before running commands that could alter infrastructure. Do not rely on profile names or folder names to guess the active account.

### Step 2: Format, Initialize, and Validate Configuration

```bash
terraform fmt -check -recursive
terraform init
terraform validate
```

`terraform fmt` standardizes HCL formatting. Use `terraform fmt -recursive` to auto-format files across subdirectories; use `-check` in CI to verify without modifying files. `terraform init` downloads providers and required modules and initializes the backend. `terraform validate` checks configuration structure and data types once required components are initialized.

If `init` reports a backend authentication error, check identity, access permissions, and backend configuration. If `validate` reports reference or type errors, fix the configuration and re-run. Never ignore errors to jump ahead to apply.

### Step 3: Generate and Inspect the Plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

A plan previews the actions Terraform will perform after comparing configuration, state, and information read from target systems. Saving the plan with `-out` allows reviewing and then applying that exact plan. Before approving, check:

- Whether the target account, region, and environment are correct.
- Whether any resources will be deleted or replaced. The `-/+` symbol typically indicates a resource will be replaced; replacement can cause disruption or data loss.
- Whether any changes open network access, modify IAM, or delete volumes, databases, or buckets.
- Whether changed values align with requirements and pull request scope.
- Whether any attributes show `known after apply` because they can only be determined upon resource creation.

Do not assume an error-free plan equals a safe change. A plan tells you what Terraform intends to do; reviewers must still evaluate service and data impact. Some sensitive values may be masked on screen yet remain inside state or the plan file, so protect both.

### Step 4: Apply the Exact Reviewed Plan

Once the plan is reviewed and approved by an authorized party, apply the saved plan file:

```bash
terraform apply tfplan
```

Do not use `-auto-approve` in production workflows lacking an independent approval step. If configuration, state, or the environment changes after plan creation, Terraform may refuse to apply the stale plan; in that case, generate a new plan and review it again. Never reuse an old plan file across different environments or commit it to a repository.

### Step 5: Verify After Deployment

After applying, inspect results from both Terraform and the target platform. Confirm resources are in the right state, access permissions are appropriate, applications operate properly, and operational metrics show no anomalies. Terraform outputs are useful for lookups, but do not replace functional testing of the service.

The overall workflow can be visualized as follows:

```mermaid
flowchart TD
  A[Prepare configuration and environment] --> B[fmt, init, validate]
  B --> C[Create plan]
  C --> D{Review changes}
  D -- Needs revision --> A
  D -- Approved --> E[Apply saved plan]
  E --> F[Verify infrastructure and application]
  F --> G[Monitor drift]
```

## 6. State, Backends, and Locking

### 6.1. What Does State Store?

State is the data Terraform uses to map resource addresses in configuration to real-world objects managed by providers. State also stores metadata and certain attributes required for subsequent planning runs. Thus, state is a critical component of the deployment system, not a temporary file to delete or edit freely.

State can hold sensitive information, including resource attributes marked `sensitive`. The `sensitive` flag primarily controls how some values are displayed; it does not guarantee secrets are excluded from state. Restrict state read access, encrypt storage, enable version history, and set appropriate retention policies.

### 6.2. Why Do Teams Need a Remote Backend?

Local state fits single-machine exercises and sandbox experiments. When multiple people or pipelines manage an environment, use a supported remote backend so all runs read and update a shared state. Backends typically offer centralized storage, access control, and locking mechanisms.

The example below illustrates an S3 backend with encryption and lock-file locking. The state bucket must be created and secured beforehand; replace bucket name, key, and region with environment-specific values. Backend configuration is initialized during `terraform init` and cannot reference input variables like normal provider configurations.

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "sandbox/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

With the S3 backend, `use_lockfile` requires a Terraform version supporting this mechanism. Other backends have their own locking configurations; follow the documentation of the backend in use and do not disable locking to bypass contention errors. State buckets should enable versioning, encryption, least-privilege access policies, and appropriate recovery mechanisms. Read or write access to state should only be granted to identities that truly need it.

### 6.3. State Locking and Concurrent Operations

State locking prevents two processes from writing to the same state simultaneously while performing operations that could alter state. If a command reports the state is locked, verify whether a valid process is running and wait for it to complete. Never delete locks or use `force-unlock` just to push a command through; only consider unlocking after verifying the lock-holding process is no longer active and following the team's operational procedure.

Workspaces can help manage multiple states for the same configuration, but do not automatically create security boundaries. For production and sandbox environments, consider separating accounts, permissions, backend keys, and pipelines. Do not rely solely on workspaces to prevent someone with broad permissions from accidentally affecting the wrong environment.

## 7. Detecting and Handling Drift

Drift occurs when actual infrastructure differs from the state described by configuration and state. Common causes include manual console edits, another tool modifying resources, or changes outside the Terraform workflow.

Run `terraform plan` periodically or before each deployment so Terraform reads actual state and surfaces differences. When drift appears, first identify whether the change was intentional or an out-of-band action:

- If the manual change is unwanted, update or apply configuration to return infrastructure to the declared state after evaluating impact.
- If the manual change is an approved architectural decision, update configuration to reflect the desired state and review the plan.
- If an existing resource should be managed by Terraform, use an appropriate import workflow, then write the matching configuration and verify the plan before applying.
- If you need to update state with details currently on the target system without modifying infrastructure, consider `terraform plan -refresh-only`; only run `terraform apply -refresh-only` after reviewing the result.

Never edit state with a text editor. `terraform state` commands can alter mappings and cause major impact if used with wrong addresses. Before any state modification operation, take an appropriate backup, verify the right backend, and follow a reviewed change procedure.

## 8. Testing and Evaluating Changes

Terraform testing should happen across multiple layers:

1. **Syntax and formatting checks:** run `terraform fmt -check` and `terraform validate` to catch basic errors.
2. **Plan review:** inspect resources to be changed, replaced, or deleted; cross-check against the change goal.
3. **Policy and security checks:** use configuration scanners or policy-as-code tools to catch overly broad permissions, public ports, missing encryption, and non-compliance with internal standards.
4. **Sandbox testing:** deploy into an isolated environment, verify results, and clean up resources as planned.
5. **Module testing:** with supported Terraform versions, use `terraform test` to verify module behavior. Some tests create real resources, so providers, permissions, and test environments must be controlled.

Do not treat a successful plan as complete proof of system correctness. Check non-functional requirements such as security, recoverability, cost, availability, and resource replacement impacts. For data-storing resources, pay special attention to deletion policies, backups, retention, and restore capability.

## 9. Integrating Terraform into CI/CD

A common pipeline separates verification and execution into clear stages:

- **Pull request:** checks formatting, initializes locked providers, validates, runs security/policy checks, and creates a plan for the right environment.
- **Review:** attaches the plan summary as a protected artifact; reviewers inspect changes and request revisions if out-of-scope actions appear.
- **Apply:** only pipelines from protected branches are allowed to apply approved plans, with approval gates aligned to the environment's risk level.
- **Post-deployment:** verifies outcomes, stores deployment logs, and monitors for drift or operational errors.

CI should use short-lived identities, such as cloud platform federation/OIDC mechanisms, instead of storing long-lived access keys in pipeline variables. Permissions for plan jobs should suffice for reading needed information; apply permissions should only be granted to protected jobs and environments. Plan artifacts must restrict viewer access and retention duration as they can contain sensitive data.

Pipelines touching the same state must be serialized or rely on backend locking. Backend locking protects state at the Terraform layer; limiting concurrency in CI also prevents two workflows from competing and complicating reviews and operations. Never auto-apply every change just because checks are green: production usually requires human approval based on plan contents.

## 10. Common Pitfalls for Beginners

| Scenario | Consequence | Prevention |
|---|---|---|
| Not pinning CLI/provider versions | Different machines may produce different plans | Declare `required_version`, `required_providers`, and commit `.terraform.lock.hcl` |
| Committing state or variable files with secrets | Leaks sensitive data and infrastructure details | Use remote backends, `.gitignore`, secret managers, and least-privilege access |
| Applying without reading the plan | May delete, replace, or expose permissions unexpectedly | Save plans, review every change, and require proper approvals |
| Using local state in a team | Each person may end up with different mappings | Use a remote backend and enable locking |
| Disabling or clearing locks arbitrarily | Risks overwriting state or corrupting mappings | Verify lock-holding processes and follow backend procedures |
| Using `-target` as a routine deployment workflow | Can leave partially updated states | Use only for intentional recovery scenarios; follow with a full plan |
| Using `-auto-approve` in production | Skips change review opportunities | Enforce approval gates and apply approved plans |
| Manually changing resources without updating code | Causes drift and makes future plans unpredictable | Record changes, update code, or revert in a controlled way |

## 11. Recommended Practice Roadmap

You can learn through stages of progressively increasing complexity:

| Stage | Practice Focus | Completion Evidence |
|---|---|---|
| 1. Learn HCL basics | Declare variables, local values, outputs, and one resource in a sandbox | Configuration is properly formatted; `init` and `validate` succeed |
| 2. Understand plans and dependencies | Create multiple resources with references; inspect creation and deletion order | Can explain why Terraform chooses the execution order |
| 3. Reusability | Extract a group of resources into a module with clear inputs/outputs | Root module calls child module and receives expected outputs |
| 4. State management | Move exercises to a remote backend; enable versioning and locking | Multiple users share state without concurrent write conflicts |
| 5. Drift handling and testing | Make a controlled change outside Terraform, detect and resolve it | Can explain the plan and how to bring code/state back to consistency |
| 6. Automation | Build a PR plan, review, and approved apply pipeline | Pipeline uses least privilege, protects artifacts, and retains logs |

At each stage, document the goal, environment, commands run, plan before apply, and verification results. Upon finishing exercises, check remaining resources and destroy test resources that do not need to be kept. For resources containing data, explicitly define backup and deletion policies before creating them.

## 12. Pre-Apply Checklist

Before every apply, verify:

- [ ] I am in the correct root module directory using the right Terraform version.
- [ ] Providers, modules, and lock files are managed in Git.
- [ ] Current identity, account, region, and target environment are verified.
- [ ] Access permissions are sufficient and no broader than required.
- [ ] State is stored in an appropriate backend with access controls and locking for team workflows.
- [ ] `terraform fmt` and `terraform validate` passed.
- [ ] I have read the plan and understand every create, update, replace, or delete action.
- [ ] Sensitive changes to networking, IAM, data, and cost have been reviewed.
- [ ] The plan is saved and protected; authorized approvers have signed off if required by the environment.
- [ ] A post-deployment verification plan and remediation steps exist if results differ from expectations.

## 13. Self-Assessment

Learners can check their understanding by answering these questions:

1. Why are providers and resources two distinct concepts?
2. How does Terraform infer dependencies from reference expressions? When is `depends_on` actually needed?
3. Why should `.terraform.lock.hcl` be committed while state is normally not committed?
4. A plan indicates a resource will be replaced. What impacts should you verify before applying?
5. What problems do remote backends and state locking solve when multiple people collaborate?
6. How would you investigate drift if a console change does not appear in configuration?
7. Why should a production pipeline separate planning, review, and apply steps?

You can consider yourself ready for the next lab when you can prepare a sandbox environment independently, explain plan contents, protect state, and describe how to approve a change prior to apply.
