# Decommissioning Legacy Management Mechanisms After Verifying Handover

When bringing an existing system under Infrastructure as Code (IaC) management, organizations often have to transfer management authority from a legacy mechanism: manual operations in a cloud console, custom scripts, legacy pipelines, configuration tools, CloudFormation, ARM/Bicep, or another Terraform state. The transition does not end once new IaC code is written or an import command succeeds. You must verify that the new system has adopted the right resources, accurately describes actual configuration, operates stably, and can take responsibility for future changes.

Only after verifying the handover should you decommission the legacy management mechanism. Turning off the old tool too early can cost the team recovery capability or leave resources behind. Allowing both systems to continue applying can cause them to overwrite each other's configurations. Deleting an old stack or state without checking resource-deletion behavior can cause "cleanup" to wipe out live infrastructure or user data.

The goal of this workflow is a controlled transfer of management ownership: identifying resources and current owners, freezing changes, adopting resources into the new state, reconciling configurations, testing operations, transferring execution authority, and retiring the legacy mechanism in a non-destructive way.

## Distinguishing Decommissioning Management Mechanisms from Deleting Resources

This is the most critical distinction during handover.

| Action | Meaning | Desired Impact |
| --- | --- | --- |
| Halt legacy pipeline | Prevent old workflows from deploying further | Stop changes from the legacy system |
| Revoke legacy permissions or credentials | Revoke the identity used by the legacy tool | Prevent the old tool from continuing to edit resources |
| Remove resources from legacy state | Old system no longer claims management of those resources | Preserve resources in the cloud |
| Import into new IaC state | Create link between resource address in new code and real object | New system assumes management responsibility |
| Remove legacy configs or controllers | Eliminate unused code and deployment mechanisms | Reduce confusion and excess permissions |
| Destroy/delete resources | Delete real infrastructure objects | Execute only on a separate resource-decommission request |

Decommissioning a legacy management mechanism typically means stopping pipelines, revoking permissions, and having the old system release management of resources. It does not inherently mean deleting VMs, databases, networks, buckets, or stacks containing those resources.

For example, `terraform state rm` removes a binding from the current state without calling the provider to delete the real resource. Conversely, `terraform destroy` is designed to destroy resources managed by the configuration/state. These two actions serve completely different purposes.

For other management tools, check the exact semantics of `detach`, `forget`, `retain`, `remove`, or `delete` operations. Some tools delete managed objects alongside child resources; never infer behavior solely from button or command names.

## Risks of an Incomplete Handover

### Two Systems Managing the Same Resource

If the legacy tool and new IaC both hold apply permissions on a resource, they can continuously flip configurations back and forth. For example, an old pipeline sets replica count to 3 while new IaC code sets it to 5. Each run toggles the value, creating drift and obscuring the authoritative configuration.

This risk also appears when autoscalers, Kubernetes operators, service controllers, or scheduled scripts are present. Not every controller can be turned off; determine which system owns each attribute. IaC may manage base configuration while a runtime controller manages replica counts or dynamic state.

### Importing the Wrong Resource or Wrong Scope

A resource ID can exist across multiple accounts, regions, or projects. Importing into the wrong backend, workspace, or Terraform address can cause subsequent plans to alter the wrong resource. Verify account/project/subscription, region, resource ID, state key, and resource address before importing.

### New Code Does Not Reflect Current Configuration

Importing creates only the state link; it does not automatically write complete desired configuration. If HCL differs from reality, a post-import plan may propose updating, replacing, or deleting resources. Applying that plan before understanding differences can cause outages or data loss.

### Loss of Operational Audit Trail

If legacy logs, pipelines, and configuration repositories are turned off before saving change history, teams can lose evidence of who created a resource, why custom settings exist, or how past recoveries worked. Archive handover records and keep legacy configurations in read-only mode for an appropriate retention period.

## Defining Scope and Current Owners

