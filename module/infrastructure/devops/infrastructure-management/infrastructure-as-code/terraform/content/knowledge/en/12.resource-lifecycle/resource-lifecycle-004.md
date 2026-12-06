# Using ignore_changes in Models with External Management Components

In real-world systems, Terraform often coexists with other tools or controllers that adjust parts of the same resource's configuration. For example, Terraform creates an Auto Scaling Group while an autoscaler changes the number of running instances; Terraform provisions a server while a patching tool updates an operational tag; or Terraform declares a Kubernetes workload while a Horizontal Pod Autoscaler adjusts the replica count. If Terraform attempts to restore every attribute to the exact value in the HCL file on every plan, two systems may continuously overwrite each other's changes.

`lifecycle.ignore_changes` lets you specify attributes that Terraform should not attempt to re-synchronize during updates. This mechanism is useful when ownership of certain attributes is explicitly delegated to an external component. In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners need to understand how to divide ownership, choose the exact attributes to ignore, and evaluate the risks when Terraform no longer actively corrects drift on those attributes.

## Objectives

After this lesson, learners will be able to:

- Explain the conflicts that can arise when Terraform and an external controller modify the same resource.
- Use `ignore_changes` for a specific attribute or nested element.
- Distinguish between ignoring changes to a specific attribute and ignoring all updates with `all`.
- Understand how `ignore_changes` interacts with create, refresh, update, and destroy.
- Assess impacts on drift, security, observability, and operational responsibility.
- Design a coordination workflow between Terraform and external management systems.

## 1. The Problem When Multiple Systems Manage One Resource

Terraform operates based on desired configuration. During a standard plan, Terraform reads configuration, refreshes resource information from the provider, and compares actual state against configuration. If an attribute has been modified externally, Terraform may propose reverting that attribute back to the value in HCL.

This creates conflict when the external change is intentional. For example:

- Terraform declares `desired_capacity = 3`, but the autoscaler raises the instance count to `5` as traffic increases.
- Terraform declares an initial set of tags, but the patch management system adds a `LastPatchedBy` tag after each patching run.
- Terraform creates a Kubernetes workload with `replicas = 2`, while a Horizontal Pod Autoscaler scales replicas according to load.
- Terraform creates a network resource, while a network management system updates a metadata field or independently mutable state.

If Terraform keeps enforcing the old value, the two systems can enter an overwrite loop. The autoscaler increases capacity and Terraform scales it back down; next time the autoscaler scales up again. The patching tool adds a tag and Terraform deletes it; next run the patching tool adds it again. The result is constant plan diffs and unpredictable operational behavior.

## 2. Defining Ownership Before Using ignore_changes

`ignore_changes` should only be used after clearly defining who is the authoritative source for each attribute. For a resource managed by multiple components, split responsibility by attribute rather than letting multiple systems write the same value.

Example ownership split for an Auto Scaling Group:

| Attribute | Managing Component | Rationale |
| --- | --- | --- |
| `min_size` | Terraform | Lower bound is an architectural and cost decision managed by infrastructure configuration. |
| `max_size` | Terraform | Upper bound must comply with approved quotas and capacity policies. |
| `desired_capacity` | Autoscaler | The autoscaler adjusts instance count according to actual load. |
| Launch template and IAM role | Terraform | Foundational configuration requiring review and version control. |

Before ignoring an attribute, answer:

1. Which external component will modify that attribute?
2. Are those changes allowed automatically, or must they go through approval?
3. Who is responsible for detecting out-of-bounds values or misconfigurations?
4. Which attributes of the same resource must Terraform continue to manage?
5. If the external component stops operating, who takes over the attribute?

An attribute should only have one authoritative source at a time. If two systems both write to it without clear precedence rules, `ignore_changes` merely masks the conflict in plans instead of resolving ownership conflicts.

## 3. How Does ignore_changes Work?

`ignore_changes` is a lifecycle meta-argument placed inside a resource's `lifecycle` block. It specifies attributes whose configuration values Terraform should not use to propose updates in subsequent update plans.

Crucially, behavior differs between creation and update:

- **Create:** Terraform still uses the HCL configuration to create the resource. The initial declared value of an ignored attribute is still used during creation, unless the attribute has special behavior per the provider schema.
- **Refresh:** Terraform still calls the provider to read actual state. The current value from the target system can still be recorded in state.
- **Update:** Terraform ignores differences in the specified attributes and does not try to revert them back to configuration values solely because they changed externally.
- **Destroy:** `ignore_changes` does not stop Terraform from deleting the resource when configuration or state requires a destroy.

