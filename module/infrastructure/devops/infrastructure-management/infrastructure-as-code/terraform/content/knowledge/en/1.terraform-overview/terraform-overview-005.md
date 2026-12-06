# Workflow from Writing Configuration to Plan, Apply, and Change Management

Terraform turns infrastructure descriptions into changes that can be reviewed and repeatedly executed. Operators declare the desired state using HCL, initialize the working directory, validate the configuration, generate a plan, review the plan, and only then apply it. After deployment, Terraform uses state to link the configuration to real resources; backends and locking mechanisms help multiple people or pipelines collaborate safely.

This workflow forms the foundation of infrastructure management with Terraform: providers connect to target platforms, resources describe infrastructure assets, modules group reusable configurations, and the dependency graph determines creation and update ordering. `plan` and `apply` create an important control boundary between intent in code and changes on real systems.

## 1. Lifecycle of a Change

A Terraform change typically goes through the following steps:

| Stage | Action Taken | Outcome to Review |
|---|---|---|
| Declare | Edit `.tf` files, input variables, and modules | Configuration reflects the desired state |
| Initialize | Run `terraform init` | Providers, modules, and backend are prepared |
| Validate | Run `terraform fmt` and `terraform validate` | HCL is formatted and structurally valid |
| Plan | Run `terraform plan` | List of actions Terraform intends to execute |
| Approve | Read the plan carefully and confirm scope | Responsible party understands the impact before deployment |
| Apply | Run `terraform apply` | Infrastructure is adjusted and state is updated |
| Monitor | Inspect results, drift, and subsequent changes | State and infrastructure continue to be managed consistently |

For small changes on a personal machine, one person might run these sequentially. In a team or production environment, checks, reviews, and approvals should be explicitly enforced in pull requests and CI/CD pipelines.

## 2. Writing HCL Configuration

Terraform reads `.tf` files in the working directory as a unified configuration. A configuration typically contains these components:

- `terraform`: declares the Terraform version and required providers.
- `provider`: configures how Terraform authenticates and connects to a platform, such as AWS, Azure, or another service.
- `resource`: describes a resource to be created or managed.
- `variable` and `output`: define input data and exported values.
- `module`: packages configurations for reuse and divides the system into parts with clear responsibilities.

The minimal example below declares a storage bucket on AWS:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type        = string
  description = "AWS region for resource deployment"
}

