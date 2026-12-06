# Recovering State from a Copy and Reconciling Actual Resources

State is critical data that allows Infrastructure as Code (IaC) tools to link resource addresses in code to real objects on the platform. If state is deleted, overwritten, corrupted, or reverted to an older version, the tool can lose partial knowledge of managed resources. However, restoring state does not equate to restoring infrastructure: servers, databases, networks, and data on the cloud retain their actual state.

Therefore, state recovery requires two parallel efforts: restoring management records from a trustworthy copy and reconciling every resource in state against actual infrastructure. Simply restoring a state file and running apply immediately can cause Terraform to create duplicate resources, replace active objects, or accidentally delete resources because the backup does not reflect recent changes.

In the `DEVOPS_IAC_FUNDAMENTALS` module, this process connects state management, drift, dependencies, and controlled change. This article uses Terraform for examples; backend recovery procedures and checking lineage/serial should be cross-referenced against your actual Terraform version and backend.

## 1. Distinguish State Recovery from Infrastructure Recovery

State describes the relationship between IaC configuration and resources managed by the tool. A state copy typically contains resource addresses, provider-assigned IDs, observed attributes, and internal metadata. It does not contain everything needed to rebuild every service or data store on the platform.

| Component | How can a state backup help? | What other recovery source is needed? |
|---|---|---|
| Resource addresses and cloud IDs | Restores management links | Provider inventory and APIs to verify IDs still exist |
| Observed attributes | Provides data for reconciliation | Provider refresh to read current state |
| Desired configuration | Does not replace the IaC repository | Approved Git commit/module version |
| Database and object data | Does not restore data contents | Database backups, snapshots, replication, or archives |
| Actual VMs, networks, and storage | Does not recreate resources | Cloud backups/images/snapshots or controlled IaC execution |
| Secrets and encryption keys | May contain some sensitive values, though not a dedicated secret store | Secret manager, key management service, and rotation workflow |

Recovering state aims to restore management capability. Recovering data or services is a separate workflow that may require coordinating database backups, volume snapshots, DNS, IAM, networking, and operational dependencies.

## 2. Signs That State Incident Investigation Is Needed

Common signs include:

- Terraform cannot read state or reports formatting/decryption errors.
- The backend reports state object/key not found or state overwritten.
- The resource list in state suddenly drops items or looks abnormal.
- A plan proposes recreating multiple resources that already exist.
- A plan proposes destroying or replacing critical resources unexpectedly.
- State has a serial or timestamp inconsistent with known change history.
- An apply was interrupted and it is unclear which operations completed.
- Multiple pipelines wrote to state concurrently or someone modified the backend directly.

Not every large plan means state is corrupted. Changes to modules, resource addresses, providers, or input variables can also alter plans significantly. Compare against commits, pipeline history, backend versions, and actual state before concluding.

## 3. Halt Writes and Preserve Evidence Before Recovering

When suspecting state loss or corruption, the first step is stopping the incident from spreading. Do not keep running apply just to "see if it fixes itself."

Take the following actions:

1. Pause apply pipelines, scheduled runs, and manual operations targeting the same state.
2. Identify the exact affected backend, bucket/container, key, workspace, and environment.
3. Check whether any Terraform jobs are still running or holding a state lock.
4. Save logs, pipeline run IDs, commit SHAs, plan artifacts, and incident discovery timestamps.
5. Preserve the current state version, even if suspected corrupted, for investigation.
6. Record the Terraform version, provider lock file, and backend configuration in use.
7. Notify owners and state/backend maintainers per incident procedures.

If state exposure is possible, simultaneously restrict access, protect copies, and evaluate rotating related secrets. Never post state contents or plans into chats, public tickets, or uncontrolled logs.

### Why Must All Writers Be Stopped?

If another pipeline keeps applying during recovery, it can overwrite the newly restored state or alter resources the team is actively reconciling. Backend locking protects state operations when supported, yet does not automatically halt all workflows or out-of-band actions. Pause at the CI/CD layer and confirm no writing processes remain.

