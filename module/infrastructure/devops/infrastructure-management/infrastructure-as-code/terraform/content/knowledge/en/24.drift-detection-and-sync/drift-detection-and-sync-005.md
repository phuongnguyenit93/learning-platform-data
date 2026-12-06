# Deciding Whether to Restore Configuration or Accept External Changes

## Objectives

Infrastructure managed by Terraform can still change outside the `terraform apply` workflow: engineers make edits directly in the cloud console, another pipeline calls APIs, an autoscaler changes instance counts, or a controller updates an attribute it owns. These changes can create drift—where the actual state of resources differs from the desired Terraform configuration.

When drift is detected, you should neither automatically restore every value nor blindly accept every change. Some changes are out-of-process edits that must be reverted; others are valid operational decisions that should be codified back into HCL; and some attributes are managed by another system whose boundaries Terraform must respect. This lesson guides you through collecting evidence, classifying changes, and choosing the right synchronization approach.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches practical infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locks, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. Within the `Drift and Synchronization` chapter, the focus is deciding whether to restore configuration or accept external changes based on ownership, operational intent, risk, and evidence.

Upon completion, you can:

- Distinguish desired configuration, recorded state, and actual platform status.
- Identify drift via normal plans and refresh-only plans.
- Distinguish state synchronization from updating HCL configuration.
- Decide when to restore resources to configuration and when to adopt valid changes.
- Handle attributes managed by autoscalers or external controllers.
- Use `ignore_changes` with narrow scope and clear ownership.
- Design a drift review workflow with evidence, approvals, and audit trails.
- Verify after synchronization to avoid recurring drift or unintended destructive changes.

## Three states to distinguish

To make the right decision, distinguish three sources of truth:

| Component | Meaning | Example |
|---|---|---|
| HCL configuration | Desired state declared by the team | `instance_type = "t3.small"` |
| Terraform state | Information Terraform stored about resources and the last refresh | State records the current ID and attributes of the instance |
| Remote reality | Actual resource state read by the provider from the API | Instance was manually changed to `t3.large` |

Drift occurs when remote reality changes outside existing configuration and state. Terraform typically refreshes provider information before planning, then compares the read state against HCL. Thus, state may not reflect a change immediately after it occurs; a refresh/plan lets Terraform re-read details from the provider.

Example:

```hcl
resource "aws_instance" "api" {
  ami           = var.api_ami_id
  instance_type = "t3.small"
}
```

If an engineer changes the instance type in the AWS Console to `t3.large`, HCL still declares `t3.small`, state may still hold the old value until the next refresh, while remote reality is already `t3.large`. A normal plan can detect the discrepancy and propose returning the instance to `t3.small`.

Key point: drift is a discrepancy to investigate; it does not on its own tell you whether the change is right or wrong. The decision depends on who owns the attribute, why the change happened, and which state should become the source of truth.

## Where does drift come from?

Common sources include:

- Operators making direct changes via the cloud console or CLI.
- Another script or pipeline calling APIs without updating Terraform source/state.
- Autoscalers adjusting `desired_capacity`, replicas, or worker counts.
- Kubernetes operators or controllers updating resource attributes.
- Cloud services automatically updating values re-read by the provider, such as metadata or operational status.
- A resource being deleted, altered, or replaced outside Terraform.
- Misused access permissions, emergency changes, or break-glass procedures.

Not every difference is drift that can be fixed by changing HCL. Some attributes are computed or platform-managed; some changes are the desired result of autoscaling; others are security incidents requiring immediate restoration.

Terraform only detects resources managed by configuration/state and attributes readable by the provider. Resources completely outside state do not automatically appear as drift in the root module. Separate inventory, policy, or cloud discovery tools are needed to detect unmanaged resources.

## Detecting drift with a normal plan

Normally, `terraform plan` refreshes resources in state before computing changes:

```shell
terraform plan
```

The plan can display a section for drift read by the provider from remote reality, followed by the actions Terraform proposes to bring infrastructure to the HCL configuration. For instance, if `instance_type` was changed outside Terraform, the plan can show the current attribute differing from configuration and propose an update or replacement depending on the schema/provider.

A normal plan is useful for answering two questions simultaneously:

1. In what ways do real resources differ from state/config?
2. If proceeding with current HCL, how will Terraform change the resources?

Do not apply immediately just because a plan shows drift. First determine whether the external change is legitimate, unauthorized, temporary, or owned by a controller.

### Saving a plan for review

You can create a saved plan for review:

```shell
terraform plan -out=drift-review.tfplan
terraform show drift-review.tfplan
```

A saved plan is tied to the state snapshot and configuration at creation time. Protect plan files as sensitive data because they may contain information from state and input variables. If state or configuration changes before apply, the plan may no longer be valid; create and review a new plan instead of forcing an old artifact.