Before making changes, list the resources within handover scope. Do not start by importing an entire account or project without identifying which resources belong to which application and who operates them.

### Building a Resource Inventory

For each resource, record at minimum:

| Field | Information to Record |
| --- | --- |
| Resource ID | Exact ID/ARN/resource name from the platform |
| Resource type | Network, VM, database, storage, IAM, load balancer, etc. |
| Account/project/region | Scope containing the resource |
| Business owner | Service, team, and accountable person |
| Current managing mechanism | Console, script, pipeline, stack, controller, or old state |
| Legacy address | Stack logical ID, Terraform address, or identifier in old tool |
| New IaC address | Resource address/module managing post-handover |
| Data status | Stateful/stateless, backups, retention, and dependencies |
| Change status | Whether changes are running or pending |
| Decision | Import, keep outside IaC, planned replacement, or separate retirement |

Inventory should pull from multiple sources: APIs/cloud inventory, legacy state, legacy configurations, tags, CMDB, or service catalogs. Sources may disagree. Mark the source and collection timestamp to avoid mistaking stale data for current state.

### Defining Ownership Boundaries

A resource may be shared among multiple applications. For instance, a VPC or cluster may be managed by the platform team while workloads inside belong to application teams. Do not import shared resources into a single application's state if doing so violates responsibility boundaries.

Partition scope into groups:

- Resources moving completely to new IaC.
- Resources remaining under specialized systems.
- Shared resources needing a platform-owned state/module.
- Resources scheduled for replacement or retirement in a separate project.
- Resources with unclear ownership requiring clarification before handover.

Do not force every object into Terraform solely to hit a high management percentage. Some resources are better managed by specialized services or controllers with distinct lifecycles.

## Preparing Before Adoption

### Preserving Legacy State and Evidence

Before freezing or modifying legacy mechanisms, save:

- Exports of current configurations or templates.
- Legacy state and state backups if the tool is stateful.
- List of resource IDs and key attributes.
- Versions of tools, plugins, providers, and modules currently in use.
- Pipeline definitions, schedules, and automated triggers.
- Deployment logs, change history, and approved exceptions.
- Backups/snapshots and restore instructions for stateful resources.
- Identities, roles, and credentials used by the legacy tool.

Exports and states may contain secrets or internal information. Store them in an encrypted repository with restricted access and a clear retention period. Never place state copies or secrets into the new IaC repository.

### Verifying Recoverability

For databases, volumes, object storage, and critical resources, verify the latest backups, retention periods, decryption keys, and restore workflows. If a restore has never been tested, log that as a pre-handover risk. Do not treat the mere existence of a snapshot as sufficient proof that data is recoverable.

### Identifying Ongoing Changes

Check whether any pipelines, scheduled jobs, autoscaling policies, operators, or scripts are updating resources during handover. Determine which changes are expected and which must pause.

For continuously changing systems, choose a maintenance window or freeze mechanism. If a full freeze is impossible, explicitly define which attributes each controller owns and how to sync the baseline at cutover time.

## Freezing and Transferring Change Authority

Before importing, prevent the legacy system from introducing unexpected changes.

A freeze workflow can include:

1. Announce the handover window and coordinator.
2. Disable automated schedules on legacy pipelines.
3. Block apply operations from legacy teams or service accounts.
4. Retain read and audit permissions during reconciliation.
5. Confirm no jobs or deployments are still running.
6. Collect a final baseline from APIs and the legacy tool.
7. Record timestamp, resource IDs, and freeze status.

You do not need to revoke all read permissions immediately. During reconciliation, the adopting team may need read access to legacy configurations or logs. However, write access must be locked to prevent two systems from controlling the resource simultaneously.

### When Legacy Controllers Cannot Be Stopped

Some controllers continuously reconcile state, such as Kubernetes operators or autoscalers. Rather than shutting them down indiscriminately, analyze field/attribute ownership and design boundaries:

- IaC manages clusters, node pools, or base configurations.
- Operators manage custom resources and application state.
- Autoscalers adjust replica counts within declared bounds.
- Secrets controllers sync secrets per separate policies.

Never let IaC continuously overwrite an attribute that another controller is authorized to adjust. Use supported ignore or ownership mechanisms with explicit justification, and document why that attribute sits outside IaC control.

## Adopting Resources into Terraform State

### Importing Does Not Generate Complete Configuration

Terraform import links a resource address in configuration to the ID of an existing object. Importing does not create a new resource and does not automatically sync all desired configuration. After importing, declare appropriate resource blocks and run `plan` to compare.

Example existing resource needing management:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"
}
```

You can use an `import` block:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Then run:

```bash
terraform init
terraform plan
```

The plan displays the import action and differences between configuration and the actual object. After review, apply the import plan to write the binding into state. Import ID syntax depends on resource and provider; consult documentation for the exact resource type and provider version.

### Using CLI Import When Appropriate

The general CLI command takes the form:

```bash
terraform import aws_s3_bucket.logs company-prod-logs
```

CLI import updates state to record the resource at the specified address; it does not auto-generate a full resource block in HCL and does not replace subsequent plan/review steps. After importing, run `terraform plan` to see whether configuration matches current state.

Never run import before confirming target backend, workspace, account, and region. One Terraform address should be managed by only one authoritative state. Importing the same remote object into multiple states causes conflicts and unpredictable behavior.

### Batch Importing Must Be Split into Small Groups

For large systems, never import hundreds of resources at once without verification. Split by dependency group or service:

1. Networking and shared foundation.
2. IAM roles/policies and workload identities.
3. Storage, databases, and backups.
4. Compute, load balancers, and application resources.
5. Monitoring, logging, and auxiliary resources.

The exact order depends on the dependency graph. After each group, verify state, plan, and operations before moving to the next group. Record resource IDs, Terraform addresses, and import results so you can resume or stop safely.

### Avoiding Confusing Import with State Migration

Importing is used when the new state lacks a binding to an existing resource. State/backend migration is moving existing state data to a new backend or location. The two operations serve different purposes.

If simply changing backends for the same state, Terraform provides mechanisms to migrate state when initializing the new backend properly. There is no need to re-import every resource if bindings in state are already complete. Conversely, when transitioning from a tool that does not use Terraform state, resource import or an equivalent adoption mechanism is typically required.

## Reconciling Configuration After Import

### Achieving a Stable Plan State

After importing, run `plan` and analyze each change. The initial goal is usually a plan proposing no unexpected changes. An empty plan or zero-action plan for the handed-over resource group is useful evidence, though you must understand its scope and attributes not read by the provider.

If the plan proposes update, replace, or destroy, do not apply simply to "make it clean." Find the cause:

- HCL does not match actual configuration.
- Provider version or schema differs from the legacy tool.
- Defaults or computed attributes are interpreted differently.
- An attribute changed outside Terraform during import.
- The resource was imported with the wrong ID or wrong account/region.
- Another controller manages part of the attributes.
- Legacy configuration had custom settings not yet recorded.

Adjust HCL or ownership boundaries, then re-run `plan`. For differences requiring real changes, create a separate change request, evaluate impact, and approve before applying.

### Checking Dependencies and References

Existing resources may be referenced by other systems via IDs, DNS, endpoints, ARNs, or static IPs. After importing, inspect outputs and data sources to avoid accidentally altering values workloads depend on.

Do not rename or replace resources merely to standardize structure at the exact time of handover. Separate Terraform address refactoring, `moved` blocks, or renaming into a distinct change once handover stabilizes.

### Checking Drift Before Transferring Authority

Compare:

- Declarative configuration in IaC.
- Post-import Terraform state.
- Actual configuration read from cloud APIs.
- Baselines/exports from the legacy tool.
- Dynamic attributes managed by controllers or services.

If sources disagree, log discrepancies and decide which source is authoritative for each attribute. Never assume either legacy state or new code is entirely right by default.

## Verifying Operations Before Retiring Legacy Mechanisms

A successful import proves only that Terraform recorded the resource by ID. It does not prove the new system can operate and recover the full workload.

### Checking Infrastructure and Applications

At minimum, verify:

- Resource IDs, accounts/projects, regions, and tags match inventory.
- Network routes, security groups, DNS, and service connectivity work.
- IAM roles and workload identities have properly scoped permissions.
- Databases, storage, and volumes remain accessible.
- Backups, snapshots, retention, and logging remain operational.
- Health checks, latency, error rates, and metrics show no abnormal degradation.
- Related scheduled jobs, autoscaling, and controllers continue functioning properly.

### Verifying New Management Authority

Confirm the new IaC pipeline can:

- Read the correct backend and state.
- Run plans with pinned providers/modules.
- Generate reports and store artifacts per policy.
- Assume only authorized environment roles.
- Apply a small, reversible test change if workflows allow.
- Record audit events and deployment metadata.

There is no need to make a real production change solely to prove the pipeline runs. Verification can rely on plans, policies, sandboxes, or approved low-risk changes. If a canary is required, select explicit target resources and success criteria.

### Handover Completion Criteria

Before removing legacy mechanisms, obtain evidence that:

1. All in-scope resources are classified and have owners.
2. Resources slated for transfer are imported or adopted via approved methods.
3. New state is stored in the right backend with locking, backups, and proper access controls.
4. Plan shows no unexpected changes after configuration reconciliation.
5. Applications and operational dependencies have passed verification.
6. New pipeline can plan and is authorized to apply per workflow.
7. No legacy jobs can apply to the same resources.
8. Audits, backups, runbooks, and handover records are archived.
9. Service owners and operators sign off on the handover.

## Decommissioning Legacy Mechanisms by Tool Type

No single command is safe for every legacy tool. Identify the specific mechanism and check behavior before deleting.

### Custom Pipelines or Scripts

- Disable schedules and webhook triggers.
- Disable write permissions for legacy service accounts.
- Confirm no jobs are still running or retrying.
- Archive scripts, parameters, run history, and runbooks in read-only storage.
- Delete credentials from secret stores after confirming no other system uses them.
- Delete or archive pipelines per source-control procedures.

Delete scripts only after verifying no other jobs invoke them. A legacy script might still be called by backup, bootstrap, or incident-response workflows.

### Legacy Terraform State

When moving resources between two Terraform states, ensure no two states manage the same remote object.

A conceptual controlled handover:

1. Freeze applies on both legacy and new pipelines.
2. Back up both legacy and new states; verify backends and workspaces.
3. Import resources into the new state and verify the plan.
4. Confirm the new state manages the right IDs and configurations.
5. Remove bindings from the legacy state via a reviewed workflow, such as `terraform state rm` per address where appropriate.
6. Run a plan on the legacy state to confirm it no longer proposes managing/deleting handed-over resources.
7. Enable apply permissions on the new pipeline only after confirming no legacy writers remain.

`terraform state rm ADDRESS` removes only the binding from the current state without deleting the real resource. However, if the old state still has configuration declaring that resource, a subsequent plan will propose creating a new resource at that address. Therefore, handle old configurations and old pipelines synchronously rather than running `state rm` and letting old workflows keep running.

Do not delete the entire old state or backend immediately after importing. Keep backups and necessary records per retention policies; revoke write permissions first, then decide to archive or delete the backend once verified that no other resources depend on it.

### CloudFormation Stacks

A CloudFormation stack can manage many resources. Deleting the stack may delete resources in the stack depending on each resource's deletion and retain policies. Before retiring a stack:

- Identify which resources moved to new IaC.
- Check `DeletionPolicy` and `UpdateReplacePolicy` on critical resources.
- Review retain or resource import/detach per service capabilities.
- Check nested stacks, dependencies, and custom resources.
- Test the workflow in a non-production environment if possible.
- Verify unmanaging actions do not delete real resources.

Do not delete a stack simply because Terraform imported some of its resources. The stack may still manage unmigrated resources or contain custom resources that execute actions upon deletion.

### Ansible, Puppet, Chef, or Configuration Controllers

Configuration management tools may continuously enforce desired state on operating systems or services. Distinguish cloud resources managed by Terraform from in-host configuration managed by configuration tools.

If migrating both layers to a new system, identify which attributes and config files move, application order, how to avoid two agents writing the same file, and recovery procedures. You can retain configuration management tools for the OS while Terraform manages cloud infrastructure; there is no need to remove the old tool if it still serves a clear, non-conflicting role.

### Kubernetes Controllers and Operators

A controller may continuously reconcile resources. Removing a controller or CRD can impact custom resources and workloads. Before removing:

- Identify CRDs and custom resources still in use.
- Check finalizers and cleanup behaviors.
- Identify which controller owns each field.
- Check replicas, service endpoints, volumes, and secrets.
- Transfer ownership following operator documentation.
- Remove the controller/CRD only when no dependent resources remain.

Do not uninstall an operator merely because manifests moved into Git. GitOps or new IaC must prove it can manage the resource type cleanly without triggering reconciliation loops.

## Preventing Dual Applies During Transition

The transition window carries the highest risk because ownership can become ambiguous. Maintain a permissions matrix:

| Phase | Legacy System | New IaC | Rule |
| --- | --- | --- | --- |
| Discovery | Read/write per current operations | Read-only or non-production testing | Do not import or modify without inventory |
| Freeze | No apply; retain read/audit permissions | Prepare configuration and backend | Lock baseline and freeze changes |
| Import | No apply | Write state/import in batches | One designated writer; no dual applies |
| Verification | Read-only | Plan/read/verify | Do not apply unplanned changes |
| Cutover | Write permissions revoked | Receives deployment authority | Confirm new state and owner before opening apply |
| Post-handover | Archive/read-only or decommission | Official manager | Monitor drift and audits |

If the old pipeline is found still capable of applying, cutover is incomplete. Disabling schedules while leaving manual triggers active may not suffice; check IAM permissions, webhooks, tokens, and runners.

## Rollback Plan During Handover

Rollback is not always simply re-enabling the legacy tool. Once the new state holds ownership, re-running the old pipeline can create dual writers or apply outdated configuration onto updated resources.

Before cutover, align on stop points and fallbacks:

- If import is incomplete, keep the legacy system as owner and halt the new workflow.
- If import finished without transferring apply authority, keep both pipelines non-writing; fix the new config/state and re-verify.
- If new IaC has already applied changes, evaluate actual state before restoring ownership. Rolling forward or reverse-importing may be necessary instead of immediately turning the old pipeline back on.
- If data was impacted, recover from backups/snapshots per dedicated runbooks; switching state does not restore data.

Any ownership rollback must explicitly record which state is authoritative, who holds apply permissions, and the transition timestamp. Never allow two teams to restore write permissions in parallel independently.

## Example Handover Workflow for an Existing S3 Bucket

Suppose a production log bucket was created by a legacy script and needs to migrate to Terraform.

### 1. Discovery

Collect bucket name, region, encryption, versioning, public access block, lifecycle, replication, bucket policy, access logging, object lock, and tags. Identify which script/pipeline creates or updates the bucket.

### 2. Freeze

Stop the bucket configuration update script, retain audit logs, and confirm no jobs are running. Workloads remain permitted to write logs under application policies; the freeze applies strictly to configuration-modification mechanisms.

### 3. Declare Configuration Matching Current State

Create resource blocks with verified attributes. Do not add out-of-scope security or lifecycle changes simply to standardize during the same import pass.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.existing_logs_bucket_name
}

import {
  to = aws_s3_bucket.logs
  id = var.existing_logs_bucket_name
}
```

