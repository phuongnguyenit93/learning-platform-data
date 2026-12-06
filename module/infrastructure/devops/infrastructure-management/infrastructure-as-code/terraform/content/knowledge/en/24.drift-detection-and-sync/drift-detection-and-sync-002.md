# Identifying Causes from Manual Edits, External Services, and Automated Policies

Drift occurs when the actual state of infrastructure differs from the state Terraform expects or has recorded. The discrepancy may come from an operator making direct edits in the cloud console, an external service automatically adjusting resources, or an automated policy changing configuration after Terraform applies. To handle it properly, you must identify **who or which system changed the attribute**, who owns that attribute, and whether the change behavior was intentional.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, drift detection is part of controlled infrastructure management. This lesson belongs to the **Drift and Synchronization** chapter and focuses on classifying causes from manual edits, external services, and automated policies; reading signals in plans and audit logs; determining the authoritative source; and choosing how to update configuration, state, or ownership so systems do not continuously overwrite one another.

## 1. What is drift and how does Terraform recognize it?

Drift is the difference between Terraform configuration, state, and the actual object on the target platform. An external change can cause an attribute to no longer match the value in the configuration. Terraform needs to re-read the remote object to recognize that difference.

There are three layers to distinguish:

- **Configuration:** HCL describing the desired state, including resource arguments, module inputs, and lifecycle rules.
- **State:** data Terraform uses to map resource addresses to remote objects and store observed attributes.
- **Remote infrastructure:** resources and attributes actually existing in the cloud or target service.

For example, the configuration declares an instance count of two, state records two instances, but an operator increases the count directly in the cloud to three. Remote infrastructure now differs from configuration and state; the next plan can detect the difference.

### 1.1. Three types of differences to recognize

| Type of difference | Example | Observable signs |
|---|---|---|
| Change outside configuration | Operator edits a tag or security rule in the cloud | Refresh observes a remote attribute differing from state |
| Terraform configuration change | Developer changes instance type in HCL | Plan shows an intended change relative to remote |
| State mapping discrepancy or absence | Resource deleted outside cloud, state still holds mapping | Refresh shows the object no longer exists; plan may propose recreating it |

Drift is commonly used to refer to changes outside Terraform, but during investigation you must distinguish external causes from changes introduced by HCL commits themselves. Otherwise, the team might misclassify a legitimate change in a pull request as an operational incident.

### 1.2. Terraform detects drift during plan

By default, Terraform refreshes resource information from the provider before generating a plan. Terraform compares the newly read remote state against the existing state and desired configuration, then computes the necessary actions.

Common command:

```shell
terraform plan
```

The plan may show:

- Remote attributes changed outside Terraform.
- A resource no longer exists on the target platform.
- HCL configuration wants to change an attribute.
- A resource needs in-place update or replacement.
- Changes depending on other resources in the dependency graph.

A normal plan does not automatically modify infrastructure. It lets operators inspect proposed actions before applying. However, a plan can reflect multiple sources at once: drift, HCL edits, provider behavior, fresh data sources, or state changes.

Not every object created externally automatically appears in a plan. Terraform primarily refreshes resources already managed in state. A new remote object without a state mapping generally needs to be imported or discovered through appropriate inventory/data sources.

### 1.3. Refresh does not equal configuration synchronization

Refresh helps Terraform re-read information from remote objects. It does not decide whether an external change is valid or should be reverted.

Two common handling paths:

- **Reconcile infrastructure:** keep HCL as the desired source and apply to bring infrastructure back to the declared configuration.
- **Adopt external change:** confirm the external change is intentional, update HCL or module inputs so Terraform continues managing it at the new value.

In cases where you only want to update state to reflect remote reality without altering infrastructure, refresh-only mode can be used. This is a separate operation requiring review because it changes the state baseline Terraform will use for future plans.

## 2. First cause group: manual edits by operators

Manual edits occur when users modify resources directly through the cloud console, CLI, API, or another administrative tool without updating the corresponding Terraform code.

Examples:

- Changing an instance type to resolve a performance incident.
- Opening an additional inbound rule on a security group.
- Modifying tags for cost allocation.
- Increasing disk capacity from the console.
- Adjusting instance count in an Auto Scaling Group.
- Changing policies, encryption, or backup configuration.

