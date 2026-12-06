# Declaring replace_triggered_by for Appropriate Replacement Conditions

## 1. When Do You Need to Force Resource Replacement?

Terraform normally relies on the provider schema to decide whether a change can be applied in-place or requires replacing the resource. Some attributes are mutable via the API; others can only be set when creating the resource. For attributes in the latter group, the plan may show destroying the old object and creating a new one.

Sometimes operational requirements extend beyond the provider schema. A resource may need to be recreated when another resource changes, even when its own attributes have not changed. For instance, a workload needs to restart against a new external configuration version, or a resource depending on a foundational configuration must be applied synchronously through replacement.

Terraform provides the `replace_triggered_by` meta-argument inside the `lifecycle` block to express this condition. When a referenced resource has a planned change, Terraform plans to replace the resource containing `replace_triggered_by`.

`replace_triggered_by` should be used when replacement is an intentional lifecycle requirement. It can cause service disruption, provision new resources, and incur cost, so clearly understand the relationship between the two resources before declaring it.

## 2. Syntax and Operating Principles

`replace_triggered_by` accepts a list of references to managed resources or their attributes:

```hcl
resource "example_service" "worker" {
  name = var.worker_name

  lifecycle {
    replace_triggered_by = [
      example_service.configuration
    ]
  }
}
```

This is a syntax illustration using hypothetical resource names. In a real configuration, replace `example_service.configuration` with an actual resource address or resource attribute in the module.

Key rules:

- If referencing an **entire resource**, any planned change to that resource can trigger replacement of the dependent resource.
- If referencing **a single attribute**, only a planned change to that attribute triggers replacement.
- The reference must be a Terraform-managed resource. A data source only reads data and has no planned mutation actions like a managed resource, so it cannot be used directly as a trigger.
- A pure value such as an input variable, local, or string expression has no resource action to track. To use changes in a pure value as a trigger, place that value in `terraform_data`.

Terraform evaluates the condition during planning. `replace_triggered_by` does not execute external commands and does not immediately modify resources when a value changes. The result is a replacement plan that must be reviewed and applied through the normal workflow.

## 3. Referencing an Entire Resource vs. Referencing an Attribute

The two reference forms have different impact scopes.

### 3.1. Referencing an Entire Resource

When using a resource address without selecting an attribute, any planned change to that resource can trigger replacement of the dependent resource:

```hcl
resource "example_service" "configuration" {
  version = var.configuration_version
  mode    = var.configuration_mode
}

resource "example_service" "worker" {
  name = "worker"

  lifecycle {
    replace_triggered_by = [
      example_service.configuration
    ]
  }
}
```

In this hypothetical example, if `configuration` has any planned change, `worker` is also marked for replacement. This fits cases where any change to the source resource is significant to the dependent resource's lifecycle.

### 3.2. Referencing a Single Attribute

If only one attribute meaningfully warrants triggering replacement, reference that specific attribute:

```hcl
resource "example_service" "configuration" {
  version = var.configuration_version
  mode    = var.configuration_mode
}

resource "example_service" "worker" {
  name = "worker"

  lifecycle {
    replace_triggered_by = [
      example_service.configuration.version
    ]
  }
}
```

With this illustrative configuration, a change to `version` acts as the trigger. Changing only `mode` does not trigger replacement under the selected attribute reference. Narrowing the declaration avoids unnecessary replacements when the source resource undergoes changes that do not affect the dependent resource.

When choosing between the two forms, ask: does the dependent resource need to be recreated whenever any part of the source resource changes, or only when a specific value changes? The reference scope should match the actual operational requirement.

## 4. Example: Replacing a Workload When a Configuration Resource Changes

Suppose a workload is provisioned against a separate service configuration. Whenever the configuration resource is updated, the operations team wants to recreate the workload so initialization reads the new configuration from scratch. This relationship can be expressed with `replace_triggered_by`:

```hcl
resource "example_service_configuration" "app" {
  version = var.configuration_version
  content = var.configuration_content
}

resource "example_service_worker" "app" {
  name = "catalog-worker"

  lifecycle {
    replace_triggered_by = [
      example_service_configuration.app
    ]
  }
}
```

This is a modeling example; resource names should be replaced with the actual provider resources used in production. When the configuration changes, Terraform may update the configuration resource in-place while simultaneously planning to replace the worker. That expresses the intent that the worker must be reinitialized with the updated configuration.

If the worker can reload configuration without being replaced, do not use this trigger. An in-place update or application-level deployment mechanism may be far less disruptive.

## 5. Using terraform_data to Track Variables and Pure Values

`replace_triggered_by` requires a resource reference. If the replacement condition is based on an input variable, local, or computed value, you cannot reference that value directly in `replace_triggered_by`.

Terraform provides the built-in `terraform_data` resource starting in Terraform 1.4. This resource can store an arbitrary value in state and use `triggers_replace` to request that the `terraform_data` resource itself be replaced when trigger values change.

For example, a workload needs to be recreated when the bootstrap revision changes:

```hcl
variable "bootstrap_revision" {
  description = "Revision of the workload bootstrap script"
  type        = string
}

resource "terraform_data" "bootstrap_revision" {
  input = var.bootstrap_revision

  triggers_replace = [
    var.bootstrap_revision
  ]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.bootstrap_revision
    ]
  }
}
```

When `bootstrap_revision` changes:

1. `triggers_replace` causes `terraform_data.bootstrap_revision` to be replaced.
2. The EC2 resource references `terraform_data.bootstrap_revision` via `replace_triggered_by`.
3. Terraform marks the EC2 instance for replacement in the same plan.

`input` stores the input value of the `terraform_data` resource; `triggers_replace` is the attribute that requests replacement when its value changes. Do not confuse these two attributes.

`terraform_data` requires no external provider installation. If a project uses Terraform older than 1.4, choose a representation compatible with the supported version; this built-in resource cannot be used if the CLI does not yet include it. Older projects sometimes used `null_resource` with `triggers`, though you should weigh maintaining that provider dependency and upgrade plans.

## 6. Choosing Meaningful Trigger Values

A good trigger represents a change that genuinely requires the dependent resource to be recreated. Examples include a bootstrap version, a configuration file content hash, or an artifact revision.

Example using a configuration file content hash:

```hcl
locals {
  bootstrap_hash = filesha256("${path.module}/bootstrap.sh")
}

resource "terraform_data" "bootstrap" {
  triggers_replace = [local.bootstrap_hash]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

When the contents of `bootstrap.sh` change, `filesha256` computes a new hash; `terraform_data.bootstrap` is replaced and the EC2 instance is marked for replacement by the trigger. This is useful when script changes must run from scratch on a fresh machine.

Only include values in the trigger that actually affect resource creation. Do not use an always-changing timestamp, random number, or unrelated data, as that will cause every plan to propose replacement and destabilize infrastructure.

## 7. Combining replace_triggered_by with count and for_each

When resources use `count` or `for_each`, triggers can be paired per instance. This ensures an instance is only replaced when the configuration object at the same index or key changes.

### 7.1. Pairing Instances by count.index

```hcl
variable "services" {
  type = list(object({
    name     = string
    revision = string
  }))
}

resource "terraform_data" "revision" {
  count = length(var.services)

  input = var.services[count.index].revision
  triggers_replace = [
    var.services[count.index].revision
  ]
}

resource "example_service" "worker" {
  count = length(var.services)

  name = var.services[count.index].name

  lifecycle {
    replace_triggered_by = [
      terraform_data.revision[count.index]
    ]
  }
}
```

Each worker instance references the `terraform_data` at the same `count.index`. When the revision at one position changes, the corresponding instance is marked for replacement. This pairing still depends on list position; if elements may be reordered, inserted, or removed, consider `for_each` with stable keys.

### 7.2. Pairing Instances by each.key

```hcl
variable "services" {
  type = map(object({
    revision = string
  }))
}

