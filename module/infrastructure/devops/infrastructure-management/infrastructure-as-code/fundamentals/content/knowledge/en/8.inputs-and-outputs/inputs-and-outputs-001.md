# Input Variables, Default Values, and Required Parameters

Infrastructure as Code (IaC) needs to receive data to describe infrastructure tailored to each environment and deployment purpose. That data can include cloud regions, network address ranges, machine sizes, replica counts, service names, or backup configurations. If all values are hardcoded into the code, reusing configurations across dev, staging, and production becomes difficult; if everything is turned into an optional parameter, configurations become unpredictable and may accidentally use unsafe values.

An input variable creates an interface for callers to supply data to a configuration or module. Default values define the behavior when a caller does not pass a value. Required parameters force the deployer to provide necessary information before the tool can proceed. Good design requires clearly distinguishing which data can use a default, which data must be provided, and which data needs to be validated before creating infrastructure.

## 1. What is an input variable?

In Terraform, an input variable is declared using a `variable` block. A variable has a name and a data type, and may have a description, a default value, validation rules, or an attribute to protect sensitive data.

Example:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "instance_type" {
  description = "Virtual machine type for the application"
  type        = string
  default     = "t3.small"
}
```

The example focuses only on how variables are declared; variables such as `ami_id` and the `aws_subnet.app` resource are assumed to be declared in the related configuration.

`environment` has no `default`, so the caller must provide a value. `instance_type` has a default value, so the caller can omit it and use `t3.small`. Variables can be used in resources, modules, or expressions via the `var` prefix, for example `var.environment`.

Input variables serve several main roles:

- Separating environment-specific data from shared infrastructure structure.
- Creating a clear interface between a module and its callers.
- Allowing configurations to be reused with different sets of values.
- Helping validate data before the tool sends requests to the platform API.
- Making explicit the decisions that the deployer must make.

An input variable should represent a meaningful decision or piece of data. You should not create variables for every minor value if doing so makes the module interface cluttered.

## 2. Data types and input structures

Declaring data types helps Terraform validate values and informs users what data the module expects. Commonly used basic types include:

| Type | Meaning | Example |
|---|---|---|
| `string` | Character string | `"production"`, `"ap-southeast-1"` |
| `number` | Integer or floating-point number | `2`, `0.75` |
| `bool` | True or false value | `true`, `false` |
| `list(T)` | Ordered list of elements of the same type | `["web", "api"]` |
| `set(T)` | Unordered collection of unique elements | `toset(["dev", "prod"])` |
| `map(T)` | Mapping from keys to values of the same type | `{dev = "t3.small", prod = "m6i.large"}` |
| `object({...})` | Object with defined fields and types | `{name = "web", replicas = 2}` |
| `tuple([...])` | Ordered sequence with a defined type at each position | `["web", 2, true]` |

Example of using an object to group related parameters:

```hcl
variable "application" {
  description = "Application deployment configuration"
  type = object({
    name     = string
    replicas = number
    enabled  = bool
  })
}
```

The caller must pass an object with all required fields and matching types. This approach is useful when multiple values together describe one concept, such as an application configuration or backup policy. For large interfaces, consider splitting objects by responsibility so users do not have to pass an overly deep and confusing structure.

## 3. Default values and required parameters

### When should you set a default value?

A variable with a `default` is optional for the caller: if no other value is provided, Terraform uses the default value. Default values are appropriate when there is a common, safe, and unsurprising choice.

Example:

```hcl
variable "instance_count" {
  description = "Number of application servers"
  type        = number
  default     = 2
}

variable "enable_monitoring" {
  description = "Enable basic monitoring"
  type        = bool
  default     = true
}
```

Deployers can use these two default values for test environments or typical cases. If a different count or feature setting is needed, they can pass their own values.

Set a default when:

- The value has a general meaning and fits the majority of use cases.
- The value carries low risk and does not reduce the security level.
- Callers can understand the behavior without looking through extensive documentation.
- Changing or relying on the default value does not cause unexpected impact on managed resources.

Do not set arbitrary defaults for accounts, deployment regions, network ranges, high-privilege identities, encryption keys, or critical security parameters. An inappropriate default can cause infrastructure to be created in the wrong environment or grant broader permissions than intended.

### When must you use required parameters?

If a variable has no `default`, the module caller must provide a value. This is a clear way to indicate that a piece of information must be decided at the deployment site.

Example:

```hcl
variable "vpc_id" {
  description = "ID of the target VPC"
  type        = string
}

variable "ami_id" {
  description = "ID of the approved OS image"
  type        = string
}

