# How Out-of-Band Changes Affect IaC Convergence

Infrastructure as Code (IaC) describes the desired infrastructure state and provides workflows to bring the actual environment to that state. Convergence relies on the tool's ability to observe actual state, recognize changes, and apply appropriate actions. When an operator, another script, a controller, or the cloud platform modifies resources outside the IaC workflow, the actual state can diverge from source code. This phenomenon is commonly called **configuration drift**.

Changes outside IaC are not always errors. Some are emergency actions that need to be folded back into source code; some are runtime behaviors owned by an autoscaler or controller; and others are misconfigurations that should be reverted. For the system to continue converging steadily, the team must identify the source of change, attribute ownership, and choose the right remediation.

## 1. Three States to Distinguish

When tracking an IaC resource, distinguish three states:

- **Desired state:** the state described in approved code and input variables.
- **Recorded state:** the state recorded by the IaC tool in its state file or management database.
- **Actual state:** the state currently existing on the target platform or system.

Under normal conditions, the tool uses recorded state and data read from the target system to calculate changes from actual state toward desired state. In Terraform, state maps resource addresses in configuration to real objects and stores attributes required for subsequent planning.

When an external actor modifies a resource, actual state changes immediately while code and recorded state remain unchanged. For example, an engineer adds an SSH allow rule directly in the cloud console. IaC code still allows only HTTPS, state still records the prior config, while the actual security group now contains the extra SSH rule.

~~~mermaid
flowchart TD
    A["IaC code: desired state"] --> D["Reconcile state"]
    B["State: recorded state"] --> D
    C["Platform: actual state"] --> D
    E["Operator or external system modifies resource"] --> C
    D --> F["Detect drift"]
    F --> G["Determine owner and intent of change"]
    G --> H["Revert, update code, or delegate ownership"]
~~~

An important point is that state may not yet reflect external changes. When the tool refreshes data from the provider, recorded state is updated with information read from the platform. Normal planning then compares that refreshed state against the desired configuration to propose convergence actions.

## 2. Where Do Out-of-Band Changes Come From?

Many actors can alter resources without going through IaC code:

| Change Source | Example | Potential Impact |
|---|---|---|
| Manual operations | Editing a security group or resizing a VM in the console | Actual state differs from code and state |
| Standalone scripts or CLI commands | A script adding routes, changing tags, or creating resources | Changes go unrecorded in the IaC workflow |
| Another automation tool | Ansible, another pipeline, or another config tool altering cloud attributes | Multiple tools may claim ownership of the same attribute |
| Runtime controllers | Kubernetes controllers, autoscalers, operators | Dynamic changes are by design, yet can conflict with static declarations |
| Platform services | Cloud service updating default attributes or performing maintenance changes | Some differences are not user-initiated |
| Emergency procedures | Engineer isolating a host, revoking access, or blocking traffic during an incident | Requires fast action, followed by recording and reconciling the change |
| Resources created outside IaC | A team creates a bucket or database directly | Resource is absent from state and has no IaC owner |

Not all of these changes are detected in the same way. Detectability depends on whether the provider can read the attribute, whether the API returns consistent state, and whether the tool manages that attribute.

## 3. How Does Drift Affect Convergence?

Suppose IaC code specifies a security group opening HTTPS only from an approved network range. An engineer manually opens SSH from an IP address. As a result:

1. Desired state still contains only the declared HTTPS rule.
2. Actual state includes the extra SSH rule.
3. Recorded state may still hold pre-change data.
4. When Terraform refreshes and plans, the provider can detect the difference.
5. The plan may propose deleting the out-of-band rule to return the resource to the desired state.

If operators keep editing directly in the console after each apply, the IaC tool and the operators will continually overwrite each other's changes. The system never reaches steady state because both sides are pursuing conflicting targets.

Drift can cause serious consequences:

- **Security gaps:** network ports, IAM permissions, or encryption policies altered outside review.
- **Poor reproducibility:** newly built environments from code lack manual tweaks present in older environments.
- **Unpredictable change plans:** plans may propose unexpected updates, replacements, or deletions.
- **Instability from overwrites:** different tools continually modifying the same attribute.
- **Loss of traceability:** repository diffs no longer reflect the full history of actual changes.
- **Data and outage risk:** a convergence action may replace a resource or revert an attribute impacting a live service.

