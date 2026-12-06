# Restoring Verified State and Checking Lineage and Serial

In the **Backup and Recovery** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson guides you through selecting and restoring a trustworthy Terraform state copy. Before replacing the active state, operators must confirm the exact backend and workspace, verify the copy's origin, compare `lineage` and `serial`, and compare state contents against real infrastructure. These steps help prevent attaching the wrong state to another environment or causing Terraform to misunderstand resource ownership.

Terraform state stores the mapping between resource addresses in configuration and the real objects Terraform manages, along with attributes needed to plan changes. State is not a backup of VMs, databases, or application data. Restoring state only restores Terraform's management metadata; it does not revert infrastructure to an older state. Therefore, an older state copy is only safe when the operator has verified it accurately describes existing objects and understands all changes that occurred since the copy was created.

## Learning Objectives

After this lesson, learners can:

- Explain the role of Terraform state in tracking resources and distinguish state from infrastructure data backups.
- Identify the right backend, workspace, and environment scope before restoring.
- Read and interpret `lineage` and `serial` in state, and understand the safety checks during state push.
- Evaluate the origin, integrity, and suitability of a state copy.
- Execute a controlled recovery procedure, preserve the current state, and verify results with `plan`.

## 1. What Does State Contain and Why Does Restoration Require Caution?

In every run, Terraform uses state to know which object an address like `aws_instance.app` or `kubernetes_namespace_v1.orders` represents. State can contain:

- Resource and module addresses in the Terraform configuration.
- Object IDs on the target platform, such as instance IDs, ARNs, namespace names, or other resource identifiers.
- Attributes read from providers, dependency metadata, and output values.
- Internal metadata about the state format version, state history, and the Terraform version that wrote the state.

State frequently contains sensitive data, including values marked `sensitive` in configuration. Marking `sensitive` primarily controls how Terraform displays values in output; it does not strip data from state. Therefore, state files and backups must be protected like a secrets store: encrypted at rest and in transit, read-restricted, copy-controlled, and kept out of Git, public artifacts, and CI logs.

| Component | Role | What to verify during recovery |
|---|---|---|
| Backend | Where Terraform reads and writes state, possibly with locking and version history | Do the backend, bucket/container, key, or state path match the environment? |
| Workspace | Separates states per workspace within one configuration | Does the current workspace match the selected copy? |
| Resource address | Resource identifier in Terraform configuration | Does the address still align with current source code? |
| Resource ID | Links a Terraform address to a real object | Does the object exist and is it the intended resource? |
| `lineage` | Identifies a continuous state history stream | Does the copy belong to the same state lineage? |
| `serial` | Sequential snapshot number within the same lineage | Is the copy older than the current state, and why? |

Restoring state differs from restoring application data. For instance, if a database is deleted, bringing back an older state can make Terraform believe the database is still managed under the old mapping, but it does not recreate lost data. If an instance was replaced after the backup timestamp, an older state may still point to the previous instance's ID. In both cases, resources or data must be restored under a separate procedure before resynchronizing state.

## 2. Understanding `lineage` and `serial`

Every state has a `lineage` field, typically a UUID generated when a new state stream is initialized. Subsequent updates along the same state history preserve the same lineage. This field helps Terraform distinguish two states that look similar in content but belong to different management histories.

The `serial` field is the sequential snapshot number within the same lineage. Each time Terraform writes a new state, `serial` increments. Serial helps detect when an older copy is about to overwrite a newer state. It is neither the backup creation timestamp, nor the count of `terraform apply` runs, nor the source code version.

Illustrative example:

```json
{
  "version": 4,
  "terraform_version": "1.x",
  "serial": 42,
  "lineage": "8f4d2c10-7b63-4a8a-ae1b-0d1a2b3c4d5e"
}
```

The values in this example only illustrate metadata structure. Do not manually edit `lineage` or `serial` to make a copy appear valid. The `version` field in the example is the state format version; it has a different meaning from `serial`.

### Interpreting Comparisons Between Two States

