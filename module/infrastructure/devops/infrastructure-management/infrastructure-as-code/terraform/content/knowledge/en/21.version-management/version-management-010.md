# Preparing recovery plans and evaluating state downgrade limits

**Chapter: Version Management**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs. When upgrading the Terraform CLI or providers, state structures can be updated to match the new version. If you later need to revert to an older version, recovery is not as simple as reinstalling an older binary or copying an old state file into the backend.

A recovery plan must distinguish three objects: HCL configuration code, Terraform/provider versions, and state snapshots. Each object has its own lifecycle and compatibility limits. Rolling back configuration code can return the repo to an earlier HCL version; downgrading the CLI or provider may be blocked by upgraded state formats and schemas; restoring a state snapshot only recovers what Terraform remembers, and does not automatically return cloud resources to their prior state.

This lesson covers preparing snapshots before upgrading, understanding lineage and serial, evaluating downgrade compatibility, restoring state from backends or copies, and verifying infrastructure after recovery.

## 1. Distinguishing configuration rollback, tool downgrade, and state restore

Three operations are often lumped together as "rollback," yet they solve different problems:

| Operation | Component reverted | What does NOT happen automatically |
|---|---|---|
| Revert configuration | HCL, module sources, variables, and lock file in repository | Does not restore state or modified resources |
| Downgrade Terraform/provider | Terraform CLI binary or provider plugin | Does not guarantee the older version can read newer state/schemas |
| Restore state | Previously saved state snapshot | Does not reverse changes already applied on the cloud |

For example, an `apply` changed an instance type and updated state. Reverting the HCL commit only sets configuration back to the old value; the next plan may propose changing the instance back. To use an older Terraform CLI, you also must check state formats and provider schemas. If you restore the pre-apply state snapshot, live infrastructure may still be on the new instance type, leaving state and reality out of sync.

Before picking an approach, clarify the recovery objective: restoring code to a stable release, restoring the ability to run Terraform, recovering corrupted state data, or returning live infrastructure to its pre-incident state.

## 2. What does a state snapshot store?

Terraform State is the data Terraform uses to track bindings between resource addresses and real-world objects, along with attributes and metadata needed for planning. A snapshot can contain:

- Managed resource instances and module instances.
- Identifiers returned by providers, such as VPC IDs, instance IDs, or database identifiers.
- Resource attributes read or recorded.
- Provider configuration associations needed for resource lifecycles.
- Root module outputs.
- Metadata about state format, lineage, and serial.

State is not a full copy of cloud infrastructure. Nor is it a backup of application data, volumes, or databases. Restoring state does not equal restoring business data or service configurations outside Terraform.

State can contain sensitive information, including attributes marked `sensitive`. All state copies, pulled files, backups, and recovery artifacts must be protected as sensitive data.

## 3. State format version, Terraform version, lineage, and serial

A state snapshot carries metadata that helps Terraform identify its format and history:

| Metadata | Role |
|---|---|
| State format version | Indicates the state data format version |
| Terraform version | Terraform version that wrote the snapshot |
| Lineage | Identifier for the state's history line |
| Serial | Snapshot sequence number within the same lineage |

**Lineage** distinguishes independent states. When restoring or pushing state, confirm the snapshot belongs to the exact state and workspace. Never take state from another environment simply because resource names match.

**Serial** identifies which snapshot is newer within the same lineage. An older snapshot can have a lower serial than the current state. Terraform uses lineage and serial as part of safety checks when writing state.

Do not manually edit these metadata fields to bypass compatibility errors or force overwrites. Incorrect edits can cause Terraform to accept a snapshot from the wrong source or reject needed operations.

## 4. Why might downgrading Terraform not be feasible?

A newer Terraform CLI can write state in a format or with metadata that an older CLI does not understand. An older CLI may refuse to read state written by a newer version. Downgrading the binary does not automatically convert state back to an older format.

Limits to evaluate:

- Newer state formats may be unsupported by older CLIs.
- Newer configuration features or HCL syntax may not exist in older CLIs.
- Newer provider plugins may write state schemas unreadable by older providers.
- Module or provider sources may require a higher Terraform version.
- Lock files and version constraints may not fit older toolchains.

Never assume every Terraform version can read state from every other version. Compatibility must be verified per specific versions, release documentation, and testing against a state copy in an isolated environment.

## 5. Provider schemas can make downgrades harder

Providers define schemas for resources and data sources. When upgrading a provider, the newer version may change attribute representations or execute state migrations converting old data to the new schema.

Some changes are backward compatible; some require migrations; some older provider versions cannot understand state already written by a newer provider.

Example risk:

1. An older provider version stores an attribute under schema A.
2. A newer provider upgrades state to schema B when reading or writing the resource.
3. Later, an operator restores the lock file to use the older provider.
4. The older provider does not understand schema B and may fail during refresh, plan, or resource operations.

Not every provider upgrade changes state schemas, but read changelogs and migration notes before upgrading. Do not assume that because an older provider still installs, it can manage current state.

## 6. Lock files and version constraints

The **.terraform.lock.hcl** file records selected provider versions and package checksums. It helps initializations of the same configuration use providers consistently.

Example provider constraint:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

The constraint above allows compatible releases in the 5.x branch under pessimistic constraint rules. The lock file records the specific version picked during initialization.

During an intentional upgrade, **terraform init -upgrade** can select a newer provider version satisfying constraints and update the lock file. This is not a rollback command. To return to an earlier provider version, verify constraints allow that version, restore or update the lock file in a controlled manner, and verify state schema compatibility.

Do not delete the lock file to work around downgrade errors. Deleting the file can cause Terraform to pick a different provider version and increase the number of variables to verify.

## 7. Preparing before upgrading Terraform or providers

A recovery plan should be prepared before running upgrades:

1. Record the current Terraform CLI version.
2. Record provider versions from the lock file.
3. Record module sources and versions/refs.
4. Identify the backend, workspace, and state key in use.
5. Run `plan` and save review output per workflow.
6. Create a pre-upgrade state snapshot or backup.
7. Verify the backup is readable and belongs to the right lineage/workspace.
8. Read changelogs, deprecations, and state migration notes for Terraform/providers.
9. Check whether older versions can read state after the upgrade.
10. Identify the accountable owner and stop/recovery criteria.

Example toolchain recording commands:

~~~bash
terraform version
terraform providers
terraform workspace show
terraform state list
~~~

Note that commands reading state can expose sensitive data. Do not put full outputs into public logs or broadly accessible tickets.

## 8. Creating a state copy before changes

For state accessible via Terraform CLI, export the current snapshot:

~~~bash
terraform state pull > state-before-upgrade.tfstate
~~~

The resulting file contains the state snapshot and may include secrets or sensitive attributes. Store the file in a private backup vault, encrypted per policy, with restricted access and a retention period.

For remote backends, enable versioning or state history features supported by the service:

| Backend | Versioning mechanism to check |
|---|---|
| Amazon S3 | Bucket versioning and object version access permissions |
| Google Cloud Storage | Object versioning and retention |
| Azure Blob Storage | Blob versioning, soft delete, or service snapshots |
| HCP Terraform/Terraform Enterprise | State version history and restore permissions |
| Local backend | Protected state copies and workflow-managed backup files |

Never assume versioning features are enabled by default. Verify backend configuration, read/restore permissions, and test recovery procedures before relying on them.

## 9. Difference between backing up state and backing up infrastructure data

Backing up state protects the data Terraform uses to track resources. It does not back up data inside databases, filesystems, object storage, or application systems.

| Backup type | What can it recover? | Example |
|---|---|---|
| Terraform state snapshot | Bindings, attributes, and outputs recorded by Terraform | Pre-upgrade state |
| Configuration backup | HCL, module sources, variables, and lock file | Git commit or release tag |
| Service data backup | Application data and stored contents | Database snapshot, object version, volume backup |
| Backend backup | State objects and service version history | S3 object version or HCP state version |

A database rollback plan requires database data backups and its own restore workflow. Restoring an old Terraform state cannot recover rows deleted from a database.

## 10. Restoring state from a remote backend

If state is corrupted or an upgrade wrote an unwanted snapshot, you may need to restore a previous version from the backend. General sequence:

1. Stop pipelines and Terraform operations writing to the state.
2. Confirm the right backend, workspace, and state key.
3. Save the current state so you have a fallback recovery point if needed.
4. Pick the pre-incident snapshot based on timestamp, lineage, and serial.
5. Perform the restore using mechanisms supported by the backend.
6. Verify permissions, version, and lock status.
7. Run `plan` to compare restored state against current infrastructure.
8. Continue to `apply` only after understanding every change proposed by the plan.

With S3, you may need to restore the chosen object version per bucket governance procedures. With GCS or Azure Blob, use the corresponding object/blob version restore mechanism. With HCP Terraform, use workspace state version history per permissions and workflow.

Never swap state objects while another `apply` is running. State locking coordinates Terraform operations, but direct restores via storage consoles/APIs must also be coordinated to avoid overwriting newer state.

## 11. Restoring local state

