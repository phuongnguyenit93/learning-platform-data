# Assessing Corrupted State, Lost State, and State Mismatch with Infrastructure

Terraform uses state to link resource addresses in configuration to real objects on a cloud platform or target system. When state is corrupted, lost, or no longer accurately reflects infrastructure, Terraform may propose recreating existing resources, missing changes, or acting on the wrong objects. Therefore, state health must be assessed before running `apply`.

This lesson explains how to identify the three failure categories, preserve evidence, restore from backup, and resynchronize the mapping between configuration, state, and infrastructure. Recovery operations must be performed in a controlled manner because state can contain sensitive information and determines which resources Terraform will manage.

After this lesson, learners can:

- Distinguish corrupted state, lost state, and state drift against actual infrastructure.
- Assess the risk of a Terraform plan when state shows signs of abnormality.
- Select an appropriate backup and recover state in a controlled manner.
- Use refresh-only, import, and state management commands to restore resource mappings.
- Verify results via plan, actual resource checks, and safe operational procedures.

## 1. Where Does State Sit in the Terraform Model?

Terraform works with three sources of information that have different roles:

| Component | Content | Question to answer |
|---|---|---|
| Configuration | Resources, modules, variables, and desired attributes in HCL | What state do we want the system to be in? |
| State | Mapping of Terraform addresses to IDs and attributes of managed objects | Which objects is Terraform currently tracking? |
| Real infrastructure | VMs, networks, disks, permissions, services, and attributes currently on the platform | How does the system currently exist? |

For example, configuration defines `aws_instance.app`, state maps this address to instance ID `i-0123456789abcdef0`, and AWS confirms whether that instance actually exists and what its status is. The three sources can become out of sync after someone deletes resources outside Terraform, makes manual configuration changes, restores the wrong state, or performs concurrent operations.

State is neither a full backup of infrastructure nor the desired configuration. It stores information Terraform needs to plan and manage resource lifecycles, including addresses, identifiers, attributes, dependency relationships, and metadata. State typically contains `lineage` to identify the state stream and `serial` to indicate the sequential state version. These two values help Terraform detect certain unsafe state write operations.

## 2. Distinguishing the Three Failure Categories

### 2.1. Corrupted State

State is corrupted (*corrupted state*) when its content or structure cannot be safely read by Terraform, or when data has been partially written, truncated, or improperly altered. Common symptoms:

- Terraform reports JSON parsing errors, state format errors, or cannot read state from the backend.
- State has an unusual size, is truncated at the end, or does not resemble prior valid state versions.
- A state write operation was interrupted, the backend suffered a storage failure, or an operator manually edited the JSON.
- Terraform reports lineage/serial errors or detects that the state in use is not the expected state.

Not every backend error means state is corrupted. Authentication, network, permission, workspace configuration, or state locking errors can prevent Terraform from reading an intact state. First determine whether the error lies in connectivity/backend or in the state content itself.

### 2.2. Lost State

State is lost (*lost state*) when Terraform can no longer find the managing state, while part or all of the real resources still exist. Causes can include accidentally deleting `terraform.tfstate`, deleting the object in a remote backend, selecting the wrong workspace, changing the key/backend, or initializing a new workspace without restoring the old state.

A key symptom is that Terraform treats existing resources as unmanaged. A `plan` may propose creating new VMs, networks, or databases even though the corresponding objects are already running. Applying that plan can produce duplicate resources, naming conflicts, unexpected costs, or service disruption.

Lost state does not mean infrastructure is lost. Locate the right state and backup first; only rebuild mappings with import when no suitable state can be recovered.

### 2.3. State Mismatch with Infrastructure

State mismatch with infrastructure (*state drift or state mismatch*) occurs when Terraform can still read state, but recorded mappings or attributes do not reflect current resources. Several situations must be distinguished:

| Situation | Example | Initial handling direction |
|---|---|---|
| Attribute drift | An operator changed VM size or network rules outside Terraform | Refresh to observe, then decide whether to align infrastructure to HCL or update configuration |
| Resource deleted outside Terraform | An instance in state no longer exists on the cloud | Confirm ID and actual status; plan may propose recreating if configuration still requires it |
| Resource not yet in state | Machine created manually or by another system | Import the object into the appropriate Terraform address if Terraform should manage it |
| Incorrect address mapping | Resource moved into a module without updating state | Use a `moved` block or `terraform state mv` after checking source and target addresses |
| State belongs to another environment | Wrong workspace or backend key selected | Stop operations and identify the right backend, key, workspace, account, and region |