### 2.1. Why do manual edits cause drift?

Suppose Terraform manages a security group:

```hcl
resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

An operator opens port 22 from an administrative network range using the console. The remote security group now has an extra rule, but HCL does not describe it. The next plan may propose deleting the out-of-band rule to return the security group to its declared state.

If the rule was opened during incident response, applying immediately could close access that the operations team still needs. Before reconciling, you must verify the reason, who made it, the expiration time, and who is accountable for the change.

### 2.2. Signs of manual changes

Several useful signals:

- The plan shows a changed attribute, yet recent HCL commits did not touch that attribute.
- Cloud audit logs record an action from an individual user or admin role.
- The change timestamp coincides with an incident, ticket, or change request.
- The console shows a value different from the configuration.
- A resource drifts in only one environment, even though modules and inputs across environments are similar.

You cannot conclude from a plan alone that a change was manual. You must cross-check audit trails, cloud activity logs, change tickets, and owner records.

### 2.3. How to handle manual edits

After verification, choose one of the following paths:

1. **Unapproved change:** restore the configuration per HCL after confirming no operational dependencies remain; review the plan, then apply.
2. **Approved change to be retained:** update HCL or input variables to describe the new value; review and apply through the standard process.
3. **Temporary change for incident mitigation:** record the expiration time, accountable owner, and rollback method; avoid letting temporary exceptions become unmanaged configuration.
4. **Resource needing ownership transfer:** identify the new management system and update the Terraform management boundary.

Do not use an automated `apply` to revert every discrepancy before knowing the cause. For security, networking, database, or storage changes, an incorrect reconcile action can cause outages or data loss.

## 3. Tracing the source of change with evidence

A plan shows what difference Terraform sees, but is usually insufficient to conclude who caused the change. To determine the source, combine multiple sources of evidence.

### 3.1. Using a timeline to correlate

Build a timeline including:

- Time of the most recent Terraform apply.
- Time when a plan first detected drift.
- Time the remote attribute changed according to audit logs.
- Time when policy remediation or controller events ran.
- Most recent commit or release.
- Related incidents, tickets, or change requests.

If the remote attribute changed immediately after a policy remediation event, that is evidence worth inspecting. If the change coincides with an action by an individual role, cross-check tickets and the operator involved.

### 3.2. Cross-checking identity and actor

Audit logs can record:

- User or service principal.
- IAM role or workload identity.
- API action called.
- Resource ID and affected region.
- Request ID or correlation ID.
- Timestamp and operation outcome.

A service role is not necessarily a native cloud service; it may be used by a pipeline, controller, or internal automation. Map the role against registered systems and execution schedules.

### 3.3. Using plan to isolate attributes

Run `plan` and examine the differing attributes:

```shell
terraform plan
```

When you need to save the result for review:

```shell
terraform plan -out=drift-review.tfplan
terraform show -no-color drift-review.tfplan
```

Plan artifacts can contain sensitive data. Restrict access permissions, retention periods, and sharing. Do not expose plan or state files in public logs.

When comparing, note clearly:

- Resource address.
- Old attribute in state.
- Newly refreshed remote value.
- Desired configuration value.
- Action Terraform proposes.
- Actor or system likely to have changed the attribute.
- Supporting evidence and confidence level.

Do not conclude the drift source based on a single attribute or a single plan run.

## 4. Identifying the authoritative source for each resource and attribute

Terraform does not always need to own every field. Infrastructure can be managed by multiple systems, provided each piece has clear responsibility boundaries.

You can choose one of three models:

### 4.1. Terraform is the authoritative source

Terraform owns the resource and its primary configuration attributes. External changes must be reflected in HCL if approved, or reverted via apply if unauthorized.

Suitable for:

- Networking and security baselines.
- Storage encryption and access policies.
- Database configurations managed by the platform team.
- Resources whose lifecycles are controlled via pull requests.

### 4.2. A service or controller owns certain attributes

Terraform creates the resource and base configuration, while another service adjusts specific fields during operation.

Examples:

- Auto Scaling owns `desired_capacity`.
- HPA owns replica count.
- A policy engine owns certain compliance tags.
- A managed service owns computed values or runtime metadata.

In this model, clearly identify which fields Terraform ignores or only reads. `ignore_changes` can be used for specific intentional attributes, but its scope must be reviewed and the owner documented.

### 4.3. Resource transferred to another management system

If a resource is no longer within Terraform's scope, establish a plan to transfer ownership. Depending on the situation, you can:

- Move the resource to another module/state using a state migration workflow.
- Use `terraform state rm` to remove the state mapping without deleting the remote object, after confirming the new system has taken over.
- Keep the resource outside Terraform and use a data source to read information if only references are needed.
- Use import to take ownership back into Terraform if ownership returns.

Do not use `state rm` as a routine way to handle drift. This command only removes the mapping from state; it does not delete the resource and does not resolve ownership conflicts if another system has not taken over.

## 5. Choosing how to synchronize after identifying the cause

Once the change source and owner are known, choose the appropriate action.

| Investigation finding | Appropriate action |
|---|---|
| Unapproved manual edit | Confirm no dependencies remain, review plan, then reconcile to HCL |
| Approved manual edit to be retained | Update HCL/module inputs, review, then apply |
| Autoscaling service owns desired capacity | Keep min/max and base configuration in Terraform; consider `ignore_changes` on the exact field |
| Policy adds mandatory tags | Sync tags in HCL or define tag ownership and ignore the exact scope |
| Policy modifies security configuration | Update HCL per policy; confirm policy and Terraform describe the same state |
| Resource deleted in cloud | Determine whether recreation is needed; assess impact and dependencies before applying |
| New resource created externally | Identify owner; import if Terraform takes over, or leave under another system's management |
| Resource transferred to another controller | Transfer ownership systematically, updating state and configuration accordingly |

### 5.1. Reconcile to Terraform configuration

If Terraform is the authoritative source and the drift is unapproved, a normal plan will propose bringing the resource back to the desired configuration.

Workflow:

1. Confirm the change source and owner.
2. Check whether the resource is currently relied upon by another system.
3. Read the plan and related dependencies.
4. Evaluate updates, deletes, or replacements.
5. Review and approve.
6. Apply per process.
7. Re-run `plan` to confirm a stable state.

Do not auto-apply if the drift involves security groups, routes, databases, storage, or resources that could cause outages.

### 5.2. Adopt the change into HCL

If an external change is approved, update the configuration so Terraform describes the new desired state.

For example, a security group was approved to allow HTTPS from a new CIDR. Update HCL, review the pull request, and run `plan` to confirm Terraform no longer tries to remove that rule.

Do not manually edit state to make a plan disappear while HCL still describes the old value. State is not where desired configuration is maintained; HCL and module inputs are the declarative source.

### 5.3. Refresh-only when updating the state baseline is needed

If a remote change is accepted and the goal is to update state to reflect remote reality without changing infrastructure, create a refresh-only plan:

```shell
terraform plan -refresh-only
```

After review, run:

```shell
terraform apply -refresh-only
```

A refresh-only apply updates state according to information the provider reads from remote objects; it does not perform the infrastructure configuration changes that a normal apply would propose.

Before using it, understand that the new state baseline will be used in subsequent plans. If HCL still declares the old value, a subsequent normal plan can still propose returning infrastructure to the HCL value. Refresh-only does not replace updating configuration or defining ownership.

## 6. Using lifecycle ignore_changes intentionally

`ignore_changes` allows Terraform to ignore certain attribute changes when planning updates for a resource. This is appropriate when an external system is designated to manage a specific attribute.

Example:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

In this example, Terraform still manages the Auto Scaling Group and its other attributes. It ignores differences in `desired_capacity` so the scaling service can adjust based on load.

### 6.1. When should it be used?

Use `ignore_changes` only when:

- The attribute is genuinely managed by another system.
- The owner and change responsibility have been defined.
- Ignoring drift creates no security or compliance risk.
- There is a way to monitor that attribute in the authoritative system.
- The team understands how initial configuration and subsequent updates are handled.

### 6.2. Risks of overly broad usage

If you ignore the entire `tags` map, Terraform may fail to detect tag changes the team needs to control. If you use `ignore_changes` for many attributes, the plan may look stable while remote configuration has diverged from requirements.

Do not use `ignore_changes = all` to mask all drift unless the resource is explicitly designed for initial creation only with full management handed off to another system. Doing so reduces Terraform's ability to detect future changes.

`ignore_changes` is not an API authorization mechanism. Other users or services still need cloud permissions to modify the resource; the lifecycle rule only affects how Terraform plans.

## 7. Preventing drift loops between Terraform and automation

A drift loop happens when Terraform and an automated system continuously overwrite the same attribute.

Example:

```mermaid
flowchart TD
    A["Terraform apply: desired_capacity = 2"]
    B["Autoscaling increases desired_capacity = 4"]
    C["Terraform plan detects difference"]
    D["Terraform apply resets desired_capacity = 2"]
    E["Autoscaling increases desired_capacity = 4 again"]
    A --> B --> C --> D --> E --> B
