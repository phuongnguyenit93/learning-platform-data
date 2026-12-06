# Precedence Order of Value Sources and the Risk of Unintended Overrides

In Infrastructure as Code (IaC), configurations often receive values from multiple sources: defaults in declarations, environment variables, variable files, command-line arguments, parent modules, and secret management systems. These sources make it possible to reuse code across dev, staging, and production, while also introducing the risk of a value being overridden without the deployer noticing.

To keep inputs and outputs under control, you need to know where values come from, which source takes higher precedence, which values are passed into modules, and which values are exported to subsequent steps. This article uses the Terraform CLI as the primary example; other tools such as Ansible, Helm, or CI/CD platforms have their own precedence rules that must be verified against each tool's documentation.

## 1. Distinguishing inputs, derived values, and outputs

An IaC configuration typically contains three kinds of data:

- **Input:** a value supplied from outside to decide which resources are created or how they are configured. Examples: deployment region, CIDR, machine type, replica count, or environment name.
- **Derived value:** a value computed from inputs or other resources. Examples: a resource name assembled from project name and environment, or a subnet CIDR calculated from a main network range.
- **Output:** a value exposed after the tool evaluates the configuration or creates resources. Examples: VPC ID, load balancer address, or service endpoint.

In Terraform, `variable` declares inputs, `locals` holds derived values, and `output` exposes results. Do not use multiple input variables for the same concept if a value can be derived consistently from one canonical source.

```hcl
variable "project" {
  type = string
}

variable "environment" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  name_prefix = "${var.project}-${var.environment}"
}

output "name_prefix" {
  value = local.name_prefix
}
```

In this example, `project` and `environment` are inputs; `name_prefix` is derived from those two values; the output exposes the result for users or later steps to reference. If the prefix name were entered separately elsewhere, it could diverge from the two source values.

## 2. Variable precedence in the Terraform CLI

The Terraform CLI follows defined precedence rules when the same variable is set by multiple sources. For a root module, the order from lowest to highest precedence is typically:

| Order | Value source | Example | Notes |
|---:|---|---|---|
| 1 | `default` in `variable` declaration | `default = "t3.small"` | Used when no higher-precedence source exists |
| 2 | Environment variables `TF_VAR_...` | `TF_VAR_instance_type=t3.medium` | Useful for passing values from the execution environment |
| 3 | `terraform.tfvars` or `terraform.tfvars.json` | `instance_type = "t3.large"` | Default variable file in the working directory |
| 4 | `*.auto.tfvars` or `*.auto.tfvars.json` files | `prod.auto.tfvars` | Multiple files are loaded in lexical filename order; values in later files can override earlier ones |
| 5 | `-var` and `-var-file` flags on the command line | `-var="instance_type=t3.xlarge"` | Highest precedence; if the same variable appears multiple times in CLI arguments, the last value supplied is used |

For example, if `instance_type` has `default = "t3.small"`, the environment sets `TF_VAR_instance_type=t3.medium`, `terraform.tfvars` sets `t3.large`, and the command passes `-var="instance_type=t3.xlarge"`, the final value used for that run is `t3.xlarge`.

The key point is that the effective value may differ from what is visible in the configuration file a deployer currently has open. When multiple sources assign the same variable, inspect the entire execution context—especially runner environment variables and pipeline parameters.

### Command-line override example

```bash
# env/dev.tfvars sets instance_type = "t3.small"
terraform plan -var-file="env/dev.tfvars"

# The -var flag takes higher precedence than the file value
terraform plan -var-file="env/dev.tfvars" -var="instance_type=t3.large"
```

The second command uses `t3.large` for `instance_type` in that run. If a pipeline injects `-var` dynamically from a CI variable, that change might not show up in `.tfvars` file diffs. Therefore, safe logs or plan summaries should indicate the configuration source and the non-sensitive values selected.

These rules apply to root module variables in the Terraform CLI. `TF_VAR_name` environment variables do not pass directly into child modules; the parent module must forward values via arguments inside the `module` block. HCP Terraform/Terraform Enterprise, wrapper scripts, or orchestration tools may add extra variable layers and rules, so verify the actual execution platform's behavior.

## 3. Multiple variable files can override each other

Variable files help separate shared code from environment-specific values. Example:

```text
infra/
  main.tf
  variables.tf
  terraform.tfvars
  env/
    dev.tfvars
    staging.tfvars
    production.tfvars
  region.auto.tfvars
```

Having multiple files does not automatically mean configuration is clear. If the same variable appears in `terraform.tfvars`, `region.auto.tfvars`, and `production.tfvars` passed with `-var-file`, the final value depends on precedence rules and CLI invocation order.

Common risks:

- An old `.auto.tfvars` file remains in the working directory and gets auto-loaded by Terraform.
- Two `.auto.tfvars` files assign the same variable without the author noticing lexical filename order.
- A pipeline passes another environment's `-var-file` or adds `-var` overriding standard values.
- A runner reuses a workspace and retains leftover variable files from a previous job.
- A developer has an untracked local `terraform.tfvars`, causing local results to differ from CI.

