# Dividing Responsibilities When Importing Resources Managed by Another Tool

## Import is transferring management authority, not just adding a state line

In practice, a cloud resource may already have been created and operated by another tool before a project adopts Terraform. For example, a VPC created with CloudFormation, a bucket managed by Pulumi, a VM provisioned by Ansible, or a resource created manually in the cloud console. When bringing that resource into Terraform, the team must decide which system will be the source of truth and which tool is responsible for modifying its lifecycle.

Terraform import binds an existing object on the platform to a resource address in Terraform state. Neither the `import` command nor an `import` block automatically disables the old tool, deletes the old configuration, or transfers operational responsibility from the previous system. If the old tool continues reconciling or applying changes to the same object, Terraform and the old tool may repeatedly overwrite each other.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, importing resources managed by another tool must go hand-in-hand with dividing ownership. Each object needs one system clearly responsible for writes and lifecycle control. Other systems can read information or consume outputs, but should not co-manage changes on the same resource without an explicitly designed coordination mechanism.

## Distinguishing import, discovery, and continuing with the old tool

Not every resource Terraform can see needs to be imported. Determine whether Terraform genuinely needs to own the resource lifecycle or merely needs to know its information.

| Approach | What does Terraform do? | When appropriate |
|---|---|---|
| Import into a resource | Binds an existing object to a resource address in Terraform state for Terraform to manage | The team decides to transfer change and lifecycle management to Terraform |
| Data source | Reads resource information without assuming lifecycle ownership of that object | Another tool remains the owner; Terraform only needs an ID, endpoint, or attribute |
| Consume outputs from another system | Uses values published via API, remote state, parameters, or a registry | Integration is needed without querying or managing the resource directly |
| Keep the old tool | The current tool continues managing and modifying the resource | No safe handover plan exists yet or ownership boundaries remain unclear |

For example, a Terraform application needs to deploy instances into a subnet managed by the network team. If the network team remains responsible for the VPC and subnets, the application root module only needs to receive `subnet_id` via an input or read information using a data source. Importing the subnet into the application state blurs responsibility boundaries and risks two states managing one object.

Conversely, if the team decides to transfer VPC management from CloudFormation to Terraform, a plan is needed for CloudFormation to stop managing the VPC while keeping the real object intact. Only then does Terraform accept the binding into state and become the sole place executing approved changes.

## Determining ownership before import

Before running commands, list the resources planned for transition and answer the ownership questions.

### Who is the current owner?

Record the tool that created the resource, the stack or project containing it, the active configuration, the responsible team, and the pipelines with write permissions. Do not rely solely on tags or resource names; inspect the configuration and deployment history of the source tool.

### Who will be the owner after cutover?

Identify the target Terraform root configuration, backend, workspace, provider account/region, and the team responsible for review/apply. Specify who is allowed to modify the resource, who approves changes, and which systems are permitted to run automatically.

### Does any other tool continue reconciling?

Check scheduled jobs, controllers, pipelines, stack deployments, policy engines, and manual operational tasks. A tool can continue modifying a resource even after a team deletes a configuration file from a repository. Stop or reconfigure all relevant write streams before declaring that ownership has transferred.

### Is ownership scope the entire resource or only part of it?

Some tools manage the entire resource; others manage only attributes or sub-configurations. Terraform typically manages a resource according to the provider schema, so if another tool continues writing attributes of the same object, both sides may conflict. Define clear enough boundaries so only one system controls that resource.

### Can handover happen without deleting the resource?

Verify whether the old tool has a mechanism to retain, detach, or relinquish a resource. For example, removing a resource from a CloudFormation template may default to deleting the resource depending on its type and deletion policy. Use the appropriate retain policy or detach procedure, verify impacts beforehand, and ensure dependent resources are not deleted along with it.

## Responsibility assignment matrix

A simple ownership table prevents two systems from controlling the same object:

| Task | Source tool | Terraform after cutover | Operations team |
|---|---|---|---|
| Creating new resources | Stopped for handed-over scope | Responsible per configuration | Reviews and approves |
| Modifying attributes | No longer reconciles transferred resources | Responsible via plan/apply | Checks impact |
| Reading state | May retain history or audit logs | Reads via provider/state | Cross-checks and monitors |
| Deleting resources | Must not auto-delete after relinquish | Per lifecycle and approved workflow | Approves destructive actions |
| Backup/retention | Per agreed data policy | Per assigned state/resource policy | Ensures compliance and recovery |
| Incident response | Provides history and handover details | Provides state/plan and apply logs | Coordinates response |

