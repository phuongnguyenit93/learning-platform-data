# Drift between Desired State and Actual Infrastructure

Infrastructure as Code (IaC) describes the infrastructure state that a team wants to maintain. After deployment, actual resources can change because an operator edits them in the cloud console, another script runs, an autoscaling service adjusts capacity, a platform policy intervenes, or a pipeline runs without using the same IaC workflow. When the actual state differs from the desired configuration, the team encounters configuration drift.

Drift causes the running environment to no longer match the reviewed source code. If left undetected and unresolved, subsequent deployments can produce unexpected results, weaken security, or leave the team uncertain about which configuration is the standard.

This lesson uses Terraform to explain the relationship between configuration, state, and actual infrastructure; how to detect drift using plan and refresh-only; how to decide whether to accept changes or restore resources to their desired state; and how to integrate drift checks into operational workflows.

## 1. Distinguishing Desired Configuration, State, and Actual Infrastructure

To understand drift, it is necessary to distinguish three layers of information:

1. **Desired configuration:** the IaC code describing the resources and attributes that the team wants to maintain.
2. **State:** the data Terraform stores to map resource addresses in code to actual resources and record known attributes.
3. **Actual infrastructure (remote infrastructure):** the resources and attributes currently existing in the cloud or target platform.

These three layers are related but not identical:

| Layer | Question Answered | Example |
|---|---|---|
| Configuration | What does the team want? | Security group only allows HTTPS from an internal IP range |
| State | What is Terraform recording? | State stores the security group ID and attributes read during the last refresh |
| Actual infrastructure | What does the platform currently have? | Someone just added a rule allowing access from the Internet |

Drift typically occurs when actual infrastructure changes outside the IaC workflow while configuration remains unchanged. State may not be aware of that change until Terraform refreshes information from the provider.

This can be visualized as:

```mermaid
flowchart TD
    C["Desired configuration in code"]
    S["Terraform state"]
    R["Actual infrastructure on the cloud"]
    C --> P["terraform plan"]
    S --> P
    R --> P
    P --> D["Differences detected"]
    D --> A["Evaluate and choose how to handle"]
```

Terraform does not merely compare code files against state. During a normal plan, Terraform typically refreshes resources through the provider to retrieve actual information, then calculates the actions needed to bring the infrastructure back to the desired configuration.

## 2. Where Does Drift Come From?

Drift can arise in many situations:

- **Manual changes:** an operator modifies a security group, IAM policy, server size, or database configuration via the cloud interface.
- **Tools outside IaC:** maintenance scripts, automation systems, or another pipeline modify resources managed by Terraform.
- **Automated service actions:** autoscaling, controllers, or cloud services modify attributes within a range designed for self-adjustment.
- **Emergency changes:** the operations team modifies production configuration to resolve an incident without updating the source code yet.
- **Platform policies:** an organization-level policy or governance mechanism modifies or blocks certain resource attributes.
- **Changes managed by others:** another team modifies shared resources without coordinating with the IaC-owning team.
- **Provider or API differences:** a provider reads and normalizes attributes differently after a version upgrade, causing differences that need inspection.

Not every resource change is drift that needs remediation. Some attributes are self-managed by the service, have frequently changing values, or are declared as computed. The team must understand the ownership of each attribute and the provider's behavior before deciding to revert it to the old configuration.

## 3. Example: A Security Group Modified Manually

Suppose a team manages the security group for an orders API using Terraform. The desired configuration only allows HTTPS from the internal network range:

```hcl
resource "aws_security_group" "orders_api" {
  name        = "orders-api"
  description = "Access for the orders API"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from internal network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  tags = {
    Environment = "prod"
    Service     = "orders"
    ManagedBy   = "Terraform"
  }
}
```

During incident troubleshooting, an operator adds a rule allowing HTTPS from `0.0.0.0/0` in the cloud console. This change might help with quick testing, but it expands access scope beyond the original requirement.

If Terraform manages the security group and its rules, the next plan may show the extra rule needing to be removed to restore the configuration in code. Drift here has a clear security implication: the actual resource is granting broader access than the reviewed state.

The remediation decision depends on the cause:

- If the rule was added by mistake or is no longer needed, the team can restore the resource to the desired configuration using a reviewed plan.
- If the rule is a valid change accepted for the long term, the team must update the source code, open a pull request, review it, and deploy through IaC.
- If the rule is only a temporary emergency exception, record the approver, reason, expiration, and removal plan; do not let manual changes become unmanaged configuration.