Drift may be an approved legitimate change or an out-of-band modification. Do not automatically overwrite all drift. First determine which changes were intentional and which source should become the management standard.

## 3. Safety Rules Before Recovery

When abnormal state is detected, pause pipelines that might run `apply` and notify team members working in the same workspace. Then:

1. Record the error, timestamp, command just run, workspace, backend, key, cloud account, and region involved.
2. Confirm no `apply` or state write operation is still running. Do not clear a lock just because you have waited a long time; check the process and lock owner.
3. Save a copy of the current state for investigation if it is still readable, even if you suspect it is incorrect. Preserve available backups intact.
4. Collect state backups, backend version history, and infrastructure change logs from the same time window.
5. Confirm the correct configuration, provider credentials, backend, and workspace before reading or writing state.
6. Assign one person to execute recovery actions and another to review the plan before allowing apply.

Do not use `-lock=false` to bypass lock errors during normal recovery procedures. Do not run `apply` just to see what happens. A plan containing an unusual number of `create`, `destroy`, or `replace` actions is a signal to stop and find the root cause.

## 4. Backing Up and Finding a Recoverable State

### 4.1. Selecting the Backup Source

For a local backend, check the current state file and backup files created by Terraform during prior state writes. For a remote backend, prioritize the storage system's versioning or snapshot features. For example, object versioning or snapshots of a bucket, blob, or Terraform management service can retrieve state content at a specific point in time.

A useful backup must match the exact:

- Module and configuration directory that produced the state.
- Backend, bucket/container, key, and workspace.
- Corresponding account, subscription or project, and region.
- Timestamp, serial, lineage, and latest confirmed successful deployment.

Do not choose a backup solely because it is the newest. The newest copy may already reflect the incident. Compare timestamps against pipeline history and infrastructure activity to pick the last consistent state.

### 4.2. Capturing a Copy of the Current State

If the backend can still read state, you can export it to keep a copy for investigation:

```bash
terraform init
terraform workspace show
terraform state pull
```

`terraform state pull` prints the current state to standard output. When saving the output to a file, use a secure location, restrict read permissions, and avoid printing the content into CI/CD logs. State can contain passwords, tokens, private endpoints, or other sensitive data even if certain outputs are marked `sensitive`.

If state is unreadable, do not attempt to overwrite it with a guessed file. Use the backend's version restore feature to extract a copy to a separate recovery area, or use a protected backup. Keep the original object intact until the recovered copy has been verified.

### 4.3. Inspecting State Before Use

Before restoring, compare the following details:

- `lineage`: the copy must belong to the same state lineage as the workspace being recovered.
- `serial`: cross-check with known state writes; a higher serial does not automatically prove that copy is right.
- List of addresses and IDs: verify critical resources map to the actual real-world resources.
- Outputs and metadata: use for context verification, not as sole proof.
- Backup creation time: correlate with apply history and out-of-band changes.

If `lineage` differs or `serial` is lower than the current state, Terraform may refuse to write that state. This is a safety guardrail and should not be bypassed without understanding its origin and consequences.

## 5. Recovering Corrupted or Lost State

### 5.1. Restoring from Remote Backend Versioning

When the backend supports versioning, the preferred procedure is:

1. Stop state-writing pipelines and confirm the workspace is protected against concurrent operations.
2. Identify the object/key and the last confirmed good state version.
3. Restore that version using the backend's mechanism or download it to a separate recovery area.
4. Check `lineage`, `serial`, resource addresses, and IDs of critical resources.
5. Ensure Terraform is targeting the right backend and workspace; only place verified state back into active location.
6. Run `plan` to observe how Terraform recognizes the infrastructure. Do not apply if unexpected create, delete, or replace actions remain.

The advantage of versioning is retrieving exact pre-incident content without rebuilding all mappings. Follow backend locking mechanisms and write procedures so another client does not overwrite it right after recovery.

### 5.2. Pushing a Verified State

When a state backup file must be loaded into the backend, `terraform state push` can perform this operation:

```bash
terraform state push ./recovered.tfstate
```

