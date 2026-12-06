# Distinguishing lost state from deleted real-world resources

Terraform state is the mapping record between a resource address in configuration and the identifier of a real-world object on the platform. State helps Terraform know which instance `aws_instance.application` represents, which provider configuration the resource belongs to, and which attributes have been read or managed. State is neither the infrastructure itself nor a complete backup of the cloud account.

Therefore, two scenarios can produce similar symptoms yet require different handling. **Lost state** means Terraform no longer has the mapping record to the resource, even though the resource may still exist. **A deleted real-world resource** means the object on the platform no longer exists, while state may still record the old identifier. Confusing these two cases can lead operators to create duplicate resources, lose management control, or cause unintended infrastructure changes.

After this lesson, learners can:

- Explain the role of state in mapping resource addresses to real-world objects.
- Distinguish lost state, empty state, wrong workspace/backend state, and resources deleted outside Terraform.
- Verify the right backend, workspace, provider, account, region, and identifier before drawing conclusions.
- Choose how to restore state from backups or backend versioning.
- Import still-existing resources into state when old records cannot be recovered.
- Handle resources that were genuinely deleted using refresh, plan, and controlled recreation decisions.
- Avoid commands that can cause further state loss or destroy infrastructure during investigation.

## 1. What does state store?

In Terraform, a resource address is a logical address in configuration, for example:

```text
aws_instance.application
module.network.aws_vpc.main
aws_s3_bucket.logs["archive"]
```

State stores the mapping from that address to the object managed by the provider. Depending on the resource and provider, state may contain API IDs, configured attributes, attributes read from the platform, metadata, and information Terraform needs to calculate changes on the next run.

Configuration example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

After the resource is created and state is updated, Terraform may store a mapping like:

| Component | Example |
| --- | --- |
| Resource address | `aws_instance.application` |
| Provider | `registry.terraform.io/hashicorp/aws` |
| Remote ID | `i-0123456789abcdef0` |
| Workspace | `production` |
| State lineage/serial | Metadata identifying the state line and state version |

The values in the table are illustrative only. Actual state structure is Terraform's internal format; it should not be edited directly by hand.

### State does not contain real-world resources

Deleting a state file does not delete instances, VPCs, buckets, or databases in the cloud. Conversely, deleting resources in the cloud does not automatically delete the state file storing mappings to those resources. The two systems have separate lifecycles:

- Terraform state is stored in a local file or remote backend.
- Real-world resources are stored and managed by the infrastructure provider's API.

Terraform connects the two sides via providers. When running plan or refresh, the provider reads real-world objects and compares them with records in state.

## 2. Two easily confused scenarios

### Scenario A: state is lost while the resource still exists

For example, a virtual machine was created successfully. Later, the local state file is deleted or the state object in the remote backend is lost. The VM continues running in the cloud, yet Terraform no longer knows which resource address manages that machine's ID.

If plan is run with an empty state, Terraform may treat the resource in configuration as uncreated and propose creating a new VM. If names, IPs, or identifiers must be unique, creation may fail because the old resource still exists. If the platform allows creating additional ones, duplicate resources and unexpected costs may appear.

### Scenario B: the resource was deleted while state remains

For example, someone deletes an instance directly from the cloud console. State still records `aws_instance.application` with the old ID. When Terraform refreshes, the provider attempts to read that ID and finds the object no longer exists. Depending on the provider and how the API returns errors, Terraform can mark the resource as no longer present in state, and a regular plan may propose recreating it because configuration still requires that instance.

### Quick comparison

| Indicator | State lost, resource still exists | Real resource deleted, state still has mapping |
| --- | --- | --- |
| Resource address in state | No matching mapping or state is empty | May still have mapping and old remote ID |
| Object in the cloud | Still exists | No longer exists |
| Regular plan | May propose creating new resources, leading to duplicates | Refresh may detect missing resource and propose recreation |
| Primary resolution | Restore state or import existing resource | Verify deletion, then decide to recreate or update configuration |

Key takeaway: do not conclude from a single line of plan output. Verify both state and the real platform using the exact account, region, and identifier.

## 3. Checking context before concluding state is lost

A state that appears empty has not necessarily been deleted. Terraform might be reading the wrong backend, workspace, key, or root module directory. Incorrect credentials or provider configuration can also prevent the provider from finding resources even when objects still exist.

First, confirm the right configuration and backend:

```bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
```

Check further:

- Are you in the right root module?
- Do the backend block and backend configuration point to the right bucket, container, key, workspace prefix, or storage path?
- Is the workspace the right environment, e.g., `production` instead of `staging`?
- Do provider aliases have the right region, project, subscription, or account?
- Do credentials have the right identity and sufficient permissions to read resources?
- Does the resource ID in state belong to the right account and region?