```

To prevent loops:

1. Define a single owner for each mutable attribute.
2. Express policy and automation requirements in the module interface.
3. Use narrowly scoped `ignore_changes` if the external service genuinely owns the field.
4. Avoid having multiple controllers manage the same resource or field.
5. Monitor audit logs to see which controller wrote changes.
6. Check `plan` after changing ownership.
7. Document expected drift behavior so operations teams do not misclassify it as an incident.

Terraform state locking protects state write operations across Terraform processes when supported by the backend. It does not lock cloud APIs and does not stop a controller or user from modifying resources while Terraform is planning/applying. External systems must be coordinated through separate mechanisms.

## 8. Establishing a periodic drift detection workflow

Drift can emerge hours or days after an apply. Therefore, teams should detect it periodically rather than waiting for the next deployment.

A workflow can include:

- Running scheduled plans per root module and workspace.
- Using the same backend, provider lock file, and reviewed module sources.
- Storing plans/logs in an access-controlled location.
- Classifying changes by resource, attribute, and environment.
- Sending alerts to owners when unexpected changes are detected.
- Linking findings to audit logs, tickets, or automation events.
- Tracking the time from when drift appears until it is resolved.
- Not auto-applying every plan that detects drift without an explicit approval policy.

### 8.1. Using exit codes to classify plan results

In automation, you can use:

```shell
terraform plan -detailed-exitcode
```

Common exit codes:

| Exit code | Meaning |
|---|---|
| `0` | Plan succeeded with no changes to perform |
| `1` | Error while generating plan |
| `2` | Plan succeeded with changes |

Exit code `2` does not guarantee drift occurred. It may also stem from HCL or dependency changes. The pipeline must parse plan output or plan data to classify the cause before opening an incident or creating an approval request.

### 8.2. Refresh-only plans in scheduled checks

If the goal is to observe external changes without planning infrastructure reconciliation, you can use:

```shell
terraform plan -refresh-only
```

This output helps review differences between state and remote objects. Do not auto-apply a refresh-only plan without confirming those changes are valid and should update the state baseline.

### 8.3. Protecting plans and logs

Plans, state, and logs may contain internal resource names, network configurations, sensitive outputs, or secret data. The drift detection workflow must:

- Restrict artifact read permissions.
- Avoid posting full plans in public channels.
- Set appropriate retention periods.
- Mask or restrict sensitive outputs.
- Record the commit, workspace, backend, and plan timestamp.
- Use the exact plan artifact when applying is needed, rather than reusing an old plan after remote state has changed.

## 9. Drift occurring between plan and apply

Even when a plan was just reviewed, remote infrastructure can still change before apply. For example, autoscaling adjusts capacity or policy remediation modifies a security group during that window.

A plan artifact is built from a state snapshot and remote observations at plan time. If state or remote objects change, Terraform may reject applying the saved plan because state has changed; in some situations, out-of-band changes can still occur after the plan is created.

When significant changes occur between plan and apply:

1. Stop using the old plan if it no longer represents the current state.
2. Refresh and generate a new plan.
3. Cross-check the new changes against audit logs or controller events.
4. Re-review proposed actions and approve per process.
5. Apply the new plan once confirmed.

Do not assume a state lock prevents changes from the cloud console or automation. Locks only coordinate Terraform state operations according to backend capabilities.

## 10. Common mistakes when investigating drift

| Symptom | Possible cause | Remedy |
|---|---|---|
| Plan wants to delete a newly added tag | Policy or auto-tagger added a tag outside HCL | Identify the tag owner; update HCL or ignore the exact attribute |
| Desired capacity keeps changing | Autoscaling and Terraform both manage the field | Assign `desired_capacity` ownership to autoscaling and configure appropriate lifecycle |
| Plan wants to close a security rule | Operator or remediation modified the rule | Cross-check audit logs, tickets, and security requirements before reconciling |
| Resource recreated after cloud deletion | Resource still in state and HCL | Confirm whether to restore the resource or transfer ownership |
| Manually created resource is missing | Resource not yet in state | Use inventory/data source or import after identifying owner |
| Plan exits with code 2 without drift | HCL or dependencies changed | Compare commits and plan to classify |
| Refresh-only leaves state different from before | Remote values accepted as new baseline | Verify HCL and owner before running a normal plan |
| Drift recurs after every apply | Another automation keeps editing the same field | Define a single owner and resolve reconciliation conflicts |
| Unknown actor changed the resource | Audit logs missing or short retention | Add audit logging, correlation, and ownership metadata |
| Applying an old plan fails | State changed after plan creation | Refresh, create a new plan, and re-review |

## 11. Drift investigation and synchronization workflow

A controlled workflow can follow this order:

1. **Detect:** run `plan` or `refresh-only` plan and record differing resources/attributes.
2. **Scope:** identify the module, resource address, workspace, and environment.
3. **Gather evidence:** cross-check audit logs, cloud activity, controller events, commits, and change tickets.
4. **Classify source:** manual edit, managed service, automation/policy, HCL change, or state mapping.
5. **Determine owner:** decide whether Terraform, an external service, or a controller is responsible for the resource/field.
6. **Choose action:** reconcile, adopt into HCL, refresh-only, narrowly scoped `ignore_changes`, or transfer ownership.
7. **Review impact:** inspect plan, dependencies, replacements, downtime, and security/data impact.
8. **Execute with approval:** apply or update state per process.
9. **Post-change observation:** re-run `plan` and check whether controllers/policies continue modifying the field.
10. **Record lessons learned:** update module contracts, ownership documentation, auditing, and drift detection schedules.

## 12. Second cause group: external services modifying resources automatically

Some cloud services are designed to adjust resource attributes or counts during operation. This is normal service behavior, not necessarily a manual edit.

Examples:

- Auto Scaling changing EC2 instance counts based on load.
- Kubernetes Horizontal Pod Autoscaler changing replica counts.
- Managed databases automatically adjusting storage or maintenance attributes per service configuration.
- Load balancers or networking services updating endpoints and allocated addresses.
- Backup services updating metadata or backup status.
- Another deployment system managing images, replicas, or runtime configuration.

### 12.1. Auto Scaling changing desired capacity

Suppose Terraform declares an Auto Scaling Group with desired capacity equal to two:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 6
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids
}
```

