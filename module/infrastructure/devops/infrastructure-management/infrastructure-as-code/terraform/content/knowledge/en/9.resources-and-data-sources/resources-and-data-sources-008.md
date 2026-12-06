# Identifying In-Place Editable Attributes vs. Attributes Requiring Replacement

When a resource attribute changes, Terraform must decide whether it can update the existing object or must destroy the old object and create a new one. This decision depends on the schema and behavior published by the provider, external API limitations, and dependency relationships between resources. Reading change plans accurately helps operators anticipate downtime, data loss risks, and blast radius before applying.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, resources describe the desired state of infrastructure. Each provider determines which attributes can be updated, which require replacement, and which are only computed by the target system. This lesson focuses on recognizing those behaviors in `terraform plan`, understanding update/replacement symbols, and controlling resource lifecycles when a change may cause disruption.

## Objectives

After this lesson, learners will be able to:

- Distinguish in-place updates from resource replacement.
- Read symbols in `terraform plan` to determine Terraform's planned actions.
- Explain why certain attributes force the provider to recreate a resource.
- Identify the impact of replacement on downtime, data, identifiers, and dependent resources.
- Use lifecycle meta-arguments to control ordering and constrain changes appropriately.
- Review plans and verify state after deploying changes.

## 1. Two ways Terraform handles attribute changes

Terraform compares the current configuration with state and information the provider reads from the target system. When an attribute differs from the managed value, the provider determines the appropriate change method based on the API and resource model.

**Update in-place** happens when the existing object can be modified while preserving its resource identity. Terraform sends an update request to the provider; the provider calls the API to modify the attribute. The resource generally keeps its ID and does not need a new object to be created.

**Replacement** happens when a change cannot be applied to the existing object in a way the provider supports. Terraform must create a new object and remove the old one, or remove the old object first and then create the new one. The new resource may receive a different ID, network address, or identifier.

```mermaid
flowchart TD
    A[Attribute changed in HCL] --> B[Terraform generates plan]
    B --> C{Can provider update existing object?}
    C -->|Yes| D[Update in-place]
    C -->|No, replacement needed| E[Replacement]
    D --> F[Preserve resource identity, update attribute]
    E --> G[Create new and destroy old or destroy old then create new]
    F --> H[Review plan and apply]
    G --> H
```

There is no universal rule that every seemingly important attribute requires replacement. Nor can behavior be inferred from attribute names alone. The provider decides how Terraform plans based on schema, plan logic, and API capabilities. Always inspect the plan and the documentation for the exact provider version.

## 2. Why can some attributes be edited in place?

An API may provide an operation to update an attribute without recreating the object. For instance, a service might allow changing descriptions, tags, monitoring settings, or certain operational parameters on an existing resource.

When a provider supports updating an attribute, Terraform typically displays the change with the `~` symbol:

```text
  # example_service.api will be updated in-place
  ~ resource "example_service" "api" {
        id          = "service-123"
      ~ description = "API for testing" -> "API for internal orders"
        name        = "orders-api"
    }
```

In this example, the provider allows modifying `description` on the existing service. The ID stays unchanged; Terraform does not need to replace the resource. An update can still have operational impact depending on the API, such as requiring a service configuration reload or causing a brief interruption. The in-place symbol does not mean an operation has zero user impact.

Groups of attributes that can often be updated in place, depending on the provider:

- Tags or labels used for categorizing and governing resources.
- Descriptions, display names, or metadata editable via the API.
- Certain performance parameters or operational settings with an update API.
- Policies, rules, or configuration lists that can be modified independently.

These are only examples. An attribute like `name` may be editable for one service yet force replacement for another. Do not carry over assumptions from one provider or resource to another.

## 3. Why do some attributes require replacement?

Some attributes define the identity or foundational structure of a resource. The API may not offer an operation to change the attribute after creation, or the provider chooses replacement to ensure consistent state.

Common reasons include:

1. **API does not support updates:** the target system only allows setting the attribute at creation time.
2. **Identity-defining attributes:** changing the value effectively creates a different object, such as an immutable identifier or attachment point.
3. **Architectural constraints:** changing foundational configuration may require reinitializing the entire object.
4. **Provider rules:** the provider marks an attribute as requiring replacement to reflect actual API behavior and avoid unsafe updates.
5. **Dependency changes:** another resource needs to reference a new ID, causing Terraform to replace part of the resource graph.

Plans typically display replacement with `-/+` or `+/-`:

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ id         = "service-123" -> (known after apply)
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`-/+` denotes destroying the old object first and then creating the new object. `+/-` denotes creating the new object first and then destroying the old object, usually driven by `create_before_destroy`. Both are replacements; they differ in execution order.

