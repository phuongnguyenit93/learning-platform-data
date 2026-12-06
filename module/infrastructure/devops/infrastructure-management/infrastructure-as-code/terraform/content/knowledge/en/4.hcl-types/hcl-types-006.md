# Distinguishing Required Attributes, Optional Attributes, and Default Values

When writing Terraform configurations in HCL, some values must be provided by users, some can be omitted, and some appear only after a provider reads or creates a resource. Understanding these cases helps design user-friendly modules, avoid planning errors, and predict what Terraform will send to the target platform.

These three common concepts live at different layers. The resource or data source schema defined by the provider determines whether an argument is required, optional, or computed. A `variable` declaration determines whether a module caller must supply a value and what default value is used. An `object` type can mark individual attributes as optional via the `optional()` function. These rules work together, without replacing one another.

## 1. Required and Optional Attributes in a Provider Schema

HCL lets you write attributes as `name = expression`, but which attributes are accepted and whether they are mandatory is determined by the resource or data source schema. That schema belongs to the provider. Terraform checks configurations against the schema during initialization, validation, and planning.

Providers commonly classify attributes into these states:

| Schema state | Meaning | Usage |
|---|---|---|
| Required | The configuration author must provide a value | Omitting the attribute causes a configuration or plan error |
| Optional | The configuration author can provide or omit it | When omitted, the provider handles it per the service's schema and API |
| Computed | The provider reads or generates the value | Usually read-only; cannot be assigned in configuration |
| Optional and Computed | Can be configured; if omitted, the provider can determine it automatically | Fits attributes that can either be overridden or populated by the platform |

`Required`, `Optional`, and `Computed` are provider schema characteristics, not HCL keywords that users add to each resource. Always consult documentation for the exact resource and provider version in use to know whether an argument is required.

### Example with an AWS Resource

In `aws_instance`, arguments like `ami` and `instance_type` must be configured to specify the VM to create. `tags` is an optional argument. An attribute like `id` is populated by the provider after the resource is created and is a computed value.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = var.tags
}

output "instance_id" {
  description = "ID of the created EC2 instance"
  value       = aws_instance.web.id
}
```

In this example, `ami` and `instance_type` are assigned explicitly. `tags` can receive an empty map if no tags are needed. `aws_instance.web.id` is not an input users guess ahead of time; the provider returns this value once information from the real resource is available.

Some resources also have attributes that are both optional and computed. For example, a provider may allow users to specify a value, or if omitted, read the existing value or let the service pick one. Exact behavior depends on the provider's schema and implementation; do not assume every optional attribute shares the same default behavior.

## 2. Required Arguments in Resource Configurations

Required arguments must be declared and have a value compatible with the schema. The value may be a constant, input variable, local value, or an expression referencing another resource. Sometimes the concrete value is unknown at plan time—such as referencing the ID of a resource about to be created; Terraform can still plan and resolve that value during apply.

For instance, an EC2 module might declare an AMI variable without a `default`:

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID used to create the EC2 instance"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Module callers must provide `ami_id`. Without a value from a variable file, CLI flag, environment variable, or module call, Terraform reports a missing input variable value. If a resource does not receive a valid required argument, Terraform cannot generate a valid plan either.

Do not confuse writing an expression on a resource with a value actually having been supplied by the user. For example, `ami = var.ami_id` is only a reference; if `ami_id` has no value, the required argument is still unsatisfied.

## 3. Optional Arguments in Resources

Optional arguments can be omitted. In that case, the provider may use a provider-defined default, let the target service apply default behavior, read the existing value, or omit the attribute from the API request. These behaviors differ across providers and resources.

For example, `tags` on `aws_instance` can be omitted when a module needs no tags:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Omitting `tags` does not mean Terraform automatically creates a map with specific tags. It means the configuration leaves that argument unset; the provider handles it according to its schema and API.

If you want behavior to be explicit for reading and review, declare the value explicitly:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  tags          = {}
}
```

Explicit values help teams express intent, though you should still understand how the provider handles empty values. For attributes affecting security, networking, encryption, backups, or cost, inspect provider documentation and the plan instead of relying on unverified defaults.

## 4. Default Values on Input Variables

In Terraform, `default` on a `variable` declaration determines what happens when a caller omits that variable. Without `default`, the variable is required on the module interface. With `default`, callers can omit the variable and Terraform uses the default value.

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID to deploy"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