Bucket features such as versioning, encryption, lifecycle, policies, and public access blocks are typically managed by separate resources in the AWS provider. Declare the corresponding resources accurately and reference the right bucket ID per your provider version.

### 4. Import and Review Plan

Run `init` and `plan`, confirming the import targets the right bucket. After importing, verify the plan does not propose deleting the bucket, disabling encryption, altering lifecycle rules, or overwriting existing policies unexpectedly. If differences appear, update configuration or split changes into a separate change request.

### 5. Operational Verification

Confirm applications continue writing/reading logs, lifecycle and retention operate, encryption remains enabled, public access stays blocked, and audit logs continue recording activity. Verify the new state holds the exact bucket ID.

### 6. Retire the Legacy Script

Revoke bucket write permissions from the legacy identity, archive the script and pipeline definition, and store old runbooks as read-only. Confirm no scheduled jobs or other operators still use legacy credentials. The bucket and objects inside remain intact.

This example illustrates the workflow, not complete configuration for every bucket. Bucket policies, Object Lock, replication, and specialized features must be described according to actual state and specific security requirements.

## Handover Records to Archive

A handover record should capture:

- Resource scope and before/after inventories.
- Legacy and new systems, owning teams, and approvers.
- Freeze time, baseline timestamp, and cutover timestamp.
- Resource IDs, legacy addresses, new IaC addresses, and backend/state keys.
- Import results, plan summaries, and accepted discrepancies.
- Evidence of application, backup, logging, and telemetry checks.
- New pipeline, execution roles, and approval policies.
- Evidence that legacy pipelines stopped and legacy write permissions were revoked.
- Out-of-scope resources or items remaining under other controllers.
- Rollback/restore runbooks and incident contacts.
- Retention period for state backups, config exports, and legacy logs.

