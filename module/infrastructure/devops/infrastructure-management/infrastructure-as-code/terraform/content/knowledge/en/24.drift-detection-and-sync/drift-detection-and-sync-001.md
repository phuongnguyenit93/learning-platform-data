# Understanding Drift When Real Infrastructure Differs from Configuration and State

**Chapter: Drift and Synchronization**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and the dependency graph. When infrastructure is modified through the console, CLI, API, or another automation system, the actual state may no longer match the Terraform configuration and state. This divergence is called **configuration drift**, or simply **drift**.

Drift must be detected and handled intentionally. If ignored, Terraform may continue planning based on an outdated state, causing subsequent changes to produce unexpected results. If state is synchronized mechanically, the team may accidentally accept an out-of-band change or lose track of information needed to manage resources.

This lesson explains the relationship between configuration, state, and real infrastructure; how Terraform detects drift through refresh and plan; the difference between refresh-only and normal apply; how to decide whether to keep or revert external changes; and the periodic drift detection workflow in collaborative and CI/CD environments.

## 1. What is drift?

Terraform manages infrastructure by comparing the desired state in the configuration against the state that the provider reads from the target platform. In that process, three components must be distinguished:

- **Configuration (C):** the desired state described in HCL.
- **State (S):** the most recent information Terraform recorded about resources and real objects.
- **Remote infrastructure (R):** the current state of resources on the cloud or target system.

Drift occurs when the actual state R differs from state S in attributes that the provider can observe. Configuration C may also differ from R, but the cause and handling must be distinguished.

~~~text
HCL configuration (C)
        |
        | desired state
        v
Terraform compares
        ^
        | last known state
Terraform State (S)
        ^
        | refresh through provider API
        |
Remote infrastructure (R)
~~~

For example, HCL declares an EC2 instance with an instance type of `t3.medium`. State most recently recorded `t3.medium`. An administrator changes the instance type directly in the AWS Console to `t3.large`. Then:

| Component | Value |
|---|---|
| Configuration | t3.medium |
| State before refresh | t3.medium |
| Remote infrastructure | t3.large |

This is drift because the remote infrastructure changed outside the state update recorded by Terraform.

## 2. Distinguishing drift from intentional configuration changes

Not every difference between configuration and state is drift.

For example, when an operator edits HCL from `t3.medium` to `t3.large` but has not applied yet, configuration C already differs from state S, while remote R is still `t3.medium`. This is a desired change pending deployment, not an out-of-band change outside Terraform.

| Scenario | Configuration | State | Remote | Interpretation |
|---|---|---|---|---|
| In sync | Matches | Matches | Matches | No changes to handle |
| HCL was just edited | New | Old | Old | Configuration change pending apply |
| Out-of-band change outside Terraform | Old | Old | New | Drift in remote |
| State was just refreshed | Old | New | New | State has recorded remote, but HCL may still differ |
| HCL has accepted the external change | New | Old or new | New | Run plan to verify convergence |

The three-part model helps avoid confusing drift with a legitimate configuration change. When reading a plan, ask: who changed which component, was that change approved, and what is the ultimate target state to keep?

## 3. Common causes of drift

Drift can originate from many sources:

- Operators modifying resources directly in the cloud console.
- A script or CLI calling APIs without going through Terraform.
- Another pipeline updating the same resource.
- A configuration management tool or automation system modifying attributes.
- Autoscaling or a managed service automatically adjusting instance count or status.
- Another team changing tags, firewall rules, policies, or access permissions.
- Resources being manually deleted or replaced outside Terraform.
- Default configurations or service behavior changing over time.

Not every automated change is an error. Autoscaling may be the intended behavior of the service; a security system may add tags or policies as required. What matters is defining attribute ownership and how that change is reflected in the Terraform configuration.

## 4. How does Terraform detect drift?

When running a plan by default, Terraform performs a refresh: the provider queries the API to read the current state of managed resources. Terraform uses that result to update state information during planning, then compares it against the configuration.

General workflow:

1. Read the HCL configuration.
2. Read the current state.
3. Call the provider to refresh readable resources.
4. Compare the newly observed remote state with the previous state.
5. Compare the refreshed state against the desired configuration.
6. Generate a plan showing the necessary changes.

Basic command:

~~~bash
terraform plan
~~~

A default plan includes refresh. If a remote object has changed, Terraform can display the out-of-band changes and propose actions to bring the infrastructure back to the configuration.

Refreshing during a plan does not mean Terraform has written the new state to the backend. Writing state only occurs when the corresponding apply operation completes or when the operator runs a separate state update procedure.

## 5. Example of reading drift in a plan

Suppose the configuration declares:

~~~hcl
resource "aws_instance" "application" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.medium"

  tags = {
    Name = "application-production"
  }
}
~~~

An operator changes the instance type directly on AWS to `t3.large`. When running `plan`, Terraform may display:

~~~text
Note: Objects have changed outside of Terraform

  # aws_instance.application has changed
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.medium" -> "t3.large"
    }

  # aws_instance.application will be updated in-place
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.large" -> "t3.medium"
    }
~~~

The first section indicates that the provider observed a change outside Terraform. The subsequent plan section indicates that the configuration still requires `t3.medium`, so Terraform plans to revert the remote object back to that value.

This is an operational decision, not merely a syntax issue. If the `t3.large` change is approved and needs to be kept, HCL must be updated to reflect the new desired state. If the change was unintended, a normal plan can be used to restore the resource to the approved configuration.

## 6. Which attributes can drift affect?

Drift can appear across many groups of attributes:

| Group | Examples | Possible impact |
|---|---|---|
| Sizing and capacity | Instance type, disk size, replica count | Cost, performance, availability |
| Network | CIDR, route, subnet, firewall rule | Loss of connectivity or expanded attack surface |
| Security | IAM policy, role binding, encryption | Overly broad access or missing protection |
| Availability | Multi-AZ, deletion protection, backup retention | Increased risk of outage or data loss |
| Metadata | Tags, labels, annotations | Incorrect ownership, billing, or automation |
| Service configuration | Version, timeout, parameter, feature flag | Changed application behavior |

Not every attribute is fully refreshed by the provider. Some values are read-only, computed, or not exposed by the API. Terraform can only detect drift that the provider schema and API allow it to observe.

## 7. Distinguishing normal plan from refresh-only plan

The two plan modes have different objectives:

| Command | Objective | Expected outcome |
|---|---|---|
| terraform plan | Compare the refreshed actual state against HCL | Propose infrastructure changes to reach the desired state |
| terraform plan -refresh-only | Evaluate updating state to match the actual state | Propose state changes only, without planning modifications to remote resources |

A normal plan answers the question: if applied, what will Terraform do to make remote infrastructure match the configuration?

A refresh-only plan answers the question: if only updating state to reflect what the provider currently observes, how will state change?

The two outcomes are not interchangeable. Refresh-only is useful when the team decides to accept an out-of-band change and needs to synchronize state; it does not automatically edit HCL and does not revert infrastructure to the old configuration.

## 8. Using refresh-only to update state

When an out-of-band change has been approved and needs to be recorded in state, you can generate a refresh-only plan:

~~~bash
terraform plan -refresh-only
~~~

Terraform reads remote objects and proposes updating state to reflect the current state. If the plan matches the operational decision, it can be applied:

~~~bash
terraform apply -refresh-only
~~~

A refresh-only apply updates state and outputs according to the data observed by the provider; it does not invoke update/create/delete operations to bring remote infrastructure back to HCL.

You can save the plan to review beforehand:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
terraform apply refresh.tfplan
~~~

A saved plan may contain sensitive data. Store and share plan files according to your organization's security policy.

After refresh-only, run a normal plan:

~~~bash
terraform plan
~~~

If HCL still requires the old state, a normal plan may propose modifying remote infrastructure to return to the configuration. Therefore, refresh-only is not a way to make drift disappear from all future plans; it only synchronizes state with remote.

