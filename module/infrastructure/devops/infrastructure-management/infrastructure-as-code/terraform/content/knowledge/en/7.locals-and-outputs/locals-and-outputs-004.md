# Declaring outputs to expose root module and child module results

## Outputs are a module's result-publishing interface

In Terraform, resources describe the infrastructure to be managed, while outputs expose values that users or other modules need after configuration evaluation. Outputs are commonly used to display IDs, addresses, names, endpoints, or aggregated information produced from resources and HCL expressions.

A module can contain multiple `.tf` files; placing outputs in `outputs.tf` is a common convention that helps readers locate the output interface, though Terraform loads all configuration files in the same module directory so the filename does not change the semantics of `output` blocks.

Within the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, outputs connect infrastructure layers: the root module can expose deployment information to operators or pipelines, while child modules can expose results for parent modules to consume. Clear output design makes modules easier to reuse, test, and integrate into `plan`/`apply` workflows and CI/CD.

## Structure of an output block

An output block has the form:

```hcl
output "output_name" {
  description = "Short description of the exposed value."
  value       = expression
  sensitive   = false
}
```

Commonly used attributes:

- **Output name** (`output_name`) is a unique identifier within the module scope. This name is used when referencing a child module's output or querying a root module's output from the CLI.
- **`description`** describes the meaning, unit, or usage of the value. Descriptions help others use the module without reading its full implementation.
- **`value`** is an HCL expression producing the output value. This is a required attribute; Terraform infers the type from the expression rather than declaring `type` directly in the output block.
- **`sensitive`** marks sensitive values so Terraform masks them in certain messages and standard CLI output. Defaults to `false`.
- **`depends_on`** declares explicit dependencies when a wait relationship cannot be inferred from the `value` expression. Use only when there is a clear reason.

Outputs can return many value types: string, number, bool, list, set, map, object, or tuple. The value can be a resource attribute, a local value, a composite expression, or a child module output.

## Declaring outputs in the root module

The root module is the module in the working directory where you run Terraform commands such as `terraform plan`, `terraform apply`, and `terraform output`. Root module outputs serve as the interface displaying results to operators, pipelines, or systems invoking Terraform.

For example, a root module creates a VPC and two subnets:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "public" {
  for_each = {
    a = "10.40.1.0/24"
    b = "10.40.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}

output "vpc_id" {
  description = "ID of the VPC created for the application."
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "Map of public subnet IDs by configuration key."
  value = {
    for key, subnet in aws_subnet.public : key => subnet.id
  }
}
```

Here, `vpc_id` exposes the VPC ID, and `public_subnet_ids` exposes a map with keys `a` and `b`. Because the output expressions directly reference resource attributes, Terraform automatically infers that the outputs depend on those resources. If a resource is newly created, the ID value may be unknown during plan and resolved after apply.

An output can expose a value standardized by a local value instead of repeating a long expression:

```hcl
locals {
  service_endpoint = "https://${aws_lb.app.dns_name}"
  common_tags = {
    ManagedBy = "Terraform"
    Service   = var.service_name
  }
}

output "service_endpoint" {
  description = "Service access address after deployment."
  value       = local.service_endpoint
}
```

Local values consolidate expressions and computation rules inside a module; outputs decide which values are exposed externally. Not every local value needs to become an output. Only expose values that users or calling modules genuinely need.

## Reading root module outputs from the CLI

After a successful apply, you can inspect all root module outputs with:

```bash
terraform output
```

To inspect a specific output:

```bash
terraform output vpc_id
```

For simple types such as strings, you can use `-raw` to retrieve the value without display formatting:

```bash
terraform output -raw service_endpoint
```

To receive structured data as JSON, use:

```bash
terraform output -json
```

JSON output is useful for scripts and pipelines because it preserves map, list, and object structures. However, if an output is marked `sensitive`, `-json` or `-raw` can reveal the real value. Treat the output as sensitive data, and avoid writing it to public logs or storing it in unprotected artifacts.

`terraform output` reads output values stored in state from the most recent apply; it does not run a new plan or update infrastructure. If you recently changed the configuration without applying, the stored outputs may not yet reflect the new desired state.

In a plan, outputs depending on resources about to be created or updated may display as `(known after apply)`. This is an unknown state during planning, not an output error. Once apply completes and the provider returns the result, Terraform can store the concrete value in state and display it.

## Declaring outputs in a child module

A child module is a module called from another module via a `module` block. A child module's outputs form the interface through which the parent module retrieves results without directly accessing internal resource details.

Suppose the directory structure is as follows:

```text
terraform-project/
├── main.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        └── outputs.tf
```

In `modules/network/main.tf`, the child module creates a VPC and subnets:

```hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnet_cidrs

  vpc_id     = aws_vpc.this.id
  cidr_block = each.value
}
```

The child module exposes results in `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the VPC managed by the network module."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map of private subnet IDs by configuration key."
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

The root module calls the child module and can use those outputs:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.50.0.0/16"
  private_subnet_cidrs = {
    app  = "10.50.1.0/24"
    data = "10.50.2.0/24"
  }
}

resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = module.network.vpc_id
}

output "network_vpc_id" {
  description = "VPC ID created by the network child module."
  value       = module.network.vpc_id
}

