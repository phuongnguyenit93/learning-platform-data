# Using count to Create Multiple Instances of a Resource or Module

Terraform can create multiple instances from a single declaration using the `count` meta-argument. Instead of writing repetitive resource blocks or module blocks, you specify the number of instances to create and use `count.index` to distinguish each instance. This approach is useful when an infrastructure component has multiple servers or when you need to call the same module multiple times with different parameters.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, `count` supports dynamic configuration and helps keep source code more concise. However, each instance still has its own address in state. Understanding how indexing works, how to reference results, and the impact of changing the count is essential to avoid unexpected resource replacements or deletions.

## 1. What is count?

`count` is a meta-argument that accepts a non-negative integer and instructs Terraform to create that many instances from a resource block or module block.

Simple example:

```hcl
resource "aws_instance" "web" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Terraform creates three instances from the same declaration. Their addresses are:

- `aws_instance.web[0]`
- `aws_instance.web[1]`
- `aws_instance.web[2]`

Indexing starts at `0`. Therefore, when `count = 3`, the valid indices are `0`, `1`, and `2`. `count` does not create a single resource with an internal quantity; it creates multiple instances managed separately by Terraform under the same base address.

`count` is commonly used in two scenarios:

- Creating a number of resources of the same type with nearly identical structure.
- Calling the same module multiple times, passing a different value based on the index each time.

## 2. Using count.index to Configure Each Instance

Inside a block where `count` is declared, Terraform provides the `count` object with the `count.index` attribute. This attribute is the index of the instance currently being evaluated.

For example, creating multiple servers and naming them from an input list:

```hcl
variable "instance_names" {
  type        = list(string)
  description = "Names assigned to the application instances"
  default     = ["web-a", "web-b", "web-c"]
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID used by the instances"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

resource "aws_instance" "app" {
  count         = length(var.instance_names)
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = var.instance_names[count.index]
  }
}
```

In this example:

- `length(var.instance_names)` calculates the number of elements in the list of names.
- `count` creates one instance for each element.
- `count.index` takes values from `0` to `length(var.instance_names) - 1`.
- `var.instance_names[count.index]` retrieves the corresponding name for each instance.

When the list has three elements, Terraform creates three servers named `web-a`, `web-b`, and `web-c`. If the list has five elements, five instances are created without needing to add more resource blocks.

`count.index` only has meaning inside a block that declares the `count` meta-argument. It cannot be used as a global variable in a resource or module block that does not declare `count`.

## 3. count Must Be Known During the Plan Phase

Terraform needs to know the number of instances to manage when building the plan. Therefore, the value of `count` must be determined before Terraform performs any remote resource creation or modification operations.

Expressions based on input variables, local values, or static calculations are generally suitable:

```hcl
variable "worker_count" {
  type        = number
  description = "Number of worker instances"
  default     = 2

  validation {
    condition     = var.worker_count >= 0 && floor(var.worker_count) == var.worker_count
    error_message = "worker_count must be a non-negative whole number."
  }
}

locals {
  desired_worker_count = var.worker_count
}