## 9. When should an out-of-band change be accepted?

An out-of-band change may be legitimate if it has been approved, has an operational reason, and needs to become the new desired state.

For example, the operations team increases the instance type from `t3.medium` to `t3.large` to handle high load and decides to keep this configuration long term. The workflow should be:

1. Verify the change on the remote object.
2. Confirm the change has an owner and approval.
3. Update HCL from `t3.medium` to `t3.large`.
4. Run `plan` to verify Terraform does not propose reverting the change.
5. Apply refresh or refresh-only if state needs to be synchronized.
6. Review the normal plan again.
7. Update documentation and change record details.

Once HCL accurately reflects remote state, a normal plan will typically propose no changes for that attribute after a successful refresh.

Do not just run refresh-only and skip updating HCL. If the configuration still holds the old value, subsequent plans may continue proposing to revert remote back to the old value.

## 10. When should drift be reverted?

If an out-of-band change is unapproved or violates the desired state, the team may choose to bring remote infrastructure back to the managed configuration.

Workflow:

1. Identify who or which system made the change.
2. Assess impact and check whether an incident is ongoing.
3. Confirm HCL is the valid source of desired state.
4. Run a normal plan and review every update/replacement/destroy.
5. If the plan is appropriate, apply following the approval process.
6. Inspect the remote object and state after apply.
7. Address the root cause to prevent recurring drift.

Do not apply immediately just because Terraform proposes reverting. The external change may be an emergency measure to restore service or protect the system. Verify the context before reversing it.

## 11. Resources deleted or replaced outside Terraform

If a resource is manually deleted, a provider refresh can determine that the remote object no longer exists. A normal plan will usually propose recreating the resource to satisfy the configuration.

If the goal is to continue managing the resource, review the creation plan and its dependencies. For resources with important data or identity, creating a new one may not be equivalent to restoring the old resource.

If a resource was replaced outside Terraform with a new object, determine whether the provider recognizes the new identity and can refresh state. In some cases, the new object must be imported into the proper resource address or the old binding handled through a controlled state procedure.

Do not delete a state entry just to make drift disappear. Forgetting a resource can leave Terraform no longer managing the old object while the remote object still exists.

## 12. Limitations of drift detection

Terraform is not a real-time monitoring system for every change in the cloud.

Common limitations:

- Only detected when a Terraform run performs a refresh.
- Providers may not be able to read all attributes or provide complete data.
- Some services have computed values or change automatically over time.
- APIs may return eventual data after a delay.
- Insufficient provider permissions can cause refresh to fail or omit certain resources.
- Resources outside state will not be detected as drift on managed resources.
- Changes in external services may not be represented in the Terraform schema.

Therefore, combine `terraform plan` with audit logs, cloud configuration monitoring, policy evaluation, and change management processes if the environment requires continuous detection.

## 13. Role of providers and access permissions during refresh

Refresh depends on the provider configured in the root module. The provider needs sufficient permissions to read the required attributes to determine remote state.

If permissions are lacking:

- Plan may fail when reading resources.
- Some data sources or resources cannot be refreshed.
- Terraform may report authorization errors instead of providing reliable drift results.

Do not reduce read permissions just to keep a plan from failing. Identify which APIs the provider needs, grant appropriate least-privilege permissions, and verify the identity running Terraform.

The provider version also affects how schemas and attributes are read. When upgrading a provider, review the changelog and plan because value normalization or defaults may change.

## 14. State locking does not prevent changes outside Terraform

Remote backends may support state locking to prevent multiple Terraform processes from writing to the same state simultaneously. Locking helps avoid competing applies and state overwrites.

Locking does not lock cloud APIs. An administrator can still modify a security group in the console while a Terraform run holds the state lock, if cloud permissions allow it.

Therefore:

- Locking protects the consistency of state operations.
- IAM/RBAC controls who can modify resources.
- Audit logs record activities.
- Drift detection identifies differences when Terraform refreshes.