## Detecting changes solely to sync state with refresh-only

Terraform offers refresh-only mode to view changes in remote reality and update state/outputs without having Terraform modify real resources to match HCL in that same plan.

Create a refresh-only plan:

```shell
terraform plan -refresh-only
```

To save the plan for review:

```shell
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

If you decide to accept the data read from remote reality into state, apply the exact reviewed refresh-only plan:

```shell
terraform apply refresh.tfplan
```

A refresh-only apply updates Terraform state and outputs according to provider-read information; it does not invoke update operations to bring the resource back to HCL. However, it also does not modify HCL. If HCL still declares the old value, the next normal plan may again propose changing the remote resource back to the old value.

Example: a real resource was changed from `t3.small` to `t3.large`. A refresh-only apply can update state to record `t3.large`; yet if HCL still sets `t3.small`, a subsequent normal plan will still propose reverting the resource to `t3.small`. To accept the change long term, update HCL or input variables to reflect the approved value.

### Refresh-only is not a decision to permanently accept drift

Refresh-only is an operation that synchronizes state with remote reality. It is useful for recording accepted changes, updating outputs, and separating the refresh step from modifying infrastructure. However, it does not determine ownership and does not replace updating the source of truth.

If you only run refresh-only and skip updating HCL, configuration and remote reality can remain out of sync. If the external change is invalid, do not run a refresh-only apply just to "make state fresher"; investigate and decide how to handle it first.

The legacy `terraform refresh` command has been deprecated. In modern workflows, use `terraform plan -refresh-only` to inspect diffs, review, and `terraform apply` the saved refresh-only plan when choosing to synchronize state.

## Deciding: restore, accept, or delegate management

After detecting drift, classify the change by ownership and intent:

| Scenario | Decision | Execution |
|---|---|---|
| Out-of-process, unapproved change | Restore configuration | Keep HCL as source of truth, review normal plan, and apply to revert |
| Approved emergency change to keep | Accept and codify into HCL | Update variables/resources/modules, review plan, then apply or refresh state per workflow |
| Attribute owned by another autoscaler/controller | Delegate management of that attribute to the controller | Establish a single writer, use narrow `ignore_changes`, or design appropriate resource boundaries |
| Time-bounded temporary change | Conditionally accept | Record owner, ticket, expiration, and rollback plan; do not leave drift indefinitely |
| Change weakening security or posing data risk | Restore or handle incident | Halt related deployments, assess impact, and execute remediation with emergency approval |
| Resource deleted accidentally | Restore or replace per plan | Verify backup/data protection, read plan, and decide between recreating or data recovery |

Do not decide solely based on whether a plan reports update or replace. Understand business, data, security, downtime, and attribute ownership impacts.

## Case 1: Restoring declared configuration

Choose this path when an external change is unapproved, violates policy, or introduces risk. For example, someone enables public access on a bucket that must remain private.

HCL:

```hcl
resource "aws_s3_bucket_public_access_block" "logs" {
  bucket = aws_s3_bucket.logs.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

If a manual edit disables one of these flags, a normal plan can propose restoring the configured values. Before applying:

1. Verify the right account, region, backend, and workspace.
2. Gather audit events to know who changed it and when.
3. Assess whether a security incident or service impact is underway.
4. Review the plan, especially related replace/destroy actions.
5. Apply following incident/change approval procedures.
6. Re-verify cloud configuration and run a fresh plan.

If the change is a legitimate emergency action, do not revert mechanically before coordinating with the incident owner. You may need to update HCL after the risk is addressed.

## Case 2: Accepting the change and updating HCL

Choose this path when the external change reflects an approved operational decision that needs to be maintained long term. For instance, the team increased an instance type to meet load and later decided to keep the new configuration.

Initially:

```hcl
variable "api_instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "api" {
  ami           = var.api_ami_id
  instance_type = var.api_instance_type
}
```

After the change is approved, update the input value or configuration value per environment conventions:

```hcl
variable "api_instance_type" {
  type    = string
  default = "t3.large"
}
```

If the value depends on the environment, place it in a `.tfvars` file or managed configuration system rather than unintentionally altering a shared default.

After updating HCL:

```shell
terraform plan
```

Ideally, the plan no longer proposes reverting the instance to the old value. If state was not yet refreshed, the normal plan will read actual state and compare it with the new HCL. If the plan still proposes changes, inspect other attributes, provider defaults, additional drift, and the actual inputs the pipeline is passing.

A refresh-only apply can be used beforehand to record remote state, though it is not mandatory if a normal plan already refreshes and HCL is updated properly. The goal is convergence between source code and remote reality, not running a refresh command out of habit.

## Case 3: Attributes managed by external systems

Some attributes change continuously under another controller. For example, an autoscaler adjusts `desired_capacity` of an Auto Scaling Group based on load. If Terraform constantly forces that attribute to a fixed value, the two systems will continually overwrite each other.

Example:

```hcl
resource "aws_autoscaling_group" "api" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Here, Terraform still manages min/max size and other attributes, while the autoscaler is delegated authority to change desired capacity after resource creation. `ignore_changes` limits Terraform from planning updates to the specified attribute; it does not make the entire resource unmanaged and does not block destroy operations.

Only use this pattern when you have identified which controller owns the attribute. If both Terraform and the autoscaler are treated as primary writers, the system becomes unpredictable and plans may fail to reflect operational intent.

### Using ignore_changes with narrow scope

Guidelines:

- Only list attributes genuinely owned by another system.
- Document the controller name, owner, and rationale in code or operational docs.
- Keep Terraform managing the remaining attributes.
- Periodically check actual values and controller policies.
- Do not use `ignore_changes = all` to mask drift or make plans look clean.
- When ownership changes, update the lifecycle rule and handoff procedures.

`ignore_changes` does not delete data from state. During refresh, Terraform can still record values read by the provider; the lifecycle rule alters how Terraform handles differences when planning updates.

## Case 4: Accepting temporary changes

During an incident or load test, a team may temporarily change configuration outside Terraform. If HCL cannot be updated immediately, record:

- The person or team approving the change.
- Ticket/incident and reason for the change.
- Affected resource address and attribute.
- Before/after values and timestamp of the change.
- Expiration time for accepting the drift.
- Accountable person to update HCL or revert.
- Tracking method so no pipeline accidentally overwrites it during the temporary window.

Do not let a "temporary" state become permanent. When the time expires, pick one of two paths: update HCL to adopt the decision or restore the value per approved configuration.

## Distinguishing drift from desired configuration changes

Not every change shown in a plan is drift. A plan may contain:

- Drift: remote resource changed outside Terraform.
- Configuration change: HCL or input variables were just edited.
- Replacement due to an immutable attribute changing.
- New resources or intentionally removed resources in source.
- Computed values changing as returned by provider/API.

Cross-check diffs against commits, variable values, audit logs, and state. If a plan was generated after a commit modifying `instance_type`, that change may be the new configuration rather than drift. If HCL did not change while remote reality did, that is a drift signal to investigate.

## Drift decision-making workflow

### Step 1: Confirm the exact scope

Check the root module, backend, state key, workspace, provider identity, account/project/subscription, and region. A plan run against the wrong state can yield false conclusions about drift or miss changes in the target environment.

```shell
terraform workspace show
terraform providers
```

Also cross-check backend configuration and provider identity. A workspace name or `environment` variable alone does not prove the provider is accessing the right account.

### Step 2: Generate a plan and record evidence

```shell
terraform plan -out=drift-review.tfplan
terraform show drift-review.tfplan
```

Record the resource address, drifted attribute, HCL value, state value, and provider-read value if shown in the plan. For critical attributes, verify directly via APIs/cloud console and audit logs.

### Step 3: Identify owner and cause

Ask who owns that resource and attribute. Check change requests, incidents, autoscaler policies, controllers, or other pipelines. Do not assume a change is unauthorized simply because it was not created by Terraform.

### Step 4: Choose an action

- Restore: keep HCL and apply a normal plan after review.
- Adopt long term: update HCL/variables and re-plan.
- Delegate to controller: use ownership boundaries and narrow `ignore_changes` where appropriate.
- Accept temporarily: document TTL, owner, and rollback plan.
- Severe incident: follow incident response, prioritizing data protection and security.

### Step 5: Sync state when needed

If you decide to accept the state read by the provider into state without wanting Terraform to modify the resource yet, generate a refresh-only plan, review, and apply it. Do not use refresh-only as a way to conceal drift before an ownership decision is made.

### Step 6: Verify convergence

After updating HCL or reverting, run a fresh normal plan. Confirm no unexpected changes remain and actual values align with the source of truth. If an external controller exists, verify Terraform does not contend with the controller over the delegated attribute.

### Step 7: Record audit and prevent recurrence

Record the decision, approver, plan artifact, state/workspace, HCL changes, and result. If drift resulted from overly broad permissions or another pipeline, adjust IAM, change management processes, or policy-as-code.

## Automating drift detection in CI/CD

A periodic pipeline can run `plan` without `apply`:

```shell
terraform init -input=false -lockfile=readonly
terraform plan -input=false -detailed-exitcode
```

With `-detailed-exitcode`, exit codes typically mean:

| Exit code | Meaning |
|---|---|
| `0` | Plan succeeded with no changes |
| `1` | Error while generating plan |
| `2` | Plan succeeded with changes |

Exit code `2` alone does not prove drift; it may also reflect intentional HCL changes. The pipeline must save plans/outputs and classify changes, or compare against commits/source changes to identify drift. Do not auto-apply just because exit code `2` is detected.

A scheduled drift job should:

- Use the environment's exact backend, workspace, and provider identity.
- Have read permissions for state and resources, without apply permissions if detection-only.
- Avoid running concurrently with another apply on the same state whenever possible.
- Store plan output in an access-restricted location because plans can contain sensitive data.
- Generate alerts/tickets containing resource address, environment, and risk level.
- Route the restore/accept decision to the owner or an approval gate.

State locking protects backend state operations; it does not prevent users from changing cloud resources via the console while a drift job is running. For critical environments, establish change coordination processes and concurrency controls.

## Limitations of drift detection

Drift detection depends on providers and APIs:

- Providers need permission to read all required attributes; missing permissions can cause errors or incomplete data.
- APIs may have eventual consistency, causing newly changed values not to appear immediately.
- Some attributes are computed or not re-read by the provider in the desired manner.
- Unmanaged resources outside state do not automatically appear in the root module's plan.
- Controllers may continuously alter attributes, causing repeated plans to show diffs.
- `-refresh=false` skips refresh and can hide drift; do not use it as a detection method.
- A plan is only a snapshot at runtime; actual state can change after the plan is generated.

Therefore, for high-risk changes, verify via platform audit logs and APIs rather than relying solely on a single plan line.

## Common issues and remedies

| Symptom | Common cause | Remedy |
|---|---|---|
| Normal plan repeatedly proposes reverting an attribute | HCL still holds the old value while the external change was kept | Decide to adopt and update HCL, or revert the remote value |
| Refresh-only apply finished, yet plan still shows diffs | Refresh-only updates state, not HCL | Update desired configuration or identify controller owner |
| Drift reappears after every apply | External controller continues writing the Terraform-managed attribute | Choose one writer; use narrow `ignore_changes` or adjust ownership architecture |
| Plan fails to detect manual changes | Provider does not read attribute, missing permissions, or `-refresh=false` used | Check provider schema, IAM, and ensure refresh is enabled |
| Plan reports changes, unclear if drift or config | HCL/inputs also just changed | Cross-check commits, variables, state, and audit events |
| `ignore_changes` masks changes that need management | Ignore list too broad or `all` used | Narrow the attributes, document owner, and review lifecycle policy |
| Scheduled plan continuously exits with code 2 | Pipeline only counts changes without classifying | Save plans, compare source changes, and establish a triage workflow |
| Refresh-only plan contains sensitive values | State/provider data contains secrets | Protect artifacts, restrict read permissions, and set retention |
| Resource deleted, yet plan proposes recreating | Remote resource no longer exists while HCL still declares it | Verify deletion, backups, and decide between recreating or restoring data |

## Checklist before synchronizing drift

- [ ] Correct root module, backend, state key, and workspace.
- [ ] Provider identity, account/project, and region verified.
- [ ] Specific resource address and drifted attributes identified.
- [ ] Compared HCL, state, and remote reality.
- [ ] Checked audit logs, tickets/incidents, and change owner.
- [ ] Determined who owns the resource and each modified attribute.
- [ ] Decision to revert, adopt, delegate, or temporarily accept has clear justification.
- [ ] If adopting long term, HCL/variables have been updated.
- [ ] If a controller owns an attribute, `ignore_changes` is scoped and documented.
- [ ] Refresh-only is applied only after review and understanding state impact.
- [ ] Saved plans, state, and logs are protected as sensitive data.
- [ ] Post-handling normal plan has no unexpected changes.
- [ ] Audit trail, owner, and measures to prevent recurring drift are in place.

## Self-check exercise

1. Which three states must be compared to identify drift?
2. How do a normal plan and a refresh-only plan differ?
3. Why does a refresh-only apply not equate to accepting drift long term?
4. When should HCL be kept and the resource restored to configuration?
5. When should HCL be updated to adopt external changes?
6. In which scenarios is `ignore_changes` appropriate, and why should `all` be avoided?
7. Is exit code `2` from `terraform plan -detailed-exitcode` sufficient to conclude drift?
8. Why must audit logs and ownership be checked before applying a revert plan?

You have mastered this lesson when you can read a plan to pinpoint differences, trace the owner and cause, select the appropriate handling path, and verify that HCL, state, and remote reality converge on an agreed source of truth.

In the Terraform module, drift is a signal to investigate and decide on ownership. Restore unauthorized changes, codify legitimate changes into HCL, and clearly delegate attributes to controllers when another system is responsible. Synchronize state only after understanding the decision; then run a new plan and store evidence to prevent out-of-process changes from recurring.
