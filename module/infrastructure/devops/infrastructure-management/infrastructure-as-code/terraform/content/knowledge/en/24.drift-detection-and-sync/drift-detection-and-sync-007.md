# Distinguishing ignore_changes from Drift Detection Mechanisms

`ignore_changes` and drift detection solve two different problems in Terraform. `ignore_changes` is a resource-level rule telling Terraform to ignore certain attribute differences when planning updates. Drift detection is the process of comparing configuration and state against the actual state read by the provider on the platform.

When an external system is designated to manage an attribute, `ignore_changes` can prevent Terraform from continuously overwriting that value. However, it is not a drift detection tool, does not prevent provider refresh, and does not create an inventory mechanism for the whole infrastructure. To manage changes outside Terraform, teams must define attribute owners, choose the right plan modes, and maintain a workflow for handling discrepancies.

## 1. Learning objectives

After this lesson, learners can:

- Explain what drift is and why Terraform needs to refresh state from providers.
- Accurately describe how `lifecycle.ignore_changes` affects the planning process.
- Distinguish ignoring attribute changes from detecting and synchronizing drift.
- Use `terraform plan`, `terraform plan -refresh-only`, and `terraform apply -refresh-only` for their intended purposes.
- Recognize limitations of drift detection for resources not yet in state.
- Choose appropriate attributes to ignore when an external system is granted management authority.
- Distinguish drift to accept, drift to restore, and drift to investigate.
- Design a periodic CI workflow to detect drift and notify safely.
- Avoid using `ignore_changes` to mask configuration errors or replace security controls.

## 2. What is drift in Terraform?

### 2.1. Three sources of information Terraform compares

When planning, Terraform combines:

1. **Configuration:** desired state declared in `.tf` files and input variables.
2. **State:** the most recent bindings and attributes Terraform recorded for resource instances.
3. **Remote object:** actual state read by the provider from cloud APIs or the target service.

Drift occurs when actual state differs from what Terraform expects based on configuration and state, typically due to changes outside a Terraform apply.

For example, HCL declares a security group allowing only HTTPS, yet a user adds a rule opening SSH directly in the cloud console. When the provider refreshes, Terraform can detect that the actual rule differs from configuration and plan to remove the unexpected rule.

### 2.2. Where can drift come from?

- Operators modifying resources directly in the cloud console or CLI.
- Another pipeline or IaC tool altering the same object.
- An autoscaling controller adjusting capacity based on load.
- A Kubernetes operator or automation system updating specific attributes.
- A platform service normalizing or altering attributes via API.
- Emergency changes executed outside the Terraform workflow.

Not every change outside Terraform is wrong. Some changes are intentionally delegated to another controller or team; others are unintended modifications needing investigation and restoration.

### 2.3. Within what scope does Terraform detect drift?

Terraform primarily refreshes resource instances already recorded in the current state and readable through providers. It does not automatically scan the entire cloud account to find every unmanaged resource.

A resource created manually without being imported into state will not automatically appear in a root module's plan just because it exists in the cloud. To discover resources outside state, you need inventory, cloud asset discovery, policy scanners, or separate import/adoption workflows.

Detection capability also depends on whether the provider reads the attribute, granted API permissions, resource schema, and how the service returns data.

## 3. What is `lifecycle.ignore_changes`?

### 3.1. Rule to ignore specific attributes on update