Do not apply a plan just because it reports changes. For security groups, IAM, databases, storage, and production resources, read carefully which rules will be added, modified, or deleted.

## 4. Detecting Drift with Terraform Plan

A normal `terraform plan` command refreshes resource information from the provider before calculating proposed changes. Therefore, this is a common way to detect drift.

```bash
terraform init
terraform validate
terraform plan
```

If a resource has been modified outside IaC, the plan can show the differences between configuration and actual state. Symbols in the plan typically indicate which attributes will be added, updated, or removed; some changes may require replacing the resource.

For example, if a public access rule was added manually and is not in the configuration, the plan may propose deleting that rule to restore the desired state.

Keep in mind that a normal plan can display both groups of changes:

- Drift between actual infrastructure and desired configuration.
- Intentional changes in code or parameters compared to the previous deployment.

Therefore, a plan with changes does not automatically prove that all changes are drift. Reviewers need to cross-check commits, input variables, state, and operational history.

### 4.1. Refresh-Only Plan

Terraform supports a refresh-only mode to view the updates needed in state when actual resource information differs from the stored state:

```bash
terraform plan -refresh-only
```

A refresh-only plan focuses on synchronizing state and outputs with what the provider reads from actual resources. It does not propose modifying remote resources to bring them back to the configuration in code the way a normal plan does.

If the team confirms that state should reflect the new actual state, they can apply the refresh-only plan:

```bash
terraform apply -refresh-only
```

Or save the plan first for review:

```bash
terraform plan -refresh-only -out="refresh.tfplan"
terraform show "refresh.tfplan"
terraform apply "refresh.tfplan"
```

After applying, state is updated according to the information read by the provider. Actual infrastructure is not modified by a refresh-only operation. If the team accepts the actual change as the new desired state, they still need to update the corresponding source code so that the next normal plan does not propose reverting the resource back to the old configuration.

Refresh-only is not a way to automatically fix drift. It only synchronizes state with reality. It is essential to clearly distinguish the goal of refresh-only from the goal of a normal plan.

## 5. Distinguishing Three Ways to Respond to Drift

When drift is detected, the team needs to decide which actual state is correct and who has the authority to make that decision. Three common approaches are:

| Approach | When Appropriate | Outcome |
|---|---|---|
| Restore to IaC configuration | The actual change is unapproved or is a deviation | Apply a reviewed plan to bring the resource back to desired configuration |
| Accept the actual change | The change is confirmed as a new requirement | Update code, review, and deploy through IaC |
| Keep a time-bound exception | An emergency or temporary change needs to be maintained | Record owner, reason, scope, expiration, and rollback plan |

### 5.1. Restoring to Desired Configuration

If the drift is unacceptable, run a normal plan:

```bash
terraform plan -out="reconcile.tfplan"
terraform show "reconcile.tfplan"
```

Review the proposed actions carefully. If the plan only removes the manually added security group rule and that aligns with policy, an authorized person can approve and apply it:

```bash
terraform apply "reconcile.tfplan"
```

After applying, re-verify the actual configuration and run a subsequent plan to ensure no unexpected differences remain.

### 5.2. Accepting the Actual Change

If the change in the cloud is valid and needs to be kept, do not just refresh state and stop there. Update the source configuration to describe the new state.

Workflow:

1. Confirm the owner and reason for the change.
2. Check impacts on security, cost, availability, and dependent services.
3. Update the IaC code to describe the new desired state.
4. Create a pull request and review it like a normal infrastructure change.
5. Generate a new plan and verify there are no unintended operations.
6. Apply through an approved pipeline.
7. Re-check to ensure code, state, and actual infrastructure are consistent.

Updating code preserves the decision in Git history, rather than leaving the standard configuration solely in the cloud console.

### 5.3. Managing Temporary Exceptions

During a production incident, manual changes may be necessary before a pull request can be completed. This case requires a clear break-glass procedure:

- Record the resource and attributes that were changed.
- Record the implementer, approver, and timestamp.
- State the technical reason and accepted risk.
- Set a deadline for review or rollback.
- Create a task to update the code or restore configuration.
- Check for drift after resolving the incident.

Exceptions without an owner or expiration easily become long-lived drift. Emergency changes should be recorded as part of operational history.