variable "environment" {
  description = "Target environment: dev, staging, or prod"
  type        = string
}
```

These variables do not have default values because the configuration should not guess the target VPC, image, or environment. If a required value is missing, Terraform raises an error when evaluating the configuration and cannot proceed to produce a valid plan.

In Terraform, `nullable` defaults to `true`. Therefore, a variable without a `default` requires the caller to supply a value, but a `null` value can still be accepted unless `nullable = false` is set. When a variable must always have a non-null value, declare it explicitly:

```hcl
variable "environment" {
  type     = string
  nullable = false
}
```

Requiring a value to be provided and disallowing `null` are two related but distinct conditions. In addition, an empty string `""` is still a string; if empty strings are not acceptable, validation must be added.

## 4. Sources of variable values

Terraform can receive variable values from multiple sources. Common ways to pass them include:

- **Default value** in the `variable` declaration.
- **Environment variables** whose names start with `TF_VAR_`, for example `TF_VAR_environment`.
- **The `terraform.tfvars` or `terraform.tfvars.json` file** in the working directory.
- **Auto-loaded files** whose names end with `.auto.tfvars` or `.auto.tfvars.json`.
- **Command-line flags** `-var` and `-var-file` when running Terraform.

With the Terraform CLI, when the same variable is assigned from multiple sources, the higher-precedence source overrides the lower-precedence one. The typical order of precedence from lowest to highest is: default value, environment variables, `terraform.tfvars`/`terraform.tfvars.json`, `*.auto.tfvars` files in lexical filename order, and then `-var`/`-var-file` command-line arguments. If multiple command-line arguments are passed for the same variable, the later value can override the earlier one.

Example `dev.tfvars` file:

```hcl
environment    = "dev"
instance_count = 1
instance_type  = "t3.small"
```

You can run:

```bash
terraform plan -var-file="dev.tfvars"
```

In CI/CD, explicitly select the variable file or variable source intended for the target environment. Avoid leaving an unexpected `*.auto.tfvars` file that gets automatically loaded and overrides the active configuration. For critical values, record the source that supplied them so reviewers know why the plan has those values.

## 5. Input data validation

Data types only verify that a value has the right shape. They do not guarantee that the value is meaningful or safe. For example, `instance_count = -3` is a valid number by type, but it is not a valid server count.

Terraform supports `validation` blocks inside variable declarations to check conditions and display a message when a value is unsuitable:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "instance_count" {
  description = "Number of application servers"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count must be between 1 and 20."
  }
}

variable "name_prefix" {
  description = "Resource name prefix"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.name_prefix)) > 0
    error_message = "name_prefix must not be empty or contain only whitespace."
  }
}
```

Validation should check constraints that are meaningful to the module: allowed value sets, quantity limits, naming formats, supported regions, or relationships between fields. Error messages should clearly state the condition that must be met so users can fix issues quickly.

Do not use `try`, `lookup`, or default values to silently replace all missing data. Those mechanisms are useful when a field is genuinely optional, but they can hide typos or missing critical configuration.

## 6. Input variables vs. internal values

Not every value used in a configuration needs to become an input variable. Distinguish among:

- **Input variable:** data supplied by the caller or deployment environment.
- **Local value:** a value computed from variables or expressions inside the configuration to avoid repetition and clarify logic.
- **Output value:** information exposed by the module for callers to use.

Example:

```hcl
variable "environment" {
  type = string
}

variable "application_name" {
  type = string
}

locals {
  resource_name = "${var.environment}-${var.application_name}"
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

The caller only needs to provide the environment and application name. `resource_name` and `common_tags` are internal results computed consistently. Letting callers pass values that can already be derived from inputs gives the module redundant parameters and risks receiving conflicting values.

## 7. Designing a variable interface for a module

A good module should have an interface that is easy to understand, stable, and aligned with the module's responsibility.

Several principles:

1. **Use meaningful names.** Use `instance_count`, `vpc_id`, or `backup_enabled` instead of vague names like `value1` or `flag`.
2. **Declare explicit types.** Avoid `any` if the module can define a specific data structure.
3. **Write descriptions for important variables.** State units, formats, purpose, or usage conditions if the name alone is not clear enough.
4. **Use defaults intentionally.** Defaults must be safe, common, and not hide decisions that the deployer should make.
5. **Require foundational data.** Information that determines deployment scope or location should be provided explicitly.
6. **Validate inputs.** Check value domains and key constraints before creating resources.
7. **Avoid redundant parameters.** Use locals for values that can be computed from other inputs.
8. **Maintain compatibility when making changes.** Adding, renaming, or changing variable types can affect callers; review changes carefully and manage versions.

Example module interface for an application server group:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "subnet_id" {
  description = "Subnet where application servers are placed"
  type        = string
}

variable "instance_type" {
  description = "Virtual machine type"
  type        = string
  default     = "t3.small"
}

variable "instance_count" {
  description = "Number of instances to maintain"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
```