`ignore_changes` is a lifecycle meta-argument declared inside a resource block. It instructs Terraform to ignore changes in specified attributes when planning updates to the resource.

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name          = "orders-api"
    Owner         = "platform-team"
    LastScannedAt = "not-scanned"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"],
    ]
  }
}
```

This example allows a security scanner to update the `LastScannedAt` tag without Terraform trying to write back the old value on subsequent updates. Other attributes such as `instance_type` or the `Owner` tag remain managed by Terraform as usual.

### 3.2. Ignoring does not mean the attribute is unused on creation

Values in the configuration are still used when Terraform creates the resource initially. `ignore_changes` primarily alters how Terraform handles differences during subsequent updates.

For example, if `desired_capacity` is declared as `2` and the resource is newly created, Terraform uses that value. After the autoscaling controller increases capacity to `5`, `ignore_changes = [desired_capacity]` can prevent Terraform from lowering it back to `2` in an update plan.

### 3.3. Ignoring does not disable refresh

`ignore_changes` does not tell the provider to stop reading the resource and does not turn off refresh. Terraform still needs to read remote status to work with state and other attributes.

The difference lies in diff handling: for an ignored attribute, Terraform does not propose adjusting it back to the configuration value in the normal way. Thus, a normal plan may not show an action modifying that attribute even though the remote value differs from HCL.

When auditing the actual value of an ignored attribute, do not conclude "no drift" from a normal plan alone. Inspect a refresh-only plan, state after refresh, provider/API data, and appropriate audit logs.

### 3.4. Ignoring does not change infrastructure ownership

`ignore_changes` does not grant permissions to an external controller, does not verify the actor's identity, and does not record why changes occurred. Teams must explicitly define which system is allowed to update that attribute and who is accountable for oversight.

Without a defined external owner, ignoring an attribute can allow bad changes to persist longer without alerts.

## 4. `ignore_changes` syntax

### 4.1. Ignoring a single attribute

```hcl
lifecycle {
  ignore_changes = [desired_capacity]
}
```

Appropriate when a controller is assigned to manage capacity while Terraform continues managing the resource's other attributes.

### 4.2. Ignoring part of a map attribute

```hcl
lifecycle {
  ignore_changes = [
    tags["LastScannedAt"],
    tags["ExternalTicket"],
  ]
}
```

Key-level declarations narrow the ignore scope. Syntax and per-element update capabilities depend on the resource/provider's attribute structure; confirm valid attribute paths in the schema.

### 4.3. Ignoring an entire attribute

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

This declaration is broader than ignoring a single key: all changes in the `tags` map are ignored during update planning. If Terraform still needs to manage other tags, use specific paths to avoid unintended omissions.

### 4.4. `ignore_changes = all`

```hcl
lifecycle {
  ignore_changes = all
}
```

`all` tells Terraform to ignore all attribute changes when updating the resource. Terraform can still create or destroy the resource per configuration and state, but will not propose attribute updates on that resource.

This is a very broad choice and typically weakens the purpose of managing configuration with Terraform. Use it only with special justification, a clear external owner, and dedicated oversight controls.

### 4.5. Ignore applies only within a resource's lifecycle

`ignore_changes` is a lifecycle meta-argument on managed resources. It is not a global flag, does not apply directly to data sources, and does not replace validation, policies, or IAM permissions.

## 5. Example: autoscaling controller managing desired capacity

### 5.1. Problem without ignoring

Suppose Terraform creates an Auto Scaling Group with an initial capacity of `2`. An autoscaling policy raises instance count to `5` under high load. If HCL still declares `desired_capacity = 2` and Terraform continues managing that attribute, a normal plan may propose reducing capacity back to `2`.

This creates contention between Terraform and the autoscaling controller: one adjusts based on static configuration, the other based on real load.

### 5.2. Delegating ownership of one attribute to a controller

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

In this model:

- Terraform manages the group name, min/max size, subnets, and other attributes.
- The autoscaling controller is granted authority to adjust `desired_capacity`.
- The value `2` is still used when initially creating the resource.
- After the controller changes capacity, Terraform does not force it back to `2` in normal update plans.

Before adopting this, confirm the controller genuinely manages capacity and its policy cannot exceed safe bounds. If the team wants Terraform to regain control of capacity, remove the ignore in a planned change and review the plan before applying.

## 6. Example: controller updating specific tags

### 6.1. Ignore only tags assigned to external systems

```hcl
variable "application_name" {
  type = string
}

variable "owner" {
  type = string
}