The `# forces replacement` annotation highlights the attribute triggering replacement in text plans. Inspect the entire resource block to notice other accompanying changes, not only the line with this comment.

## 4. Reading action symbols in terraform plan

Common symbols in a plan:

| Symbol | Meaning | What to check |
| --- | --- | --- |
| `+` | Create new resource | Resource name, location, permissions, cost, and dependencies. |
| `~` | Update in-place | Which attributes change and whether the API can cause disruption. |
| `-` | Destroy resource | Which data or services will be lost, and which resources depend on it. |
| `-/+` | Destroy first, create after | Service gap exists; old resource is removed before new resource is ready. |
| `+/-` | Create first, destroy after | Temporary extra capacity needed; check quota limits and name collisions. |
| `<=` | Read data source | Inspect queried data and its effect on the plan. |

Composite plan example:

```text
Plan: 1 to add, 1 to change, 1 to destroy.

  # example_network.subnet will be updated in-place
  ~ resource "example_network" "subnet" {
      ~ tags = {
          + "CostCenter" = "training"
        }
    }

  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ network_id = "network-a" -> "network-b" # forces replacement
    }

  # example_log_group.audit will be created
  + resource "example_log_group" "audit" {
      + name = "orders-audit"
    }
```

The plan shows one update, one replacement, and one new resource. The summary line `1 to add, 1 to change, 1 to destroy` reflects actions, not necessarily that only three resources are touched in all cases: a replacement contributes both one add and one destroy action.

When a plan must be examined during review or in a pipeline, you can save the plan:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

A plan file contains the concrete execution plan and may hold sensitive data. Protect this file as sensitive data, do not commit it to Git, and share it only through controlled channels. For automated processing, you can use `terraform show -json review.tfplan`, though JSON output can also contain sensitive data.

## 5. Known, unknown, and computed values in a plan

Not every attribute has a final value during planning. Some values are only returned by the provider after the resource is created, such as automatically assigned IDs, endpoints, or IP addresses. Terraform displays those values as `(known after apply)`.

Example:

```text
  + resource "example_service" "api" {
      + name     = "orders-api"
      + id       = (known after apply)
      + endpoint = (known after apply)
    }
```

`known after apply` does not necessarily indicate an error or replacement. It shows Terraform cannot know the value at plan time. That value may be read or generated by the provider during apply.

When an unknown attribute is used as input to another resource, the dependency graph orders execution so the dependent resource is processed only after the required value exists. If an unknown attribute leads to changes in downstream resources, the plan's action scope can expand. Therefore, always inspect dependent resources when an identifying attribute changes.

## 6. Relationship between attributes and the dependency graph

A replacement can affect more resources than just the edited object. For instance, replacing a network resource produces a new ID. Servers, load balancers, or network rules referencing the old ID may need to be updated or replaced depending on what the provider supports.

```mermaid
flowchart TD
    A[Network resource] --> B[Subnet resource]
    B --> C[Application service]
    C --> D[Monitoring attachment]
    A -. ID changes .-> E[Plan re-evaluates references]
    E --> B
    E --> C
    E --> D
```

Terraform uses expression references to build the dependency graph. When a resource is replaced, dependent nodes are re-evaluated to determine whether they can be updated in place or also require replacement. Not every dependency is automatically replaced; exact behavior depends on which attributes downstream resources receive and the provider schema.

You can inspect the graph using:

```bash
terraform graph
```

This command outputs the graph in DOT format. The graph helps understand dependency relationships, though `terraform plan` remains the primary source for viewing concrete actions of a deployment.

## 7. Using terraform_data to observe updates and replacements

Terraform 1.4 and later include the built-in `terraform_data` resource, useful for demonstrating the difference between updating a value and triggering replacement without creating cloud resources.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_config" {
  type = object({
    description = string
    replicas    = number
  })
  default = {
    description = "Internal order service"
    replicas    = 2
  }
}

variable "release_revision" {
  type    = string
  default = "release-001"
}

resource "terraform_data" "service" {
  input = var.service_config

  triggers_replace = [var.release_revision]
}