Here, `environment` and `subnet_id` are required inputs because they determine where the deployment goes. `instance_type` and `instance_count` have suitable defaults for typical cases, yet can be overridden per environment. In production, the team can choose different values through a reviewed variable file.

## 8. Managing sensitive variables

Some variables contain passwords, tokens, keys, or sensitive data. Terraform allows marking a variable with `sensitive = true` to restrict displaying its value in certain messages and outputs:

```hcl
variable "database_password" {
  description = "Database connection password"
  type        = string
  sensitive   = true
  nullable    = false
}
```

`sensitive = true` primarily controls how Terraform displays values; it does not automatically remove values from state or all plan files. Therefore:

- Do not commit passwords, tokens, or keys to the source code repository.
- Retrieve secrets from a secret manager or CI/CD secret mechanism.
- Use short-lived identities and credentials whenever possible.
- Restrict read access to state, plan files, and logs.
- Do not print secret values in outputs or debug messages.

Marking a variable as `sensitive` does not replace protecting the secret source and state backend. If a value does not need to persist long-term in state, consider sensitive-data handling mechanisms appropriate to the Terraform version and resources used; check the documentation carefully before applying.

## 9. Module outputs

Input variables receive data from callers; outputs expose useful information after the module is evaluated or applied. Outputs can be network IDs, endpoint addresses, resource names, or information for another module to reference.

Example:

```hcl
output "application_instance_ids" {
  description = "IDs of managed application instances"
  value       = aws_instance.app[*].id
}

output "application_subnet_id" {
  description = "Application subnet ID"
  value       = var.subnet_id
}
```

The output example assumes the module has an `aws_instance.app` resource declared elsewhere in the configuration.

A calling module can reference an output via `module.<module_name>.<output_name>`. Outputs should also be designed intentionally: expose only the data that callers actually need, and avoid exporting secrets or unnecessary internal details. Outputs are marked `sensitive` when they contain sensitive values, while state still must be protected.

## 10. Variable verification workflow before applying

Before deploying, the team should verify:

1. All required parameters have been provided.
2. Values have the right types and fall within allowed domains.
3. Default values are appropriate for the target environment.
4. Variable sources are clearly identified and there are no unintended overrides.
5. Sensitive variables come from secure sources and do not appear in logs.
6. The change plan reflects the expected resources and attributes according to the inputs.
7. Outputs expose only necessary information and do not leak secrets.

With Terraform, you can run `terraform fmt -check`, `terraform validate`, and `terraform plan` to check configuration, data types, and expected impact. Generating a successful plan does not prove every input decision is correct; reviewers still need to confirm the environment, region, permissions, counts, networking, and high-impact parameters.

## 11. Real-world scenario

A team uses the same module to deploy an application in dev and production. The module requires callers to provide `environment`, `subnet_id`, and `ami_id`, because these values depend on the environment. The module sets a default of `instance_count = 2` for typical cases and validates that the count stays within allowed limits.

Dev uses a `dev.tfvars` file with one server and a small machine type. Production uses a `prod.tfvars` file with a larger count and an approved machine type. The pipeline selects the appropriate variable file based on the target environment, runs validation, and creates a plan. Reviewers verify that the subnet, image, count, and machine type match production before approving the apply.

The database password is retrieved from a secret manager at runtime and marked `sensitive` in the configuration. The state backend is encrypted and has restricted read permissions. After applying, the module outputs resource IDs and endpoints needed for the pipeline to verify the service.

This example shows how separating required variables, default values, environment-specific data, and secrets allows a single module to be reused while keeping caller responsibilities clear.

## 12. Key takeaways

- Input variables form the interface for callers to provide data to a configuration or module.
- Variables with a `default` are optional; variables without a `default` require the caller to supply a value.
- `nullable = false` is used when a variable is not allowed to receive `null`; empty strings still require separate validation if disallowed.
- Choose specific data types and validate value domains to catch errors early.
- Use defaults for safe, common values; explicitly require parameters that determine scope and security.
- Understand variable sources and precedence order to prevent unintended overrides.
- Use locals for internal values computable from inputs; use outputs to expose necessary information to callers.
- Protect secrets in their sources, state, plan files, and logs; `sensitive` does not replace storage protection.

When designing input variables, determine what callers need to decide, which values can safely have defaults, and which conditions must be validated. A clear interface makes modules easier to reuse, change plans easier to review, and reduces the risk of deploying to the wrong environment.