output "private_subnet_ids" {
  description = "Private subnets exposed by the network module."
  value       = module.network.private_subnet_ids
}
```

The syntax `module.network.vpc_id` retrieves the output named `vpc_id` from the module instance named `network`. Child module outputs do not automatically appear in the root module interface. If someone running `terraform output` needs to see that value, the root module must declare its own output to forward the value, such as `network_vpc_id` in the example.

A parent module can also use a child module's output directly in resource, local, or other output expressions. This lets the parent module depend on the child module's published interface rather than referencing its internal resources directly.

## Outputs as a module interface contract

When designing a reusable module, treat output names and structures as part of an interface contract:

- Choose descriptive names, such as `vpc_id`, `private_subnet_ids`, `load_balancer_dns_name`.
- Write a `description` stating what the value represents, any units, and how it is used.
- Choose an appropriate data type. If callers need to look up by subnet name, a map may be more useful than an unkeyed list.
- Expose only the necessary attributes; do not leak internal implementation details that the module may change.
- Keep the interface stable when possible. Renaming or changing an output's type can break calling modules and pipelines consuming that output.

For example, if a child module returns a map:

```hcl
output "subnet_ids" {
  description = "Map of subnet IDs by logical name."
  value = {
    for name, subnet in aws_subnet.this : name => subnet.id
  }
}
```

The parent module can access it by key such as `module.network.subnet_ids["app"]`. This preserves the association between logical names and IDs, which is more convenient when the set of subnets can grow.

## Outputs and the dependency graph

When an output's `value` references a resource or another module's output, Terraform automatically infers the dependency from that reference. For example:

```hcl
output "database_endpoint" {
  value = aws_db_instance.main.endpoint
}
```

Terraform knows the output requires the database's `endpoint` attribute. If the database is being created, the output waits for that value to be returned by the provider.

Sometimes an output needs to indicate that another operation has completed even though the output value does not directly reference that operation. In that case, `depends_on` can be used:

```hcl
resource "aws_iam_role" "application" {
  name = "application-role"

  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

output "application_role_arn" {
  description = "Role ARN after the application policy has been attached."
  value       = aws_iam_role.application.arn

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

The output value only references the role ARN, so without `depends_on`, Terraform would not know you want to wait for the policy attachment to finish before considering the output ready. `depends_on` adds this implicit wait relationship. Use it only when a dependency cannot be expressed through a value reference; overusing it widens the dependency graph and reduces parallelism.

## Protecting sensitive outputs

An output may contain sensitive information such as passwords, tokens, or connection strings. You can mark it with `sensitive = true`:

```hcl
output "database_password" {
  description = "Database administrator password."
  value       = random_password.database.result
  sensitive   = true
}
```

Terraform masks the value in certain standard outputs, such as the output display during `plan` or `apply`. Marking an output sensitive does not encrypt the data and does not prevent the value from being stored in state. Anyone with permission to read state or run formatted output commands can retrieve the real value.

Therefore:

- Limit secret outputs if calling modules do not genuinely need to receive those values.
- Use a remote backend with encryption, access controls, and proper auditing.
- Do not write sensitive outputs to CI logs, chat notifications, or unprotected artifacts.
- Grant state read permissions following the principle of least privilege; state can contain sensitive data even if not marked sensitive.
- Use a secrets manager or appropriate identity issuance mechanism to distribute secrets to applications rather than passing secrets through multiple output layers when possible.

A `sensitive` output can still be used in HCL expressions and passed from a child module to a root module. Sensitivity can propagate to outputs that depend on that value; do not remove the `sensitive` flag just to make display output easier to view.

## Verifying and using outputs in CI/CD

A simple workflow to verify outputs may include:

1. Run `terraform init` to initialize providers and modules.
2. Run `terraform fmt -check` and `terraform validate` to check configuration.
3. Run `terraform plan` and inspect projected outputs, paying attention to unknown values or unexpected changes.
4. Once the plan is reviewed and applied per workflow, use `terraform output` to read root module results.
5. If a pipeline needs to pass values to another step, use a structured format like `terraform output -json` and protect sensitive data throughout the entire processing flow.

You can test outputs using `terraform console` to try expressions like `module.network.vpc_id` once state contains appropriate data. The console helps observe how Terraform evaluates expressions, but it does not replace verifying outputs after apply in the target environment.

Do not assume an output always has a value during plan. If an output depends on a new resource or a data source read after apply, it may be unknown until the operation completes. Pipelines must handle this case at the proper stage instead of attempting to read a value that has not yet been created.

## Common errors and troubleshooting

**Output not found when running `terraform output`.** The CLI only lists root module outputs stored in state. If the value resides in a child module, create an output in the root module to forward it, then apply and run the command again.

**Parent module cannot access `module.child.name`.** Check whether the child module declares an output named `name`, whether the module instance name in the root is correct, and whether the expression is written as `module.<module_name>.<output_name>`.

**Output displays `(known after apply)`.** Check whether the value depends on a new resource, an unavailable provider attribute, or a deferred data source. If the dependency is valid, the value will be resolved after apply.

**Output is masked as a sensitive value.** Check `sensitive` on the output and its source values. If a pipeline needs to use a secret, pass it through a controlled secret channel; do not disable `sensitive` just to print the value to logs.

**Output changes unexpectedly.** Trace the `value` expression, local values, and child module outputs it references. Check whether resources or external data have changed, then review the plan before applying.

## Conclusion

The `output` block exposes results that users or other modules need to receive. Root module outputs appear through `terraform output` and can be consumed by pipelines; child module outputs form an interface for parent modules to reference using `module.<module_name>.<output_name>`. Value references create automatic dependencies, while `depends_on` should be used only for hidden relationships that require an explicit wait. By choosing stable names, data types, and descriptions—while protecting sensitive outputs and state—teams can build Terraform modules that are easier to compose, test, and operate safely.
