# Distinguishing local values from input variables and output values

In Terraform, input variables, local values, and output values all carry data within a configuration, but they solve three different needs. Input variables accept values from users or a parent module; local values name expressions computed inside a module; output values expose results that a module provides to callers or operators.

Properly distinguishing these three concepts helps design modules with clear interfaces, avoid repeated expressions, and control data flow during infrastructure deployment. Within the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, they connect with providers, resources, modules, the dependency graph, and the plan/apply workflow. This lesson belongs to the **Local values and outputs** chapter.

## 1. Three roles in a Terraform module

| Concept | Declared with | Purpose | Who provides or consumes it? |
|---|---|---|---|
| Input variable | `variable` block | Receive configuration from outside the module | Passed in by the root module operator or parent module |
| Local value | `locals` block | Name and reuse internal expressions | Referenced by other expressions in the same module |
| Output value | `output` block | Expose a value from the module | Consumed by a parent module or root module operator |

The data flow can be visualized as follows:

```mermaid
flowchart LR
    A["Terraform operator or parent module"] --> B["Input variables: var.*"]
    B --> C["Local values: local.*"]
    B --> D["Resources and data sources"]
    D --> C
    C --> E["Resource arguments"]
    C --> F["Output values"]
    D --> F
    F --> G["Parent module or terraform output"]
```

The diagram illustrates the typical flow. A local value can reference input variables, resources, data sources, or child module outputs; an output value can expose a local value or resource attributes. Terraform determines dependencies through these references when building the execution graph.

## 2. Input variable: data entering a module

An input variable is the interface through which users configure a module from outside. It allows changing deployment behavior or parameters without modifying the module's source code.

Declared with a `variable` block:

```hcl
variable "project_name" {
  type        = string
  description = "Short name used to identify the project"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances"
  default     = 2
}
```

In this example:

- `project_name` has no default, so the caller must provide a value.
- `environment` has a default value of `development`.
- `instance_count` accepts a number and defaults to `2`.

Inside the module, reference an input variable with the `var.` prefix:

```hcl
locals {
  deployment_label = format("%s-%s", var.project_name, var.environment)
}
```

Input variables are suitable for information that users need to decide, such as project name, region, instance count, network CIDR, instance size, or feature toggles.

Values for input variables can come from many sources, such as `tfvars` files, `-var` flags, `TF_VAR_...` environment variables, default values, or arguments passed by a parent module. How values are supplied should be clear when running in CI/CD so pipelines do not depend on interactive input.

### 2.1. Input constraints and validation

Input variables can declare `type`, `description`, `default`, and other attributes such as `sensitive` or `validation`. Type constraints help Terraform check data structure; validation enforces business rules on values.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment: development, staging, or production"
  default     = "development"

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}
```

This example restricts the environment name to an allowed set of values. When a user passes another value, Terraform reports a validation error and does not proceed with planning as if the input were valid.

Input variables form part of a module's public contract. Therefore, use clear names, describe units or value ranges, and only set a default when the module genuinely has a sensible default choice.

## 3. Local value: names for internal expressions

A local value lets you name an expression for reuse within the same module. Local values are declared in one or more `locals` blocks (with an `s`) and referenced with the `local.` prefix.

```hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)

  common_tags = {
    managed_by = "terraform"
    project    = var.project_name
    env        = var.environment
  }

  enable_backups = var.environment == "production"
}
```

The local values above respectively:

- Build a resource name prefix from the project name and environment.
- Create a shared tag map for resources.
- Compute a boolean value based on the environment.

Once declared, other parts of the same module can reference them:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
  tags   = local.common_tags
}
```

This is an illustrative example for the AWS provider; actual bucket names must comply with S3 naming rules and be unique within the applicable scope. Provider configuration and specific deployment prerequisites are declared in the corresponding parts of the project.

Local values are useful when:

- A long expression is used in multiple places.
- Multiple resources need the same set of tags or naming convention.
- Computation logic from multiple input variables needs to be consolidated.
- You want to clarify the business meaning of an expression in the configuration.
- You want to change internal computation without altering the module's input/output interface.

A local value is not an input parameter. Module callers do not pass values directly to `local.name_prefix` and cannot override a local value via module arguments. If callers should choose a value, declare an input variable and use a local to compute from that variable.

### 3.1. Scope and referencing local values

A local value is scoped only to the module where it is declared. A child module cannot directly reference a parent module's locals, and a parent module cannot directly read a child module's local values.

Example:

```hcl
locals {
  resource_name = format("%s-api", var.project_name)
}

resource "example_service" "api" {
  name = local.resource_name
}
```

In this example, `local.resource_name` can only be used in the module containing the `locals` block. If another module needs that value, the current module must expose it via an output value.

The `example_service` resource type in the snippet is an illustrative name for a specific provider resource; in practice, replace it with the actual resource type used by your provider.

Multiple `locals` blocks can be declared in the same module to organize configuration by group. However, each local name within a module must be unique. Do not reuse the same local name across two different blocks expecting Terraform to pick one.