## 6. Drift in Self-Adjusting System Attributes

Terraform should not always control every attribute of a resource. Some attributes are intentionally managed by another system.

For example, a team may use Auto Scaling to adjust instance counts based on load. If Terraform also fixes `desired_capacity` while Auto Scaling continuously updates this value, plans may frequently propose resetting the count to the configured value.

Terraform provides the lifecycle meta-argument `ignore_changes` to ignore changes to certain attributes during update planning:

```hcl
resource "aws_autoscaling_group" "orders" {
  name                = "orders-asg"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [
      desired_capacity
    ]
  }
}
```

This example allows the autoscaling system to change `desired_capacity` without Terraform attempting to reset that attribute to its initial value during normal updates.

`ignore_changes` must be used intentionally:

- Only apply it to attributes genuinely owned by another system.
- Clearly document which tool or team manages that attribute.
- Do not use it to hide security changes or critical modifications.
- Re-evaluate when attribute ownership changes.
- Understand that ignored attributes may not appear as changes needing reconciliation in a plan.

Lifecycle ignore does not prevent actual changes and does not replace monitoring. It changes how Terraform handles the attribute during planning. The team still needs to observe actual values using appropriate tools and define operational limits.

## 7. Limitations of Drift Detection

Terraform can only detect differences that the provider can read and represent. Therefore, a plan with no changes should not be treated as absolute proof that every infrastructure attribute is correct.

Common limitations include:

- The provider does not support reading or managing an attribute.
- The identity running the plan lacks read permissions, leading to incomplete data or refresh errors.
- The API returns a normalized value that differs from the representation in configuration.
- Some attributes are marked computed or are self-managed by the service.
- Changes occur after the refresh time or between the plan and apply steps.
- Resources managed by an external controller have dynamic lifecycles and fluctuating values.
- The API has eventual consistency lag or temporary read results do not reflect the latest change yet.

If refresh encounters permission errors or API errors, do not interpret the absence of reported drift as "no drift". Read errors must be resolved before trusting the result.

For critical systems, combine Terraform plan with cloud configuration monitoring, audit logs, policy enforcement, and dedicated security tools. These tools can detect changes outside Terraform or attributes that the provider does not fully track.

## 8. Automating Drift Checks in CI/CD

Drift should be checked periodically, not only when the team prepares for a release. A scheduled pipeline can run plan on the main branch with the appropriate backend, workspace, variables, and identity for the environment.

Example:

```bash
terraform init -input=false
terraform validate
terraform plan -detailed-exitcode -no-color
```

With `-detailed-exitcode`, Terraform returns:

| Exit Code | Meaning |
|---|---|
| `0` | Plan succeeded with no changes |
| `1` | Error generating plan |
| `2` | Plan succeeded with changes |

Exit code `2` only indicates that there are proposed changes; it does not automatically classify all changes as drift. The pipeline needs to run from approved source code and use stable inputs to reduce noise from undeployed code changes.

If the goal is to observe discrepancies between state and actual infrastructure, you can run:

```bash
terraform plan -refresh-only -detailed-exitcode -no-color
```

Refresh-only results help identify changes that need to be synchronized into state. The pipeline can generate an alert or issue for the owner instead of automatically applying. Whether to update state or modify infrastructure should be decided according to organizational policy.

A reference monitoring workflow:

```mermaid
flowchart TD
    A["Scheduled check"] --> B["Select correct commit and environment"]
    B --> C["Verify account, role, and backend"]
    C --> D["Refresh and generate plan"]
    D --> E{"Any differences?"}
    E -->|No| F["Record successful check"]
    E -->|Yes| G["Save plan and create alert"]
    G --> H["Owner analyzes root cause"]
    H --> I{"Is change accepted?"}
    I -->|Yes| J["Update code via pull request"]
    I -->|No| K["Review remediation plan"]
    J --> L["Plan and apply via CI/CD"]
    K --> L
    L --> M["Re-verify drift"]
```

Do not automatically apply every plan that has changes just to make drift disappear. A plan might delete data, replace a database, or revoke permissions required by an application. Alerting and review are necessary steps before taking impactful action.

## 9. Preventing Drift through Process and Architecture

Detecting drift tells the team what happened. Preventing drift reduces how often configuration is changed outside the workflow.

Measures include:

- **Manage changes through Git:** every long-term infrastructure change needs a commit, review, and history.
- **Restrict manual edit permissions:** grant only necessary console permissions; break-glass permissions should be time-bound and audited.
- **Use pipelines as the standard deployment path:** avoid having multiple scripts or teams modify the same resource without coordination.
- **Separate ownership:** clearly define whether IaC, autoscaling, a controller, or a specific team manages each attribute.
- **Enable audit logs:** record the identity, API call, and timestamp of changes.
- **Run periodic checks:** run plan or drift detection tools on a schedule matching the criticality level.
- **Enforce policies:** use policy as code or cloud guardrails to prevent non-compliant configurations.
- **Manage exceptions:** every emergency change needs an owner, reason, and expiration.
- **Review providers and modules:** upgrade versions in a controlled manner to avoid unexpected differences.

If multiple systems have permissions to manage an attribute, the team must agree on a source of truth. For example, Terraform can manage the min/max of an Auto Scaling group while the autoscaling service adjusts desired capacity. This division must be reflected in code and documentation.

## 10. Handling Drift on Stateful or Critical Resources

Drift on certain resources can have far greater consequences than ordinary metadata changes.

### 10.1. Databases

Changes to database parameters, engine versions, subnet groups, or backup policies can affect performance, availability, and recoverability. If a plan proposes replacing a database, the team must check snapshots, replication, maintenance windows, and rollback options before applying.

### 10.2. Storage

Changes to bucket policies, versioning, encryption, or lifecycle rules can expose data or alter retention periods. Do not automatically reconcile without understanding the impact on data and compliance requirements.

### 10.3. IAM and Networking

Drift in IAM policies or security groups can broaden access permissions. Determine whether the change is an emergency exception, evaluate audit logs, and restore through an approved workflow. Do not rely solely on rule names or descriptions to conclude safety.

### 10.4. Resources with Autoscaling or Controllers

If a controller is designed to modify attributes continuously, clearly define which fields Terraform owns and which fields the controller owns. Use `ignore_changes` selectively or use an appropriate interface, while monitoring actual values with operational tooling.

## 11. Checklist for Handling a Drift Detection

When a pipeline or operator detects drift, the following checklist can be used:

- [ ] Verify the correct account/project, region, backend, and workspace.
- [ ] Verify the identity running the plan has sufficient permissions to read resources.
- [ ] Identify the resource address and modified attributes.
- [ ] Compare current configuration, state, and actual data.
- [ ] Check audit logs to find the person or system that made the change.
- [ ] Determine whether the change was approved or is an emergency exception.
- [ ] Assess impacts on security, data, cost, and dependent services.
- [ ] Decide to restore, accept and update code, or maintain a time-bound exception.
- [ ] Generate a new plan and review create, update, replace, or delete actions.
- [ ] Apply through an approved workflow if infrastructure changes are needed.
- [ ] Re-verify state and infrastructure after remediation.
- [ ] Record the root cause and preventive measures.

## 12. Common Mistakes When Managing Drift

- **Treating every change as an error:** some attributes are self-managed by controllers or services by design.
- **Only refreshing state and assuming drift is fixed:** refresh-only updates state; it does not bring infrastructure back to the configuration in code.
- **Applying a plan without reading actions:** a plan may replace or delete critical resources.
- **Editing the cloud directly without updating code:** drift will reappear in the next plan.
- **Using `ignore_changes` too broadly:** hides changes that need to be detected and reviewed.
- **Ignoring read permission errors:** a plan missing data does not prove resources have not drifted.
- **Running plan on the wrong workspace or account:** results may not reflect the environment being monitored.
- **Scheduled auto-apply:** can cause outages or data deletion before drift is investigated.
- **Not documenting exceptions:** emergency changes turn into uncontrolled configuration.
- **Not re-checking after remediation:** the team does not know whether configuration has converged or drift remains.

## Conclusion

Drift is the discrepancy between the desired IaC configuration and actual infrastructure; Terraform state is the layer recording the state known to the tool. A normal plan refreshes data from the provider and proposes how to bring resources back to the declared configuration, while a refresh-only plan focuses on updating state to match reality. When drift is detected, the team needs to verify the environment, root cause, and attribute ownership before deciding to restore, accept the change by updating code, or maintain a time-bound exception. Combining periodic plans, audit logs, least privilege, policies, and reviews keeps code, state, and infrastructure consistent while respecting attributes intentionally managed by other systems.