If backend configuration changes or `terraform init` is run with reconfigure options, Terraform can connect to a different state location. A new state at another backend/key can make it look like the old state vanished.

### Backend and workspace are two different layers

The backend determines where state is stored and how state is locked. A workspace selects an independent state within a backend that supports workspaces. The same configuration directory can have multiple workspaces, and each workspace has a different set of resource mappings.

For example:

```bash
terraform workspace show
terraform workspace select production
terraform state list
```

Select a workspace only after verifying its name and target. Do not create a new workspace merely to silence error messages or make state look valid. A new workspace typically starts with its own empty state, which can cause Terraform to plan recreating resources that already exist in another workspace.

### Access permissions do not mean a resource was deleted

A provider may fail to read a resource due to `AccessDenied`, expired credentials, wrong role, wrong region, or temporary API unavailability. Timeout, throttling, or network errors also do not prove a resource was deleted.

When an API returns `NotFound`, still verify the ID, account, project, region, and endpoint. A resource might exist in another region or under a different account. Only treat it as deleted after querying with the exact identity and scope.

## 4. Diagnosing state and resources with read-only commands

The following commands help check which addresses Terraform is managing and what state records:

```bash
# List resource addresses in current state
terraform state list

# View details of a managed resource
terraform state show aws_instance.application

# Export current state for inspection or safe backup
terraform state pull

# Display current state in Terraform format
terraform show
```

`terraform state pull` and several state-viewing commands can return sensitive data. Do not print raw outputs to CI logs, tickets, or public chats. If you need to save a copy for investigation, write it to an encrypted location and restrict access permissions.

### How to interpret results

- If `terraform state list` shows the resource address, current state has a mapping. This does not prove the remote object still exists.
- If no addresses appear, state may be empty, in the wrong workspace, wrong backend/key, or lost. Verify context before recovering.
- If `terraform state show` shows a remote ID, that is the ID state has recorded; query the provider/cloud API to confirm the real object still exists.
- If `terraform state pull` cannot read state, the cause may lie in the backend, permissions, lock, configuration, or the state object not existing. Do not rush to conclude resources were deleted.

### Verifying on the platform side

Use the official cloud console, CLI, or API with the exact same identity, account/project, and region used by the provider configuration. Cross-check the remote ID, name, tags, creation time, and dependencies.

For instance, with EC2, verify the instance ID in the right AWS account and region. With buckets, check the right namespace and bucket name. With databases, check the right project, region, and instance identifier. Display names can collide or change; remote IDs are usually stronger identifying evidence.

## 5. General diagnostic flow

```mermaid
flowchart TD
    A[Terraform reports missing resource or empty state] --> B[Check root module, backend, and workspace]
    B --> C[Check provider identity, account, and region]
    C --> D[Read state list/show/pull]
    D --> E[Look up remote ID on the platform]
    E --> F{Does remote resource still exist?}
    F -- Yes --> G{Does state have accurate mapping?}
    G -- Yes --> H[Check permissions, refresh, and provider errors]
    G -- No --> I[Restore state or import resource]
    F -- No --> J{Does state still map resource?}
    J -- Yes --> K[Review refresh-only or normal plan]
    J -- No --> L[Cross-check configuration and change history]
    K --> M[Decide whether to recreate or remove resource from config]
    I --> N[Full plan and review before apply]
    M --> N
    L --> N
```

The diagram helps structure investigations. In practice, retain evidence of the backend, workspace, identity, and remote ID before making any state changes.

## 6. When state is lost while the resource still exists

If the remote resource still exists while state no longer holds the mapping, the two main recovery directions are restoring an appropriate state copy or re-importing the resource. Prioritize restoring a trustworthy state when possible, because state often contains metadata and attributes needed beyond a lone ID.

### Step 1: Stop concurrent apply operations

Pause pipelines and other Terraform sessions using the same state. If multiple processes continue creating or changing resources during investigation, state can be updated inconsistently or duplicate resources can arise.

Do not run `terraform apply` just to see what Terraform will do. Plan may propose creating new resources because Terraform lacks mappings; apply will turn state confusion into real infrastructure changes.

### Step 2: Verify the right backend and workspace

Check backend configuration, key/path, workspace, state storage account, and access permissions. Confirm you are not looking at a new state location or an empty workspace.

If the backend has versioning or snapshots, find the latest version prior to when state was lost. Do not pick a snapshot solely by timestamp; verify it belongs to the right state lineage, environment, and configuration.

