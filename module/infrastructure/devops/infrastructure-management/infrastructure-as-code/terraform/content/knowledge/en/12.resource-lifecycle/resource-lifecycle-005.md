# Identifying Drift-Masking Risks When Ignoring Too Many Attributes

## Objectives

Terraform uses configuration to describe the desired state of resources. When actual state differs from configuration, `terraform plan` normally shows which attributes changed and whether Terraform intends to update, replace, or delete the resource. However, `lifecycle.ignore_changes` can instruct Terraform to ignore differences in certain attributes when planning updates. If the ignore scope is too broad, the plan may stop surfacing discrepancies that the team needs to detect.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs; it also covers protecting state, using backends and locking, detecting drift, testing changes, and integrating CI/CD for controlled infrastructure delivery. In this lesson, you learn how to scope `ignore_changes` to the right attributes, recognize the risks of `ignore_changes = all`, and design drift-inspection workflows when part of the state is controlled by another tool.

After completing this lesson, you will be able to:

- Explain how `lifecycle.ignore_changes` affects update planning.
- Distinguish between ignoring a specific attribute, ignoring an entire attribute group, and ignoring all changes.
- Identify discrepancies that can be masked when `ignore_changes` is overly broad.
- Determine legitimate cases where an external tool manages an attribute.
- Use `terraform plan -refresh-only` to inspect external changes affecting state.
- Design narrow ignore scopes with clear ownership, rationale, and review intervals.
- Review plans to confirm attributes Terraform remains responsible for are still enforced.

## How Does `ignore_changes` Alter Terraform Planning?

`ignore_changes` is a lifecycle meta-argument placed inside a resource's `lifecycle` block. It specifies attributes that Terraform will not use to propose updates in subsequent plans after the resource has been created. Terraform still uses the configured values when creating the resource initially.

For example, an operations team allows an autoscaling system to adjust the desired instance count of an Auto Scaling Group. Terraform still creates the group and manages capacity bounds, without resetting `desired_capacity` to the declared number whenever the autoscaler adjusts it:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

In this example, Terraform initializes `desired_capacity` to `3`. Afterward, an autoscaling mechanism can scale the instance count up or down based on load. Because this attribute is in `ignore_changes`, Terraform does not continuously overwrite the count adjusted by the autoscaler during normal updates. Terraform still manages `min_size`, `max_size`, the launch template, subnets, and the Auto Scaling Group lifecycle.

`ignore_changes` does not stop other tools from changing the resource. Nor does it hand over ownership of the entire resource to an external tool. It only alters how Terraform handles differences in the specified attributes during update planning.

## Distinguishing Ignore Scopes

The scope of `ignore_changes` determines how much of the configuration Terraform still checks:

| Declaration | Scope | Risks to Consider |
|---|---|---|
| `ignore_changes = [desired_capacity]` | One specific attribute | May overlook unexpected changes to that single attribute |
| `ignore_changes = [tags]` | The entire `tags` attribute | May mask tags Terraform needs to maintain, such as Owner, Environment, or ManagedBy |
| `ignore_changes = all` | Every updatable attribute | Most attribute drift stops producing update proposals; the plan loses much of its control signal |

For example, if an inventory system only adds a `LastScannedAt` tag, ignoring the entire `tags` map can also mask someone changing `Environment` from `prod` to `dev` or deleting the `OwnerTeam` tag. If the provider and schema support managing specific map elements, consider narrowing the attribute path to just the delegated element. Syntax and support for nested paths depend on the resource schema; verify with provider documentation and `terraform validate` before applying.

Do not use `ignore_changes = all` simply to make plans report `No changes`. Fewer changes in a plan do not prove infrastructure is correct; it may simply indicate Terraform has been configured not to report differences that need review.

## What Does Terraform Still Manage?

When an attribute is in `ignore_changes`, Terraform still manages the resource as an object. The following behaviors must be understood:

- When creating the resource, Terraform still uses the configured value of the ignored attribute.
- When updating the resource, Terraform ignores differences on the listed attributes.
- Attributes not ignored are still compared and can produce change proposals.
- Terraform still manages creation and deletion of the resource per configuration and state.
- `ignore_changes` does not remove the attribute from state and does not stop the provider from reading actual state.