variable "bucket_name" {
  type        = string
  description = "Unique bucket name on AWS"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "assets" {
  bucket = var.bucket_name

  tags = {
    ManagedBy = "Terraform"
    Purpose   = "assets"
  }
}
```

The provider entry in `required_providers` specifies the plugin source and version constraints. The `provider` block supplies connection settings; credentials should be supplied via an appropriate runtime mechanism, such as environment variables or workload identity, rather than writing access keys directly into `.tf` files.

A resource has a Terraform address in the form `type.name`—in this example, `aws_s3_bucket.assets`. This address is used in references across configuration blocks. When one resource references an attribute of another resource, Terraform can infer the dependency relationship and order execution accordingly. Only use `depends_on` when there is a real dependency that Terraform cannot infer from data references.

As configurations grow larger, related groups of resources can be moved into modules. Modules help reuse conventions, inputs, and outputs; they do not eliminate the need to inspect the plan at the root configuration level, because a change inside a module can still affect many resources.

## 3. Initializing and Validating Configuration

In the root directory of the configuration, run:

```bash
terraform init
```

This command downloads required providers, retrieves referenced modules, and initializes the configured backend. For projects using Git, commit `.terraform.lock.hcl` so the team shares the resolved provider version selection. The `.terraform/` directory contains local working data and is normally not committed.

After initializing, format and validate the configuration:

```bash
terraform fmt -recursive
terraform validate
```

`terraform fmt` standardizes HCL formatting; `-check` can be used in CI to report an error when files are unformatted without modifying them:

```bash
terraform fmt -check -recursive
```

`terraform validate` checks configuration validity, references, and data types to the extent Terraform can verify them statically. It does not prove that the target account has sufficient permissions, available quotas, valid resource names on the platform, or that the operation will be safe. Those aspects must be evaluated further via the plan and deployment environment.

Only use `terraform init -upgrade` when intentionally updating providers or modules within version constraints. After upgrading, review changes in `.terraform.lock.hcl`, re-run checks, and evaluate the plan before merging changes into the main branch.

## 4. Generating and Reading an Execution Plan

The `terraform plan` command compares the desired configuration against state and information read from infrastructure, then computes the required actions:

```bash
terraform plan
```

Common symbols in a plan:

| Symbol | Meaning |
|---|---|
| `+` | Create resource |
| `-` | Delete resource |
| `~` | Update resource in place |
| `-/+` | Destroy and then recreate resource |
| `<=` | Read data during apply |

Do not look solely at the summary line counting additions, updates, and deletions. Inspect each resource, which attributes change, whether the change forces resource replacement, and whether it affects data or running services. A small edit in HCL can lead to replacing a critical resource if that attribute cannot be updated in place.

To save a plan to a file for review and for applying the exact reviewed plan:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
```

The saved plan file serves as input to `terraform apply change.tfplan`. This file can contain sensitive data, including values marked sensitive in the configuration; restrict access permissions, retention duration, and storage locations. Never expose plan artifacts publicly in logs or source repositories.

In CI scripts, `-detailed-exitcode` helps distinguish between no changes, changes present, and errors:

```bash
terraform plan -detailed-exitcode
```

Exit code `0` means no changes, `1` means an error occurred, and `2` means the plan contains changes to review. Pipelines must handle these three states separately; do not treat every non-zero exit code as the same kind of error.

### Dependency Graph

Terraform constructs a graph from references among resources, data sources, and modules. For example, if one resource uses an ID exported by another resource, Terraform knows the resource supplying the ID must be ready first. The graph lets Terraform execute independent branches in parallel while preserving ordering where dependencies exist.

You can export the graph to aid analysis:

```bash
terraform graph
```

This command outputs a DOT representation of the graph. When a visual diagram is needed, you can pipe the output through Graphviz. The graph is useful for finding circular dependencies, understanding why a resource is recreated, or identifying operations that can run in parallel. Avoid adding `depends_on` indiscriminately, as overly broad manual dependencies reduce parallel execution and make plans harder to interpret.

## 5. Reviewing and Applying Changes

Before applying, reviewers should confirm:

1. The workspace, account, region, and backend point to the correct environment.
2. Created, updated, or deleted resources match the intended change objective.
3. Replacements or deletions have been assessed for data impact, downtime, and dependencies.
4. Changes to access permissions, networking, encryption, and security settings have been reviewed.
5. Sensitive values are not exposed in review output or logs.

With interactive planning, `terraform apply` generates a new plan and prompts for confirmation before execution:

```bash
terraform apply
```

In a workflow where a saved plan has been reviewed, apply that exact file:

```bash
terraform apply change.tfplan
```

When passed a saved plan file, Terraform executes the actions in that plan without asking for interactive confirmation again. Therefore, approval controls must be enforced prior to the apply step in the pipeline. If state or infrastructure changes and renders the plan invalid, Terraform may refuse to apply it; in that case, generate a new plan and review it again.

After applying, read the command output and verify the target system. A successful apply indicates Terraform completed the operations reported by providers, but does not replace checking the application, connectivity, monitoring, and service operational criteria.

## 6. Managing State, Backends, and Locking

State maps resource addresses in configuration to identifiers and attributes of real-world objects. Terraform uses state to know which resources are already managed, detect differences, and determine subsequent actions. State can contain passwords, internal IDs, network addresses, or other sensitive data; treat state as critical data that requires protection.

In team environments, use a suitable remote backend to store state centrally. The backend must satisfy requirements for access control, encryption, backups, versioning, and state locking. Backend configuration is typically initialized with `terraform init`; when changing backends, carefully read migration or reconfiguration prompts and verify state is placed in the right location.

State locking prevents multiple processes from writing to the state of a workspace at the same time. When an operation holds a lock, another process usually waits or terminates with a lock message. Do not manually remove locks just to bypass errors; first verify that the lock-holding process has stopped and follow the backend's recovery procedure. Not every backend supports locking, so check the characteristics of the backend in use.

Useful commands for inspecting state:

```bash
terraform state list
terraform state show aws_s3_bucket.assets
```

These commands let you inspect resources managed by Terraform and attributes of a specific address. Avoid editing the state file directly with a text editor. For state-modifying operations such as moving an address or removing a resource from management, take a backup, confirm the exact workspace, and follow a reviewed procedure; mistakes can break Terraform's link to real resources.

## 7. Detecting and Handling Drift

Drift occurs when real infrastructure changes outside Terraform configuration and workflows—for instance, someone edits a resource directly in the console or another automated system modifies an attribute. During a standard plan run, Terraform refreshes data from providers and compares it against configuration to highlight differences.

When drift is detected, determine whether the out-of-band change was intentional:

- If the out-of-band change is unauthorized and configuration remains the source of truth, inspect the plan so Terraform restores infrastructure to the desired state.
- If the change is a new decision to retain, update the corresponding HCL, generate a new plan, and review it like a standard change.
- If the goal is to update state to reflect actual status without altering infrastructure, use refresh-only mode after careful inspection:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

`refresh-only` updates state based on information read from infrastructure; it does not replace updating configuration to describe the long-term desired state. Do not automatically accept every drift without understanding its root cause, as doing so may legitimize an out-of-process change or mask a security incident.

## 8. Integrating the Workflow into CI/CD

A controlled Terraform pipeline usually separates planning and applying steps:

1. When a pull request is opened, the pipeline checks formatting, validates, and generates a plan for the right workspace/environment.
2. The plan is stored as an access-restricted artifact so reviewers can inspect its impact.
3. Authorized approvers approve the pull request or deployment step according to team rules.
4. The apply pipeline uses the approved plan with short-lived credentials and least-privilege permissions.
5. Deployment results are logged; errors are handled according to operational procedures without automatically bypassing lock states or state errors.

The pipeline must ensure plan and apply use the same configuration, Terraform version, provider lock file, workspace, and backend. Never run concurrent applies against the same state. You can combine CI/CD concurrency controls with backend locking to reduce conflicts. Secrets should be provided from a secret store or workload identity; never store them in HCL variables, committed `.tfvars` files, or build logs.

Files typically managed in Git include `.tf` files, non-sensitive sample variable files, and `.terraform.lock.hcl`. Items such as `.terraform/`, local state, plan files, and variable files containing secrets should be excluded from the source repository or stored in dedicated secure locations per team policy.

## 9. End-to-End Workflow Example

Using the bucket configuration above, a basic run can be carried out as follows:

```bash
# 1. Initialize providers and backend
terraform init

# 2. Format and validate HCL
terraform fmt -recursive
terraform validate

# 3. Create a plan for review
terraform plan -out=change.tfplan -var="aws_region=ap-southeast-1" -var="bucket_name=unique-bucket-name"
terraform show change.tfplan

# 4. After the plan is approved, apply the exact reviewed plan
terraform apply change.tfplan

# 5. Inspect resources managed by Terraform
terraform state list
```

Replace the example values with valid region and naming values for your target environment. In real projects, manage inputs through appropriate variable files or CI/CD variable injection systems; do not put credentials on the command line because flags can appear in shell history or process logs. The `change.tfplan` file must also be protected because it may contain sensitive data.

If you modify HCL after creating a plan, regenerate the plan and review the new version. If another apply or out-of-band change affects state, re-evaluate the plan before deploying as well.

## 10. Common Errors and Best Practices

| Scenario | How to Handle |
|---|---|
| Providers or modules not downloaded | Run `terraform init` in the right configuration directory and check connectivity, sources, and version constraints |
| `terraform validate` reports missing variables or references | Check variable declarations, data types, resource names, and module inputs |
| Plan proposes replacing or deleting resources | Inspect which attributes changed, data impact, and dependencies before approving |
| State is locked | Verify any active running process and backend; only clear abandoned locks following recovery procedures |
| Plan cannot apply because state changed | Generate a new plan, re-read differences, and request re-approval given the change scope |
| Drift exists between configuration and infrastructure | Identify the origin, decide on the desired state, then update HCL or run a controlled refresh-only |

When managing infrastructure long-term, keep configurations in version control, lock provider versions, review plans before impactful changes, protect state and plan artifacts, use a locking-capable backend for team environments, and clearly record who is authorized to apply. When a rollback is needed, it is generally better to edit or revert the configuration to the previous desired state and generate a new plan to see what Terraform will do. Do not use `terraform destroy` as a general rollback operation, as that command can delete all managed resources within the execution scope.

The workflow `write configuration → init and validate → plan → review → apply → monitor` makes every infrastructure change explainable, verifiable, and traceable. When combined with protected state, a locking-capable backend, version control, and CI/CD with approvals, Terraform supports consistent infrastructure deployments across multiple environments and reduces risks from manual changes.