When load rises, a scaling policy may increase desired capacity to four. Terraform refresh reads the new value; if HCL still declares two, the plan may propose reverting desired capacity back to two.

This is an ownership conflict: Auto Scaling needs authority to decide instance count based on load, while Terraform is declaring a fixed value.

If Auto Scaling is the authoritative system for desired capacity, let Terraform manage foundational attributes such as min/max and networking, while the scaling service manages desired capacity:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 6
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

`ignore_changes` instructs Terraform to ignore differences on the specified attribute when planning resource updates after creation. It does not automatically hand resource management to the scaling service; the team must still explicitly define which service is responsible for changing that attribute.

Do not ignore the entire resource or multiple attributes just to make the plan drift-free. Limit `ignore_changes` strictly to the attribute managed by the external system and document the owner.

### 12.2. Kubernetes controllers and GitOps

In Kubernetes, a controller such as a Horizontal Pod Autoscaler can update workload replica counts. If Terraform also continuously declares a fixed replica count, the two systems can overwrite each other's values.

Similarly, a GitOps controller can continuously apply manifests from a repository. If Terraform and GitOps manage the same resource or the same field, they can create a reconciliation loop.

Organizational principles:

- Designate a single authoritative system for each resource or field.
- Draw a clear boundary between base infrastructure managed by Terraform and workloads managed by GitOps/controllers.
- Avoid having two tools write to the same attribute without an explicitly designed coordination mechanism.
- If Terraform only needs to provision clusters or namespaces, consider letting workload tools manage deployments and replicas.