Do not remove a state lock just because one exists. First verify the lock-owning job has ended and no process can continue writing state.

## 4. Selecting the Right State Copy

The newest backup is not always the right one. If state was miswritten at 14:00, a 14:05 backup may already hold the broken state; a 13:50 copy may be safe yet lack valid changes from 13:55.

When selecting a recovery point, verify:

- **Right backend key and workspace:** never use development state to recover production or confuse keys across two root modules.
- **Creation timestamp:** determine whether the snapshot precedes or follows the error-inducing event.
- **Lineage:** confirm the snapshot belongs to the exact state history, not another system's state.
- **Serial:** inspect the state sequence number to gauge relative versions and spot abnormally stale copies.
- **Resource contents:** compare address and ID lists against inventory, logs, and recent changes.
- **Backup provenance:** prefer backend versioning/snapshots or backups with integrity controls and protection.
- **Compatibility:** confirm Terraform/provider versions and state format are readable.

### Lineage and Serial in Terraform

Terraform state includes metadata such as lineage and serial:

- **Lineage** identifies the history of a specific state. State from a different lineage may belong to an independent configuration.
- **Serial** increments when state updates. It helps detect certain cases where older state attempts to overwrite newer state.

These two fields are important safety guards, not an absolute chronological order across all systems. Never edit state JSON directly to alter lineage or serial to bypass checks. If conflicts arise, verify snapshot provenance and follow backend/tool recovery workflows.

## 5. Recovering from Remote Backend Versioning

If the backend stores state in object storage with versioning or snapshots, an earlier version can be restored via storage service mechanisms. This is often a good way to retrieve a pre-incident state object, though caution is needed because storage-level restores can bypass Terraform locking.

General workflow:

1. Stop all pipelines and clients permitted to write to state.
2. Confirm exact bucket/container, object key, and workspace.
3. List state versions with timestamps, version IDs, and metadata.
4. Select the pre-incident version and verify lineage/serial/contents if possible.
5. Keep the current version intact for rollback or investigation.
6. Restore/copy the selected version per backend guidelines.
7. Check permissions, encryption, metadata, and locking after restoration.
8. Use Terraform to read the restored state, then proceed to resource reconciliation.

Operation names and version restore behavior differ across S3, Azure Blob, GCS, and other backends. Do not apply one generic command to every service. Verify how the backend handles version history, lock metadata, and consistency semantics.

### Do Not Overwrite Current State Before Preserving It

Before restoring, store the current snapshot in a safe location. The current version may contain valid changes newer than the chosen backup. Without preserving it, the team can lose evidence needed to re-import resources or recover updates made after the recovery point.

## 6. Recovering via Terraform CLI

Terraform provides state reading and writing commands. These are advanced operations; execute only after stopping writers, confirming the right backend/workspace, and saving a copy of current state.

### Read Current State

```shell
terraform state pull
```

This command writes current state to standard output. If saving to a file for recovery, redirect output safely while preserving your shell environment's UTF-8 encoding, set restricted permissions, and never add the file to the repository. Never print state contents to public CI logs.

### Push a State File to the Backend

```shell
terraform state push ./recovery/known-good.tfstate
```

`terraform state push` can push local state to the current backend. Terraform checks conditions like lineage and serial to prevent improper state writes. If the backup is older than existing state, the command may reject it due to a lower serial.

Do not reflexively add `-force` to bypass errors. That option skips certain lineage/serial protections and can overwrite existing state with an unsuitable snapshot. Consider it only under special recovery procedures after preserving current state, verifying exact backup provenance, assessing actual resources, and obtaining authorized owner approval.

### Prefer Controlled Recovery Methods

Depending on backend and situation, prefer:

- Restoring a version using backend versioning features per official documentation;
- Using `terraform state push` when procedures and lineage/serial checks allow;
- Running narrow-scoped imports or state operations to fix missing/extra links rather than replacing the entire state.