This is an example assignment; actual responsibilities should be documented in the organization's runbooks or change procedures. The essential point is never letting an old pipeline keep writing to the resource after Terraform becomes the owner.

## Preparing the resource and target Terraform configuration

Import does not produce a complete HCL configuration. Before importing, create the resource block with the planned address and desired attributes.

For example, an existing S3 bucket being handed over to Terraform:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}
```

The Terraform address is `aws_s3_bucket.application_logs`; the bucket name is the AWS identifier and also the import ID in this example. Import IDs are not always equal to display names or ARNs. Each resource type has its own ID rules; some resources use composite IDs made of multiple parts. Always check the import documentation of the provider in use.

Before importing, verify:

- The resource exists in the right account, project, and region.
- The provider configuration in the root module points to the right identity and region.
- The resource type matches the actual object type.
- The resource address is unique in the target state.
- The import ID matches the provider's format.
- HCL reflects current attributes or the approved desired state.
- The target backend and workspace are verified, not an empty state or wrong environment.

Do not import the same object into multiple addresses or multiple active independent states. A remote object needs one primary management binding; creating multiple bindings can cause inconsistent actions across plan/apply runs.

## Using import blocks to declare adoption

Starting in Terraform 1.5, you can describe the import operation using an `import` block in configuration. This brings resource adoption into the standard plan/review/apply workflow.

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

Run plan:

```bash
terraform plan -out=import-logs.tfplan
```

The plan shows the import action into the specified address. At the same time, Terraform may propose attribute updates if the HCL configuration differs from the actual state read by the provider. Therefore, do not treat the import line as proof that apply will only change state. Review the entire plan to confirm there are no unexpected updates, replacements, or destroys.

After approval, apply that exact saved plan:

```bash
terraform apply import-logs.tfplan
```

Once import completes and the binding is in state, the import block can be removed from configuration after the onboarding process is finished and change trails are recorded per project standards. The resource block must remain so Terraform continues managing the resource.

## Using the terraform import command

Another option is using the CLI command:

```bash
terraform import \
  aws_s3_bucket.application_logs \
  company-production-application-logs