### 12.3. Changes made by managed services

Managed services can automatically update certain attributes or metadata during their operational lifecycle. For example, the platform may assign endpoints, maintenance status, associated IDs, or system-allocated metadata.

Distinguish between:

- **Computed attribute:** the provider reads the value from the remote service; HCL typically does not set this value.
- **Configurable attribute:** the operator can set the value and Terraform can manage it.
- **Service-managed attribute:** the service determines the value within configured bounds or declared policies.

Read the resource schema and documentation to learn which attributes are computed, optional/computed, or require explicit configuration. Do not attempt to override a service-managed attribute if provider documentation states that the value is allocated or adjusted by the service.

## 13. Third cause group: automated policies and remediation tools

Automated policies can affect resources in two main ways:

- **Preventive control:** blocks operations that do not satisfy policy before a change is accepted.
- **Corrective control:** modifies resources after a violation is detected or after a change is performed.

Preventive controls usually produce API errors or apply failures; corrective controls can modify resources after Terraform applies and create drift in the next plan.

### 13.1. Automated tagging policies

An organization may use policies or automation to add `CostCenter`, `Owner`, or `ComplianceScope` tags to new resources. Terraform creates the resource with tags in HCL, and then the automated system appends missing tags.

If Terraform manages the entire tag map and the configuration omits the policy-added tags, the plan may propose removing those tags. On the next run, the policy may re-add them, resulting in a recurring cycle of changes.