| Comparison result | Possible meaning | Appropriate action |
|---|---|---|
| Same lineage, candidate has lower serial | Copy belongs to the same history but is older than the current snapshot | Verify changes after the snapshot; restore only with a clear reason and plan |
| Same lineage, candidate has higher serial | Copy may contain a newer snapshot than the state being read | Check origin and history; confirm exact workspace and backend before using |
| Different lineage | Two states belong to different histories, or wrong environment/copy selected | Stop recovery and investigate origin; never force overwrite just to bypass the check |
| Same lineage, same serial | Two copies share the same sequence number in one history | Still compare contents, storage source, and real objects; equal serial does not prove identical files |

When using `terraform state push`, Terraform checks the `lineage` and `serial` of the target state to prevent accidentally overwriting a different or newer state. By default, the command rejects state with a different lineage and rejects copies with a lower serial than the stored state. The `-force` option bypasses these safety checks. Therefore, `-force` is not a routine way to handle push errors; it may only be considered in an approved recovery workflow after saving the current state and proving the candidate copy is the one that must be restored.

## 3. Verifying the Right Copy Before Recovery

A state copy with valid JSON can still be from the wrong environment or no longer accurately describe infrastructure. Verify both origin and content.

### Confirming the Recovery Target

First, inspect the root module configuration, backend, workspace, and provider account or project information. In an organization with multiple accounts, regions, and clusters, also check provider aliases and environment variables passed by pipelines. Do not rely solely on workspace name because it does not prove the selected backend key, cloud account, or cluster is correct.

Read-only commands can assist verification:

```bash
terraform workspace show
terraform state pull
```

`terraform workspace show` displays the currently selected workspace. `terraform state pull` reads the current state from the configured backend and prints it to standard output. If saving output to a file to preserve the pre-recovery state, place the file in access-restricted storage because it may contain secrets. Do not paste state contents into tickets, chat, or ordinary logs.

If the workspace or backend is wrong, stop and fix the environment selection per operational procedures before continuing. Do not use a state copy to guess backend keys or workspaces.

### Verifying Source and Timestamp of the Copy

Prefer copies from backend version history, controlled backup systems, or documented export procedures with a clear origin. Cross-check:

- Backend, state key or path, and workspace the copy represents.
- Creation time, user or pipeline that created it, reason for creation, and related deployment ID.
- `lineage`, `serial`, state format version, and Terraform version that wrote the snapshot.
- File size, checksum if provided by the backup system, and integrity check results.
- Change logs, saved plans, pipeline history, and infrastructure changes after the snapshot timestamp.

File modification time is only one indicator, insufficient to conclude it is the latest or right copy. A later copy may already contain a broken state from a mistaken operation. Conversely, an older copy may be the last confirmed good version before state corruption. Combine metadata with change history and actual resource status.

### Inspecting Contents and Resource Mappings

Read the copy's metadata in a secure environment and inspect the list of addresses, modules, object IDs, and key attributes. Cross-check high-risk objects such as databases, volumes, networks, IAM roles, Kubernetes clusters, and resources with easily confused names or IDs across environments. Verify several IDs via target platform read APIs or appropriate operational tools.

If state contains an address no longer in source code, determine whether it was intentionally unmanaged, refactored across modules, or indicates the wrong copy was chosen. If source code has resources newer than the snapshot, determine whether those resources were already created and whether another state manages them. Do not manually delete or edit entries in the JSON file to make the list appear to match.

If `lineage` differs from the current state, stop. You may have selected state from another workspace, another backend, a fresh initialization, or a copy from a different project. Proceed only after its origin is clarified and an appropriate state transition process is chosen.

## 4. Controlled Recovery Procedure

Recovery is a high-impact change because all subsequent plan/apply runs will rely on the restored state. Follow this sequence:

1. **Stop writers.** Pause pipelines and operator Terraform commands capable of writing to the same state. Confirm no apply, refresh, or state operation is running. Use backend locking; do not disable locking just to force commands through.
2. **Confirm the environment.** Verify root module, backend, key, workspace, account/project, region, and provider aliases. Record the intended target in the change log.
3. **Preserve current state.** If current state is still readable, export a separate copy before replacing it. If unreadable, preserve the current backend version and metadata for investigation. Protect this copy as confidential data.
4. **Select the verified copy.** Check origin, checksum if available, `lineage`, `serial`, and resource list, and reconcile changes after the snapshot timestamp. Clearly identify which resources may have been created, replaced, or deleted since then.
5. **Choose a backend-appropriate restore method.** If the backend has version history, use its supported version restore process and keep all writers paused. For remote backends, `terraform state push` can upload a verified state file; this command enforces lineage/serial checks and backend locking by default. Do not replace the state object directly while other processes remain active.
6. **Handle rejected checks only after investigation.** If Terraform reports a lineage mismatch or a higher target serial, stop and re-verify. Do not add `-force` reflexively. Only use an override if you have proved the copy is the state to restore, saved the current state, obtained owner approval, and prepared a rollback plan.
7. **Read back state after recovery.** Pull state from the exact backend/workspace, confirm `lineage` and `serial` match the chosen copy, and verify addresses and IDs of critical resources.
8. **Check plan before re-enabling deployments.** Run a refresh-only plan to inspect differences between state and actual infrastructure, then run a standard plan to compare against current configuration. Investigate every unexpected create, delete, or replace proposal. Do not apply until differences are explained and the plan is reviewed.
9. **Re-enable pipelines under control.** Record the restored snapshot, verification results, and approver. Allow only one deployment stream to write state during the transition window, then restore normal schedules.

Example command to push a verified copy to a remote backend:

```bash
terraform state push ./verified-state.tfstate
```

Run the command only after confirming the right backend and workspace, pausing writers, protecting the current state, and completing input file verification. `terraform state push` is not a command to restore application data or roll cloud resources back to an older version.

With backends supporting versioning, restoring at the backend layer may be preferable. However, acting directly on the state storage object may bypass locks Terraform normally uses. Therefore, pause all writers and follow backend restore instructions, then read state back via Terraform to verify. Do not let version restoration discard previous state version history.

## 5. Post-Recovery Verification

A recovery command completing without error only proves the write finished. You cannot yet conclude state is safe for further applies. Verify independently across three layers.

### Verifying Metadata and State Content

Read state back from the right backend and workspace. Compare `lineage` with the selected copy; check `serial` reflects the expected snapshot and was not manually edited. Confirm critical addresses still map to the right object IDs. State inspection commands can be used:

```bash
terraform state list
terraform state show 'aws_instance.app'
```

`terraform state list` lists addresses present in the active state; `terraform state show` shows details for one address. Outputs may contain sensitive attributes, so run them only in controlled terminals and avoid saving to public logs. Replace the example address with an actual configuration address.

### Comparing State with Real Infrastructure

A refresh-only plan tells Terraform to read current status from providers and shows which state updates are needed to reflect existing infrastructure. Carefully review resources marked as nonexistent, changed IDs, and differing attributes. Do not automatically apply a refresh-only plan before verifying the cause; a refresh can overwrite state to match current infrastructure and erase mapping clues the team needs to investigate.

Next, run a standard plan to compare the restored state with desired configuration. Carefully inspect `create`, `update`, `delete`, and `replace` actions. A batch of creations may indicate state is missing real resources; a batch of deletions or replacements may indicate mismatched IDs or attributes in state. Halt deployments if the plan shows unexplained impact.

### Verifying Ownership and Dependencies

Check critical resources using target platform read APIs, operational dashboards, or suitable observability tools. Confirm Terraform manages the right resources and no other state claims ownership over the same object. Check dependency relationships such as instances and volumes, clusters and node pools, databases and subnets, or namespaces and related Kubernetes resources.

If a real object exists but is missing from the restored state, evaluate a controlled import procedure instead of creating a new one. If state points to a nonexistent object, verify deletion history and impact before letting Terraform recreate it or drop that entry. Every resource should have one clear management source so two states or tools never act on the same object.

## 6. Scenario Example: Candidate Copy Has a Lower Serial