Do not hand-edit state JSON structure, and do not delete lock files or metadata just to make commands pass. Those actions can render state inconsistent or unrecoverable.

## 7. Reconciling State Against Actual Resources

Once readable state is restored, do not apply immediately. Build a map between state addresses, IaC configuration, and objects existing on the cloud.

A minimal reconciliation table:

| State status | Actual status | Possible meaning | Handling direction |
|---|---|---|---|
| Address and ID present | Resource exists with matching ID | Link may still be valid | Refresh, compare attributes, and review plan |
| Address and ID present | Resource was deleted | Backup may be old or resource deleted outside IaC | Determine whether to recreate or decommission; do not apply immediately |
| Address absent | Resource still exists | Resource created post-backup, lost from state, or managed by another system | Verify owner; import if this config must continue managing it |
| Address present | Actual ID differs or resource replaced | State may point to stale ID | Verify new resource and perform controlled import/move |
| Address absent | No resource exists | May have been completely removed | Confirm inventory and update configuration if needed |

Reconciliation should draw on multiple sources: cloud inventory/APIs, state, plans, audit logs, change records, backup catalogs, owner tags, and input from operations teams. Do not rely solely on resource names since names can be reused or lack global uniqueness.

## 8. Refresh-Only Plan to Observe Drift

Terraform offers refresh-only mode to inspect external changes on managed resources without planning infrastructure modifications toward desired configuration.

```shell
terraform plan -refresh-only
```

This command generates a plan that updates state to match provider-read information if applied. It does not modify real infrastructure and does not write state until the refresh-only plan is applied.

After reviewing the output, if the goal is updating state to reflect verified current reality, run:

```shell
terraform apply -refresh-only
```

Do not apply refresh-only mechanically. If an out-of-band change was unauthorized or is not desired state, recording it into state shifts the management baseline. Classify drift first:

- Valid and approved changes;
- Unintended changes needing restoration via IaC;
- Intentionally deleted resources;
- Accidentally deleted resources needing recreation;
- Resources transferred to another owner or management system.

Only after deciding how to treat drift should state or configuration be updated along the approved path.

## 9. Handling Resources That Exist Yet Are Missing from State

An older backup may omit resources created after the backup timestamp. If these resources still exist and should be managed by the current configuration, bring them back into state rather than letting Terraform create duplicates.

### Importing Existing Resources

Terraform supports `import` blocks in configuration (Terraform 1.5 and later) or the `terraform import` command. Example with an `import` block:

```hcl
import {
  to = aws_s3_bucket.reports
  id = "company-prod-reports"
}
```

The corresponding resource block must also be declared and match actual configuration. Then run plan to see how Terraform will import and whether it proposes attribute changes.

CLI command format:

```shell
terraform import aws_s3_bucket.reports company-prod-reports
```

Importing links an existing resource to a resource address in state; it does not automatically generate the complete desired configuration. Review configuration and plan after import to prevent Terraform from modifying or replacing resources unexpectedly.

### Verify the Exact Owner Before Importing

Do not import a resource merely because you found an object with a matching name. Confirm ID, account, region, owner, and whether another state already manages it. A single resource must never be managed concurrently by multiple independent states.

## 10. Handling Old Addresses, Deleted Resources, and Moved Resources

After restoring a backup, you may encounter resource addresses that no longer match the current design.

### Resources Intentionally Deleted After the Backup Timestamp

An older backup may contain resources subsequently decommissioned. During refresh, the provider may report the object not found; a standard plan may propose recreating it because configuration still declares the resource. If the decommission decision remains valid, update configuration or state per proper procedures before applying.

Do not use `terraform state rm` to hide errors before confirming the goal. This command removes the link from state without deleting the actual resource. Use it only when the resource no longer belongs to this state's management scope and the new owner is established.

### Resources Whose Addresses Moved in Code

