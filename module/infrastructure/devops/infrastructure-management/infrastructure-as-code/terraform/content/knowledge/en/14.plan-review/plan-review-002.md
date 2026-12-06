# Distinguishing Configuration Changes from Changes Detected in Actual Infrastructure

When running `terraform plan`, Terraform compares the desired configuration against state and newly read information from the infrastructure. The output can reflect two different sources of change: the author edited HCL, or the actual infrastructure was modified outside Terraform since the last management run. The second case is commonly called drift.

Distinguishing these two sources helps reviewers understand why Terraform proposes updating, recreating, or deleting a resource. A single plan can contain both configuration changes and drift simultaneously; if you only look at `~`, `+`, or `-` symbols, operators might confuse Terraform enforcing new intent with Terraform reverting an out-of-band change.

## 1. Three States Terraform Uses During Planning

To understand a plan, distinguish three concepts:

- **Configuration:** the desired state described in `.tf` files, input variables, and modules.
- **State:** the mapping Terraform stores between resource addresses and actual objects, along with attributes recorded by the provider.
- **Remote infrastructure:** the current state of resources on the target platform, read by the provider via API.

Terraform uses all three sources to compute actions. Configuration states what state the system should be in; state records which objects Terraform manages and what it already knows about them; refresh updates observations from the platform so the plan reflects current conditions.

| Comparison | Configuration Change | Drift from Actual Infrastructure |
|---|---|---|
| Origin | Someone edited HCL, variables, or modules | A user, console, API, or another system modified the resource outside Terraform |
| Desired configuration | Changed | Not necessarily changed |
| Actual infrastructure | May still be the same as last run | Differs from values Terraform recorded or the desired configuration |
| Indication in plan | Planned actions produced by the configuration diff | Section noting objects changed outside Terraform and actions needed to handle them |
| How to handle | Review the new intent and its impact | Determine whether the change was intentional, then decide whether to update HCL or restore infrastructure |

State is not a complete, always-up-to-date copy of the entire platform. It is management data Terraform uses to track objects within the configuration's scope. Refresh helps update attributes that the provider can read from the API.

## 2. What Is a Configuration Change?

A configuration change occurs when an operator edits the desired state in HCL or supplies different input values. For example, a server configuration using `t3.micro` is changed to `t3.small`:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}
```

If actual infrastructure still has instance type `t3.micro`, Terraform compares the new configuration against the refreshed state and proposes the action required to reach `t3.small`. Depending on the provider schema and specific attribute, the action may be an in-place update or a replacement.

Common sources of configuration changes:

- Editing values directly inside a resource or data source.
- Changing input variables or an environment's `.tfvars` file.
- Changing default values of variables or object attributes.
- Changing module versions, provider versions, or inputs passed from the root module.
- Adding, removing, or changing keys in `for_each`, or changing `count`.

A configuration change can cause multiple resources to change due to the dependency graph, even if only a single HCL file was edited. Therefore, review must track both direct resources and dependent components.

## 3. What Is Drift and Where Does It Come From?

Drift occurs when actual resources change outside the Terraform workflow, causing values read from the provider to no longer match stored state or desired configuration. For example, an engineer changes a tag, opens an extra firewall port, or resizes a server directly in the cloud console.

Common sources of drift:

- An operator modifies attributes in the cloud provider's management console.
- A script, another pipeline, or an automated system calls an API to modify a resource.
- An external service adjusts an attribute that Terraform also manages.
- An emergency change is made directly in production and has not yet been reflected back into HCL.
- A resource is deleted or modified outside Terraform.

Drift is only detected within the scope Terraform can read and manage. An external change on a resource not belonging to the current configuration's state does not automatically become drift for that resource. To manage an existing resource, it must be declared and imported using the appropriate workflow.

## 4. Terraform Refreshes Infrastructure During Plan

During a normal plan, Terraform refreshes information for managed resources before calculating actions. The provider queries the API to read current attributes, then Terraform compares the new observation with the configuration and state.

Basic command:

```bash
terraform plan
```

If Terraform detects that a resource changed outside Terraform, the plan output may include a notice similar to:

```text
Note: Objects have changed outside of Terraform

Terraform detected the following changes made outside of Terraform
since the last "terraform apply" which may have affected this plan:
  # aws_instance.app has changed
  ~ resource "aws_instance" "app" {
      ~ instance_type = "t3.micro" -> "t3.small"
    }