Never put secrets or full raw state inside the handover record. Use IDs and links to controlled repositories to reference sensitive evidence.

## Checklist Before Decommissioning Legacy Management Mechanisms

- Is there a complete inventory and owner for every resource?
- Have legacy tools, pipelines, controllers, and states managing each object been identified?
- Are legacy config exports, state backups, logs, and runbooks archived?
- Have backups/restores been tested for stateful resources?
- Are legacy pipelines frozen with zero running jobs confirmed?
- Are target accounts, projects, regions, resource IDs, backends, and workspaces verified?
- Have resources been imported or adopted into one single authoritative state?
- Does the post-import plan show zero unexpected changes?
- Have dependencies, DNS, networking, IAM, secrets, and applications been checked?
- Do backups, logging, audits, monitoring, and alerts remain operational?
- Can the new pipeline plan, save artifacts, and apply under approved permissions?
- Is there evidence that no legacy identity or automation retains write access?
- Have detach/forget/state-removal actions been clearly distinguished from destroy/delete?
- For legacy stacks/controllers, have deletion policies, retain rules, finalizers, and resource dependencies been verified?
- Is there a rollback plan defining authoritative state and writer?
- Have service owners signed off on handover and have records been archived?

## Post-Handover Checklist

- Monitor drift and periodic plans during the stabilization phase.
- Inspect audit logs for operations from legacy identities.
- Confirm tags, owners, and deployment metadata on resources.
- Audit permissions and revoke unused legacy credentials.
- Retain state backups and legacy exports per approved retention schedules.
- Confirm legacy pipelines have no remaining schedules, webhooks, or manual triggers.
- Update runbooks, ownership diagrams, and operational contact lists.
- Document exceptions or unmigrated resources along with a remediation plan.

Decommission legacy management mechanisms only after the new IaC system has proven state ownership, configuration alignment, deployment capability, and service health. By handing over in batches, maintaining a single writer per resource scope, and clearly distinguishing unmanaging from deleting resources, organizations can retire legacy tools while keeping live infrastructure and data safe.