If a resource was refactored from an old address to a new address, preserve state links using a `moved` block or `terraform state mv` per proper procedures. Simply restoring old state and applying new code without declaring the move can cause Terraform to misinterpret it as deleting the old resource and creating a new one.

Example `moved` block:

```hcl
moved {
  from = aws_instance.api
  to   = module.application.aws_instance.api
}
```

This example is valid only if the old and new addresses match the actual module structure. After adding it, run plan to confirm Terraform recognizes an address move rather than a resource replacement.

## 11. Distinguishing Post-Restore Scenarios

An old state backup can produce several types of discrepancies. Handle each case individually:

| Scenario | Risk if applied immediately | Next step |
|---|---|---|
| Resource in backup still exists | Attribute drift may exist | Refresh and review changes |
| Resource in backup was deleted later | Terraform may propose recreation | Verify decommission vs. incident; update config/state to match goal |
| New resource exists yet missing from backup | Terraform may propose duplicate creation | Verify owner, then import if this state should manage it |
| Resource changed ID or was recreated | State may point to stale ID | Verify new ID and perform controlled import/move |
| Resource belongs to another state | Risk of duplicate management | Establish single owner and avoid arbitrary imports |
| Provider/schema changed | Refresh/plan results may differ | Use compatible toolchain and review upgrades separately |

The objective is reconstructing a state that accurately reflects the set of resources this configuration is responsible for managing, not forcing every cloud resource into one state.

## 12. End-to-End Recovery Workflow

A reference workflow for state incidents:

```mermaid
flowchart TD
    A[Detect state missing, corrupted, or wrong] --> B[Stop all writers and applies]
    B --> C[Preserve current state, logs, and artifacts]
    C --> D[Identify backend, key, workspace, and recovery point]
    D --> E[Check lineage, serial, timestamp, and inventory]
    E --> F[Controlled copy restore]
    F --> G[Reconcile state with real resources]
    G --> H[Refresh-only plan and drift review]
    H --> I[Import, move, or reconcile required addresses]
    I --> J[Run normal plan and review full impact]
    J --> K{Owner approved?}
    K -- No --> L[Stop and investigate further]
    K -- Yes --> M[Controlled apply if needed]
    M --> N[Verify resources, state, and service]
    N --> O[Re-enable pipeline and write post-incident review]
```

### Detailed Phases

1. **Containment:** pause writers, protect the backend, and notify owners.
2. **Evidence preservation:** save current state, backups, logs, plans, commits, and operation timestamps.
3. **Recovery point selection:** choose a snapshot matching backend/workspace, verifying lineage, serial, and contents.
4. **State restore:** use backend versioning or approved Terraform CLI procedures.
5. **Reality reconciliation:** cross-check each address against actual cloud IDs and status.
6. **Refresh and repair:** run a refresh-only plan, import missing resources, handle deleted resources or moved addresses.
7. **Normal plan review:** generate a new plan from code and reconciled state; carefully inspect create/update/replace/destroy.
8. **Controlled apply:** apply only when owners and authorized approvers accept the impact.
9. **Verification:** check state, resources, dependencies, service health, and data.
10. **Resume and learn:** re-enable pipelines, monitor, and update preventive measures.

## 13. Post-Recovery Verification

Do not close an incident simply because Terraform can read state. Verify both management data and actual resources.

### State Checks

- Backend key and workspace match the environment.
- State lineage matches the intended recovery state.
- Resource list and IDs have been reconciled.
- No abnormal locks or unexpected writers remain.
- Imported/moved resources are bound to the right addresses.
- Pre- and post-recovery backups are stored per policy.

### Infrastructure and Service Checks

- Required resources are present with appropriate attributes.
- No resources were duplicated or unexpectedly deleted.
- Databases, volumes, and object data meet integrity requirements.
- Dependent DNS, networking, IAM, keys, and endpoints operate properly.
- Monitoring, alerting, and backup jobs have resumed.
- Owners confirm the service meets recovery criteria.

### Final Plan Check