```mermaid
flowchart TD
    A[Terraform reads HCL and state] --> B[Provider refreshes actual state]
    B --> C[Compare against configuration]
    C --> D{Is attribute in ignore_changes?}
    D -->|No| E[Plan update if a difference needs fixing]
    D -->|Yes| F[Do not propose syncing that attribute]
    E --> G[Review plan and apply]
    F --> G
```

Therefore, `ignore_changes` does not disable the provider, does not prevent refresh, and does not remove the attribute from state. It adjusts how Terraform handles differences when planning updates.

## 4. Syntax for Ignoring a Single Attribute

The following example illustrates an AWS server with a `LastPatchedBy` tag updated by a patch management tool after creation:

```hcl
variable "ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "common_tags" {
  type = map(string)
  default = {
    Environment = "test"
    ManagedBy   = "Terraform"
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = merge(var.common_tags, {
    Name = "orders-api"
  })

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
```

Terraform continues to manage `Name`, `Environment`, `ManagedBy`, `ami`, `instance_type`, and `subnet_id`. The patching tool is permitted to update only the `LastPatchedBy` tag. If an external tool changes `Name`, Terraform can still detect it and propose restoring the name according to configuration.

Attribute paths in `ignore_changes` are written as HCL attribute references, not quoted strings. You can ignore an entire top-level attribute such as `tags`, or just a single map element such as `tags["LastPatchedBy"]`. The narrower the scope selected, the more control Terraform retains over the remaining attributes.

## 5. Ignoring Nested Attributes

Resources can contain nested blocks or map/list structures. When only one child field is managed by an external controller, specify the path to that field if the provider schema supports path-level access.

Example illustrating a Kubernetes workload whose replica count is adjusted by a Horizontal Pod Autoscaler:

```hcl
resource "kubernetes_deployment_v1" "application" {
  metadata {
    name = "orders-api"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "orders-api"
      }
    }

    template {
      metadata {
        labels = {
          app = "orders-api"
        }
      }

      spec {
        container {
          name  = "api"
          image = "example/orders-api:1.0.0"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      spec[0].replicas
    ]
  }
}
```

In this example, Terraform still declares the workload and its other attributes. The Horizontal Pod Autoscaler can adjust `spec.replicas`; Terraform will not try to reset replicas to the initial count on subsequent updates. Path syntax must match the schema of the specific resource and provider version in use. Check provider documentation before applying to real nested blocks.

Do not use a broad path if only a single child field needs to be delegated to a controller. For instance, ignoring the entire `spec` block would cause Terraform to lose control over many other attributes in the workload.

## 6. Ignoring All Attributes with all

Terraform supports the special keyword `all`:

```hcl
resource "example_external_object" "managed_elsewhere" {
  name = var.object_name

  lifecycle {
    ignore_changes = all
  }
}
```

With `ignore_changes = all`, Terraform can create and delete the resource but will not propose updates to it. This effectively hands over nearly complete control of post-creation changes to an external system.

Use `all` only when it is explicitly intended that Terraform handles creation/deletion while another system manages all changes throughout the lifecycle. This is a very broad scope and can mask critical changes such as security, networking, or encryption settings. In most shared-ownership cases, listing specific attributes is safer and easier to review.

## 7. What Happens When an External Value Changes?

Suppose Terraform creates a server with tags:

```hcl
tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
}
```

Later, the patching tool adds the tag `LastPatchedBy = "patch-agent"`. On the next plan:

- The provider reads current tags from the API.
- Terraform recognizes the new tag in actual state.
- Because `tags["LastPatchedBy"]` is in `ignore_changes`, Terraform does not propose removing that tag just because it is absent from HCL configuration.
- If `Environment` is changed unexpectedly, Terraform can still propose restoring it to the declared value.

When an external tool changes an ignored attribute, refreshed state may reflect the new value. The HCL configuration continues to express the initial value or original intent, while Terraform does not use that attribute's difference to propose an update. Keep this in mind when reading state and plans: the value in state may not match the literal in the configuration file for an ignored attribute.

`ignore_changes` does not verify whether an external change is valid. If a controller writes an incorrect value, Terraform will not automatically fix that attribute via a normal plan. The external system and monitoring processes must be responsible for checking bounds, policies, and value correctness.

## 8. Distinguishing ignore_changes from Other Lifecycle Mechanisms

Lifecycle meta-arguments solve different problems:

| Mechanism | Effect | What It Does Not Do |
| --- | --- | --- |
| `ignore_changes` | Ignores update diffs on specified attributes. | Does not prevent create/destroy and does not validate externally written values. |
| `prevent_destroy` | Causes plan to fail if Terraform plans to destroy the resource while the rule applies. | Does not stop users from deleting directly via API or deleting the resource block from configuration. |
| `create_before_destroy` | Creates a new resource before deleting the old one during replacement when possible. | Does not turn an immutable attribute into an in-place updatable attribute. |
| `replace_triggered_by` | Triggers replacement when a referenced resource or attribute changes. | Not a mechanism for ignoring drift. |

Do not use `ignore_changes` in place of `prevent_destroy` when a resource needs protection against deletion. Likewise, do not use `ignore_changes` to work around an attribute that forces replacement if that change can still occur due to another attribute.

## 9. Choosing the Right Scope for ignore_changes

The ignored scope should accurately mirror management boundaries:

| Scope | Example | When Appropriate |
| --- | --- | --- |
| Single attribute | `desired_capacity` | Autoscaler manages capacity while Terraform manages min/max. |
| Single map element | `tags["LastPatchedBy"]` | Another tool updates only one specific tag. |
| Single nested field | `spec[0].replicas` | HPA manages replicas while Terraform manages other fields. |
| Entire map/block attribute | `tags` or a supported block | External system owns that entire group of attributes. |
| All updates | `all` | Terraform only creates and deletes; another system manages all post-creation changes. |

The guiding principle is to start with the smallest scope that meets the requirement. If another controller only manages one key in a map, do not ignore the entire map. If a controller only adjusts replicas, do not ignore the entire workload specification.

## 10. Drift and Observability When Using ignore_changes

Drift is the difference between a resource's actual state and the desired configuration or Terraform-managed state. When using `ignore_changes`, Terraform still refreshes data, but a normal plan does not propose fixing differences in ignored attributes. Thus, some drift is intentionally accepted and does not appear as a pending update action.

This creates an operational requirement: there must be a way to observe attributes that Terraform no longer actively reconciles.

Ways to achieve this:

- Use the target system's API or CLI to inspect actual values.
- Use monitoring or audit logs to track which controller modified an attribute and when.
- Use controller policies to constrain valid value ranges.
- Review refreshed state and use refresh-only plans when assessing state updates without modifying infrastructure.
- Document which attributes are ignored, which system owns them, and how values are checked.

Example command to inspect refresh-only changes:

```bash
terraform plan -refresh-only
```

A refresh-only plan focuses on updating state to match actual state read by the provider without planning infrastructure edits. Interpret its output accordingly: it helps inspect refreshed state, not replace dashboards or audit logs of external systems.

## 11. Risks of Ignoring Too Many Attributes

`ignore_changes` reduces Terraform's ability to detect and remediate discrepancies on the specified attributes. If the scope is too broad, risky changes can persist long-term without showing up as actions in plans.

Common risks include:

- **Unhandled drift:** actual configuration may diverge from policies the team assumes Terraform enforces.
- **Loss of change attribution:** reviewers cannot tell whether a controller, an operator, or a manual edit changed the attribute.
- **Difficult ownership handoff:** when a controller is removed, Terraform still will not restore values until the ignore rule is removed and state/plan are reconciled.
- **Security impact:** fields such as ingress rules, IAM policies, encryption, or public access can be altered without Terraform fixing them.
- **Harder debugging:** state reflects refreshed values while configuration shows different values; readers may mistakenly assume Terraform controls those values.

Do not ignore an attribute merely because plans frequently show diffs or because you want cleaner plan output. Identify the cause of drift, the legitimate owner, and the controls in place before ignoring it.

## 12. When Should ignore_changes Not Be Used?

Avoid using `ignore_changes` in the following situations:

- You cannot identify which system is responsible for changing the attribute.
- The external component lacks policies or bounds to ensure safe values.
- The attribute directly governs access permissions, firewalls, encryption, or public exposure without compensating controls.
- The team still expects Terraform to detect and fix drift on that attribute.
- The external change was only a temporary manual edit rather than an approved management model.
- `all` scope is used merely to hide diffs from an unstable configuration.

If two systems genuinely need to adjust the same value, design a single orchestrating source or a synchronization mechanism with clear precedence rules. `ignore_changes` is not a concurrency conflict resolution tool.

## 13. Process for Introducing ignore_changes into a Module

Before adding the lifecycle rule, follow this workflow:

1. **Identify the controller:** record the external system's name, function, and resource scope it manages.
2. **Create an ownership table:** list attributes managed by Terraform and attributes managed by the controller.
3. **Verify schema:** check attribute names and nested paths against the exact provider version.
4. **Select a narrow scope:** ignore only the necessary attribute or key, avoiding `all` without explicit justification.
5. **Test creation:** confirm initial values in HCL are still applied when the resource is created.
6. **Test external change:** update the attribute in a lab environment, run plan, and confirm Terraform does not try to overwrite it.
7. **Test other attributes:** confirm Terraform still manages attributes outside the ignore list.
8. **Establish observability:** define how actual values, change sources, and controller bounds are monitored.
9. **Document:** record the reason for ignoring, the owner, the accountable person, and criteria for removal.

During review, plans should be checked for ownership boundaries of ignored changes as well. Do not just confirm that the plan has no pending updates; confirm that the controller actually manages that value and proper monitoring is in place.

## 14. Modifying or Removing ignore_changes

Attribute ownership can change over time. For instance, a team stops using an autoscaler and wants Terraform to manage `desired_capacity` again. When doing so, do not simply delete the lifecycle rule without checking the current value.

Ownership transfer procedure:

1. Confirm the external controller has stopped writing to the attribute.
2. Read the current value from the target system and refreshed state.
3. Decide the target value Terraform will manage.
4. Update HCL and remove the exact path from `ignore_changes`.
5. Run plan to see whether Terraform proposes a value update or replacement.
6. Review and apply following the environment's workflow.
7. Verify the controller does not resume overwriting after Terraform takes over.

If you do not want to change the value immediately upon takeover, align Terraform configuration with the approved current state before removing the ignore rule. That way, the first plan after handoff does not introduce unintended changes.

## 15. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Terraform still proposes modifying the attribute | Wrong ignore path, schema mismatch, or a different attribute is ignored | Verify attribute names, map keys, and nested blocks in provider documentation. |
| Plan no longer shows important changes | Ignore scope is too broad | Narrow the list and review ownership of each attribute. |
| HCL value does not appear after initial creation | Mistakenly assuming ignore_changes only ignores after the first update | Check creation config and provider schema; ignoring does not override initial values. |
| Controller and Terraform keep overwriting each other | Both still retain management over the same attribute | Choose one authoritative source and partition attributes clearly. |
| State holds a different value than HCL | Attribute was refreshed externally and ignored during updates | Check ownership, state, and actual value via API. |
| Deleted resource thinking ignore would keep it | ignore_changes does not block destroy | Use an appropriate protection mechanism such as `prevent_destroy` to block Terraform destroy. |
| Removing ignore causes many plan diffs | Actual value diverged from configuration over a long period | Align HCL with the approved target value before resuming management. |

## 16. Lab Exercise

The objective is to simulate a scenario where Terraform creates a resource and an external tool updates an operational tag. You may use an AWS lab account if provisioned; do not run this on production servers.

Illustrative resource declaration:

```hcl
variable "ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "tags" {
  type = map(string)
  default = {
    Environment = "lab"
    ManagedBy   = "Terraform"
    Name        = "ignore-changes-lab"
  }
}

resource "aws_instance" "lab" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_id
  tags          = var.tags

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
```

Complete the following steps:

1. Provide `ami_id` and `subnet_id` from the lab environment, then run `terraform init`, `terraform validate`, and `terraform plan`.
2. Review the plan and create the resource following the lab workflow.
3. Use the AWS Console or an API with appropriate permissions to add the tag `LastPatchedBy = "patch-agent"` to the instance.
4. Re-run `terraform plan`; verify Terraform does not propose removing the ignored tag.
5. Modify the `Environment` tag outside Terraform in the AWS Console; run plan and verify Terraform still proposes restoring the Terraform-managed tag.
6. Try changing `ignore_changes` from a single key to the entire `tags` map and compare the scope of ignored changes.
7. Remove the ignore rule in the lab environment, run plan, and explain the impact when Terraform takes over the `LastPatchedBy` tag.
8. Clean up resources after completion and verify no test instances remain.

If you do not have an AWS account, describe the workflow above using an equivalent lab provider/resource and clearly explain which attribute is managed by an external system. The focus is on understanding ownership and plan results rather than provisioning real cloud infrastructure.

## Self-Check

- Why can Terraform and an external controller overwrite each other's changes?
- How does `ignore_changes` behave during create, refresh, update, and destroy phases?
- Why should you ignore a single map key rather than the entire map?
- Which actions does `ignore_changes = all` still allow Terraform to perform?
- Is an ignored attribute still refreshed and stored in state?
- Why is `ignore_changes` not a tool for detecting or remediating drift?
- Which categories of attributes require special caution before ignoring?
- What steps should be taken when transferring attribute ownership from a controller back to Terraform?