variable "tags" {
  type        = map(string)
  description = "Shared tags for resources"
  default     = {}
}
```

Here, `ami_id` is a required input. `instance_type` and `tags` have default values so callers do not need to pass them. These variables can be used in a resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  tags          = var.tags
}
```

Note that `instance_type` in the resource schema is still an argument that must be configured. The variable's default lets the module supply a value for that argument automatically. These are two distinct layers: a variable can be optional to the module caller while the resource argument still must be assigned.

Callers can override default values by passing variables via `terraform.tfvars`, `*.auto.tfvars` files, `-var`, `-var-file`, `TF_VAR_name` environment variables, or module calls. Choose one consistent method per environment and avoid conflicting value sources that are hard to trace.

Example `terraform.tfvars` file:

```hcl
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.small"

tags = {
  Environment = "development"
  ManagedBy   = "Terraform"
}
```

In this case, `instance_type` uses `t3.small` instead of the default `t3.micro`; `ami_id` is supplied because it has no default.

## 5. Default Values on Object Attributes

A variable can be an object with multiple attributes. Starting in Terraform 1.3, object types support `optional()` so callers can omit individual attributes. You can pass a default value as the second argument to `optional()`.

```hcl
variable "instance_config" {
  description = "EC2 instance configuration"

  type = object({
    ami_id        = string
    instance_type = optional(string, "t3.micro")
    monitoring    = optional(bool, false)
    tags          = optional(map(string), {})
  })
}
```

In the object above, `ami_id` is a required attribute because it does not use `optional()`. The other three attributes can be omitted; Terraform fills in the declared defaults when converting the input to the object type.

A module caller can pass:

```hcl
instance_config = {
  ami_id = "ami-0123456789abcdef0"
}
```

After normalization to the object type, the value has `instance_type = "t3.micro"`, `monitoring = false`, and `tags = {}`. The resource can reference these attributes directly:

```hcl
resource "aws_instance" "web" {
  ami           = var.instance_config.ami_id
  instance_type = var.instance_config.instance_type
  monitoring    = var.instance_config.monitoring
  tags          = var.instance_config.tags
}
```

If you use `optional(string)` without a second default argument, the optional attribute receives `null` when omitted. If you use `optional(string, "t3.micro")`, Terraform replaces missing or `null` values with the declared non-null default. This is useful when designing objects with many attributes while letting callers specify only what they actually need.

Do not mark every attribute as optional. Core details such as resource identifiers, deployment regions, or essential security settings should remain required if the module cannot operate safely without them.

## 6. Distinguishing Variable Defaults from Provider Defaults

Two kinds of defaults are frequently confused:

| Declaration location | Scope of effect | Who determines the value |
|---|---|---|
| `default` in `variable` | Module input value | Module author |
| Second argument of `optional()` | Missing or null attribute in an object type | Author of the module's data type |
| Default in provider schema | Omitted resource or data source argument | Provider developer |
| Target service default | API behavior when provider sends no value | Target platform |

Terraform has no universal `default` keyword inside resource blocks to set a default for arbitrary resource arguments. A resource block only accepts arguments defined in the provider schema. Writing `default = "..."` inside a resource when the schema defines no argument named `default` causes Terraform to report `Unsupported argument`.

The valid approach is declaring a default on a variable and assigning that variable to the resource:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

If a provider documents a default for an optional argument, you can omit that argument to let the provider apply its rule. However, defaults can change across provider or service versions. For configurations needing repeatability across environments, consider setting explicit values in the module when that fits your design goals.

## 7. Null Values, Missing Values, and Unknown Values

`null` in Terraform represents the absence of a value for an argument or attribute. When passed to a resource argument, `null` generally acts like omitting the argument. If that argument is required, the result may be an error because Terraform has no required value to send to the provider.

Example:

```hcl
variable "description" {
  type    = string
  default = null
}

resource "example_service" "app" {
  name        = "application"
  description = var.description
}
```

The resource block above is valid only if `example_service`'s schema allows omitting `description` or accepts `null`. If `description` is required, a non-null value must be supplied. `example_service` here is an illustrative name; replace it with an actual resource from your provider.