Suppose the backend currently holds state with `lineage` `L` and `serial` `58`. The team finds a snapshot created before an incident, also with lineage `L` but `serial` `54`. This snapshot appears to be the last version before a faulty state write occurred.

You cannot conclude snapshot 54 is safe solely because lineage matches. The team must find out what the subsequent four state writes reflected: which resources were created, updated, replaced, or deleted; which pipelines ran; and what IDs real infrastructure currently holds. If changes after serial 54 were only state updates that can be safely resynchronized, restoration may be suitable. If a database was subsequently created or a volume replaced, snapshot 54 may no longer accurately describe running resources.

When pushing snapshot 54 with `terraform state push`, Terraform may reject it because the target state has a higher serial. This is a protective signal requiring investigation. The team saves the serial 58 state, pauses writers, verifies snapshot 54 contents, and plans how to handle changes made after the snapshot. Only after the recovery procedure is approved should state overwriting proceed. If the snapshot's lineage were `M` instead of `L`, the team must stop to determine why two state histories differ; do not use `-force` to mask that inconsistency.

After restoring, the team reads state back, checks key IDs, runs a refresh-only plan, and runs a standard plan. Only when proposed changes match the explained infrastructure status and configuration does the team re-enable the apply pipeline.

## 7. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Terraform reports lineage mismatch | Wrong state, workspace, backend selected, or newly initialized independent state | Stop operation; verify state origin and target |
| Terraform reports target state has higher serial | Input copy is older than current state | Compare change history and contents; restore only on explicit rollback decision |
| State push rejected due to active lock | Another process holds the lock or lock was not released | Verify process owning the lock; do not use `-lock=false` to bypass |
| State restored but plan proposes recreating many resources | State lacks addresses or IDs mismatch infrastructure | Stop apply; compare actual resources, backend, and chosen copy |
| Plan proposes deleting or replacing critical resources | Old snapshot, different config, or resource replaced outside Terraform | Verify IDs and change history; do not accept plan until impact is understood |
| Unable to read state file | File corrupted, incomplete, malformed, or truncated during copy | Re-acquire copy from verified source; check checksum and format |
| State restored but unknown who made changes | Missing backup history, pipeline logs, or audit | Preserve evidence, correlate version history and logs; add tracking next time |

Do not edit state JSON directly to fix `lineage`, `serial`, resource IDs, or attributes. When only one resource has drifted, narrower state operations like `import` or `move` may be more appropriate than replacing the entire state, though they still require planning and separate review. If the cause is the wrong backend or workspace, fix the operational target before attempting recovery again.

## 8. Recovery Record and Prevention

Each recovery should leave a brief record sufficient for others to reconstruct the decision:

- Environment, root module, backend, state key, and workspace recovered.
- Backup source, creation timestamp, checksum if available, `lineage`, and `serial`.
- Pre-recovery state `lineage` and `serial`, plus backup storage location of that state.
- Incident triggering recovery and infrastructure changes occurring after the snapshot.
- Recovery method, lock status, operator, and approver.
- Results of reading back state, refresh-only plan, standard plan, and real resource checks.
- Follow-up actions, including controlled imports or synchronization if unmapped resources remain.

To reduce emergency recovery risks, enable versioning or multi-version storage on the backend where supported, configure appropriate retention, encrypt state, and restrict read permissions. Create copies before risky state operations, periodically test recoverability, and record `lineage`/`serial` in operational records. Test recovery procedures in an isolated environment so the team understands locking, version selection, and plan verification before a production incident occurs.

## 9. Self-Check

1. What does `lineage` help distinguish between two state files?
2. Why does a lower `serial` not automatically prove a copy is wrong, yet still require investigation before restoring?
3. When `terraform state push` rejects due to a different lineage, what information must be verified before deciding the next step?
4. Why must the current state be saved before restoring an older snapshot?
5. After restoring, what types of discrepancies do a refresh-only plan and a standard plan help detect?

Recovering Terraform state is a decision about resource ownership and mappings. Verify the backend, workspace, snapshot source, `lineage`, `serial`, and actual IDs before writing state. After recovery, read state back and inspect `plan` until every proposed change has a clear explanation.