To reduce confusion, establish clear conventions: which file is canonical, which files are allowed to auto-load, which are CI-only, and which files plan/apply commands must pass. You can keep an example template such as `terraform.tfvars.example` in Git, while sensitive or environment-specific files are generated from a secret manager or protected CI/CD variables.

A command can specify the environment explicitly:

```bash
terraform plan -var-file="env/production.tfvars"
```

Production pipelines should invoke commands from a controlled template, avoiding dynamically stacking multiple unreviewed variable sources. If an emergency override is required, record the reason, approver, and any non-sensitive values altered.

## 4. Declaring variables with types and validation rules

Declaring `type`, `description`, `default`, and `validation` constrains inputs. Malformed or out-of-range values should be blocked before generating a plan or applying changes.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "instance_count" {
  description = "Number of application servers"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}

variable "enable_public_access" {
  description = "Whether to allow a public entry point"
  type        = bool
  default     = false
  nullable    = false
}
```

Data types catch certain unsuitable inputs, while validation checks business rules. For instance, `environment` only accepts the three approved environment names; `instance_count` cannot be less than one or exceed the chosen cap.

`nullable = false` prevents a variable from accepting `null` when a concrete value is required. However, `default` does not replace verifying the value source. In production, do not rely on defaults for high-impact parameters such as deployment region, CIDR, machine type, public access policy, or data protection level if the team requires explicit confirmation.

## 5. Input values from environment and CI/CD

CI/CD typically supplies values to Terraform via environment variables, variable files, or command-line flags. Each method has trade-offs and risks to manage:

| Passing method | When appropriate | Risks to control |
|---|---|---|
| `TF_VAR_name` | Values provided by the runner or deployment environment | Leftover variables from prior jobs or overridden by higher-precedence sources |
| `-var-file` | Reviewable per-environment configuration | Picking the wrong file or passing multiple files with overlapping values |
| `-var` | Explicit override for a single run | Hard to spot in diffs; may appear in process arguments or logs |
| Secret manager | Passwords, tokens, private keys, or sensitive values | Overly broad permissions, secrets printed to logs, or recorded in state |
| Defaults in code | Safe, stable, shared values | Defaults unsuitable for production getting used when inputs are missing |

A pipeline should start with a clean runner, load only the variables for one environment, validate required inputs, and generate a plan. Do not reuse working directories across environments without cleanup and variable-file verification. If using `TF_VAR_...`, verify which variables are set in the job and clear them upon completion per the CI/CD platform's mechanisms.

### Do not pass secrets through unsafe sources

Do not commit passwords or tokens into `terraform.tfvars`, and do not pass secrets via `-var` if they could appear in shell history, process lists, or logs. Fetch secrets from a secret manager or protected CI/CD variable store scoped to the job's identity.

Marking a variable `sensitive = true` causes Terraform to redact its value in certain UI outputs, yet does not remove it from state or all logs. State, saved plans, and related artifacts still must be protected with access control, encryption, and proper retention policies.

## 6. Child module inputs and value-passing boundaries

Child modules receive values from parent modules through arguments in `module` blocks. Example:

```hcl
module "network" {
  source = "../../modules/network"

  name        = local.name_prefix
  cidr_block  = var.vpc_cidr
  environment = var.environment
}
```

Inside the `network` module, `name`, `cidr_block`, and `environment` are declared individually. They receive values from the parent module. If the parent module omits a required argument and the child module has no default, Terraform reports an error.

Do not let child modules rely directly on runner environment variables or read the root module's variable files. That makes modules hard to reuse and test. Modules should receive inputs through their declared interfaces so callers clearly see which data is passed in.

Keep module interfaces compact and meaningful:

- Inputs describe decisions the caller must make.
- Internal derived values are computed via `locals` when callers do not need to control them.
- Outputs expose only information consuming modules need to know.
- Changes to variable names, types, or semantics should be reviewed as interface changes that may affect callers.

## 7. Outputs and passing data to downstream steps

Outputs expose values created or queried by the configuration. Example:

```hcl
output "vpc_id" {
  description = "ID of the application network"
  value       = aws_vpc.app.id
}