```

The resource block must be declared beforehand so Terraform knows the address and provider configuration. This command reads the object from the provider and writes the binding into the current state. It does not auto-generate HCL and does not automatically reconcile differences between configuration and reality.

After importing via CLI, run:

```bash
terraform state show aws_s3_bucket.application_logs
terraform plan
```

Inspect state to confirm the right object, then review the plan to catch changes HCL is requesting. If the plan proposes updates or replacements, determine the cause before applying.

Import blocks generally fit reviewed workflows better because the import action appears in the plan and can be saved as an artifact. The `terraform import` command can be convenient for one-off operations, yet requires the discipline of immediate readback and plan review after importing.

## Example handover from CloudFormation to Terraform

Suppose a log bucket was created by CloudFormation and now the platform team wants Terraform to manage it. The transfer does not just involve importing the bucket into the new state; CloudFormation must also stop controlling the bucket without deleting data.

### Before cutover

Record the stack, logical resource ID, bucket name, encryption, versioning, lifecycle policy, bucket policy, notifications, replication, and dependent resources. Determine which deletion policy or retain behavior the stack currently applies. Back up templates, parameters, stack outputs, and audit information per organizational procedure.

Pause pipelines updating the stack during the cutover window. If detaching the resource from the stack, use the retain/detach mechanism supported by CloudFormation and confirm the action will not delete the bucket. Do not simply remove the resource from the template and apply without knowing the deletion behavior.

### Terraform configuration

In the Terraform root configuration, declare the resource with the attributes to manage. Example:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

Related settings such as versioning, encryption, lifecycle, ownership controls, and policies may be separate resources or sub-resources depending on the provider schema. Inventory thoroughly so you do not inadvertently omit configurations the old stack was managing.

### Review and adoption

After CloudFormation has relinquished the bucket via the retain procedure, run the Terraform plan. Confirm the exact bucket is imported, there are no delete or replace actions, and all attribute changes are explained. Apply the approved saved plan, then inspect state and the real configuration on AWS.

### After cutover

Move pipelines, alerts, and runbooks to Terraform. Retain CloudFormation templates and history per audit policy, but prevent the old stack from continuing to update the bucket. If the old stack still manages other resources, inspect stack dependencies and outputs to ensure detaching the bucket did not cause unintended changes to the remaining resources.

## You do not always need to import an entire stack

A system may contain many resources with different owners and lifecycles. Do not import an entire stack simply because the resources were created together. Divide by responsibility:

- Network team manages VPCs, subnets, routes, and gateways.
- Security team manages security policies, keys, and roles.
- Application team manages workloads and service configurations.
- Data team manages databases, backups, and retention.

If a Terraform application only needs a subnet ID, receive the output from the network state or use a data source. Do not import the subnet into the application state if the network team remains the owner. If the team wants to migrate a subset of resources out of an old stack, verify the detach mechanism and remaining dependencies before executing.

Good boundaries typically align with ownership, blast radius, lifecycle, and approval workflows. Splitting too finely creates many states and pipelines that are hard to coordinate; lumping everything into one state makes permissions and change risk overly broad.

## Evaluating the plan after import

After importing, the plan is the most important step to confirm Terraform adopted the right resource and that HCL configuration fits.

| Signal in plan | Meaning | Action |
|---|---|---|
| Import into exact resource address, no other changes | Terraform acquired binding; config is compatible with read state | Verify state and ownership, then complete handover |
| Import accompanied by in-place update | HCL differs on some current attributes | Determine whether standardization is intentional or HCL needs adjustment |
| Import accompanied by replacement | An attribute forces recreation or resource type/config is incompatible | Stop; do not apply until impact is understood |
| Import accompanied by destroy | Config or dependency triggers a destructive action | Stop and investigate address, lifecycle, state, and module graph |
| No import action shown | Resource already in state, import block not loaded, or address/ID incorrect | Check backend, workspace, configuration, and current state |
| Provider cannot read object | Wrong ID, account, region, permissions, or resource type | Verify provider identity and import ID |

Do not use `-target` or ignore parts of the diff to hide unwanted actions. If the configuration does not accurately describe the resource, adjust HCL and generate a fresh plan to re-review.

## After import: who is responsible for what?

Once Terraform becomes the owner, hand over the entire operational process, not just the state binding.

| Responsibility | Tasks to complete |
|---|---|
| Configuration | HCL fully describes attributes Terraform is assigned to manage |
| State | Resource address, backend, workspace, and locking match the environment |
| Permissions | Credentials and IAM policies allow the right team/pipeline to execute changes |
| Pipeline | Old write jobs stopped; Terraform pipeline has plan review and approval |
| Monitoring | Alerts and dashboards reflect the new owner, while old history is preserved |
| Backup/retention | Data policies, snapshots, versioning, and recovery are maintained |
| Incident response | Runbook specifies how to check state, plan, drift, and rollback |
| Audit | Record timestamp, approver, source tool, ID, and cutover outcome |

Ownership transfer must be confirmed with relevant teams. A resource can be successfully imported yet not operationally handed over if old pipelines, alerts, or modification permissions remain un-updated.

## Handling dependencies and related resources

A resource may depend on resources still managed by the old tool. For example, Terraform manages an instance while subnets and security groups remain in the network stack. In this case, the Terraform consumer can obtain IDs via outputs or data sources; there is no need to import the entire dependency chain.

Conversely, if the imported resource has child resources or related configurations managed by the old tool, determine who will manage each part. For some services, providers model sub-configurations as separate resources; importing the parent while omitting child resources can cause the plan to propose deleting or altering related configurations. Inventory and plan review must cover dependent components, not just the primary object.

When migrating multiple dependent resources, import them in ordered groups and keep referenced IDs clear. Never let Terraform recreate a dependency still managed by the old tool, or let the old tool delete a dependency after Terraform has adopted a dependent resource.

## Rollback when handover fails

Rollback must restore ownership without accidentally deleting real resources or creating two co-writing owners.

A controlled rollback workflow:

1. Pause both the Terraform pipeline and the source tool's pipeline.
2. Determine whether Terraform only imported or also applied attribute changes to the resource.
3. Inspect state, plans, provider logs, and the object's actual status.
4. If Terraform only imported without modifying the resource, you can remove the binding from state via a reviewed `terraform state rm` procedure; this command does not delete the real object. Do not run it before verifying the address and state.
5. If Terraform already applied changes, evaluate each change and restore the appropriate state before handing authority back to the old tool.
6. Restore configuration/ownership in the source tool using its supported import/adopt or attach mechanism; do not re-enable the old pipeline before it accurately recognizes the current resource.
7. Run read-only/review plans on both sides to confirm the source tool is the sole owner and Terraform no longer proposes managing that object.
8. Record the cause, timestamp, state backups, and recovery actions.

`terraform state rm` only removes the binding from Terraform state; it does not delete the resource on the platform. If the resource block remains in HCL, the next plan may propose creating a new resource. Therefore, coordinate removing or adjusting Terraform configuration and stopping import blocks before returning management authority. Do not use `terraform destroy` to roll back an import if the goal is keeping the resource intact.

## Protecting state and handover information

State can contain sensitive values read from resources by the provider. During import and handover:

- Back up state before modifying bindings.
- Protect the backend with encryption, IAM, and state locking as supported by the service.
- Do not commit state, plan files, or credentials into repositories.
- Limit state read access to teams that genuinely need it.
- Do not send sensitive IDs, state outputs, or credentials over public channels.
- Store inventories, old/new owners, import IDs, resource addresses, backend/workspace, and approvals in an appropriate audit system.
- Retain old tool configurations and runbooks per organizational policy.

Import does not make state data any less sensitive. Transferring management authority must be accompanied by transferring access controls and state protection procedures.

## Sample cutover procedure

A practical sequence you can use for each resource group:

1. **Inventory:** identify remote object, provider type, import ID, account/region, and dependencies.
2. **Ownership review:** confirm current owner, new owner, write permissions, and which system will stop reconciling.
3. **Scope:** decide which resources to import, which stay with the old tool, and which only need data sources/outputs.
4. **Backup:** back up source state if applicable, old tool configurations, and metadata needed for audit.
5. **Freeze:** pause pipelines/jobs that could write to the resource during the cutover window.
6. **Relinquish:** use the old tool's retain/detach mechanism to preserve the resource and stop managing it.
7. **Prepare Terraform:** verify backend/workspace/provider, declare resource block and import ID.
8. **Plan import:** use import blocks or CLI per procedure; review every accompanying action.
9. **Apply:** apply only the approved saved plan when there are no unintended replacements/destroys.
10. **Verify:** inspect `state show`, the cloud object, key attributes, and a follow-up plan.
11. **Transfer operations:** hand over pipelines, monitoring, backups, runbooks, and approval permissions to the new owner.
12. **Close:** record the cutover, preserve old tool history, and confirm only one system retains write access.

## Common mistakes

**Importing without disabling the old tool.** The old tool continues reconciling and may overwrite Terraform. Transfer ownership and stop all pipelines/controllers writing to the same resource.

**Removing a resource from the old template without a retain policy.** The old tool may delete the real object when updating the stack. Check deletion/retention behavior and use the proper relinquish mechanism before cutover.

**Importing just because Terraform needs to read an ID.** If Terraform is not responsible for the resource lifecycle, use a data source or output. Import is not a discovery mechanism.

**Multiple states importing the same object.** This creates multiple independent bindings for the same remote object and can cause conflicts. Maintain only one primary managing state.

**Assuming import auto-generates HCL.** Import binds an object to a state address; operators still must declare the resource block and verify attributes.

**Applying immediately after import without reading the plan.** The plan may include updates, replacements, or destroys because HCL differs from actual state. Review all actions before applying.

**Importing in the wrong account, region, or workspace.** Terraform may read the wrong object or write the binding to the wrong environment's state. Verify provider identity, backend, and workspace before importing.

**Using destroy to undo an import.** Destroy will delete the real resource if the provider executes it successfully. If you only need to remove a binding, use a controlled `state rm` procedure and adjust HCL accordingly.

## Ownership transfer completion checklist

| Item | Pass criteria |
|---|---|
| Inventory | Resource type, import ID, account/region, and dependencies are known |
| Old owner | Source tool, stack, pipeline, and responsible team identified |
| New owner | Target root module, backend, workspace, and approvers designated |
| Boundaries | No two systems reconcile the same remote object |
| Retention | Old tool relinquishes resource without deleting the real object |
| HCL | Resource block reflects agreed attributes |
| Import | Exact address and ID; only one primary management binding |
| Plan | No unintended replacements/destroys; every diff explained |
| State | `state show` and backend/workspace confirm the right object |
| Operations | Pipelines, monitoring, backups, and runbooks handed over |
| Audit | Backups, approvals, history, and cutover outcomes recorded |

## Conclusion

When importing resources managed by another tool, the most critical task is determining who will be responsible for changes and the lifecycle after cutover. Terraform import only creates a binding between a remote object and a resource address in state; it does not automatically disable the old tool or transfer ownership. If Terraform only needs to read data, use a data source or output. If taking over management, inventory dependencies, verify backend/provider, coordinate freezing and relinquishing the resource in the source tool while preserving the real object, then import and review the plan. After verifying state and the resource, move pipelines, permissions, monitoring, and runbooks to Terraform to maintain a single write owner. This workflow prevents dual management, configuration conflicts, and accidental infrastructure deletion during handover.