Therefore, detecting drift is only the first step. Determine whether a change was intentional before choosing a remediation action.

## 4. Classifying Changes Before Acting

Before running apply, classify out-of-band changes by intent and ownership.

### Accidental or Unauthorized Changes

For example: someone opens an administrative port to the entire Internet, modifies mandatory tags, or accidentally disables encryption.

Typical handling:

- Verify the origin and blast radius.
- Inspect audit logs and associated change requests.
- Assess whether security or data risks exist.
- Generate a plan to see which attributes the tool will restore.
- Apply only after an accountable owner confirms the impact.

Never blindly run apply in production upon seeing drift. An out-of-band change might be an active incident mitigation; understand why it exists before reverting.

### Intentional Changes That Should Persist

For example: during an incident, operations increases connection limits or adds a partner IP range to restore service. Once the incident is resolved, if the new configuration must persist, update source code, run policy checks, and review the change as a normal pull request.

Once code is updated, the plan reflects the new desired state. The team can apply to synchronize state and platform through the standard process.

### Runtime Changes Owned by a Controller

For example: an autoscaler adjusts instance counts under load, a Kubernetes controller creates replacement Pods, or an operator updates a status field.

This can be intended behavior. Clearly define what IaC manages versus what the controller adjusts. IaC code should manage policies, bounds, or base configuration; the controller manages runtime values within its remit.

If IaC continually forces a runtime value back to a static number, the two controllers can create a change loop and defeat autoscaling.

### Resources Created Outside IaC

If a resource needs long-term management, define the corresponding configuration and bring it into state through the appropriate import workflow. Import only after verifying the right account, environment, identifier, and target state. Never let two independent states manage the same object.

## 5. How to Detect Drift

Drift detection should be a regular activity and can also run after major events. Common methods include:

**Periodic IaC planning.** In Terraform, a standard `plan` refreshes provider information and computes proposed changes. Plans reveal which attributes changed outside configuration. In drift-detection workflows, generate and store plans for review; do not auto-apply before classifying the change.

**Refresh-only state checks.** Terraform supports refresh-only mode to preview how platform changes would update state. For example:

~~~bash
terraform plan -refresh-only
~~~

This command creates a plan updating state from data read from the remote system, without proposing infrastructure changes to match code. If the team decides to accept the updated platform details into state, they can run:

~~~bash
terraform apply -refresh-only
~~~

This mode updates state and outputs to match platform state; it neither edits IaC code nor restores resources to desired state. Afterward, run a standard plan to see which parts of configuration still need convergence. Never use refresh-only to hide drift or skip updating code when a change is meant to stay.

**Reviewing audit logs.** Logs such as CloudTrail or platform audit trails show who called which API, when, and what action occurred. They are essential for distinguishing manual edits, automation, and platform service activity.

**Cloud configuration management tools.** Services like AWS Config or equivalents record configuration history, evaluate compliance rules, and flag non-compliant resources. They complement IaC plans with continuous oversight.

**Post-event checks.** After incident response, manual commands, or runs from another pipeline, run a reconciliation check to verify changes are reflected in the authoritative management source.

Note that a plan only detects attributes the provider can read and the tool manages. Eventual consistency delays or fields unmodeled by the provider can keep drift from appearing immediately in plan results.

## 6. Strategies to Return the System to a Steady State

No single approach fits every type of drift. Choose a strategy based on change intent and attribute ownership.

| Strategy | When to Use | Action Required |
|---|---|---|
| Restore to current code | Out-of-band change is unauthorized or no longer needed | Review plan and apply to return resource to desired state |
| Update code to accept change | Change is intentional and must persist | Update configuration, review, plan, and apply |
| Delegate attribute ownership | Another controller or system is designed to manage that attribute | Adjust management boundaries, configure appropriate ignore rules, and document ownership |
| Import resource | Existing resource should be brought under IaC | Write matching resource config, import by exact ID, and verify plan |
| Replace resource | Resource cannot be safely repaired or no longer meets requirements | Evaluate data, dependencies, downtime, and cutover plan |
| Leave untouched and investigate | Cause or impact is unclear | Hold apply, gather logs, and confirm with owner |