How to handle:

1. Identify which tags are set by Terraform and which are added by the organization.
2. If policy tags are mandatory requirements, consider adding those values to HCL or module inputs so both sides align.
3. If the policy genuinely owns a specific tag, evaluate `ignore_changes` at the appropriate attribute scope.
4. Confirm the policy does not modify other tags that Terraform needs to control.
5. Monitor plans after policy remediation runs.

### 13.2. Security policies and compliance configurations

For example, automated policies can:

- Enable storage encryption.
- Block public access.
- Enable logging or monitoring.
- Enforce minimum backup retention.
- Modify security groups to remove prohibited rules.
- Enable a protection setting on a managed database.

If a policy only blocks invalid configurations, `terraform apply` may fail immediately. If a policy modifies the resource after creation, Terraform may detect drift on the next refresh.

Determine whether the policy is a mandatory requirement source or merely a remediation safety net. If the policy represents an organizational standard, express that requirement in modules and input validation whenever possible. Letting Terraform repeatedly apply a configuration that gets corrected by policy produces unstable and hard-to-control plans.

### 13.3. Configuration management and security agents

Tools such as configuration management, patch management, security agents, or startup automation can modify OS configuration, agents, metadata, or cloud attributes through APIs.

Not every runtime change is modeled by the provider as a resource attribute. Only attributes present in the schema and refreshed by the provider can appear directly in a plan.

When drift does not appear in Terraform, you still need to check observability systems and audit logs. Terraform does not replace inventory, configuration management, cloud monitoring, or security compliance tools.

## Checklist

- [ ] Identified differences between HCL, state, and remote infrastructure.
- [ ] Distinguished external drift from configuration changes in commits.
- [ ] Identified the relevant resource address, workspace, and backend.
- [ ] Checked audit logs, actor, service role, and change timestamp.
- [ ] Checked events from autoscaling, managed services, controllers, or GitOps.
- [ ] Checked preventive and corrective policies.
- [ ] Identified owners for resources and any contested attributes.
- [ ] Distinguished computed attributes from configurable attributes.
- [ ] Decided to reconcile, adopt, refresh-only, or transfer ownership.
- [ ] `ignore_changes` applies only to attributes managed by external systems.
- [ ] Did not apply a plan just to clear drift without understanding the source of change.
- [ ] Generated a new plan if remote/state changed after the reviewed plan.
- [ ] Verified state after apply or refresh-only.
- [ ] Checked that automation does not create reconciliation loops.
- [ ] Protected plans, state, logs, and audit evidence.

## References

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform Language: Resource Lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform Language: ignore_changes](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle#ignore_changes)
- [Terraform CLI: state](https://developer.hashicorp.com/terraform/cli/commands/state)
- [Terraform Language: State](https://developer.hashicorp.com/terraform/language/state)