Run the command only after confirming the backend, workspace, `lineage`, `serial`, and file contents. Terraform checks several conditions to avoid overwriting newer state or state from a different lineage. If the command is rejected, stop to understand why.

The `-force` flag bypasses safety checks for `lineage` and `serial`. This is a high-risk operation that can lose valid state updates written after the backup. Do not use `terraform state push -force` as a default fix. If an exceptional situation forces considering it, ensure a current backup, proof of the right workspace, and approval from the responsible owner before proceeding.

### 5.3. When No Suitable Backup Remains

If state is truly lost and no reliable backup exists, mappings between configuration and resources must be rebuilt. General workflow:

1. Inventory actual resources using platform APIs or tools, including IDs, regions, attributes, and dependencies.
2. Match each resource against resource/module addresses in HCL.
3. Declare configurations for resources that Terraform should manage.
4. Import each object into its exact address.
5. Run `plan` and resolve attribute differences before applying.

Do not create an empty state and apply the old configuration while real resources still exist. That typically causes Terraform to propose creating duplicates or fail with conflicts. Imports must be done systematically; the same remote object should never be imported into multiple distinct Terraform addresses.

## 6. Synchronizing State with Real Infrastructure

### 6.1. Using Refresh-Only to Observe Drift

When state is readable but attributes may have changed outside Terraform, use refresh-only mode to see what the provider observes:

```bash
terraform plan -refresh-only
```

A refresh-only plan shows how state would be updated to reflect current attributes read by the provider. Inspect each change and cross-check with operational history. If real changes are valid and should be recorded, you can apply the refresh-only plan:

```bash
terraform apply -refresh-only
```

This operation updates state based on data read from infrastructure; it does not alter infrastructure to match HCL configuration. Afterward, run a standard `terraform plan` to see any remaining differences between desired configuration and current infrastructure.

If an out-of-band change is unacceptable, do not run refresh-only and treat drift as resolved. Keep the standard configuration and plan to bring infrastructure back to the desired state after assessing impact.

### 6.2. Importing Unmanaged Resources

Suppose a bucket already exists on AWS but is not yet in state. Declare the resource in HCL:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
```

With Terraform supporting `import` blocks (from version 1.5), you can declare the import in configuration:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-app-logs"
}
```

Then inspect the plan:

```bash
terraform plan
```

If the plan shows Terraform will import the right bucket and any post-import changes are clearly understood, run `terraform apply` to record the mapping. You can use the `terraform import` CLI command in appropriate workflows, but the target resource must be declared and the ID must follow provider requirements.

Import only establishes the link between an existing object and a Terraform address. It does not automatically guarantee HCL accurately describes every attribute. After import, `plan` may propose changing bucket configuration; carefully inspect encryption, versioning, lifecycle, public access, and security settings before applying.

### 6.3. Fixing Address Mappings After Refactoring

When moving a resource into a module or renaming an address, state may still store the old address. For changes describable in configuration, use a `moved` block so Terraform recognizes this as an address move:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.app
}
```

For one-off operations or cases requiring direct management, `terraform state mv` can transfer the binding between two addresses. Always check source and target addresses, then run `plan` to ensure Terraform does not intend to recreate or mistakenly delete resources.

`terraform state rm` only removes the binding from state; it does not delete the actual object on the platform. If used, Terraform will stop managing that object until it is re-imported. Do not confuse removing state management with destroying a resource.

## 7. Decision Workflow by Failure Type

```mermaid
flowchart TD
    A[Abnormal Terraform state detected] --> B[Stop apply and preserve evidence]
    B --> C{Can Terraform read state?}
    C -->|No| D{Does backend have a good version or backup?}
    D -->|Yes| E[Restore verified state copy]
    D -->|No| F[Inventory infrastructure and prepare import]
    C -->|Yes| G{Do mappings and attributes match?}
    G -->|Yes| H[Check plan and proceed per workflow]
    G -->|No| I[Classify drift, missing binding, or wrong address]
    I --> J[Refresh-only, import, or address move]
    E --> K[Plan and compare against infrastructure]
    F --> L[Import each resource into exact address]
    J --> K
    L --> K
    K --> M{Does plan have unexpected changes?}
    M -->|Yes| N[Stop and investigate further]
    M -->|No| O[Independent review before allowing apply]
