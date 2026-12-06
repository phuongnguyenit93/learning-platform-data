# Limitations of Rules for Ignoring Attribute Changes

In real-world systems, not every attribute of a resource is controlled exclusively by Terraform. A team might use Terraform to create an Auto Scaling Group while the autoscaler dynamically adjusts the instance count based on load. Another tool might add operational tags, or a dedicated controller might manage part of the configuration after the resource is created.

If Terraform continuously tries to revert those attributes back to the values in code, subsequent plans may propose changes that conflict with the external controller's decisions. Terraform provides the `lifecycle.ignore_changes` rule to ignore differences in specified attributes when planning updates to existing resources.

**`ignore_changes` is a scoped exception during configuration reconciliation: Terraform still creates the resource using the initial configuration, but does not attempt to update the specified attributes when those attributes change after creation.** This rule is useful when another system is delegated ownership of a specific attribute. It also has important limitations: it can mask drift, does not prevent the resource from being replaced for other reasons, and does not preserve external values when the resource must be recreated.

## Where Does `ignore_changes` Sit in the Resource Lifecycle?

Terraform manages resources by comparing desired configuration, state, and information read from the provider. When differences are detected, Terraform decides whether the resource needs to be created, updated, replaced, or deleted.

`ignore_changes` is a meta-argument located inside a resource's `lifecycle` block. It adjusts how Terraform handles differences in specific attributes during update planning.