Specifically, `ignore_changes = all` is not `prevent_destroy`. It does not forbid Terraform from deleting the resource if the resource is removed from configuration or a destroy action is requested. If accidental deletion must be prevented, evaluate `lifecycle.prevent_destroy` as a separate control; the two lifecycle rules address different goals.

## Risks of Ignoring Too Many Attributes

### Masking Configuration Drift

Suppose Terraform manages a database instance with `instance_class`, `storage_encrypted`, `backup_retention_period`, and `maintenance_window`. If `ignore_changes = all` is used, an unintended change such as disabling storage encryption or reducing backup retention will not generate a remediation proposal in a standard plan. Reviewers can miss drift affecting security, recoverability, or cost.

### Masking High-Impact Changes

An attribute can affect availability, network connectivity, access permissions, or performance. If that attribute falls inside the ignored scope, the plan is no longer a complete signal for detecting changes. Operators may believe a configuration is still enforced while actual values have been altered by another tool.

### Blurring Responsibility Between Tools

If both Terraform and a controller can write to a group of attributes without clear rules, `ignore_changes` can turn a conflict into silent divergence. During an incident, the team will struggle to determine which tool is the source of truth and who is responsible for restoring values.

### Rendering Configuration Edits Ineffective

An engineer might edit an attribute in HCL, run plan, and see no changes because that attribute is ignored. Reviewers may fail to notice the new configuration will not be applied. Without clear comments explaining why, editing HCL creates the false impression that the resource was updated.

### Creating a False Sense of Security

A quiet plan does not mean a system has little drift. When the ignore scope is broad, Terraform simply suppresses reporting many discrepancies. Other controls such as audit logs, policy checks, independent drift audits, and runtime monitoring remain necessary.

## Selecting Which Attributes May Change Externally

Before adding an attribute to `ignore_changes`, clearly define:

1. **Writer tool:** Which tool or controller is authorized to modify the attribute?
2. **Operational reason:** Why must the value change outside Terraform? For example, an autoscaler adjusting capacity by load.
3. **Scope:** Which exact attribute needs to be ignored? Avoid ignoring an entire object or map if only one field is controlled externally.
4. **Bounds:** Are there min/max bounds, policies, or guardrails that must be checked independently?
5. **Observability:** How will the team detect anomalous values—via metrics, audit logs, or a drift review process?
6. **Review horizon:** When should the ignore rule be re-evaluated, and is external control still needed?

A good ignore rule documents a narrow exception with an owner. If you cannot answer who is authorized to write and how anomalous values are detected, do not add the attribute to the ignore list yet.

## Comparing Configuration, State, and Actual State

To understand the impact of `ignore_changes`, distinguish three sources of truth:

| Source | Contents | Role in Drift Inspection |
|---|---|---|
| HCL configuration | Desired state declared by the team | Shows what Terraform intends to manage |
| Terraform state | Resource mappings and attributes recorded by Terraform | Tracking data carried across runs |
| Actual state | Values read by the provider from the target system | Shows what state the resource is actually in |

During a normal plan, Terraform refreshes information from the provider and compares it with configuration and state. For an ignored attribute, differences may still be read by the provider and updated in state during refresh, but Terraform does not use those differences to propose updating the attribute to match configuration. Thus, "no proposed fix" does not mean "no drift."

To inspect external changes separately and see how they affect state, you can use refresh-only mode:

```shell
terraform plan -refresh-only
```

A refresh-only plan shows how Terraform will update state to reflect newly read provider data without proposing infrastructure changes from configuration. After review, `terraform apply -refresh-only` can record the observed changes into state. This command neither restores the resource to desired configuration nor replaces a drift-remediation workflow.

If you need to bring a resource back to desired state, inspect a standard plan, identify which attributes are ignored, and align on the authorized writer before modifying the rule. Do not use `-refresh=false` as a way to handle drift; that flag skips refreshing and can base plans on stale state.

## Example: Autoscaler Managing Desired Capacity

An Auto Scaling Group has capacity bounds set by the platform team, while an autoscaler is allowed to vary the running instance count:

```hcl
variable "min_capacity" {
  type    = number
  default = 2
}

variable "max_capacity" {
  type    = number
  default = 10
}

resource "aws_autoscaling_group" "api" {
  name                = "orders-api"
  min_size            = var.min_capacity
  max_size            = var.max_capacity
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.api.id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Under this division of responsibility:

- Terraform owns the Auto Scaling Group, min/max bounds, subnets, and launch template.
- The autoscaling mechanism adjusts `desired_capacity` according to configured metrics and policies.
- The platform team still monitors actual instance counts and ensures autoscaling policies stay within approved bounds.
- When min/max changes are needed, the team edits HCL and reviews the plan as usual.

If someone modifies `max_size` outside Terraform, that attribute is not ignored, so the plan can propose restoring it to configuration. If someone changes `desired_capacity`, Terraform does not propose overwriting that value in a normal update plan. This behavior is intentional, provided the autoscaler is indeed the authorized actor.

## Example: Why Ignoring the Entire Tags Group Can Be Risky

Suppose a resource has tags:

```hcl
tags = {
  Environment = "prod"
  OwnerTeam   = "platform"
  CostCenter  = "CC-204"
}
```

A security tool only needs to add a `LastScannedAt` tag. If the configuration uses:

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

Terraform can also ignore changes to `Environment`, `OwnerTeam`, and `CostCenter`, even though those tags remain Terraform's responsibility. If a critical tag is deleted or mis-edited, a normal plan may not propose restoring it.

Reconsider the tag design: if the provider supports specific attribute paths, restrict the ignore rule to the externally authorized element. If paths cannot be separated, choose a clearer tag coordination mechanism—such as a unified tag configuration source or separating tool-owned metadata as supported by the provider. Do not default to ignoring the entire map just to avoid a single-field conflict.

## Review Process Before Accepting ignore_changes

When reviewing an HCL change that adds or expands `ignore_changes`, follow these steps:

1. Read the resource and identify the ignored attributes.
2. Identify the tool or controller authorized to update those attributes.
3. Check write permissions of pipelines and operators to ensure only the authorized actor can write them.
4. Determine how actual values are monitored and alerted when exceeding bounds.
5. Run `terraform fmt` and `terraform validate` to check the configuration.
6. Run `terraform plan` and compare with the previous plan; verify remaining managed attributes still generate diffs when expected.
7. Test a controlled change in a non-production environment to confirm ignore behavior works as expected.
8. Document the rationale, attribute owner, and review date.

A change expanding `[desired_capacity]` to `[all]` must be treated as a major control change, because it substantially reduces the discrepancies a plan can detect. Assess impact per resource and environment before approving.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Plan does not fix an attribute changed in HCL | The attribute is in `ignore_changes` | Inspect the lifecycle block and decide if that exception should remain |
| Drift does not appear in a normal plan | Attribute is ignored or refresh could not observe the new value | Check ignore scope, provider read permissions, and use refresh-only plans where appropriate |
| Terraform overwrites the autoscaler | `desired_capacity` is not ignored even though the autoscaler owns scaling | Align on ownership and ignore only the capacity attribute managed by the autoscaler |
| Critical tag is not restored | The entire `tags` map is ignored | Narrow the scope, separate tag management sources, or redesign synchronization |
| Plan reports `No changes` yet actual configuration is wrong | Ignore scope is too broad or state was not refreshed | Review lifecycle rules, inspect actual state and audit logs; do not treat a clean plan as sole proof |
| Resource is still deleted despite `ignore_changes = all` | Ignore changes does not block destroy actions | Use dedicated deletion safeguards; consider `prevent_destroy` when appropriate |

## Self-Check Exercises

1. How does `ignore_changes` affect resource creation differently from resource updates?
2. Why can `ignore_changes = [tags]` hide important changes even when only one tag is updated by an external tool?
3. Does `ignore_changes = all` prevent Terraform from destroying a resource?
4. When is `terraform plan -refresh-only` useful, and does it restore desired configuration automatically?
5. What information should be documented when an attribute is delegated to an autoscaler or another controller?
6. Why is a plan showing `No changes` insufficient to conclude a resource has no drift?

You have completed this lesson when you can read a lifecycle block, identify which drift Terraform will ignore, explain the risks of broad ignore scopes, and propose controls for externally managed attributes. You should also be able to distinguish refresh-only checks from reconciling resources back to configured state.

In a Terraform module, `ignore_changes` should reflect an explicit, auditable ownership decision. Keep the scope as narrow as possible, monitor actual values with independent mechanisms, and review every lifecycle edit as a change to your system's drift-detection capability.