variable "ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name          = var.application_name
    Owner         = var.owner
    LastScannedAt = "not-scanned"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"],
    ]
  }
}
```

The scanning system can update `LastScannedAt`; Terraform continues managing `Name` and `Owner`. Using `ignore_changes = [tags]` would make Terraform ignore changes across the entire map, including tags the team wants to manage.

### 6.2. Defining ownership per key

For shared tags, establish a table showing who manages each key:

| Tag key | Owner | Handling in Terraform |
|---|---|---|
| `Name` | Platform team | Managed by Terraform |
| `Owner` | Platform team | Managed by Terraform |
| `CostCenter` | Finance/platform | Managed by Terraform per approved input |
| `LastScannedAt` | Security scanner | Can ignore this key |
| `PatchWindow` | Operations controller | Ignore only if controller has explicit authority |

Do not ignore a key merely because it changes frequently. First verify whether the source of change is legitimate and has an audit trail.

## 7. Drift detection mechanisms using Terraform plan

### 7.1. Normal plan refreshes state by default

```bash
terraform plan
```

A normal plan refreshes managed resources by default before comparing against configuration. Terraform uses provider-read data to calculate actions needed to bring the system to the desired state.

If drift occurs on an attribute managed by Terraform, the plan can show an update or replacement. For instance, a security group rule widened outside Terraform can be proposed by the plan to be narrowed back per HCL.

### 7.2. Normal plan with a saved plan

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Saved plans let reviewers examine the exact plan before applying. Plan files can contain sensitive data; store them in artifacts with restricted access and retention limits, and never commit them to Git or attach them publicly.

### 7.3. `-refresh=false` is unsuitable for drift detection

```bash
terraform plan -refresh=false
```

This option skips the refresh step from the provider. The plan relies on existing state and may miss changes made outside Terraform since the last state update.

Do not use `-refresh=false` in scheduled drift detection jobs. It can be useful in certain diagnostic scenarios or intentional API query reductions, but results do not represent the latest remote state.

## 8. Refresh-only mode to inspect remote changes

### 8.1. Creating a refresh-only plan

```bash
terraform plan -refresh-only
```

Refresh-only mode focuses on updating state to match the actual state read by the provider. The plan describes proposed state updates and does not propose modifying remote resources to match HCL.

This mode is useful when teams want to inspect drift that occurred and decide whether to accept the new remote state as the state baseline.

### 8.2. Refresh-only plan does not modify cloud resources

`terraform plan -refresh-only` only creates a plan. It neither alters infrastructure nor writes new state to the backend.

Read the plan before approving. A remote change could be a valid hotfix, or it could be broadened access permissions or removed protective settings.

### 8.3. Applying refresh-only to update state

```bash
terraform apply -refresh-only
```

Once approved, this command records the refreshed remote status into state without modifying platform resources. It updates the baseline Terraform will use for subsequent plans.

Do not use refresh-only apply just to make diffs vanish. First classify the drift and decide whether to accept the out-of-band change.

### 8.4. After refreshing state

```bash
terraform state show aws_instance.application
terraform plan
```

`state show` inspects the recorded attributes. A subsequent normal plan shows whether the current configuration still differs from state/remote on points Terraform manages.

If HCL configuration still declares a value different from remote, a normal plan may propose bringing the resource back to HCL. If the attribute is ignored, a normal plan may continue skipping that diff per the lifecycle rule.

### 8.5. Distinguishing refresh-only from normal apply

| Command | Purpose | Modifies remote resources? | Writes state on apply? |
|---|---|---|---|
| `terraform plan` | Compute changes to match HCL | No during plan step | No |
| `terraform apply` | Execute plan changing infrastructure | Potentially | Yes |
| `terraform plan -refresh-only` | View remote changes that would update state | No | No, plan only |
| `terraform apply -refresh-only` | Accept refresh and update state | No | Yes |

## 9. Relationship between ignore_changes and drift detection

### 9.1. Two mechanisms addressing two different goals

| Mechanism | Goal | Primary outcome |
|---|---|---|
| `ignore_changes` | Prevent Terraform from overwriting attributes delegated to another owner | Ignores specific diffs when planning updates |
| Normal `terraform plan` | Compute actions to bring resources to configuration | Can propose fixing drift on Terraform-managed attributes |
| `terraform plan -refresh-only` | Observe remote changes and impact on state | Proposes updating state to match remote |
| Cloud audit/inventory | Track activities and resources across the platform | Can detect changes or resources outside Terraform |

`ignore_changes` does not replace drift detection. Nor does drift detection automatically decide which attributes should be owned by Terraform versus another controller.

### 9.2. Ignored attributes may not appear as updates in a normal plan

Suppose `desired_capacity` is ignored and the controller raises it from `2` to `5`. A normal plan may not propose lowering capacity back to `2`, because Terraform is configured to ignore that attribute.

This is the requested behavior, not proof that the remote value is still `2`. When auditing actual capacity, inspect provider/API info, refresh-only plan/state, and autoscaling controller metrics.

### 9.3. Do not use refresh-only as a mechanism to auto-accept all drift

A refresh-only apply updates the state baseline to match remote. If a change outside Terraform is unauthorized or misconfigured, accepting it into state can stop Terraform from proposing restoration to the old value in some cases.

Before applying refresh-only, determine who made the change, whether it is approved, which attributes are affected, and whether HCL needs updating.

### 9.4. Ignoring does not remove audit responsibility

When using ignore, teams still need to know which attributes the controller modified, when, and whether values stayed within permitted bounds. Use audit logs, metrics, policy engines, or inventory reports to observe values that normal plans omit from updates.

## 10. Drift classification and handling workflow

### 10.1. Classifying by ownership

| Drift type | Example | Handling direction |
|---|---|---|
| Valid change managed by external owner | Autoscaler increases desired capacity | Confirm owner, keep narrow ignore, and audit values |
| Valid change for Terraform to adopt | Operations changed approved retention | Update HCL/inputs, review plan, and deploy per process |
| Unintended change | Security group opened port violating policy | Investigate, fix HCL if needed, and apply to restore |
| Unattributed change | Tag or IAM policy changed without a ticket | Leave current state, check audit logs and owner before syncing |
| Resource absent from state | A VM was created manually | Assess inventory, import, or decommission based on ownership |

### 10.2. When Terraform configuration remains the standard

When remote values change unexpectedly, a normal plan typically proposes returning the resource to HCL configuration. Review actions, assess impact, and apply per approval.

Do not run automatic applies for every drift if changes could delete data, alter network routes, expand IAM, or cause downtime.

### 10.3. When the external change is legitimate

If the team decides to keep the new remote value, update HCL to reflect it and review the plan. When the goal is recording new remote state without modifying resources yet, refresh-only plan/apply can be part of the drift adoption workflow.

Do not use `ignore_changes` as a shortcut to accept a change with an unclear owner. If Terraform remains the owner of the attribute, updating configuration preserves a clearer source of truth.

### 10.4. When an external controller is granted authority

Declare ignore on the exact attributes managed by the controller, and document the controller name and responsibilities in the README/runbook. Keep Terraform managing the remaining attributes.

Monitor the controller via metrics, events, or audit logs. When the controller is retired or ownership shifts, review and remove the ignore via a pull request with plan review.

### 10.5. When the change is a security incident

Drift involving IAM, network exposure, encryption, public access, or logging can signal an incident. Follow incident response procedures and collect audit evidence before altering the resource again.

Do not apply refresh-only or add ignore just to clean up the plan before determining the cause.

## 11. Designing ignore_changes responsibly

### 11.1. Document owner and rationale

Every ignore rule should be able to answer:

- Which system or team is allowed to modify the attribute?
- Why should Terraform not overwrite that value?
- What limits and audit logs does the controller have?
- Which team is accountable for inspecting actual values?
- When should the ignore be removed and ownership returned to Terraform?

You can add comments directly in HCL:

```hcl
lifecycle {
  # Capacity is adjusted by Application Auto Scaling based on metrics.
  # Terraform still manages min_size and max_size.
  ignore_changes = [desired_capacity]
}
```

### 11.2. Keep ignore scope minimal

Prefer ignoring a single attribute or a specific key instead of an entire map or `all`. The broader the scope, the more changes can be hidden from normal plans.

For example, if a security scanner only edits `LastScannedAt`, do not ignore all of `tags`. If an autoscaler only changes `desired_capacity`, keep Terraform managing `min_size`/`max_size` and other attributes.

### 11.3. Do not ignore critical attributes just to avoid diffs

Do not add ignore to attributes such as IAM policies, security group ingress, encryption, public access, backup retention, or deletion protection simply because they frequently generate plan diffs.

For critical attributes, determine the drift cause and owner. Ignoring them can prevent unauthorized changes or security degradations from being fixed in a normal plan.

### 11.4. Do not treat ignore as a synchronization mechanism

`ignore_changes` does not push Terraform values to the controller nor sync controller state back to Terraform. It only alters how Terraform handles the specified diffs.

If two systems both write to an attribute without clear ownership, there is a risk of mutual overwriting or unpredictable state.

## 12. Periodic drift detection in CI

### 12.1. Scheduled normal plan

A periodic job can run a normal plan to detect changes Terraform needs to fix per HCL:

```bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode
```

With `-detailed-exitcode`, typical outcomes are:

| Exit code | Meaning |
|---|---|
| `0` | Plan succeeded with no proposed changes |
| `1` | Error while generating plan |
| `2` | Plan succeeded with proposed changes |

Exit code `2` must be handled according to pipeline policy, not necessarily as a technical job failure. CI can notify owners and store plan artifacts securely.

### 12.2. Scheduled refresh-only plan

To audit remote changes read by the provider and expected impact on state, you can run:

```bash
terraform init -lockfile=readonly
terraform plan -refresh-only -detailed-exitcode
```

This job only creates a plan. Do not auto-apply refresh-only or normal plans unless the organization has an explicit approval workflow for each type of drift.

### 12.3. CI permissions

Drift detection jobs need permission to read state and read resources from providers. Do not grant cloud API write permissions if the job only generates plans and never applies.

The backend may need permissions to acquire/release locks or read metadata per its mechanism. Grant least-privilege permissions per root module/workspace and avoid using one all-powerful credential across environments.

### 12.4. Protecting plans and logs

Plan files, `terraform show -json`, and state outputs can contain sensitive values. CI must:

- Restrict who can download artifacts.
- Limit retention periods.
- Avoid printing secrets or full state to logs.
- Never commit plans/state to repositories.
- Tag artifacts with commit, root module, backend/workspace, and creation timestamp.
- Generate a fresh plan if state or configuration changes before apply.

### 12.5. Do not auto-fix all drift

Drift detection and remediation are two separate steps. A job can detect a non-empty plan and then open a ticket or alert owners. Accountable reviewers must classify it before deciding to edit HCL, apply, apply refresh-only, or investigate an incident.

## 13. Common limitations and pitfalls

| Misconception or mistake | Consequence | Remedy |
|---|---|---|
| Thinking ignore_changes detects drift | Normal plan may skip updates on ignored attributes | Use refresh-only and audit/provider sources to inspect |
| Thinking ignore_changes prevents provider refresh | Overlooks ability to observe remote state | Distinguish refresh from diff handling |
| Using `ignore_changes = all` for convenience | Terraform stops proposing resource attribute updates | Use only with a specialized ownership model and dedicated guardrails |
| Ignoring all tags | Skips tags Terraform needs to manage | Ignore individual keys delegated to controllers |
| Using `-refresh=false` in drift jobs | Fails to read fresh remote changes | Keep default refresh enabled or use refresh-only |
| Applying refresh-only without review | Accepts unintended changes into state | Classify owner and impact before updating state |
| Thinking plan scans the entire cloud account | Misses resources not yet in state | Combine inventory/discovery with import workflows |
| Ignoring uninvestigated IAM or network diffs | May conceal unauthorized changes | Investigate audit logs and policies before deciding |
| Relying on `sensitive` to protect state | Values can still reside in state/plans | Protect backends, artifacts, and access permissions |
| Treating exit code 2 as a plan error | CI misfires errors or ignores drift | Handle `-detailed-exitcode` per exit code |

## 14. Operational workflow for detecting and handling drift

1. Identify the exact root module, backend, and workspace.
2. Verify provider identity and resource read permissions.
3. Run a normal plan to see changes Terraform wants to make per HCL.
4. Run a refresh-only plan when needing to view remote status and proposed state updates.
5. Cross-check resource address, attributes, remote ID, and change source.
6. Determine the owner of each attribute: Terraform, controller, or operations team.
7. Classify drift as valid, requiring adoption, requiring reversion, unclear source, or security incident.
8. Select remediation: update HCL, apply plan, refresh-only apply, narrowly scoped ignore, or import/ownership workflow.
9. Review a fresh plan and verify impact before writing state or modifying infrastructure.
10. Update ownership docs, audit trails, and CI alerts to prevent recurrence.

## 15. Combined example: controller-managed attribute and other drift

Suppose an Auto Scaling Group has `desired_capacity` managed by an autoscaler, while `min_size`/`max_size` are managed by Terraform:

```hcl
variable "private_subnet_ids" {
  type = set(string)
}