```hcl
resource "aws_autoscaling_group" "web" {
  name                = "web-production"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

In this example, Terraform continues to manage `min_size`, `max_size`, subnets, and other attributes. `desired_capacity` is initialized with the value `3`, but once Auto Scaling adjusts the machine count based on load, Terraform does not attempt to bring this attribute back to `3` on regular update plans.

This only makes sense if the team has designated the autoscaler as the owner of `desired_capacity`. Without a controller responsible for updating the attribute, `ignore_changes` can allow the machine count to change unexpectedly without Terraform correcting it.

## What Does This Rule Actually Ignore?

The most important point is that `ignore_changes` applies only to planning updates for an existing resource. It does not remove the attribute from the resource and does not make the attribute disappear from the configuration.

| Scenario | Behavior of `ignore_changes` |
|---|---|
| Initial resource creation | Terraform still uses the configured value for the ignored attribute |
| Existing resource, ignored attribute changes externally | Terraform does not propose updating that attribute merely to restore the value in code |
| Non-ignored attribute changes | Terraform still plans updates or replacements per schema and provider behavior |
| Resource is removed from configuration | Terraform can still propose destroying the managed resource |
| Resource is replaced due to another attribute | The new resource is created from configuration; the ignored attribute's value may revert to the declared value |
| Explicit replacement request | `ignore_changes` is not a mechanism to block all replacement requests |

Therefore, `ignore_changes` is not a resource protection lock, not an authorization mechanism, and not a way to disable refresh entirely. It only adjusts reconciliation of selected attributes in update plans.

## Distinguishing Behavior on Create vs. Update

### On Creation

When Terraform creates a resource, all attributes are processed normally according to configuration, including attributes listed in `ignore_changes`.

In the Auto Scaling Group example, the first creation still sets `desired_capacity = 3`. Ignoring this attribute from the start under the assumption that Terraform will omit setting a value is incorrect: Terraform still needs a value to create the machine group.

### On Updating an Existing Resource

Once the resource exists, if the autoscaler changes `desired_capacity` from `3` to `6`, Terraform may read the actual value via the provider. However, because the attribute is listed in `ignore_changes`, Terraform does not propose updating it back to `3` just because the configuration still reads `3`.

Other attributes are still reconciled normally. If `max_size` is changed from `10` to `8`, Terraform can still propose updating that limit. Ignoring one attribute does not stop the rest of the resource from being managed.

### On Resource Replacement

Suppose after the autoscaler scales up to `6`, the team changes another attribute that causes the provider to require replacing the Auto Scaling Group. Terraform will create a new resource. During creation, `desired_capacity` is taken from the configuration, which is `3` in the example.

Consequently, the value managed by the external system may not be preserved across a replacement. If autoscaling behavior needs to be maintained, re-examine initialization sequencing and ownership after the new resource is created. Do not assume `ignore_changes` copies the current value from the old resource to the new resource.

## Ignoring a Specific Attribute

Typically, list the exact attributes that another system is permitted to manage:

```hcl
resource "aws_autoscaling_group" "workers" {
  name             = "application-workers"
  min_size         = 2
  max_size         = 20
  desired_capacity = 4

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Here, Terraform continues controlling the minimum and maximum bounds. The autoscaler can modify the desired count within those bounds. This split creates a fairly clear contract: Terraform manages the group's boundaries and structure; the autoscaler manages the current running count.

For map-type attributes like `tags`, the entire map can be ignored:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Application = "payments"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

When ignoring the whole `tags` map, Terraform does not attempt to synchronize changes in the tag map after the resource is created. This also means important tags like `Environment` or `Application` could be modified or deleted externally without Terraform restoring them. If only one tag is managed by another system, look into specifying the exact attribute path supported by the provider schema and test the plan to ensure the ignore scope matches expectations.

`ignore_changes` takes a list of statically declared attribute references. It is not a place to pass an arbitrary variable list or dynamically generate attribute paths with expressions. `lifecycle` rules are processed early during configuration construction, so ignored attributes must be declared directly.

## What Does `ignore_changes = all` Mean?

Terraform supports the special value `all`:

```hcl
resource "aws_instance" "externally_managed" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    ignore_changes = all
  }
}
```

With `all`, Terraform does not propose updating any of the resource's attributes after creation. However, Terraform can still create or delete the resource according to the declared lifecycle. On initial creation, the values in the configuration are still used.

`all` has a very broad scope. It stops Terraform from acting as a convergence tool for the resource's attributes after initial creation. If someone changes the subnet, image, encryption settings, or security attributes externally, Terraform will not attempt to fix those differences during normal update plans.

Only consider `all` when another system genuinely owns the entire configuration after Terraform provisions the resource, and the team has separate monitoring and change management mechanisms. If only a few attributes need external control, list those exact attributes.

## Actions `ignore_changes` Does Not Prevent

### Does Not Prevent Resource Deletion

If the resource is removed from configuration, Terraform can still plan a destroy. `ignore_changes` does not mean keeping the resource forever.

To protect against accidental destroy operations, consider `prevent_destroy` and platform-level protections. `prevent_destroy` is a separate lifecycle rule with a different purpose than `ignore_changes`.

```hcl
resource "aws_db_instance" "primary" {
  identifier = "payments-primary"
  # Other database attributes are declared here.

  lifecycle {
    prevent_destroy = true
  }
}
```

`prevent_destroy` blocks a destruction plan while the rule remains present in the configuration. It does not replace backups, snapshots, or data recovery workflows. If the resource block is removed completely from code, the lifecycle rule inside that block is also no longer there to guard against deletion; resource removal must be governed by a separate process.

### Does Not Prevent Replacement Due to Other Attributes

If a non-ignored attribute changes and the provider requires replacing the resource, Terraform can still propose replace. For example, `desired_capacity` is ignored, but changing an identifier attribute or a force-new attribute can still cause the resource to be recreated.

Other lifecycle rules such as `replace_triggered_by` can also trigger replacement when a referenced resource or attribute undergoes an appropriate action. `ignore_changes` does not disable other lifecycle rules.

### Does Not Prevent External Changes

`ignore_changes` does not block APIs, consoles, autoscalers, or operators from modifying the resource. It only dictates how Terraform reacts to a portion of differences during planning. If an external system changes an ignored attribute, that change can still affect the running service.

### Does Not Disable Refresh Entirely

Terraform can still read actual state via the provider during refresh. `ignore_changes` is not equivalent to `-refresh=false`, nor does it force state to always keep old values. However, because differences on ignored attributes are skipped during update planning, the plan may not propose actions to fix that drift.

## Impact on Detecting Configuration Drift

Configuration drift is the divergence between desired configuration and actual infrastructure. One of the goals of IaC is detecting and addressing this drift. When using `ignore_changes`, the team intentionally accepts that certain attributes may differ from code without Terraform trying to converge them.

That can be a sound architectural decision if another controller is the source of truth for the attribute. For instance, an autoscaler decides the node count based on load, while Terraform specifies minimum and maximum limits. However, if an ignored attribute changes due to a mistake or an attack, Terraform will not automatically restore it either.

Example with resource tags:

- Terraform creates a server with `Environment = production`.
- An external process manages the entire `tags` map and removes the `Environment` tag.
- If Terraform ignores all of `tags`, the plan may not propose restoring the tag.
- Cost control, policy, or inventory systems relying on tags may misclassify the resource.

Therefore, ignoring an attribute must be paired with another way to observe it. Policy engines, cloud configuration monitoring, audit logs, metrics, alerts, or periodic reports can be used. Never treat a no-changes plan as proof that ignored attributes remain correct.

## When Should `ignore_changes` Be Used?

This rule is appropriate when there is a clear external owner for an attribute and Terraform should not compete for control over that attribute after creation.

Some scenarios:

| Scenario | Attribute That Can Be Delegated Externally | Required Conditions |
|---|---|---|
| Autoscaler manages machine count | `desired_capacity` or corresponding replica count attribute | Terraform still manages limits; autoscaler has proper policies and metrics |
| Tagging controller | Part or all of `tags` | Tagging standards and independent tag auditing exist |
| Operational platform updates a parameter | Attribute clearly defined in an operational contract | Clear owner, audit logs, and out-of-bounds value detection exist |
| External service adjusts runtime values | Dynamic attribute supported by the provider | Values controlled by a trusted controller without affecting Terraform-managed attributes |

Before using it, answer:

1. Which system or team will change this attribute?
2. Why shouldn't Terraform converge the attribute to the value in code?
3. To what extent does the external party have permission to change it?
4. Who checks whether actual values remain within safe bounds?
5. What happens when the resource is recreated?
6. If the external controller stops working, who is responsible for recovery?

If you cannot answer these questions, do not add `ignore_changes` yet. Ignoring just to get a clean plan or avoid investigating drift weakens infrastructure control.

## When Should It Not Be Used?

Avoid using `ignore_changes` in the following situations:

- **To hide configuration bugs:** a plan repeatedly proposing changes due to bad code is not a valid reason to ignore attributes.
- **To avoid fixing drift:** manual changes of unknown origin must be investigated, not automatically exempted from control.
- **On security-critical attributes:** ignoring firewalls, encryption, IAM, or public access can conceal dangerous changes.
- **Without an external owner:** the attribute can drift with no system responsible for it.
- **To replace an import workflow:** if a resource already exists, evaluate importing and ownership instead of ignoring attributes en masse.
- **To keep all changes outside code:** `ignore_changes = all` significantly reduces Terraform's ability to manage and detect changes.
- **When wanting protection from destroy:** use appropriate lifecycle rules and safeguards; `ignore_changes` does not serve that purpose.

## Example: Autoscaler Managing Desired Capacity

Suppose a web machine group needs between two and ten nodes. Terraform creates the Auto Scaling Group and sets the limits. A policy monitoring CPU or request rate scales the node count up and down.

```hcl
resource "aws_autoscaling_group" "web" {
  name                = "web-production"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Upon initial creation, the group has three nodes per configuration. Afterward, the autoscaler may increase to six nodes under high load or drop to two nodes under low load. Subsequent plans do not try to pull `desired_capacity` back to three, while Terraform still manages `min_size`, `max_size`, and other attributes.

If the team wants to change the maximum limit from ten to eight, the plan must still reflect that change. If subnets need changing, Terraform still evaluates according to the provider schema. If another change forces replacing the Auto Scaling Group, the new resource is created from configuration, where initial `desired_capacity` is still three. The team must ensure the autoscaler is reattached and can adjust the new group after creation.

During review, verify:

- The autoscaling policy exists and is attached to the right Auto Scaling Group.
- Metrics, thresholds, and cooldowns fit the application.
- `min_size` and `max_size` enforce cost and capacity limits.
- Resource replacement does not break policy attachment or cause capacity shortages.
- Monitoring tracks actual node counts and alerts when out of bounds.

## Example: Ignoring Tags Managed by an External System

An organization might use Terraform to create servers and let an asset management system add tags like `CostCenter`, `Owner`, or `PatchGroup`. If the external system is responsible for the entire tags map, Terraform can ignore `tags`:

```hcl
resource "aws_instance" "service" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "billing-service"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

In this setup, Terraform still uses the two tags above when creating the instance. After the asset management system modifies or adds tags, Terraform does not try to re-sync the entire map during routine updates.

The risk is that the external system could delete the `Environment` tag or alter the `Name` tag. If those tags are used for authorization, cost allocation, or resource discovery, independent policy checks are required. If only one key is externally owned, consider ignoring just that key rather than the entire map.

## How to Test Behavior Before Applying

Do not add `ignore_changes` and assume the behavior will be right. Test in a non-production environment or on a recoverable test resource.

Reference workflow:

1. Create the resource with Terraform using the initial attribute value.
2. Modify that attribute using the external system or an approved test action.
3. Run `terraform plan` and confirm Terraform does not propose reverting the ignored attribute to the configured value.
4. Change a different non-ignored attribute and confirm Terraform still detects the change.
5. Check the plan when the resource must be replaced due to another attribute; confirm the value on recreation and the behavior of the external controller.
6. Test the case where the resource is removed from configuration to confirm the team understands destroy behavior.
7. Add monitoring for the ignored attribute and document its owner.

Basic commands:

```bash
terraform fmt -check
terraform validate
terraform plan
```

If lifecycle rules change, compare plans before and after adding the rule. In CI, save plan outputs securely and require review whenever the ignore scope changes. Adding `all`, expanding from a single attribute to an entire map, or removing ignore from a dynamic attribute can all significantly alter resource management behavior.

## Governance Process for `ignore_changes` Modifications

Because this rule changes how Terraform reacts to drift, treat it as a configuration ownership decision:

1. **Identify the attribute:** record the exact resource name and attribute to delegate to another system.
2. **Identify the owner:** name the controller, team, or service responsible for changing the attribute.
3. **Limit scope:** ignore only necessary attributes; avoid `all` if attributes remain that Terraform must manage.
4. **Evaluate creation and replacement:** confirm the initial value and how the controller takes over after the resource is recreated.
5. **Assess security and operations:** determine impact if the value is misconfigured or the controller stops functioning.
6. **Test the plan:** prove the attribute is ignored properly and remaining attributes stay managed.
7. **Set up observability:** use logs, metrics, policies, or audits to detect out-of-range values.
8. **Review periodically:** remove the rule when the external system no longer owns the attribute or when the architecture changes.

In pull requests, the description should explain why `ignore_changes` is being added or modified, which system will manage the attribute, before/after plan results, and how drift is detected. Reviewers should scrutinize any change expanding the ignore scope, especially for IAM, networking, encryption, backups, and policy-serving tags.

## Distinguishing Common Lifecycle Rules

Meta-arguments inside `lifecycle` serve different purposes:

| Rule | Purpose | Does Not Replace |
|---|---|---|
| `ignore_changes` | Ignore differences on specified attributes during update planning | Authorization, deletion protection, or drift monitoring |
| `prevent_destroy` | Block destroy plans while the rule remains in configuration | Backups and data recovery |
| `create_before_destroy` | Request creating the replacement resource before deleting the old one when possible | Zero-downtime guarantees or data migration |
| `replace_triggered_by` | Require replacing the resource when a referenced resource/attribute undergoes an appropriate change | Ignoring attribute differences |
| `precondition` / `postcondition` | Validate conditions before or after creating/updating a resource | Ownership mechanisms for dynamic attributes |

Do not combine multiple lifecycle rules without understanding their interactions. For example, `ignore_changes` may ignore differences on one attribute while `replace_triggered_by` still triggers replacement because another resource changed. When the new resource is created, configured values are still used for ignored attributes.

## Common Mistakes

- **Thinking ignored attributes are not set at creation:** Terraform still uses configured values during initial creation.
- **Using `ignore_changes = all` to get a clean plan:** this hands over nearly all attribute update control to external systems and can hide critical drift.
- **Ignoring an entire tags map when only one key changes:** tags supporting security, cost, and inventory can be altered without Terraform restoring them.
- **Assuming ignore prevents destroy or replace:** resources can still be deleted or replaced for other reasons.
- **Not considering replacement behavior:** the new resource is created from configuration, so external dynamic values may be reset.
- **Not identifying an external owner:** no system takes responsibility for maintaining the ignored value.
- **Using ignore to cover up emergency changes:** investigate and update the source of truth after an incident.
- **Not monitoring ignored attributes:** plans are no longer sufficient to detect those changes.
- **Thinking refresh is disabled:** Terraform can still read actual state; the rule only affects update planning for the selected attributes.
- **Not testing remaining attributes:** ignoring one attribute does not mean other attributes stop being managed.

## Checklist Before Approving `ignore_changes`

Before merging a lifecycle change, confirm:

- There is a clear operational reason for ignoring the attribute.
- The system or team owning the attribute after creation has been identified.
- The ignore scope is as narrow as possible and matches the provider schema.
- The configured value remains valid for fresh creation.
- Behavior when the resource is replaced or deleted is understood.
- Non-ignored attributes remain managed by Terraform.
- Sensitive attributes related to IAM, networking, encryption, or backups are not accidentally ignored.
- Monitoring and alerting exist for the actual value of the ignored attribute.
- The plan has been tested in an appropriate environment.
- The pull request documents ownership, risks, and why the lifecycle rule needs to exist.

## Conclusion

`lifecycle.ignore_changes` addresses a specific situation: certain attributes are managed by another system after Terraform creates a resource. Terraform still uses the configuration on initial creation and still manages non-ignored attributes. When the resource already exists, differences in the specified attributes are not used to propose routine updates.

This rule does not prevent the resource from being deleted or replaced, does not block external changes, and does not guarantee dynamic values persist across resource recreation. Therefore, identify the attribute owner, narrow the ignore scope, test create/update/replace/destroy behavior, and monitor drift through appropriate mechanisms. When used intentionally, `ignore_changes` enables multiple systems to coordinate on the same resource without fighting over attribute updates; when used to conceal drift, it weakens infrastructure control.