A local value can reference input variables, other local values, data sources, resources, and module outputs. Terraform analyzes references to determine dependency order. Avoid creating reference cycles, such as `local.a` depending on `local.b` while `local.b` also depends on `local.a`.

### 3.2. Local values are not managed resources

A local value is only a named expression in the configuration. It does not create a resource, has no resource address of its own, and is not managed as an independent object in state.

Example:

```hcl
locals {
  app_name = format("%s-%s", var.project_name, var.environment)
}
```

`local.app_name` is evaluated by Terraform whenever the configuration needs to be evaluated. If input values change, the expression result can also change. The local itself performs no create, update, or delete operations on infrastructure; the resources using that result determine resource changes.

## 4. Output value: data leaving a module

An output value exposes a value from a module. It forms the output interface so a parent module can consume results, or so operators can inspect important information after deploying the root module.

Declared with an `output` block:

```hcl
output "application_name" {
  description = "Computed name used by the application resources"
  value       = local.name_prefix
}
```

In this example, the `application_name` output exposes the local value `name_prefix`. Callers do not access the local directly; they read the output exposed by the module.

Outputs also commonly return resource attributes:

```hcl
output "logs_bucket_name" {
  description = "Name of the log storage bucket"
  value       = aws_s3_bucket.logs.bucket
}
```

An output value is only resolved when its expression can be evaluated by Terraform. If an output references an attribute of a newly created resource, Terraform manages the dependency to obtain the value after the resource is created or read.

### 4.1. Child module and root module outputs

Suppose a project has the structure:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── application/
        ├── main.tf
        ├── variables.tf
        ├── locals.tf
        └── outputs.tf
```

The child module `application` declares outputs:

```hcl
# modules/application/outputs.tf
output "application_name" {
  description = "Name assigned to the application"
  value       = local.application_name
}

output "bucket_name" {
  description = "Name of the application log bucket"
  value       = aws_s3_bucket.logs.bucket
}
```

The root module calls the child module and passes inputs:

```hcl
# main.tf in root module
module "application" {
  source = "./modules/application"

  project_name = var.project_name
  environment  = var.environment
}
```

The root module can reference child module outputs using `module.<module_name>.<output_name>`:

```hcl
# outputs.tf in root module
output "application_name" {
  description = "Application name returned by the child module"
  value       = module.application.application_name
}