```

This is an abbreviated illustrative example. Formatting and displayed attributes depend on the Terraform and provider versions. This section shows that Terraform observed external changes since the last apply; the subsequent section of the plan shows the actions Terraform proposes to handle that state according to the current configuration.

A regular `terraform plan` command does not deploy infrastructure changes. Refresh serves planning; state is durably updated when an appropriate apply operation completes. Therefore, do not confuse Terraform detecting drift in a plan with drift having been automatically fixed.

## 5. Reading a Plan with Both Configuration Changes and Drift

A plan can contain both types of changes at the same time. Example:

1. An operator edits HCL to change `instance_type` from `t3.micro` to `t3.small`.
2. Someone else edits the `Owner` tag directly in the console.
3. When plan runs, Terraform refreshes and detects both the current instance type and the current tag.
4. Plan computes the action needed to bring the resource to the new configuration.

In this case, changing the instance type originates from the configuration, while the tag edited in the console is drift. The final action in the plan may combine both differences into a single update or replacement depending on the provider schema.

To read the plan accurately, separate three questions:

- **What changed outside Terraform?** Read the `Objects have changed outside of Terraform` section.
- **What state does the new configuration want?** Check the diff of HCL, variables, and modules.
- **What will Terraform do?** Read the planned action section for each resource and attribute.

Not every `~` symbol represents drift. An attribute may change due to new configuration, drift, or both. Compare the cause and before/after values rather than guessing solely from the action symbol.

## 6. Example: Tag Modified Outside the Console

Suppose HCL specifies:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Environment = "production"
    Owner       = "platform-team"
  }
}
```

An operator changes the `Owner` tag in the console to `temporary-admin` without editing HCL. When running `terraform plan`, Terraform reads the actual value and sees that the tag differs from the desired configuration. If the provider manages this tag, the plan will typically propose changing `Owner` back to `platform-team`.

There are two ways to handle this depending on intent:

- If the console change was out-of-band or only a temporary workaround, verify the reason and let Terraform restore the value defined in HCL.
- If the console change is a newly approved decision, update HCL to `Owner = "temporary-admin"` or the new standard value, then generate a plan to confirm no unintended actions remain.

Do not apply immediately just because the plan has few changes. A tag may be used by billing systems, access controls, or operational workflows; determine the impact of the out-of-band change before choosing how to handle it.

## 7. When Resources Are Modified or Deleted Outside Terraform

If a configured attribute is modified externally, Terraform may propose updating the value back to match HCL. If a resource is deleted directly on the platform, the provider may report that the object was not found during refresh. Terraform may treat that resource as no longer existing in state and propose recreating it because the configuration still requires it.

Example scenarios:

| Operation Outside Terraform | How the Plan May Reflect It |
|---|---|
| Changing an updatable attribute | Proposes an update to restore configuration, or keeps the new value if HCL was updated |
| Changing an attribute that forces replacement | Proposes replacement or corresponding action per provider schema |
| Deleting a managed resource | May propose recreating the resource per configuration |
| Deleting a resource and simultaneously removing its block from HCL | May propose forgetting the missing object from state without recreating it |
| Changing a computed/read-only attribute | The provider may update the read value; users cannot assign that attribute directly |

Do not assume every provider detects every change identically. Refresh capability depends on APIs, read permissions, schemas, and provider implementation. If a provider cannot read an attribute or the API does not return it, Terraform cannot use refresh to fully detect that change.

## 8. Choosing How to Handle Drift

When drift is detected, first determine whether the out-of-band change was intentional, approved, and should be retained.

### Restore Infrastructure to Match HCL

If drift is unauthorized and HCL remains the source of desired state, review the plan so Terraform brings infrastructure back to the declared configuration. For example, a tag edited in the console will be reverted to match HCL when the reviewed plan is applied.

### Accept the Change and Update HCL

If drift reflects a new decision that should be kept, update HCL or input variables to describe the new desired state. Then run plan to verify Terraform does not propose reverting that change. This keeps configuration in version control as the source of truth for future deployments.

### Update Only State to Match Actual State

If the goal is to record the current state into state without altering infrastructure, use refresh-only mode:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

The plan command previews the state updates based on information read from the provider. The refresh-only apply records observed values into state without attempting to bring infrastructure to match HCL. After this step, if HCL still describes old values, a subsequent normal plan may continue proposing infrastructure changes to match HCL.

Therefore, refresh-only is suitable when synchronizing state with reality, but it does not replace deciding on and updating the desired configuration. If an out-of-band change is accepted long-term, update HCL after verification.

## 9. Distinguishing Refresh-Only from Normal Plan

| Command | Purpose | Does It Change Infrastructure? |
|---|---|---|
| `terraform plan` | Refresh, compare configuration against actual state, and plan actions | No, planning only |
| `terraform apply` | Execute plan to bring infrastructure to configuration | Potentially yes |
| `terraform plan -refresh-only` | Plan state updates based on data read by the provider | No |
| `terraform apply -refresh-only` | Record observed changes into state | No, updates state only |
| `terraform plan -refresh=false` | Skip the refresh step during planning | No, but may miss drift |

`-refresh=false` is generally unsuitable for production review because the plan may rely on stale state and fail to reflect out-of-band changes. Use it only in special situations when you understand the limitations and have another way to verify state. Do not use it to hide drift or make a plan appear to have fewer changes.

The older `terraform refresh` command has been replaced in modern workflows by `terraform apply -refresh-only`, which lets you review a refresh-only plan before writing state. Prefer workflows with planning and review rather than updating state without an inspection step.

## 10. Role and Limitations of `ignore_changes`