These layers complement one another. Do not treat a state lock as a mechanism that prevents all changes outside Terraform.

## 15. Caution with ignore_changes

The `ignore_changes` lifecycle meta-argument allows Terraform to ignore certain attribute changes when planning updates. It can be appropriate when another system is designated as the owner of an attribute.

Example:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
~~~

Here, the patch management system can update the `LastPatchedBy` tag, while Terraform manages the remaining attributes.

Do not use `ignore_changes` to hide all drift or keep plans clean. If you ignore a security group, encryption, or public access attribute, Terraform may stop warning when that value changes unexpectedly.

Document clearly:

- Which attribute is ignored.
- Which system owns that attribute.
- Why ignoring it is necessary.
- How changes are verified and audited.
- When to review or remove the exception.

## 16. Distinguishing drift from service-managed dynamic data

Some services have attributes that change as part of normal operation:

- Autoscaling adjusting the number of instances.
- Managed databases updating maintenance status or patch versions.
- Kubernetes controllers adjusting replica counts.
- Load balancers updating node addresses or target health/status.
- Cloud services adding operational metadata or status.

Providers may model these attributes as computed, optional/computed, or separate resources/data sources. Do not force Terraform to manage a service-adjusted attribute if the schema and operational model do not support it.

Identify which attributes are desired state, which are operational outcomes, and which are managed by another controller. For attributes with multiple potential writers, establish a single source of control or clear coordination rules.

## 17. Periodic drift detection in CI/CD

Because drift can appear between deployments, teams can run a scheduled plan workflow to detect out-of-band changes.

A reference workflow:

1. The runner checks out the pinned commit and Terraform version.
2. Initialize the backend and provider for the environment.
3. Select the proper workspace or state key.
4. Run `plan` with refresh enabled.
5. Store plan output in a private location.
6. Separate intended configuration changes from drift.
7. Send notifications or create a review request when changes exist.
8. Do not automatically apply solely because drift was detected.

Example commands:

~~~bash
terraform init
terraform plan -detailed-exitcode
~~~

With the **-detailed-exitcode** option, exit codes typically mean:

| Exit code | Meaning |
|---|---|
| 0 | Plan succeeded with no changes |
| 1 | Error while generating plan |
| 2 | Plan succeeded with changes |

Exit code 2 does not definitively mean drift exists. It could also be HCL changes committed but not yet applied. CI must classify the plan contents or run a separate refresh-only plan if the goal is to check state against remote.

You can use:

~~~bash
terraform plan -refresh-only -detailed-exitcode
~~~

This command focuses on state changes observed by refresh. Exit code 2 indicates that the refresh-only plan has changes to review; it does not determine whether those changes are approved.

## 18. Designing a drift detection and handling workflow

A good workflow separates detection, triage, and remediation:

~~~mermaid
flowchart TD
    A[Scheduled Terraform run] --> B[Init backend and select workspace]
    B --> C[Refresh and generate plan]
    C --> D{Changes detected?}
    D -->|No| E[Record no observed drift]
    D -->|Yes| F[Review plan and audit logs]
    F --> G{Is the change approved?}
    G -->|Yes, keep it| H[Update HCL and sync state]
    G -->|No| I[Plan to restore remote to desired state]
    G -->|Unclear| J[Investigate and pause apply]
    H --> K[Review normal plan]
    I --> K
    J --> F
    K --> L[Apply per approval]
    L --> M[Verify remote and state]
~~~

Do not automatically run `apply` in scheduled drift detection without clear classification rules. An out-of-band change might be an emergency action, an approved change whose HCL has not yet been updated, or automated service behavior.

## 19. Handling drift when multiple teams manage infrastructure

In multi-team environments, drift often reflects ownership or change process issues.

Agree upon:

- Which team owns the root module and state.
- Who has permission to modify resources directly.
- When emergency operations outside Terraform are permitted.
- Where out-of-band changes must be recorded.
- Who updates HCL after a change is accepted.
- Who is responsible for reviewing and applying plans.
- Which attributes are managed by other services or controllers.