resource "aws_autoscaling_group" "application" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

The autoscaler raises `desired_capacity` to `5`. This is a change delegated to the controller; a normal plan should not drop capacity back to `2` just because HCL holds the initial value. The team still needs to monitor actual capacity via metrics and refresh/audit.

Meanwhile, a user edits `max_size` from `10` to `50` directly in the cloud. Because `max_size` is not ignored, a normal plan can propose bringing it back to `10`. The team must investigate that change and decide whether to restore or update HCL if approved.

This example shows that a single resource can have attributes delegated to a controller alongside attributes still owned by Terraform. Ignore rules must accurately reflect that boundary.

## 16. Checklist for reviewing ignore_changes and drift process

- [ ] Identified which attributes may change outside Terraform.
- [ ] Assigned a specific owner for every ignored attribute.
- [ ] Rationale for ignoring is documented in HCL or module documentation.
- [ ] Ignore covers only necessary attributes/keys.
- [ ] `all` is not used without special justification and guardrails.
- [ ] Critical security attributes remain controlled by Terraform or policy owners.
- [ ] Team understands ignore does not disable refresh and is not a drift detector.
- [ ] Drift jobs use refresh, not `-refresh=false`.
- [ ] Refresh-only plans are reviewed before applying.
- [ ] CI handles exit codes 0, 1, and 2 properly.
- [ ] Plan/state artifacts and logs are protected.
- [ ] Drift is classified by owner before remediation.
- [ ] Resources outside state are detected via appropriate inventory/discovery.
- [ ] Audit logs or metrics exist for external controllers.
- [ ] A plan exists to remove ignore if ownership returns to Terraform.

## 17. Self-assessment questions

1. What is drift, and which sources of information does Terraform compare?
2. At which stage of the planning process does `ignore_changes` take effect?
3. Why are values listed in `ignore_changes` still used when creating a resource initially?
4. How does ignoring a map key differ from ignoring the entire map?
5. Does `ignore_changes = all` prevent Terraform from creating or destroying a resource?
6. Why is `ignore_changes` not a drift detection mechanism?
7. How do a normal plan and a refresh-only plan differ?
8. Does `terraform apply -refresh-only` modify state or remote resources?
9. Why is `-refresh=false` unsuitable for periodic drift detection?
10. Does Terraform automatically detect resources not yet imported into state?
11. When should you accept drift, update HCL, restore configuration, or use ignore?
12. Why should CI drift detection not auto-apply every change?

Learners are ready to manage drift when they can distinguish Terraform-owned attributes from controller-delegated attributes, use normal/refresh-only plans properly, and handle each discrepancy based on owner, risk level, and operational evidence.