output "logs_bucket_name" {
  description = "Log bucket returned by the child module"
  value       = module.application.bucket_name
}
```

Only values exposed by the child module via outputs can be referenced by the parent module this way. If an internal value is needed outside the module, consider whether it should become an output. Avoid exposing too many internal details that make the module interface hard to evolve.

### 4.2. Viewing outputs after deployment

For the root module, stored outputs can be inspected with:

```shell
terraform output
terraform output application_name
terraform output -json
```

The first command displays root module outputs. The second queries a specific output. The `-json` flag emits data in JSON format, useful for scripts or automation tools.

Note that outputs marked `sensitive` are generally masked in standard output, whereas `-json` and `-raw` can reveal sensitive values in plaintext. Use these flags only in environments and workflows with controlled access; avoid writing the results into logs or public artifacts.

Child module outputs do not automatically become visible at the root level. If operators or external systems need to read a value, the root module must re-export it via its own output.

### 4.3. Protecting sensitive outputs

If an output contains sensitive data, it can be marked `sensitive = true`:

```hcl
output "service_endpoint" {
  description = "Endpoint used by internal application clients"
  value       = aws_db_instance.app.endpoint
  sensitive   = true
}
```

The `sensitive` attribute causes Terraform to mask the value in certain CLI outputs and UI displays. It does not encrypt the value and does not remove it from state. Anyone with permission to read state or query outputs appropriately can still retrieve that data. Therefore, protect the backend, restrict state access permissions, and handle outputs carefully in logs or artifacts.

Do not expose passwords, tokens, or private keys through outputs just because they can be marked `sensitive`. Consider whether the module genuinely needs to return that data and use a secrets manager or appropriate secret-sharing mechanism instead.

## 5. Direct comparison of input variables, local values, and output values

| Criterion | Input variable | Local value | Output value |
|---|---|---|---|
| Data direction | Entering the module | Used internally in the module | Leaving the module |
| Declaration syntax | `variable "name" {}` | `locals { name = ... }` | `output "name" {}` |
| How to reference | `var.name` | `local.name` | `module.child.name` from parent; `terraform output` at root |
| Who determines value | Operator or parent module | Expression inside the module | Expression exposed by the module |
| Has default? | Can have one | Value is an expression | No default |
| Scope | Module declaring the variable | Module declaring the local | Exposed through the module interface |
| Purpose | Configure the module | Organize logic and avoid repetition | Share results |

You can remember them with three questions:

- **Input variable:** What information does the module need from outside?
- **Local value:** What intermediate values does the module need to compute or name?
- **Output value:** What results does the module want to provide externally?

All three concepts combine in a single flow:

```hcl
variable "project_name" {
  type        = string
  description = "Project name"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

locals {
  application_name = format("%s-%s", var.project_name, var.environment)
}

output "application_name" {
  description = "Computed application name"
  value       = local.application_name
}
```

The operator passes `project_name` and may choose `environment`; Terraform uses both inputs to compute `local.application_name`; the module exposes the result via the `application_name` output.

## 6. Combining all three in a practical example

Suppose you need a module to store application logs. Users choose the project name and environment; the module computes the bucket name, attaches common tags, and returns the bucket name after creation.

**File `variables.tf`:**

```hcl
variable "project_name" {
  type        = string
  description = "Short project identifier used in resource names"
}

variable "environment" {
  type        = string
  description = "Environment in which the bucket is deployed"
  default     = "development"
}
```

**File `locals.tf`:**

```hcl
locals {
  bucket_name = format(
    "%s-%s-logs",
    var.project_name,
    var.environment
  )

  common_tags = {
    project     = var.project_name
    environment = var.environment
    managed_by  = "terraform"
  }
}
```

**File `main.tf`:**

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = local.bucket_name
  tags   = local.common_tags
}
```

**File `outputs.tf`:**

```hcl
output "logs_bucket_name" {
  description = "Name of the bucket created for application logs"
  value       = aws_s3_bucket.logs.bucket
}
```

Processing flow:

1. The operator supplies `project_name`; `environment` takes the passed value or uses the default.
2. Terraform computes `local.bucket_name` and `local.common_tags`.
3. Resource `aws_s3_bucket.logs` uses the local values to configure the bucket.
4. Output `logs_bucket_name` exposes the bucket name from the resource attribute.
5. If this is a child module, the parent module can retrieve the value via `module.<module_name>.logs_bucket_name`. If this is the root module, an operator can view it with `terraform output logs_bucket_name`.

The bucket name in this example must be checked against S3 naming and uniqueness rules. Provider configuration and provider version constraints must also be declared properly before initializing the project.

## 7. Dependencies and common errors

Terraform builds the dependency graph from references between expressions. For example, a resource uses `local.bucket_name`, while that local uses `var.project_name`. Terraform understands that input values are needed before evaluating the local and that the resource needs the local before resource configuration is complete.

There is no need to declare `depends_on` just to describe data references already explicit in expressions. `depends_on` is for hidden dependencies that Terraform cannot infer from direct references; unnecessary use can complicate the graph and reduce planning precision.

| Symptom | Common cause | Resolution |
|---|---|---|
| `var.name` not found | Input variable not declared or misspelled | Check the `variable` block and variable name |
| `local.name` not found | Local not declared or misspelled | Check `locals` blocks in the right module |
| Parent module cannot access child module's local | Local values are scoped internally to the module | Declare an output in the child module and reference the output from the parent |
| Parent module does not see output | Child module has not declared the output or output name is wrong | Check the `output` block and the `module.<name>.<output>` expression |
| Dependency cycle | Locals or resources reference each other in a loop | Split expressions and eliminate circular references |
| Output has no value before apply | Output depends on an attribute available only after the resource is created or read | Run plan to inspect projected changes and apply per approved workflow before reading final results |
| Sensitive value appears in logs | `sensitive` not set or external tool prints the data | Check outputs, state access permissions, and how the pipeline handles data |

Common commands to verify configuration:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

`terraform validate` checks configuration structure and internal consistency after initializing the working directory. `terraform plan` evaluates changes based on configuration, inputs, state, and providers. Review the plan before running `terraform apply`.

## 8. Principles for clean module design

- Use input variables for values callers need to decide or customize.
- Use local values for intermediate expressions, naming rules, and data shared within the module.
- Use output values to expose results that are genuinely useful to a parent module or operator.
- Name variables, locals, and outputs consistently and clearly describe their purpose.
- Keep local values internal; expose via output only when integration requires it.
- Avoid repeating long expressions across multiple resources; group appropriate calculations into `locals`.
- Do not create redundant outputs that leak internal details or sensitive data.
- Protect state and sensitive outputs; `sensitive` does not replace access control.
- Verify configurations with `terraform fmt`, `terraform validate`, and `terraform plan` before applying.

## Checklist

- [ ] Input variables represent values to be received from users or a parent module.
- [ ] Input variables have appropriate types and descriptions; defaults are used only when sensible.
- [ ] Local values are declared in `locals` blocks and referenced via `local.<name>`.
- [ ] Local values are used only within the module where they are declared.
- [ ] Shared expressions are grouped into `locals` when doing so improves readability.
- [ ] Output values are declared with `output` blocks and have a `value` expression.
- [ ] Parent modules access child module outputs via `module.<module_name>.<output_name>`.
- [ ] The root module re-exports outputs that operators need to inspect.
- [ ] Sensitive values are protected in state, outputs, logs, and artifacts.
- [ ] There are no dependency cycles among locals and resources.
- [ ] Configuration passes `terraform fmt`, `terraform validate`, and has been reviewed with `terraform plan`.

## References

- [Terraform Language: Local Values](https://developer.hashicorp.com/terraform/language/values/locals)
- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform CLI: output](https://developer.hashicorp.com/terraform/cli/commands/output)