output "application_endpoint" {
  description = "Application endpoint"
  value       = aws_lb.app.dns_name
}
```

Users can read outputs with `terraform output`; pipelines can use `terraform output -json` to obtain structured data for subsequent steps. Child module outputs can be referenced by the parent module via `module.<name>.<output>`.

Outputs are not an input override source. They are an interface for publishing results. If one module creates a VPC and outputs `vpc_id`, another module can accept that ID as an input. Passing it explicitly establishes clear data lineage and allows the tool to determine dependencies.

When using outputs to hand off data between jobs or systems, define schema, data types, versioning, and environment scope. Never read outputs from another workspace or state based solely on similar names; verify the exact account, project, region, and environment.

### Caution with sensitive outputs

Outputs may contain internal endpoints, resource names, or sensitive values. If an output is marked `sensitive = true`, Terraform redacts it in some default displays, yet JSON export or direct state access can still expose the value. Output values may also be stored in state.

Do not place passwords, private keys, tokens, or secret values into outputs just to pass them to another job. Instead, output a secret reference or secret identifier, and grant the target job permission to fetch the value directly from the secret manager.

## 8. Reading outputs from another state and avoiding unnecessary coupling

Terraform can read outputs from another configuration using the `terraform_remote_state` data source. This is useful when a platform state exposes a VPC ID or subnet ID to an application state.

Illustrative example:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  private_subnet_id = data.terraform_remote_state.network.outputs.private_subnet_id
}
```

This is a configuration example; adjust backend and authentication for the actual environment. The state consumer must have read permissions on the target backend. On some backends, state read permissions allow access to more data than just the referenced outputs. Therefore, do not treat `terraform_remote_state` as a secret-sharing mechanism or a safe public interface for arbitrary teams.

If you need to share data across teams or systems with differing access levels, publish non-sensitive values via artifacts, parameter stores, service catalogs, or a controlled API interface. Export only the fields actually needed.

## 9. Unintended override risks and how to detect them

Overridden values are often hard to spot by reading source code alone. Common causes, symptoms, and controls include:

| Cause | Symptom | Control |
|---|---|---|
| Multiple variable files set the same variable | Final value differs from the file being viewed | List loaded files and filename order; use explicit commands |
| CI passes `-var` or `TF_VAR_...` | Plan uses a value different from the environment file | Review pipeline config and log non-sensitive sources/values |
| Runner retains variables from a previous job | Results vary depending on runner history | Use clean runners and declare inputs explicitly |
| Default used due to missing variable | Production deploys with default settings | Remove defaults on required inputs or add validation |
| Parent module passes the wrong variable | Child module receives incorrect configuration | Review module interfaces and inspect plans |
| Output read from the wrong environment's state | New resources link to the wrong VPC/subnet | Verify backend key, workspace, account, and region |
| Secret written to output/state | Sensitive data could be exposed | Use secret references, protect state, and limit outputs |
| Same concept entered in multiple places | Values gradually drift out of sync | Use one canonical source and compute derived values via locals |

Before applying, reviewers should verify critical values in the plan: region, account, CIDR, instance type, counts, public access, encryption, backups, retention, and referenced resource IDs. If a value is wrong, track down the overriding source before applying instead of patching infrastructure manually after deployment.

## 10. Input and output control workflow in CI/CD

A reference workflow can proceed as follows:

1. **Select environment:** the pipeline receives the environment from a protected selection or designated branch/tag.
2. **Load canonical variable source:** load only the matching environment's variable file and declared CI variables.
3. **Validate inputs:** verify required variables, data types, validations, and bounds.
4. **Generate plan:** run Terraform with pinned tool/provider versions and recorded parameters.
5. **Review effective values:** inspect the plan to catch overridden values, wrong environments, or incorrect referenced IDs.
6. **Approve and apply:** apply the exact approved saved plan; if inputs or state change, generate and review a new plan.
7. **Export and hand off outputs:** export required outputs, exclude secrets, and tag them with the release ID.
8. **Verify:** downstream steps verify outputs belong to the right environment and live resources behave properly.

Example pipeline commands:

```bash
terraform init
terraform validate
terraform plan -var-file="env/production.tfvars" -out=tfplan
terraform show tfplan
```

The post-approval apply job can run:

```bash
terraform apply tfplan
terraform output -json
```

These commands illustrate the flow only; production pipelines must configure backends, identities, locking permissions, saved plan storage, and output protection. `terraform output -json` may contain sensitive values, so never print all of it to public logs. To hand off outputs, store them as protected artifacts or filter strictly to non-sensitive fields.

## 11. Principles for maintaining clear input/output interfaces

- Give every critical parameter one canonical source; avoid declaring the same concept across multiple files or variables.
- Use defaults only for safe, generally applicable values; values determining production settings should be passed explicitly.
- Use data types, validation, and `nullable` to constrain inputs.
- Select per-environment variable files explicitly; audit source precedence order.
- Keep child modules independent of the execution environment; pass data through module arguments.
- Use `locals` for derived values to avoid duplicate copies of the same information.
- Treat outputs as a controlled public interface; export only needed data.
- Never export secret values via outputs, logs, or unprotected artifacts.
- Tie outputs and artifacts to environment, commit, and release ID to prevent consuming stale data.
- Review effective values in the plan before applying.

By understanding source precedence order and designing input/output interfaces intentionally, teams can reuse modules across multiple environments while maintaining control over the configuration actually applied. Establishing a canonical source, tracking overrides, and protecting outputs reduces errors from unintended overrides and makes IaC workflows easier to audit and reproduce.