If multiple systems write to the same attribute, drift may recur continuously. Eliminate overlapping write permissions or define a clear synchronization mechanism.

State locking helps Terraform runs coordinate with one another, but does not replace cloud permission policies or cross-team change management processes.

## 20. Common mistakes when handling drift

| Mistake | Consequence | Remedy |
|---|---|---|
| Mistaking pending HCL changes for drift | Investigating the wrong cause | Compare configuration, state, and remote |
| Running plan only with refresh disabled | Fails to observe new remote changes | Use default refresh in drift workflows |
| Running refresh-only without updating HCL | Normal plan may propose reverting again | Update desired state if accepting the change |
| Applying a normal plan without checking external changes | May reverse an emergency action | Review audit logs and confirm intent |
| Using ignore_changes too broadly | Hides critical changes | Ignore only attributes with a clear owner |
| Assuming locking prevents console/API changes | Drift still occurs while lock is held | Combine IAM, auditing, and drift detection |
| Insufficient refresh permissions | Plan fails or lacks observation data | Grant least-privilege read access per provider |
| Auto-applying every plan with changes | May break valid changes or cause downtime | Separate detection from remediation |
| Forgetting to check workspace | Investigating or applying to the wrong environment | Confirm workspace and backend key |
| Editing state manually to remove drift | Breaks bindings or metadata | Use refresh-only or supported state procedures |

## 21. Safe drift handling workflow

When drift is detected, apply the following sequence:

1. **Confirm scope:** root module, workspace, backend, resource address, and provider identity.
2. **Collect plan:** run `plan` with refresh and store the result securely.
3. **Identify change source:** check audit logs, change records, pipelines, and operators.
4. **Classify:** approved change, unintended change, automated behavior, or provider/API issue.
5. **Choose desired state:** keep the new change or restore remote to the current configuration.
6. **Update HCL:** if accepting the change, edit the configuration to express the new desired state.
7. **Sync state:** use normal apply when deploying reviewed changes, or refresh-only when only updating state to match remote.
8. **Re-review plan:** confirm state, HCL, and remote converge toward the target.
9. **Verify service:** check health, networking, security, data, and operability.
10. **Prevent recurrence:** adjust permissions, workflows, ownership, or policies.

## 22. Drift review checklist

- [ ] Confirmed the correct backend, workspace, and root module.
- [ ] Ran `plan` with default refresh or `refresh-only` according to the goal.
- [ ] Distinguished HCL changes from out-of-band changes.
- [ ] Identified the drifted resource address and attributes.
- [ ] Verified the provider has sufficient permissions to read actual state.
- [ ] Checked audit logs or change records to find the source of change.
- [ ] Determined whether the desired state should be kept or reverted.
- [ ] If accepting the change, updated HCL.
- [ ] If only updating state, reviewed the refresh-only plan.
- [ ] If reverting, confirmed the normal plan contains no unexpected replacements or destroys.
- [ ] `ignore_changes` has a narrow scope and clear owner.
- [ ] Not relying on state locking to block out-of-band changes.
- [ ] Saved plans, state, and logs are protected.
- [ ] Performed post-apply verification and actions to prevent drift recurrence.

## 23. Conclusion

Drift is the divergence between actual infrastructure and what Terraform has recorded, while configuration describes the desired state. All three components—configuration, state, and remote infrastructure—must be examined together to distinguish drift from pending HCL changes.

Terraform detects changes via refresh in a default plan. A normal plan proposes how to bring infrastructure to the configuration; a refresh-only plan shows how state will change to reflect remote without modifying infrastructure. If accepting an out-of-band change, update HCL and synchronize state in a controlled manner. If reverting, review the normal plan and its impact before applying.

Drift detection is not real-time monitoring and depends on providers, APIs, permissions, and how often Terraform runs. Combining periodic plans, audit logs, least privilege, clear ownership, and approval workflows helps teams detect discrepancies early, choose the right state to keep, and maintain consistent infrastructure.