resource "aws_instance" "worker" {
  count         = local.desired_worker_count
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Terraform knows the number of workers from the input variable before performing operations on AWS. The validation requires the count to be a non-negative integer; the project can add an upper bound to control costs or resource quotas.

The variables `ami_id` and `instance_type` are used in the resource below; they can be declared as follows:

```hcl
variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}
```

Conversely, a count expression that depends on a value only returned by the provider after creating a resource may not be determinable during plan:

```hcl
# Inappropriate example if the number of subnets is only known after apply
resource "aws_instance" "app" {
  count = length(aws_subnet.generated[*].id)

  # ...
}
```

If Terraform does not yet know the number of elements in the expression during planning, it may report an error stating that the `count` value depends on unknown attributes. Determine the count using input variables or data that can already be computed during plan.

`count` must be a non-negative integer. A negative value or a value that cannot be converted into a valid integer will make the configuration invalid. If the count comes from user input, you should add validation to constrain the value range.

## 4. Using count to Enable or Disable a Resource

A common pattern is using a conditional expression to create either one instance or none:

```hcl
variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether the monitoring instance should exist"
  default     = false
}

resource "aws_instance" "monitoring" {
  count         = var.enable_monitoring ? 1 : 0
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "monitoring"
  }
}
```

The conditional expression `var.enable_monitoring ? 1 : 0` means:

- If `enable_monitoring` is `true`, Terraform manages one instance at `aws_instance.monitoring[0]`.
- If `enable_monitoring` is `false`, Terraform manages zero instances at that address.

When a resource already exists in state and the configuration changes from `count = 1` to `count = 0`, the plan will propose deleting the instance because the configuration no longer requires it. Therefore, toggling with count is a real lifecycle change, not simply hiding the resource from a dashboard.

If you need to retrieve the public IP of an optional resource, you can return an empty list or a single-element list:

```hcl
output "monitoring_public_ips" {
  description = "Public IP addresses of monitoring instances"
  value       = aws_instance.monitoring[*].public_ip
}
```

When `count = 0`, the output above is an empty list. When `count = 1`, the list has one element. Using a splat expression such as `resource_type.name[*].attribute` lets you reference all instances without accessing an index that might not exist.

## 5. Resource Addresses with count and How to Reference Results

When a resource uses `count`, its address refers to a collection of indexed instances. Therefore, referencing it differs from a single-instance resource.

| Requirement | Syntax | Meaning |
|---|---|---|
| Get the first instance | `aws_instance.app[0]` | Accesses the instance at index 0 |
| Get the ID of the second instance | `aws_instance.app[1].id` | Accesses the ID attribute of the second instance |
| Get the IDs of all instances | `aws_instance.app[*].id` | Returns a list of IDs |
| Get the public IPs of all instances | `aws_instance.app[*].public_ip` | Returns a list of IP addresses |

Example of outputting a list of IDs:

```hcl
output "application_instance_ids" {
  description = "IDs of all application instances"
  value       = aws_instance.app[*].id
}
```

You can pass this result to another resource or module that expects a list of IDs. When using a specific index such as `aws_instance.app[0]`, ensure that count is always greater than 0 in every scenario where that expression may be evaluated.

Do not assume a resource with count is a single object. When there are multiple instances, Terraform treats it as a collection that can be accessed by index or splat expression.

## 6. Using count to Call Multiple Instances of a Module

`count` also applies to module blocks. This allows calling the same module multiple times with different inputs. This approach is suitable when multiple components share the same structure and differ only by a few parameters.

For example, a root module calls the child module `worker` multiple times:

```hcl
variable "worker_count" {
  type        = number
  description = "Number of worker modules to create"
  default     = 2
}

variable "project_name" {
  type        = string
  description = "Project identifier"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type for workers"
  default     = "t3.micro"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

module "worker" {
  source = "./modules/worker"
  count  = var.worker_count

  name          = format("%s-worker-%02d", var.project_name, count.index + 1)
  instance_type = var.instance_type
  ami_id        = var.ami_id
}
```

In the module block:

- `source` points to the child module being called.
- `count` specifies how many times the module is called.
- `count.index` generates a different name for each call.
- The remaining arguments are passed into the child module's input variables.

Inside the `modules/worker` directory, the child module can declare its inputs and resource as follows:

```hcl
variable "name" {
  type        = string
  description = "Name assigned to this worker"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

resource "aws_instance" "this" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = var.name
  }
}

output "instance_id" {
  description = "ID of the worker instance"
  value       = aws_instance.this.id
}
```

The root module can retrieve the outputs of all module instances using a splat expression:

```hcl
output "worker_instance_ids" {
  description = "Instance IDs returned by all worker modules"
  value       = module.worker[*].instance_id
}
```

If you need to access only the first module instance, use `module.worker[0].instance_id`. If `worker_count` is 0, the output list is empty and there is no element at index 0.

`count` on module blocks is supported in modern Terraform versions (since Terraform 0.13). When working with legacy projects, check the Terraform version declared in `required_version`.

## 7. What Happens When Changing count?

Changing `count` changes the set of instance addresses in state. Terraform compares the new configuration with the current state to determine which instances to keep, add, or remove.

Suppose the initial configuration has:

```hcl
resource "aws_instance" "app" {
  count = 3
  # ...
}
```

Terraform manages the addresses:

```text
aws_instance.app[0]
aws_instance.app[1]
aws_instance.app[2]
```

If `count` is reduced from 3 to 2, Terraform typically keeps the two instances at indices 0 and 1 and proposes deleting the instance at index 2.

If `count` is increased from 3 to 4, Terraform keeps the three existing instances and creates an additional instance at index 3.

The key point to note is that an index represents a position, not a durable business identifier. If the input list changes order or an element is removed from the middle, an instance may receive the values of a different element at the same index.

For example, the initial list:

```hcl
instance_names = ["web-a", "web-b", "web-c"]
```

Then the middle element is removed:

```hcl
instance_names = ["web-a", "web-c"]
```

With `count = length(var.instance_names)`, index 0 still corresponds to `web-a`, but index 1 now corresponds to `web-c`. Terraform may update or replace the instance at index 1 depending on the attributes and provider rules; the instance at index 2 is removed from the configuration and will be proposed for deletion.

This can cause unexpected changes if each element represents a server with its own identity. Therefore, `count` is best suited when instances are nearly identical or when the list order is stable and meaningful.

## 8. When to Use count vs. for_each?

Both `count` and `for_each` help create multiple instances from a single block. The key difference is how Terraform identifies each instance.

| Criterion | count | for_each |
|---|---|---|
| Instance identifier | Integer index starting at 0 | Map key or set value |
| Access inside block | `count.index` | `each.key` and `each.value` |
| Best suited for | Nearly identical instances, stable positions | Objects with distinct names or keys |
| When a middle element is removed | May shift the meaning of subsequent instances by index | Remaining keys keep their addresses |
| Example address | `aws_instance.app[0]` | `aws_instance.app["web-a"]` |

Use `count` when:

- You need to create a number of similar instances.
- You only need to toggle a resource or module on/off using 0 and 1.
- The quantity is determined from a list with a stable order.
- An index naturally represents each instance.

Use `for_each` when:

- Each resource has a stable name or identifier.
- You need to add or remove an element without shifting the addresses of remaining elements.
- Instances have different configurations per key.
- The list may be reordered frequently.

Example using `for_each` for servers with stable names:

```hcl
variable "instances" {
  type = map(object({
    instance_type = string
    ami_id        = string
  }))

  description = "Instances keyed by stable logical names"
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = each.value.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

In this case, the resource address has the form `aws_instance.app["web-a"]`. Removing the `web-b` key does not change the addresses of `web-a` or `web-c`.

You cannot declare both `count` and `for_each` on the same resource or module block. Choose one mechanism that matches the identity and lifecycle of the instances.

## 9. Common Errors When Using count

| Symptom | Cause | Resolution |
|---|---|---|
| Terraform reports count cannot be determined | The count expression depends on data only available after apply | Use an input variable or an expression known during plan |
| Index out of range error | Referencing `[0]` when count is 0 or index exceeds element count | Use an appropriate condition or splat expression |
| Wrong name or configuration after removing a middle element | The input list changed order while count used index as identity | Use `for_each` with stable keys |
| Terraform proposes deleting multiple instances | Reducing count or changing the list caused some indices to disappear | Review addresses and destroy actions in the plan |
| count receives a negative number or decimal | Input value is not a non-negative integer | Add validation to the input variable |
| Module does not receive the right number of instances | Missing `count` on module block or passing wrong variable | Check the module block and input variables |
| Referencing module output fails | Treating a module with count as a single object | Use an index or splat expression on the module |

When an error occurs, check the count expression, the number of input elements, and the instance addresses in the plan. Do not apply changes until you clearly understand which instances will be created, updated, replaced, or deleted.

## 10. Pre-Apply Verification Workflow

A basic workflow when working with `count`:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Then verify:

1. Whether the planned number of instances matches the input variable.
2. Whether each instance receives the expected values for its `count.index`.
3. Whether instance addresses remain stable when the list changes.
4. Whether any instance is replaced or deleted due to a count change.
5. Whether outputs handle the empty-list case properly.
6. For modules with `count`, whether inputs and outputs are passed and referenced correctly.

You can use the following command to view the resource addresses currently managed in state:

```shell
terraform state list
```

This command helps compare indexed addresses, such as `aws_instance.app[0]`, against the new plan. Do not manually edit state just to make the plan look right; if managed addresses need to change, use an appropriate refactoring or state migration workflow.

Only run `terraform apply` after the plan has been reviewed and confirmed to match your deployment intent. In CI/CD environments, pass counts via controlled variables, save the plan, and apply the exact approved plan.

## Checklist

- [ ] `count` receives a non-negative integer that can be determined during the plan phase.
- [ ] `count.index` is used properly inside a block where `count` is declared.
- [ ] The number of instances matches the input variable or desired condition.
- [ ] Lists accessed by `count.index` have enough corresponding elements.
- [ ] Resources with `count` are referenced using an index or splat expression.
- [ ] Modules with `count` are referenced using a module index or splat expression.
- [ ] The `count = 0` case is handled without accessing non-existent elements.
- [ ] Impact of increasing, decreasing, or reordering the list has been evaluated.
- [ ] `for_each` has been considered if each object has its own stable identifier.
- [ ] `count` and `for_each` are not declared together on the same block.
- [ ] The plan and all create, replace, and delete operations were reviewed before applying.

## References

- [Terraform Language: count Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/count)
- [Terraform Language: for_each Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/for_each)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform CLI: state list](https://developer.hashicorp.com/terraform/cli/commands/state/list)