### Restoring to Desired Configuration

If the change is unauthorized drift, current IaC configuration remains the authoritative source. Operators review the plan to confirm corrective actions. If the plan proposes an in-place attribute update, the team can apply via standard workflow. If the plan proposes replacing or deleting a resource, evaluate dependencies, backups, and service impact before proceeding.

### Updating Code to Accept the Change

If the external change is valid, bring it into source code. For example, a team added a new partner IP range during an emergency. After confirming the requirement and duration, update variables or declarations, run policy checks, and review. Updating code ensures newly provisioned environments reproduce the same configuration.

### Delegating an Attribute to a Controller

Terraform can use the `lifecycle` meta-argument `ignore_changes` to ignore changes on attributes managed by another system. Illustrative Auto Scaling group example:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application-asg"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.initial_desired_capacity
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    # Autoscaling controller owns runtime desired capacity.
    ignore_changes = [desired_capacity]
  }
}
~~~

In this example, Terraform still manages the Auto Scaling group and its other attributes, while the autoscaling controller is permitted to adjust `desired_capacity` at runtime. Understand `ignore_changes` carefully: Terraform ignores differences in the specified attribute during update planning. The initial value still applies when creating the resource, while subsequent changes to that value are not used to drive updates as usual.

Ignore only the specific attributes owned by another system. Overbroad `ignore_changes` hides critical drift and causes configuration to stop reflecting what the team truly intends to control. Document the reason, owner, and separate monitoring for ignored attributes.

### Importing Existing Resources

When a resource was created directly in the cloud and needs to be brought into Terraform, declare the matching resource and use an `import` block or `import` command according to your Terraform version's workflow. Example:

~~~hcl
import {
  to = aws_s3_bucket.logs
  id = "company-application-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs"
}
~~~

Import links an existing object to a resource address in state. It does not automatically generate a complete configuration for all attributes and does not mean the resource already matches desired state. After importing, run plan, complete the configuration, and resolve any differences before applying. Never import the same object into multiple independent states.

## 7. Avoiding Conflicts Between Multiple Controllers

A common cause of non-convergence is multiple tools writing to the same attribute.

For instance, Terraform declares a server group with a static `desired_capacity` of three. An autoscaler observes load and scales up to five. The next Terraform apply resets it to three. The autoscaler scales back up to five. Both systems repeat changes and cause oscillation.

Solve this by defining clear boundaries:

- Terraform manages `min_size`, `max_size`, networking, and base group configuration.
- The autoscaler manages runtime `desired_capacity` within those bounds.
- Dashboards and alerts track actual count, load, and scaling reasons.
- Changes to min/max bounds still go through pull requests and the IaC workflow.

Another example appears in Kubernetes. A Horizontal Pod Autoscaler adjusts a Deployment's replica count. If a GitOps tool continually re-applies a static `replicas` value from a manifest, two controllers compete for ownership of that field. The team must configure the GitOps tool to ignore diffs on `replicas` or let HPA own the replica count while keeping other attributes in the manifest.

The key principle is that **every attribute needs one authoritative management source**. Multiple tools may touch a single resource, yet each field or lifecycle phase must have clear boundaries.

## 8. Safe Drift-Handling Workflow

A workflow for handling out-of-band changes can include these steps:

1. **Detect:** scheduled plans, config alerts, or operator reports indicate a resource differs from configuration.
2. **Collect evidence:** identify the resource, attribute, timestamp, and actor or system; pull audit logs and related change requests.
3. **Classify:** determine whether the change is accidental, emergency, valid and persistent, runtime behavior, or an unmanaged resource.
4. **Identify owner:** verify whether the attribute is managed by IaC, a controller, a config tool, or another process.
5. **Assess impact:** inspect the plan, dependencies, permissions, data, replacement risk, and potential downtime.
6. **Choose action:** restore to code, update code, transfer ownership, import, or investigate further.
7. **Review and approve:** require authorized sign-off for production changes or high-risk operations.
8. **Execute:** run the workflow under the proper owner with appropriate state backend and locking.
9. **Verify convergence:** re-run plans or checks to confirm the resource reached desired state and services remain healthy.
10. **Record:** document root cause, resolution, commit, approver, and outcome to prevent recurrence.