The `ignore_changes` lifecycle rule tells Terraform to ignore changes to specified attributes when planning updates after a resource is created:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = "production"
  }

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

This example illustrates allowing another system to update the `LastPatchedBy` tag. Terraform still manages other attributes, while changes to the specified attribute will not generate configuration-based update actions in future updates. Attribute path syntax must match the schema and Terraform version in use.

`ignore_changes` is not a general solution for handling all drift. If too many attributes are ignored, Terraform can no longer detect changes that need control. Use it only when there is a clear ownership boundary between Terraform and another system, document the reason, and review the scope of ignored attributes.

`ignore_changes` also does not mean Terraform stops refreshing or storing actual values. It adjusts how Terraform plans updates for the specified attributes. Distinguish between reading state, storing state, and deciding whether to propose changes.

## 11. Drift and Resources Not Managed by Terraform

A resource that exists in the cloud but is not in the configuration's state is not automatically recognized by Terraform as drift of another resource. Terraform does not scan an entire account to automatically claim ownership of every resource.

If you want to manage an existing resource, declare an appropriate resource block and import the object into state via a supported workflow:

```bash
terraform import aws_s3_bucket.assets example-existing-bucket
```

The import command binds the existing object to the resource address in state. Afterward, complete the HCL to accurately describe the desired state and run plan to detect any remaining differences. Import does not automatically generate completely accurate configuration for every resource and does not replace review.

Do not import a resource that is already managed by another state without a plan to transfer ownership. Two configurations managing the same object can cause conflicts, overwrite operations, and make the source of truth unclear.

## 12. Assessing Drift in Team and CI/CD Environments

In multi-person environments, drift often appears during emergency operations or when another system modifies resources concurrently. Processes should record who made the change, why, when, and the scope of change; then bring the result into HCL or revert it per an approved decision.

A review workflow might include:

1. Run plan in the correct workspace, backend, and environment account.
2. Read the notice section for changes outside Terraform.
3. Compare against the pull request's HCL diff and input variables.
4. Determine whether the drift was approved or an out-of-process change.
5. Choose to restore, update HCL, or run refresh-only based on the goal.
6. Generate a new plan if configuration or state changed and re-review all actions.
7. Apply the approved plan using an identity with the minimum required permissions.

Direct manual changes in production should be restricted, though a break-glass process may still be needed for incidents. After emergency actions, document the change and synchronize HCL/state in a controlled manner so the next deployment does not accidentally revert a necessary operational decision.

Plan files and state can contain sensitive information. When storing them as CI/CD artifacts, restrict read permissions, limit retention, and avoid printing sensitive content to public logs.

## 13. Signs to Watch for During Review

| Sign in Plan | Review Question |
|---|---|
| `Objects have changed outside of Terraform` section present | Who or what system changed the resource? Is there a ticket or approval? |
| Resource shows diff even though HCL did not change | Is there drift, a provider change, computed values, or a refresh difference? |
| Plan wants to revert a tag, rule, or network setting | Was the out-of-band change intentional or a convention violation? |
| Resource proposed for recreation after deletion in console | Should the resource be restored or should we stop managing it? |
| Multiple data sources or attributes become unknown | Did a dependency change, delaying reads? |
| Plan does not show a change the team knows happened | Was `-refresh=false` or `ignore_changes` used, or is the provider unable to read that attribute? |

If a plan differs from expectations, do not apply just to "see what happens." Check the workspace, backend, credentials, provider version, state, and refresh section before deciding.

## 14. Workflow for Handling a Plan with Drift

For example, HCL manages a security group with only an HTTPS port:

```hcl
resource "aws_security_group" "web" {
  name        = "web-access"
  description = "HTTPS access for web service"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

An operator adds an SSH rule from the console to troubleshoot an incident. When plan runs, Terraform refreshes and detects the out-of-configuration rule. The reviewer needs to determine:

1. Was the SSH rule approved and is it still needed?
2. Is the source CIDR appropriately scoped and time-bound?
3. If unauthorized, can Terraform remove the rule in the plan after confirming no users still depend on it?
4. If it must be kept, should the rule be added to HCL with validation and security review?
5. Is another system responsible for managing that rule; if so, are ownership boundaries and `ignore_changes` clearly designed?

After deciding, update HCL or confirm the restoration plan, run a new plan, and review all changes. Only apply once responsible parties understand the impact on current connectivity and have a mitigation plan if access is disrupted.

## 15. Best Practices for Distinguishing Configuration and Drift

Treat a plan as evidence of three states: configuration, state, and actual infrastructure. Clearly separate new intent in HCL from out-of-band changes detected during refresh. When drift appears, verify its origin and decide whether to keep or revert it before applying. If accepting a change long-term, update HCL so configuration reflects that decision; if only synchronizing observations into state, use refresh-only after review.

Do not skip refresh to hide differences, do not overuse `ignore_changes`, and do not let multiple states manage the same resource. Combining version control, controlled apply permissions, reviewed plans, and an emergency change logging process helps teams distinguish desired changes from drift, reduce accidental reversions, and keep infrastructure consistent across deployments.