resource "terraform_data" "revision" {
  for_each = var.services

  input = each.value.revision
  triggers_replace = [
    each.value.revision
  ]
}

resource "example_service" "worker" {
  for_each = var.services

  name = each.key

  lifecycle {
    replace_triggered_by = [
      terraform_data.revision[each.key]
    ]
  }
}
```

With a map, `each.key` links each worker to the `terraform_data` with the same key. If the revision for `api` changes, the `api` trigger changes and only the `api` worker is marked for replacement; other keys remain unaffected if their data stays unchanged.

## 8. Distinguishing replace_triggered_by from depends_on

Both meta-arguments express relationships between resources, but they serve different purposes:

| Mechanism | Purpose | Primary Behavior |
| --- | --- | --- |
| `depends_on` | Ensures operation ordering | Dependent resource waits for the specified resource to finish required operations |
| `replace_triggered_by` | Forces replacement when a referenced resource changes | Resource with the lifecycle trigger is planned for replacement when the trigger has a planned change |
| Standard attribute reference | Passes data and creates implicit dependency | Terraform knows required ordering and updates based on attribute changes; replacement depends on provider schema |

For example, if a virtual machine only needs to wait for a subnet to be created, referencing `subnet_id = aws_subnet.app.id` already establishes a data dependency. If it must wait for another operation not represented by a value, `depends_on` can be used. Only use `replace_triggered_by` if the VM genuinely must be recreated whenever the source resource or attribute changes.

Do not use `replace_triggered_by` solely to enforce ordering. Replacing a resource is far more drastic than waiting for an operation and can cause disruption or data loss.

## 9. Interaction with Other Lifecycle Rules

`replace_triggered_by` works alongside other meta-arguments in the `lifecycle` block, with each rule having its own responsibility.

### 9.1. create_before_destroy

`create_before_destroy = true` asks Terraform to prefer creating the replacement resource before deleting the old one, if supported by the provider and platform:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
    create_before_destroy = true
  }
}
```

When the trigger changes, Terraform still replaces the instance, but attempts to create the new instance before deleting the old one. This can reduce downtime but requires sufficient quotas, IP addresses, or support for running two versions concurrently. If the resource requires a unique name or cannot coexist, create-before-destroy may fail.

### 9.2. prevent_destroy

`prevent_destroy = true` blocks plans that destroy the resource while the resource block remains in configuration:

```hcl
resource "aws_instance" "critical" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    prevent_destroy = true
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

If the trigger demands replacement, Terraform needs to destroy the old instance. `prevent_destroy` will block that operation and cause the plan to fail. This is an intentional guardrail; review protection policies and approval workflows before altering protection settings.

### 9.3. ignore_changes

`ignore_changes` instructs Terraform to ignore specified attributes during update planning. If an ignored attribute produces no planned change on the source resource, it cannot produce a change action to trigger `replace_triggered_by` through a reference to that attribute.

Do not combine lifecycle rules without understanding their evaluation order. Run plan to confirm triggers fire as intended, while ensuring `ignore_changes` does not accidentally mask changes that ought to be controlled.

## 10. Conditions and Limitations to Remember

- `replace_triggered_by` is supported from Terraform 1.2.0 onward. Set `required_version` to match the CLI version used by the project.
- Reference only managed resources or attributes of managed resources; do not use data sources, variables, locals, or pure expressions directly.
- When a trigger relies on a pure value, use `terraform_data` (Terraform 1.4+) to turn that change into a trackable resource action.
- Triggers react to planned changes of the referenced resource; they are not a continuous monitoring system for changes outside Terraform.
- Changes outside Terraform can introduce drift. Terraform evaluates triggers only during plan/apply when the provider can read relevant state.
- Replacement can involve deleting old resources, creating new ones, changing addresses, or incurring costs. Check data and dependent resources carefully.
- Do not use triggers merely for ordering; use data references or `depends_on` when the goal is strictly execution order.

## 11. Reading a Replacement Plan

After declaring triggers, run:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

In the plan output, watch for these indicators:

- `~` usually indicates an in-place update.
- `-/+` indicates destroy followed by recreate.
- `+/-` indicates create first followed by destroy when `create_before_destroy` applies.
- Messages such as `must be replaced` or replacement notes indicate the resource will be recreated.

When a trigger changes, inspect both the source resource and the triggered resource. Confirm the source resource has the expected change, dependent resources are replaced within the expected scope, unrelated resources remain untouched, and create/destroy ordering is appropriate.

Do not apply if the plan shows unexpected replacements. Inspect trigger values, resource addresses, `for_each`/`count` configuration, lifecycle rules, and selected state. A saved plan file may contain sensitive information; protect it as a deployment artifact.

## 12. Hands-On Example: Replacing an Instance on Bootstrap Revision Change

Suppose an operations team wants every change to a bootstrap script to create a new virtual machine so it always boots from a clean state. Declare the script revision or hash as a trigger:

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  bootstrap_hash = filesha256("${path.module}/bootstrap.sh")
}

resource "terraform_data" "bootstrap" {
  input = local.bootstrap_hash

  triggers_replace = [
    local.bootstrap_hash
  ]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

Run the experiment:

1. Run `terraform init`, `terraform validate`, and `terraform plan`.
2. Apply in an authorized practice environment to establish initial state.
3. Modify the contents of `bootstrap.sh` and run `terraform plan`.
4. Observe `terraform_data.bootstrap` being replaced and `aws_instance.app` marked for replacement via the trigger.
5. Try editing an unrelated file; if the hash does not change, the trigger should not request replacement.
6. Inspect the plan and evaluate disruption and cost before applying.

This example demonstrates turning a file content change into a trackable value. In real environments, evaluate instance-local data, IP addresses, DNS, health checks, and parallel coexistence before adopting a replacement strategy.

## 13. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Terraform reports an invalid reference in `replace_triggered_by` | Directly using a variable, local, or data source | Use a managed resource or `terraform_data` to track pure values |
| Resource is replaced too frequently | Trigger changes on every plan, such as a timestamp or random value | Choose a stable revision/hash that changes only when replacement is needed |
| A small change replaces too many resources | Referencing an entire source resource or overly broad trigger | Reference only the specific relevant attribute |
| Trigger does not fire | Source resource has no planned change or wrong instance is referenced | Inspect plan, address, and referenced attribute value |
| Plan fails even though trigger changed | Dependent resource has `prevent_destroy = true` | Review protection policy and approved change workflow |
| Data source cannot be used as a trigger | Data sources have no planned mutation actions like managed resources | Use a managed resource or `terraform_data` to track values |
| Replacement causes unexpected disruption | Did not consider `create_before_destroy`, data, or dependencies | Read the plan, assess coexistence, and prepare recovery |

## 14. Principles for Safe Usage

- Only declare `replace_triggered_by` when there is a clear operational reason to recreate the resource.
- Choose narrow attribute references if only a subset of changes is significant.
- Use `terraform_data.triggers_replace` to track variables, hashes, or pure values.
- Avoid triggers based on timestamps or continuously changing data.
- Use `for_each` and stable keys when pairing per-object triggers; avoid list index shift confusion.
- Consider interactions with `create_before_destroy`, `prevent_destroy`, and `ignore_changes`.
- Always read `terraform plan` and confirm replacement scope before applying.
- Protect state and saved plans because they may contain sensitive data.

## 15. Conclusion

`replace_triggered_by` allows Terraform to replace a resource when a referenced resource or selected attribute has a planned change. Referencing an entire resource creates a broad trigger; referencing an attribute narrows the replacement condition. This mechanism fits cases where one resource's lifecycle depends on changes to another resource.

When the condition originates from a variable or pure value, use `terraform_data` with `triggers_replace` to create a trackable trigger resource. Distinguish replacement from ordering dependencies, understand interactions with other lifecycle rules, and inspect plans thoroughly before applying. Proper scoping keeps replacements intentional, reduces disruption, and makes infrastructure more predictable.