~~~mermaid
flowchart TD
    A["Detect out-of-band change"] --> B["Collect audit logs and state"]
    B --> C{"Intentional change?"}
    C -->|No| D["Review remediation plan"]
    D --> E["Approve if required"]
    E --> F["Apply authoritative config"]
    C -->|Yes| G{"Who owns the attribute?"}
    G -->|IaC| H["Update code and review"]
    H --> I["Plan and apply"]
    G -->|Other controller| J["Define management boundaries"]
    J --> K["Update policy or controlled ignore"]
    G -->|No owner yet| L["Import or assign owner"]
    F --> M["Verify state and services"]
    I --> M
    K --> M
    L --> M
    M --> N["Record trail and monitor drift"]
~~~

Detection and initial classification can be automated. Changes risking data loss, privilege expansion, or production resource replacement require appropriate approvals. If the intent of a change is unclear, keep it under investigation rather than applying actions that could destroy evidence or cause downtime.

## 9. Integrating Drift Detection into CI/CD

Drift detection should not rely solely on someone manually running plan. Pipelines or scheduled checks can execute these steps:

- Check out the approved code version and target workspace/environment.
- Initialize providers and backend using standard configuration.
- Run plan with refresh to read platform state.
- Persist results and separate intended code changes from out-of-band changes.
- Send alerts or open review requests when drift is detected.
- Apply only after determining ownership and obtaining required approvals.

A drift-detection pipeline needs sufficient read permissions to query resources without needing write or delete permissions. Separating detection privileges from remediation privileges prevents scheduled checks from accidentally modifying production.

For multiple environments, run checks per state and per resource scope. Do not share a single state just to reduce pipeline count; preserve clear environment boundaries, locking, and access control. Protect plan artifacts and logs because they may contain sensitive values.

## 10. Common Mistakes

**Applying immediately upon seeing drift.** A manual change may be mitigating an active incident. Determine the cause, assess impact, and identify ownership before reverting.

**Updating state and assuming drift is fixed.** Refresh-only only updates state with platform data. It neither fixes code nor brings resources back to desired state. After accepting new state, still run a normal plan to inspect remaining differences.

**Ignoring too many attributes.** Broad `ignore_changes` can mask security or critical config changes. Use it only for attributes with an identified external owner and dedicated monitoring.

**Letting multiple tools manage the same field.** Terraform, scripts, and controllers can continually overwrite each other. Assign one authoritative source per attribute.

**Failing to capture emergency changes in code.** If an out-of-band change stays active without updating the repository, new environments will not reproduce it and future applies may revert it.

**Importing resources without understanding state.** Importing into the wrong workspace or letting two states manage one object causes unexpected changes. Verify identifiers, scope, and plan after importing.

**Ignoring platform propagation lag.** APIs may not immediately reflect recent changes. Checking too early can trigger false alerts or inaccurate plans. Use bounded retries and re-verify after an appropriate interval.

**Lacking audit logs and evidence.** Not knowing who changed what, when, and why makes classifying drift difficult. Enable audit logs, retain history, and link changes to requests or incidents.

## 11. Key Takeaways

Changes outside IaC make actual state diverge from desired state and can leave tool state stale. Convergence depends on detecting changes, understanding intent, and assigning the right authoritative management source.

When drift occurs, distinguish erroneous changes to revert, valid changes to codify, runtime behavior owned by controllers, and resources to import. Use plans, audit logs, configuration checkers, and approval workflows to choose actions. Protect state, limit privileges, and verify outcomes afterward.

When every attribute has a clear owner and long-term changes are reflected in the right management source, IaC can keep driving environments to steady state without colliding with runtime controllers.