### Step 3: Locate state backups

Possible sources include:

- Version history or object versioning of the remote backend.
- Snapshots/backups provided by the backend service.
- Local backend `terraform.tfstate.backup` file if created and not yet overwritten.
- State backups saved in a controlled manner by pipelines or operational workflows.
- Backups stored in an organization-approved configuration/recovery management system.

State backups contain sensitive information. Only authorized personnel should read or restore them. Do not take state from another environment and substitute it for production state.

### Step 4: Restore state per backend procedure

With a remote backend supporting versioning, use the backend's version restore feature following operational procedures. Before modifying the current object, save the existing state (if still readable) to a protected location so you can cross-check or revert.

With the local backend, if a suitable backup exists, verify the file, timestamp, workspace, and contents before restoring. Do not overwrite the current file directly without having a copy of current state and confirming it is the right state.

When restoring, pay attention to:

- **Lineage:** identifies the state line. Avoid replacing it with another system's state.
- **Serial:** state version number within the same lineage. Older state may omit recent changes.
- **Remote ID:** whether resources in the backup still exist and keep the exact identifiers.
- **Workspace/backend:** state must be restored to the right location and environment.
- **Changes during the state-loss window:** determine whether any resources were created, deleted, or modified after the backup.

Do not use `terraform state push -force` to force a state file into the backend merely because a normal push was rejected. Check lineage, serial, and recovery procedures first; force operations can overwrite newer state and lose mappings.

### Step 5: Refresh and review plan after restoration

After state is restored to the right backend/workspace, run plan so Terraform re-reads actual status:

```bash
terraform plan
```

Review each resource. If resources were deleted or modified while state was missing, plan may propose updates, recreations, or deletions. Do not apply until these differences are explained.

If you want to update state only to match what providers observe, generate a refresh-only plan:

```bash
terraform plan -refresh-only
```

Review the plan before applying refresh-only. Applying a refresh-only plan updates state to reflect current infrastructure without creating or updating resources according to regular configuration.

## 7. When no backup remains: importing existing resources

If state is genuinely lost and no reliable backup exists, you can import existing remote resources into the corresponding resource addresses in configuration. Import re-establishes the management relationship between a Terraform address and a remote object; it does not create new objects on the platform.

Before importing:

1. Verify the real resource exists and obtain the exact remote ID.
2. Verify root module, backend, workspace, and provider configuration.
3. Ensure corresponding resource configuration already exists in HCL.
4. Check the Terraform address, including module path, `count` index, or `for_each` key.
5. Ensure the resource is not already managed by another address in the same state.

### Using the `terraform import` command

Example importing an existing EC2 instance:

```bash
terraform import aws_instance.application i-0123456789abcdef0
```

This command reads the remote object through the provider and writes the mapping to state. ID syntax depends on the resource and provider; consult the import format documentation for the specific resource type.

For a resource in a module:

```bash
terraform import module.application.aws_instance.web i-0123456789abcdef0
```

For resources using `for_each`, the address must include the exact key. The example below uses illustrative shell syntax; quoting can vary between PowerShell, Bash, or CI runners:

```bash
terraform import 'aws_instance.worker["api"]' i-0123456789abcdef0
```

### Using import blocks

Terraform 1.5 and later support import blocks in configuration, fitting workflows reviewed via plan:

```hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
```

After declaring it, run plan to view the import operation and verify resource address, provider, and remote ID. When applying the reviewed plan, Terraform writes the mapping to state. Remove or manage the import block per repository conventions once import is complete.

Import does not automatically guarantee HCL matches the full remote configuration. After importing, run plan and update HCL or handle intentional drift. If configuration describes something different from reality, Terraform may propose updating or replacing the resource in the next plan.

### Importing all resources that need management

When an entire state is lost, a system may contain many resources, modules, data sources, and instances created via `count`/`for_each`. Build an inventory from the platform and match each object to its Terraform address.

Do not import only top-level resources. For example, if the configuration manages a VPC, subnets, route tables, security groups, and instance profiles, each resource needs a corresponding mapping. Missing a resource can cause subsequent plans to propose creating new resources or mistakenly deleting related ones.

## 8. When a resource was genuinely deleted while state keeps the mapping

If you verify a resource was deleted from the platform, determine whether the deletion was intentional or accidental. State still having the old ID does not mean the resource exists; it is merely the record from before the last refresh.

### Case where the resource needs to be recreated

If configuration still requires the resource and deletion was unintended, Terraform can detect the remote object is gone and plan recreation. Before applying, check:

- Is the resource a stateful resource holding data?
- Can databases, disks, buckets, or snapshots be recovered from backups?
- Does recreating cause data loss, endpoint changes, or identifier changes?
- Do downstream resources need updated IDs or connection strings?
- Are there naming limits, quotas, or dependencies that will cause recreation to fail?

For data resources like databases or storage, do not treat recreating a resource with the same name as recovering data. Verify backups and a separate recovery plan.

### Case where you do not want to recreate the resource

If the deletion was intentional and configuration also no longer wishes to manage that resource, update HCL to match the target design and generate a plan for review. Terraform needs to know which resources to keep, which to remove from configuration, and which to destroy or unmanage.

If you only want Terraform to stop managing a still-existing resource, `terraform state rm` can delete the mapping from state without deleting the remote object. However, this is not the default handling when a resource was actually deleted. If the resource remains and configuration still declares it, the next plan may propose creating a new resource because the mapping was dropped.

### Refresh-only to record missing resources

You can use:

```bash
terraform plan -refresh-only
```

If the provider confirms the remote object is gone, a refresh-only plan can propose updating state to drop the old mapping. After reviewing and applying the refresh-only plan, run a regular plan to see what the current configuration demands.

- If the resource is still in HCL, a regular plan may propose recreating it.
- If the resource has been removed from HCL, a regular plan may no longer ask to create it.
- If the API/provider cannot confirm for certain that the resource was deleted, resolve read errors before updating state.

Do not use `terraform state rm` to mask access permission errors or API errors. Fix why the provider cannot read before deciding to update state.

## 9. Distinguishing commonly misused commands

| Command/mechanism | Effect | Deletes real resource? | When to use |
| --- | --- | --- | --- |
| `terraform state list` | Lists resource addresses in current state. | No | Check what Terraform is managing. |
| `terraform state show ADDRESS` | Displays details of a mapping in state. | No | Verify recorded address and remote ID. |
| `terraform state pull` | Reads current state from backend. | No | Back up or investigate state; protect output. |
| `terraform import` | Attaches an existing remote object to a resource address in state. | No | State lacks mapping while resource still exists. |
| `terraform state rm ADDRESS` | Removes mapping from state. | No | Stop managing a still-existing remote object under a clear plan. |
| `terraform plan -refresh-only` | Plans updating state to match status read by provider. | No | Review state changes caused by drift or missing resources. |
| `terraform apply` with refresh-only plan | Updates state per refresh-only plan. | No | Record actual status into state. |
| `terraform destroy` | Plans and executes destroying managed resources. | Yes | Intentional teardown after review. |

`state rm` and `destroy` have completely different impacts. `state rm` only removes the mapping; `destroy` tells the provider to destroy the real object. Import also does not create a new resource; it only records an existing resource.

## 10. Other reasons Terraform thinks a resource does not exist

Beyond lost state and deleted resources, other causes prevent Terraform from reading resources:

| Cause | Symptom | How to verify |
| --- | --- | --- |
| Wrong workspace | `state list` is empty or differs from expected resource set. | Check `terraform workspace show` and workspace list. |
| Wrong backend/key | State lacks resources or backend reports object not found. | Cross-check backend config, bucket/container, key, and workspace prefix. |
| Wrong account/project | API cannot find ID or returns access errors. | Verify identity and account/project ID with current provider credentials. |
| Wrong region/zone | Resource may exist in another region. | Compare region in provider alias with console/API. |
| Missing read permissions | `AccessDenied` or authorization errors. | Check roles, policies, and describe/read permissions on the resource. |
| Stale ID or wrong import | State has a remote ID not matching the desired resource. | Compare ID against inventory and metadata on the platform. |
| API/network error | Timeouts, throttling, or service unavailable. | Retry after verifying service and network; do not conclude deleted. |
| Change outside Terraform | Resource renamed, moved regions, or associations changed. | Check audit logs, change history, and new identifiers. |

## 11. Safe recovery workflow

When detecting a mismatch between state and resources, apply this workflow:

1. **Stop automated applies.** Pause pipelines and concurrent operations on the same state.
2. **Confirm scope.** Check root module, backend, workspace, provider aliases, account/project, and region.
3. **Preserve evidence.** If state is readable, save a secure copy; record remote IDs, provider errors, and discovery time.
4. **Inspect state mappings.** Use `terraform state list`, `state show`, or `state pull` in a secure environment.
5. **Verify remote objects.** Query cloud API/console using the exact identity and ID.
6. **Classify the scenario.** Lost state, deleted resource, wrong context, missing permissions, or API error.
7. **Select recovery method.** Restore the right state version; import existing resources; or refresh state if the resource is truly gone.
8. **Review plan.** Inspect all creates, updates, replacements, destroys, and unknown values.
9. **Controlled apply.** Deploy only after confirming mappings and an appropriate plan.
10. **Reconcile after recovery.** Check state list, remote IDs, outputs, dependencies, and service health.
11. **Document root cause.** Update runbooks, backups, backend permissions, auditing, and change workflows to prevent recurrence.