With a local backend, state usually resides in **terraform.tfstate**. Depending on operations, Terraform may create **terraform.tfstate.backup**. Operators can also save separate copies prior to upgrades.

Local restore workflow:

1. Stop any Terraform processes using the working directory.
2. Back up the current state file before making changes.
3. Identify the backup matching the exact root module and workspace.
4. Cross-check timestamp, lineage, and serial if available.
5. Restore the file according to internal procedures.
6. Run state inspection commands and `plan` to verify.

Never use a state file taken from another machine or another workspace without verifying its origin. Identical filenames do not mean the same state.

## 12. Using terraform state push carefully

Terraform provides **terraform state push** to write a state file into current state. This is a sensitive operation because it can replace the snapshot managed by the backend.

Example syntax:

~~~bash
terraform state push recovered.tfstate
~~~

Terraform performs safety checks, including checking lineage and serial where applicable. If metadata does not match, the command can reject the push to prevent overwriting newer state or state from a different lineage.

The **-force** flag bypasses certain safety checks. Never use this flag as routine error handling. Consider it only inside an approved recovery procedure, after verifying snapshot origin, backend, workspace, lineage, serial, and backing up current state.

State push does not alter cloud resources. After writing state, always run `plan` and compare with live reality before running `apply`.

## 13. Evaluating Terraform CLI downgrade feasibility

Before running an older CLI, check:

- Does the older version support the current state format?
- Does the HCL configuration use syntax or features only available in the newer version?
- Do provider requirements allow running with the older CLI?
- Do any called modules declare a higher `required_version`?
- Are provider versions in the lock file compatible with the older CLI?
- Can it be tested on a state copy and isolated backend?

The **required_version** constraint declares which Terraform versions the configuration supports:

~~~hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"
}
~~~

This constraint is a configuration compatibility check; it does not install the right binary and does not convert state back to an older format.

If an older CLI rejects state written by a newer version, do not attempt to edit the version field in JSON or force state writes. Use a compatible Terraform version to recover, or restore a snapshot taken before the upgrade and verify in an isolated environment.

## 14. Evaluating provider downgrade feasibility

To revert to an older provider version:

1. Identify the pre-upgrade provider version from the lock file or released commit.
2. Check whether constraints in root and child modules permit that version.
3. Read changelogs of relevant versions for state migrations or breaking changes.
4. Restore the lock file or adjust constraints in a reviewed change.
5. Run `init` in a test environment with the target provider version.
6. Verify the provider can read the current state snapshot.
7. Run `plan` and inspect any abnormal changes.

Restoring a lock file only re-selects the provider package; it does not automatically reverse an upgraded state schema. If the newer provider converted state to a schema unsupported by the older version, you may need to restore the pre-migration state snapshot after evaluating impact on live infrastructure.

Do not downgrade a provider just because a single resource errored. Determine whether the error stems from configuration, APIs, permissions, provider bugs, or schemas before deciding.

## 15. Why can restoring old state create drift?

Suppose state S0 records an instance of type **t3.small**. A subsequent `apply` changes the instance to **t3.medium** and writes state S1. If you restore S0, state records the old value while the cloud is still running **t3.medium**.

When running `plan`, Terraform refresh may read the real value and propose changes to align infrastructure with current configuration. Depending on configuration, provider, and what occurred, `plan` may propose updates, replacements, or other changes.

This demonstrates:

- Restoring state is not rolling back resources.
- Old snapshots may not reflect subsequent cloud changes.
- A post-restore `plan` is mandatory to detect discrepancies.
- Never auto-apply simply because state restoration succeeded.

If live infrastructure represents the desired state, you may need to update HCL or use a reviewed refresh-only workflow to record reality. To return infrastructure to its pre-incident state, plan a dedicated cloud change evaluating downtime and data impact.

## 16. Distinguishing state recovery from infrastructure recovery

| Goal | Primary action | Evidence to verify |
|---|---|---|
| Corrupted state snapshot | Restore valid snapshot | Lineage, serial, `state list`, and `plan` |
| Buggy HCL release | Revert commit or configuration release | Diff, `validate`, and `plan` |
| New provider causes errors | Evaluate provider downgrade or patch | Changelogs, lock file, and `plan` on a copy |
| New Terraform CLI incompatible with old tools | Keep compatible toolchain or restore fitting snapshot | CLI version and state format |
| Cloud resource altered unintentionally | Resource recovery plan via provider/API | Service backups, `plan`, health checks |
| Application data lost | Restore service data backups | Integrity checks and RPO/RTO |

In a real incident, multiple actions may need coordination. Establish the sequence so state, HCL, and live infrastructure ultimately converge to an accepted state.

## 17. Recovery workflow after a failed upgrade