For input variables, the `nullable` attribute controls whether `null` is accepted. By default, `nullable` is `true`. Set `nullable = false` when a module requires callers to supply a non-null value:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
  nullable    = false
}
```

A missing value and a `null` value are not completely identical. If a variable has a `default`, omitting the variable causes Terraform to use the default. If a variable is explicitly given `null` and allows null, `null` is preserved on regular variables; for object attributes using `optional(type, default_non_null)`, `null` is replaced by that attribute's default.

Another state is an unknown value at plan time, typically displayed as `(known after apply)`. For example, the ID of a new resource exists only after the provider creates the resource. An unknown value is not `null`, nor does it mean the user omitted the attribute; Terraform resolves it during apply or refresh.

## 8. Computed Attributes and Outputs

Computed attributes are values returned by the provider from an API or determined while reading, creating, or updating a resource. Configuration authors normally do not assign computed attributes directly. Instead, they reference them in outputs or other resources.

Example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

output "instance_id" {
  description = "Instance identifier returned by AWS"
  value       = aws_instance.web.id
}
```

Before creating the resource, `aws_instance.web.id` may be unknown. Terraform can still plan because it knows the expression will read the value from the resource after apply. Once the provider creates the resource and returns the result, the output can be inspected with `terraform output instance_id`.

Do not assign arbitrary values to computed attributes just because they appear in `terraform show` output. Check provider documentation to distinguish configurable arguments from read-only attributes. Attempting to assign a read-only attribute usually causes Terraform to report an unsupported argument or invalid configuration error.

## 9. How Terraform Handles These Cases in a Plan

Planning verifies how input values and schemas interact before modifying infrastructure. When reading a plan, check:

- Whether required arguments have values, or whether any are null or unknown.
- Whether optional arguments are omitted or explicitly set, and what behavior the provider will apply.
- Whether defaults come from variables, object types, the provider, or the target service.
- Which computed attributes are only known after apply.
- Whether changing a default modifies or replaces multiple resources.

A default change inside a module can affect every caller omitting that variable. For example, changing default `instance_type` from `t3.micro` to `t3.small` can alter VM sizing across multiple environments even when caller files stay untouched. Treat default changes like behavioral changes to the module's interface during review.

In CI/CD workflows, save the reviewed plan and ensure `apply` uses that exact plan. If configuration, variables, state, or providers change after the plan is generated, create a new plan and review it again. Do not infer impact solely from HCL diffs; the plan shows how Terraform combines configuration with state and provider schemas.

## 10. Common Errors and Troubleshooting

| Error or scenario | Common cause | Resolution |
|---|---|---|
| Missing required argument | Omitted an argument required by the resource schema | Add a value or reference a populated variable |
| No value for required variable | Variable has no `default` and caller did not pass one | Supply the variable via tfvars, CLI, environment, or module call |
| Unsupported argument | Attribute name does not exist in schema, or `default` misused inside resource | Check resource type, argument name, and provider version |
| Incorrect attribute value type | Value is incompatible with declared type | Fix type, object structure, or convert intentionally |
| Invalid null value | Required argument received null, or variable has `nullable = false` | Supply a non-null value and verify the value source |
| Result shows `(known after apply)` | Provider can only determine value after creating or reading resource | This is normal; check output after apply |
| Changing a default alters many resources in plan | Multiple callers rely on the same default | Assess blast radius, pass explicit values if needed, and review plan |

When designing modules, keep core inputs required, provide defaults for stable standard options, and use `optional()` on object fields that callers can omit. Document each variable's purpose, units, and limits; use `validation` to check input constraints; never put secrets in defaults or committed variable files.

## 11. Workflow for Inspecting an Attribute

When unsure whether an attribute is required or optional, check in this order:

1. Determine whether the attribute belongs to an input variable, object type, resource, or data source.
2. If it belongs to a resource or data source, read the schema in documentation for the exact provider and locked version.
3. If it belongs to a variable, check whether it has a `default`; if it belongs to an object, check whether it uses `optional()`.
4. Clarify the meaning of `null`, empty values, and unknown values in that context.
5. Run `terraform fmt -check`, `terraform validate`, and `terraform plan` to verify the configuration and expected impact.
6. Review the plan, especially when changing a default or removing an attribute that was previously set explicitly.

For example, if you want a module to create EC2 instances without forcing callers to pick an instance type every time, set a default on `instance_type`. If you want a configuration object with several optional fields, use `optional()` with explicit defaults. If you want the provider to determine an attribute automatically, verify that the schema marks it optional/computed and understand what happens when it is omitted. Every choice should reflect the responsibilities of the configuration layer being designed.

Properly distinguishing required, optional, computed, and default values keeps Terraform module interfaces clear, plans predictable, and changes less surprising. Configuration authors should know which values must be supplied, which can be omitted, who is responsible for defaults, and when the provider returns computed results.