## 12. Actions to avoid during investigation

- Do not run `terraform apply` when state is empty or in the wrong workspace without verifying remote resources.
- Do not run `terraform destroy` to "clean up" state.
- Do not use `terraform state rm` to deal with a resource just because a provider temporarily cannot read it.
- Do not import a remote ID into an address that already has a mapping without checking current state.
- Do not overwrite state with an old backup before checking lineage, serial, and changes occurring after the backup.
- Do not use `terraform state push -force` to bypass state lineage/serial warnings.
- Do not edit state JSON directly with a text editor.
- Do not place raw state, plans, or sensitive outputs into logs or widely shared channels.
- Do not treat `NotFound`, timeout, or `AccessDenied` errors as sole proof that a resource was deleted.

## 13. Practical example: state lost while bucket still exists

Suppose configuration manages an S3 bucket:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
    Purpose     = "application-logs"
  }
}
```

After an incident, `terraform state list` does not show `aws_s3_bucket.logs`. Before applying, the operator verifies:

- Right root module and `production` workspace.
- Backend/key matching the production state bucket.
- AWS identity matching the right account and appropriate provider region.
- Bucket named `var.logs_bucket_name` still exists in AWS.
- Bucket ID/name and metadata match the resource configuration needs to manage.

If the backend has versioning and the right state snapshot is found, restore that snapshot per backend procedures. Then run plan to refresh and check changes since the backup timestamp.

If no backup exists, import the existing bucket:

```bash
terraform import aws_s3_bucket.logs company-application-logs-prod
```

The import ID format must follow the documentation for the AWS provider version in use. After importing, run plan and cross-check attributes such as tags, versioning, encryption, lifecycle configuration, and policies. If Terraform configuration does not fully describe the existing bucket, plan may propose changes; review carefully before applying.

Do not run apply with an empty state because Terraform may try creating a new bucket with the same name and the API will report the name is already taken. For buckets containing data, verifying objects still exist and protecting data matters more than making plan diffs disappear quickly.

## 14. Practical example: instance deleted outside Terraform

Suppose state still records `aws_instance.application` with ID `i-0123456789abcdef0`, yet the cloud API confirms the instance no longer exists in the right account and region.

First, confirm whether this was an intentional deletion or an incident. If the application needs the instance and HCL still declares the resource, run plan with default refresh to see how Terraform plans to recreate it. If you want to separate the state update, create a refresh-only plan, review, and apply so state reflects the missing resource. Then run a normal plan to see the resource needing recreation.

If the instance was intentionally deleted and the application moved to another platform, update configuration to stop managing the old instance. Review the plan to confirm no unexpected destroy or recreate operations occur.

For instances with data volumes or static IPs, check whether auxiliary resources still exist. Deleting an instance does not necessarily mean volumes, snapshots, network interfaces, or static addresses were deleted as well. Auxiliary resources may still remain in state and require separate lifecycle decisions.

## 15. Checklist

When Terraform reports state or a resource does not exist:

- Are you in the right root module, backend, and workspace?
- Do provider aliases have the right account/project, region, and role?
- Does `state list` contain the target resource address?
- If yes, what is the remote ID in state?
- If no, is there a backup/version history with the right lineage and environment?
- Has the cloud API/console confirmed whether the real resource still exists or was deleted?
- Is the read error genuine `NotFound`, `AccessDenied`, wrong region, or a network error?
- If the resource still exists, can state be restored or does it need importing?
- If the resource is gone, does configuration still require recreating it?
- Are there auxiliary resources or data requiring backup/recovery?
- Does the plan propose creating duplicates, replacing, or destroying unintentionally?
- Are state, plans, and backups protected from unauthorized access?

## Conclusion

Lost state and lost resources are two different incidents. Lost state causes Terraform to lose mappings to objects while resources may still be running; a deleted resource means the real-world object is gone, even though state may still hold the old ID. Verify the backend, workspace, provider identity, and remote ID before picking a resolution. Restore state from an accurate backup version or import existing resources when needed; use refresh-only and plan to record missing resources and then decide whether to recreate or update configuration. Do not apply, remove mappings, or force-write state without clearly understanding the status of both sides.