After state and resources are reconciled, run a new plan. Every proposed change must be fully explained. If unexpected changes persist, continue investigating; do not apply merely to force a clean empty plan.

## 14. Preventing State Incidents

The best recovery is a procedure verified before an incident happens. Teams should:

- Use remote backends with proper access control, encryption, and locking;
- Enable versioning/snapshots or state backups as required;
- Periodically test restores in a safe environment;
- Restrict state read/write permissions and protect backups like sensitive data;
- Enforce pipeline concurrency to prevent multiple writers in the same scope;
- Record commit, Terraform/provider versions, and pipeline runs for each change;
- Restrict cloud edits outside IaC and detect drift;
- Manage resource ownership and avoid multiple states managing one object;
- Maintain runbooks specifying who picks recovery points and approves restores;
- Test recovery capabilities for both state and critical data/infrastructure.

An untested backup is only an assumption about recoverability. Drills should measure the time to locate the right snapshot, restore the backend, reconcile resources, and bring the service back online.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Thinking restoring state restores VMs/databases/data | Actual resources and data remain unrecovered | Separate state recovery plans from resource/data recovery |
| Restoring the newest backup without checking | May restore the corrupted state version itself | Pick recovery point based on incident timeline and inventory |
| Failing to pause pipeline writers | State may be overwritten during recovery | Freeze applies and confirm no running processes remain |
| Failing to save current state before restore | Loses evidence or valid updates post-backup | Preserve current snapshot and logs |
| Selecting wrong workspace/backend key | May corrupt another environment's state | Independently verify account, backend, key, and workspace |
| Using `state push -force` to bypass serial/lineage | Overwrites wrong state or disables safety guards | Investigate provenance and use force only under approved emergency procedures |
| Applying immediately after restore | May duplicate, replace, or destroy resources | Reconcile, refresh-only plan, and normal plan before apply |
| Failing to import new post-backup resources | Terraform may create copies of existing resources | Verify IDs and import under right owner/address |
| Using `state rm` for every extra resource | Actual resources can become orphaned | Confirm decommission, ownership, and goal before removing state |
| Failing to check encryption keys and data backups | State recovers yet data cannot be decrypted | Protect keys, snapshots, and retention on separate lifecycles |

## 16. Recommended Practical Procedure

When state is lost, corrupted, or must revert to a copy, follow these steps:

1. Stop all pipelines and actions capable of writing state.
2. Verify the right backend, key, workspace, and environment.
3. Preserve current state, backups, logs, and plan artifacts.
4. Pick a snapshot based on incident timestamp, lineage, serial, and inventory.
5. Restore using a proven backend or Terraform mechanism.
6. Reconcile state with actual cloud resource IDs and status.
7. Run a refresh-only plan to inspect drift; do not apply before classifying.
8. Import missing resources, handle deleted resources, and fix moved addresses per owner.
9. Generate a new normal plan, review create/update/replace/destroy, and request approval.
10. Perform a controlled apply if needed, then verify state, data, services, and inventory.
11. Re-enable pipelines, monitor, and update runbooks post-incident.

## 17. Self-Check

Suppose production state is restored from a 10:00 snapshot, yet another pipeline created a new server at 10:15 and an old database was decommissioned at 10:20. Answer:

- Why does the 10:00 snapshot not fully represent current resources?
- What evidence must be preserved before restoring?
- How do you verify lineage, serial, backend key, and workspace?
- How should the existing new server missing from state be handled?
- How should the decommissioned database still present in the old snapshot be reconciled?
- When do you use a refresh-only plan, and when do you need import or `state rm`?
- Why shouldn't you run `state push -force` immediately upon seeing a serial error?
- What conditions must be met before re-enabling production apply pipelines?

State recovery is only complete when state, configuration, and actual resources are reconciled, discrepancies have clear handling decisions, and related services are verified. A state copy restores management relationships; inventory, provider refreshes, data backups, and plan reviews ensure the team continues operating on actual infrastructure safely.