output "service_config" {
  value = terraform_data.service.output
}
```

In this example:

- `input` stores input values and can be updated in place when configuration changes.
- `triggers_replace` forces replacing the resource when values in the list change.
- `output` reflects the `input` value stored by the resource.

Try changing `description` or `replicas` in `service_config` and running plan. Terraform plans to update `terraform_data.service` in place. Next, change `release_revision` from `release-001` to `release-002`; the plan will propose replacement because `triggers_replace` changed.

`terraform_data` is an illustrative tool that stores data in state; it does not replace provider resources used to manage real services. For real cloud resources, which attributes require replacement is decided by the provider's schema and behavior.

## 8. Lifecycle meta-arguments affecting replacement

The `lifecycle` block allows adjusting certain rules Terraform applies when creating, updating, and destroying resources. These meta-arguments do not turn an immutable attribute into one updatable via the API; they change how Terraform plans or executes the lifecycle.

### create_before_destroy

By default, when replacement is required, Terraform may destroy the old object first and then create the new object (`-/+`). Set `create_before_destroy = true` to instruct Terraform to create the new object before destroying the old one:

```hcl
resource "example_service" "api" {
  name = var.service_name

  lifecycle {
    create_before_destroy = true
  }
}
```

The plan can display `+/-`. This reduces the window where the resource is absent, though it only works when the target system permits two objects to coexist. Consider:

- Whether the name or identifier is globally unique.
- Whether sufficient quota and capacity exist to run two objects simultaneously.
- Whether dependent resources can safely transition to the new object.
- Whether data needs to be synchronized or migrated before destroying the old object.
- Temporary costs while both objects coexist.

Terraform can propagate `create_before_destroy` behavior to necessary dependencies to maintain safe ordering. Thus, changing lifecycle on one node can affect processing order in related parts of the graph.

### prevent_destroy

`prevent_destroy = true` causes Terraform to reject any plan that attempts to destroy the resource while the lifecycle rule remains active:

```hcl
resource "example_database" "primary" {
  name = "orders-primary"

  lifecycle {
    prevent_destroy = true
  }
}
```

This is a guardrail for critical resources, not a backup mechanism or access control permission. If the resource block is deleted completely from configuration, the lifecycle rule is no longer present to protect the resource under normal operation. State protection, data backups, and change review workflows remain essential.

### ignore_changes

`ignore_changes` tells Terraform to ignore differences in specified attributes when planning updates:

```hcl
resource "example_service" "api" {
  name = "orders-api"
  tags = var.tags

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

This example assumes an external system updates the `LastPatchedBy` tag automatically. Terraform still manages the remaining tags. Use `ignore_changes` intentionally with a narrow scope; ignoring too many attributes prevents the configuration from reflecting the desired state and makes drift harder to detect.

`ignore_changes` applies to updates. It is not a general way to keep a resource when someone deletes the resource block, nor a way to alter an immutable API attribute.

## 9. Proactively requesting replacement with -replace

Sometimes you need to replace a resource even when no attributes changed, such as suspecting the existing object is corrupted or needing to recreate a component that cannot be repaired in place. You can instruct Terraform to plan replacing a resource address using the `-replace` option:

```bash
terraform plan -replace="terraform_data.service"
```

This command requests a plan containing a replacement for the specified resource. It does not apply automatically. Read the plan, inspect dependent resources, and proceed only after confirming replacement is necessary. For multiple addresses, you can pass multiple `-replace` options per CLI syntax.

Avoid using `terraform taint` in new workflows; the `-replace` option on `terraform plan` states intent clearly and enables review before deployment.

## 10. Assessing impact before accepting a replacement

A replacement can have a much larger impact than an in-place update. Before applying, answer these questions:

| Aspect | Questions to verify |
| --- | --- |
| Downtime | Will the service experience downtime between destroy and create? Can create-before-destroy or blue/green be used? |
| Data | Does the resource store data? How is data preserved, backed up, or migrated? |
| Identity | Will the ID, endpoint, IP, DNS name, or ARN change? |
| Dependency | Which resources reference the ID or attributes of the replaced resource? |
| Quota and cost | Is there enough quota for two copies during transition? Will duplicate costs occur? |
| Security | Will the new resource receive the right policies, roles, firewall rules, encryption, and secrets? |
| Recovery | If creating the new object fails, does the old object still exist or was it already destroyed? Is there a recovery plan? |
| Operations | Can health checks, monitoring, alerts, and traffic switching keep up with the change? |

Do not rely solely on the `add/change/destroy` counts at the end of the plan. A single replacement can impact critical services more severely than updating metadata on many resources in place.

## 11. Workflow for reading and reviewing a plan

Before a change that may involve replacement, follow this workflow:

1. Verify the workspace, backend, and target account/region to make sure the plan targets the right environment.
2. Run `terraform plan` with the proper variable files and environment options.
3. Look for resources marked `-/+`, `+/-`, or `must be replaced`.
4. Read attributes annotated with `forces replacement` and trace where the change originated.
5. Inspect downstream resources and ID references that may be affected.
6. Check lifecycle rules, quotas, data, downtime, and rollback feasibility.
7. Save the reviewed plan if required by your workflow, protect the plan file, and apply that exact file.
8. After apply, verify IDs, outputs, health checks, state, and service behavior.

Example workflow for saving and viewing a plan:

```bash
terraform fmt -check
terraform validate
terraform plan -out=change.tfplan
terraform show change.tfplan
```

After reviewers approve that exact plan file:

```bash
terraform apply change.tfplan
```

Do not generate a new plan between review and apply if the goal is to deploy the exact approved plan. If state or configuration changes make the plan no longer applicable, regenerate the plan and re-review it.

## 12. Checking state after replacement

After apply succeeds, state must reflect the new resource. You can run:

```bash
terraform state list
terraform state show terraform_data.service
terraform show
```

Verify whether IDs or identifying attributes changed as expected. If the new resource receives a new endpoint, IP, or ID, verify outputs and dependent resources reference the new values.

With a remote backend, state is stored in the configured backend; do not look for a local `terraform.tfstate` file and assume state was not updated. Use Terraform commands and authorized backend tools to inspect state.

If apply fails midway through replacement, do not edit state manually or rerun blindly without understanding the actual state. Inspect logs, state, resources on the target system, and a fresh plan to see what Terraform created, destroyed, or recorded.

## 13. Common mistakes when interpreting attribute behavior

| Misconception | Reality | How to handle |
| --- | --- | --- |
| Thinking every attribute change is in-place | Providers can require replacement for certain attributes | Read plan symbols and `forces replacement` lines. |
| Thinking `~` guarantees zero downtime | APIs may restart or interrupt service even while keeping the ID | Read provider docs and evaluate operational impact. |
| Thinking `-/+` is just an update | It is destroying and recreating the resource | Check data, IDs, dependencies, and recoverability. |
| Thinking `create_before_destroy` always avoids downtime | Can be blocked by unique names, quotas, or traffic switching limits | Verify service constraints and transition design. |
| Using `ignore_changes` to hide all changes | Drift can be masked and configuration loses control over attributes | Only ignore attributes managed by another system and document why. |
| Thinking `prevent_destroy` protects a resource in every scenario | Removing the resource block also removes the lifecycle rule from config | Combine reviews, backups, access controls, and state protection. |
| Thinking `known after apply` is an error | The provider determines the value during apply or refresh | Verify dependencies and post-apply outputs. |
| Looking only at the plan summary line | The summary does not show the full impact on each resource | Review every block and related dependencies. |

## 14. Hands-on exercise

Create a root module using `terraform_data` to observe in-place updates and replacement without needing a cloud account.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "app_settings" {
  type = object({
    description = string
    replicas    = number
  })
  default = {
    description = "Orders API"
    replicas    = 2
  }
}

variable "generation" {
  type    = string
  default = "generation-1"
}

resource "terraform_data" "app" {
  input = var.app_settings

  triggers_replace = [var.generation]
}

output "app_state" {
  value = terraform_data.app.output
}
```

Perform the following tasks:

1. Run `terraform init` and `terraform plan`; identify the initial resource creation action.
2. Apply inside the lab directory, then inspect the resource with `terraform state show terraform_data.app`.
3. Change `description` in `app_settings`, run plan, and determine whether this is an update or replacement.
4. Change `generation` from `generation-1` to `generation-2`, run plan, and locate the replacement symbol.
5. Add `lifecycle { create_before_destroy = true }`, run plan again, and compare the replacement order.
6. Explain why lifecycle changes the ordering but does not turn a replacement into an in-place update.
7. Try `terraform plan -replace="terraform_data.app"` and explain the difference between a configuration change and a proactive replacement request.
8. Once finished, run `terraform destroy` in the lab directory to clean up test resources.

If you have a cloud lab environment, pick a provider-supported resource, read its attribute documentation, and observe the plan when changing an in-place updatable attribute alongside an attribute that forces replacement. Do not perform tests on resources holding important data or in production environments.

## Self-check

- How does an in-place update differ from replacement regarding resource identity and lifecycle?
- What do the `~`, `-/+`, and `+/-` symbols in a plan represent?
- Why might an attribute require replacement even when the new value is valid?
- Is `known after apply` necessarily an error?
- What does `create_before_destroy` change and what are its limitations?
- Within what scope does `prevent_destroy` protect a resource?
- When is `ignore_changes` helpful and when can it mask drift?
- Why can replacement affect dependent resources?
- What should you check before approving a plan that includes replacement?