A controlled workflow can proceed as follows:

1. **Freeze changes:** pause apply pipelines and manual state operations.
2. **Scope the incident:** record root module, workspace, backend, Terraform version, and provider versions.
3. **Collect evidence:** preserve logs, plan artifacts, commits, lock files, and current state snapshots.
4. **Pick target:** decide whether to revert HCL, downgrade CLI/providers, restore state, or recover cloud resources.
5. **Check compatibility:** evaluate state format, provider schemas, and module constraints.
6. **Test recovery on a copy:** test the toolchain and snapshot in an isolated environment before altering production state.
7. **Execute recovery:** use the appropriate backend or Terraform workflow with an accountable owner.
8. **Plan and review:** inspect all creates/updates/deletes/replaces and verify account, region, and workspace.
9. **Controlled apply:** apply only when the plan matches the recovery goal and is approved.
10. **Verify post-recovery:** inspect resources, service data, outputs, logs, and the new state.
11. **Reopen pipelines:** update toolchain pinning and record the recovery decision.

~~~mermaid
flowchart TD
    A[Upgrade failed] --> B[Freeze apply and preserve evidence]
    B --> C{Recovery goal?}
    C -->|HCL or module| D[Revert configuration and review plan]
    C -->|CLI or provider| E[Check version and state compatibility]
    C -->|State snapshot| F[Select snapshot for right backend and workspace]
    C -->|Resources or data| G[Recover services via separate backups]
    E --> H[Test in isolated environment]
    F --> H
    D --> I[Plan and review full impact]
    G --> I
    H --> I
    I --> J[Approved apply if needed]
    J --> K[Verify state and infrastructure]
~~~

## 18. Common mistakes during downgrades or restores

| Mistake | Consequence | Resolution |
|---|---|---|
| Installing an older Terraform CLI and running immediately on new state | Older CLI may fail to read the state format | Test compatibility on a copy first |
| Thinking restoring state rolls back cloud | State and live resources diverge | Plan and recover infrastructure separately |
| Using a state backup from another workspace | Bindings can point to wrong resources | Verify backend, key, workspace, and lineage |
| Using an older provider after state migration | Older provider may not understand new schema | Check changelogs and test on a state copy |
| Deleting the lock file to downgrade | Terraform may pick unexpected providers | Restore lock file in a controlled way |
| Using `init -upgrade` when trying to revert to an old version | Providers may upgrade further instead | Pin versions and manage the lock file |
| Using `state push -force` to bypass all errors | Can overwrite valid state or wrong lineage | Use only in approved recovery procedures |
| Manually editing state JSON to change format version | Breaks structure and metadata | Use supported Terraform/backend recovery |
| Not pausing pipelines before restoring | Another apply can overwrite the restored snapshot | Freeze operations and coordinate locks |
| Skipping `plan` after restoring | Misses drift and replacements | Review plan before every `apply` |
| Backing up only state without data backups | Cannot restore application contents | Maintain separate backups for data services |

## 19. Checklist before approving a downgrade or restore

- [ ] Goal clarified as reverting HCL, downgrading CLI/providers, restoring state, or rolling back infrastructure.
- [ ] Terraform version, provider versions, and module sources/refs recorded.
- [ ] Backend, workspace, and state key confirmed.
- [ ] Current state copy saved and protected.
- [ ] Recovery snapshot belongs to the exact lineage and workspace.
- [ ] State format compatibility evaluated against the target Terraform CLI.
- [ ] Provider schema migrations and old provider state readability checked.
- [ ] Lock file and version constraints reviewed.
- [ ] Other apply pipelines paused or coordinated.
- [ ] Recovery tested on a copy or isolated environment when feasible.
- [ ] Separate service data backups identified if data rollback is needed.
- [ ] `plan` executed after restore and all actions reviewed.
- [ ] Accountable owner assigned for post-recovery verification.
- [ ] Audit record kept for snapshot, decisions, and recovery outcomes.

## 20. Conclusion

Downgrading Terraform or providers can be limited by state formats, HCL features, provider schema migrations, and module requirements. Lock files help reproduce provider versions, but do not reverse state migrations automatically. Restoring a state snapshot only recovers what Terraform remembers, and does not return cloud resources or application data to prior states.

Prepare snapshots before upgrading, record lineage/serial, protect state copies, and verify compatibility in an isolated environment. When recovery is required, halt write operations, confirm the right backend/workspace, select a valid snapshot, run `plan`, and cross-check with live infrastructure before applying. Separating state recovery, configuration rollback, and data recovery reduces the risk of corrupting state or causing further outages during incident handling.