```

| Symptom | Priority action | Avoid doing |
|---|---|---|
| State unreadable | Check backend/permissions/connectivity, then locate backup version | Immediately overwrite state with an arbitrary file |
| State empty or not found | Confirm key/workspace and locate backup | Apply to let Terraform recreate everything |
| Plan proposes creating many existing resources | Stop, verify state and actual IDs | Accept plan simply because `plan` succeeded |
| Attributes differ due to out-of-band change | Refresh-only to observe, decide desired standard | Refresh state and ignore cause of drift |
| Resource exists in reality but untracked | Declare HCL and import to exact address | Create duplicate bindings for the same object |
| Address changed due to refactoring | `moved` block or `state mv` | Remove old binding and apply without verifying |

## 8. Post-Recovery Verification

Do not conclude recovery merely because Terraform can read state. You must prove state represents the right infrastructure and `plan` contains no unexpected changes.

Perform these checks:

1. Confirm the active workspace, backend, key, account, and region.
2. Use `terraform state list` to inspect the list of managed resource addresses.
3. Use `terraform state show` on critical resources to verify IDs and identifying attributes.
4. Check directly on the platform that those IDs exist and belong to the right environment.
5. Run a standard `terraform plan`, carefully reviewing create, update, replace, and destroy actions.
6. Ensure every remaining change has a valid reason, impact assessment, and reviewer.
7. Store the post-recovery state, logs, approved plan, and incident root-cause report in an access-controlled location.

A plan with no changes (*no changes*) is a positive sign when configuration matches infrastructure, but it does not replace verifying critical resources outside Terraform. Providers may not read every attribute, or some systems may exhibit eventual consistency delays.

## 9. Protecting State to Reduce Recurrence Risk

State can contain sensitive data, so apply controls commensurate with critical operational data:

- Use a team-appropriate remote backend with encryption at rest and in transit, least-privilege access, and state locking.
- Enable versioning or snapshots with retention long enough to recover from late-detected incidents.
- Restrict who and which pipelines can write state; avoid multiple workflows managing the same workspace.
- Never commit state files or state backups to public repositories. Never paste state into tickets, chat, or unprotected logs.
- Use workload identities and secret managers; avoid long-lived credentials in HCL, input variables, or machine metadata.
- Test backups periodically via recovery drills in an isolated environment; never test directly on the production workspace.
- Record backend, workspace, key, operator, timestamp, and pipeline ID for every recovery event.

The `sensitive = true` attribute restricts display of certain values in output and CLI interfaces, but it does not encrypt data inside state. Protect the state file itself and its backups.

## 10. Practical Scenario

An operations team has a `production` workspace using a remote backend. After a failed pipeline run, the next run reports that state does not exist and the plan proposes creating a new cluster of application servers, security groups, and database subnets. On the cloud, those resources are still running. The team also discovers an engineer manually changed a network rule earlier that day.

Build a response plan answering these questions:

1. Which operations must be paused first? How do you confirm the right workspace and backend key?
2. Which backup sources must be checked? What details determine the suitable state version?
3. If a state prior to the failed pipeline is found, how do you compare `lineage`, `serial`, addresses, and IDs?
4. How do you distinguish lost state from selecting the wrong workspace or backend key?
5. After restoring state, should `plan` or `refresh-only` be used to evaluate the changed network rule?
6. What conditions must be met before re-enabling the apply pipeline?

A sound approach is to freeze changes through pipelines, verify the right workspace/key, and check any process holding a lock. The team retrieves the state from versioning, compares `lineage`/`serial`, and cross-checks resource IDs against the cloud. After restoring state, the team runs `plan` to inspect mappings and proposed changes. The manual network rule is evaluated separately: if the change is accepted, use `refresh-only` to update state and then update HCL for consistency; otherwise, plan to revert the rule to the desired configuration. Only re-enable the pipeline once the plan has been reviewed and no longer proposes unexpectedly creating or replacing resource groups.

## 11. Takeaways

Corrupted state, lost state, and state mismatch with infrastructure are three distinct problems requiring different responses. Preserve evidence and backups before writing state; identify the exact backend and workspace; prioritize restoring verified backups; use refresh-only to observe and record drift; use import when bindings must be restored; and always review `plan` before allowing Terraform to change infrastructure. `terraform state push -force`, `-lock=false`, and manual JSON editing are not routine recovery solutions.
