# State Storage Migration and Consistency Verification

State is critical data for an IaC tool to link declarations in code to real infrastructure resources. As a project grows, a team may need to migrate state from a personal workstation to a shared backend, change object storage, move to a centralized management service, or reorganize storage scopes by environment.

Migrating state is a sensitive operational task. Moving to the wrong backend, wrong key, or wrong workspace can cause the tool to read an empty state and mistakenly assume resources do not yet exist. The plan may then propose recreating or replacing running resources. If two pipelines write state concurrently during migration, data can diverge or no longer reflect the same infrastructure state.

This article uses Terraform for illustration. The goal of the workflow is to move state storage while preserving accurate resource bindings, verifying the target backend, and resuming deployments only after proving state consistency.

## 1. How do state and backend differ?

State stores the mapping between resource addresses in configuration and resource identifiers on the platform. It can also contain provider-returned attributes, metadata, and sensitive data.

A backend determines where Terraform stores state and how it accesses it. Depending on the backend, it can also provide locking, versioning, or integration with a management service.

Examples:

- The local backend stores state in a file on the machine running Terraform.
- The S3 backend stores state in object storage and can use a locking mechanism supported by the backend.
- HCP Terraform stores state in service-managed workspaces.
- Other backends store state in their respective services or storage systems.

Basic management flow:

~~~mermaid
flowchart TD
    CONFIG["Terraform code"] --> ENGINE["Terraform CLI"]
    BACKEND["State storage backend"] <--> ENGINE
    PROVIDER["Provider / Platform API"] <--> ENGINE
    ENGINE --> PLAN["Compare and build plan"]
    PLAN --> APPLY["Apply changes"]
    APPLY --> PROVIDER
    APPLY --> BACKEND
~~~

Migrating a backend changes where state is stored and how Terraform connects to it. It does not mean moving cloud resources somewhere else. For example, migrating state from local to S3 does not move AWS servers, networks, or databases; it only moves the management data so Terraform continues recognizing those resources.

## 2. Distinguishing backend migration from other state operations

State-related operations serve different purposes. Identify the exact task type before running commands.

| Operation | Purpose | Primary impact |
|---|---|---|
| Backend migration | Move state storage location | Migrates state data to the target backend |
| Backend reconfiguration | Re-initialize connection to the chosen backend | Does not automatically migrate old state to the new backend |
| Resource address move | Change resource address in configuration | Updates address mapping inside state |
| Import resource | Adopt an existing resource | Adds resource binding into state |
| Remove binding | Drop resource binding from state | Terraform stops managing the resource via that state; real resource is not deleted automatically |
| Resource destroy | Destroy resource per configuration | Directly impacts real infrastructure |

In Terraform, when changing backends and wanting to transfer existing state, you typically use:

~~~bash
terraform init -migrate-state
~~~

If you only run:

~~~bash
terraform init -reconfigure
~~~

Terraform re-initializes the backend using the new configuration without running the state migration workflow from the old backend. The source state remains in its old location. If the new backend does not yet contain state, the next plan may see an empty state and propose creating new resources. Therefore, never use the reconfigure option in place of migration when the goal is to transfer existing state.

If the goal is to change resource addresses within the same state, consider a `moved` block or `terraform state mv`. If a resource already exists without a binding in state, an import workflow is required. None of these operations replaces backend migration.

## 3. When does state storage need to be migrated?

Common situations:

**Moving from local to a shared backend.** Multiple team members or pipelines need to share the same state with locking and version history.

**Changing backends due to operational requirements.** The organization adopts object storage, a centralized management service, or a new standardized backend.

**Splitting state by environment or owning team.** Development, staging, and production require separate permissions, lifecycles, or recovery workflows.

**Moving a repository or root configuration.** Code moves to a new location, while state must continue managing the same resources.

**Changing storage policies.** The current backend no longer satisfies encryption, versioning, auditing, or authorization requirements.

Before choosing an approach, pinpoint the exact objective: merely changing storage location, changing resource addresses, splitting one state into several, or merging multiple states. Each case follows a different workflow. Backend migration does not automatically split or merge independent states.

## 4. Preparing before migration

Never begin a migration without clearly identifying both source and target.

### Identify source scope

Record:

- The root configuration in use.
- The current backend and state location.
- The currently selected workspace and list of relevant workspaces.
- The account, project, subscription, and region accessed by providers.
- The number and addresses of resources in state.
- Versions of Terraform, providers, and modules.
- Pipelines or users permitted to run plan/apply.

Helpful inspection commands:

~~~bash
terraform workspace show
terraform workspace list
terraform state list
terraform version
~~~

`terraform state list` shows which resource addresses are managed by state. Do not print the entire state to a terminal or ticket unnecessarily, as state may contain sensitive data.

### Identify target backend

The target backend must be provisioned and verified beforehand:

- Correct storage account or project.
- Defined bucket, container, workspace, or key.
- Appropriate permissions to read, write, and lock state.
- Encryption at rest and in transit.
- Versioning or snapshot/backup mechanisms.
- Retention and audit policies.
- Mechanism preventing multiple processes from writing concurrently.

If the target backend already holds state, determine which root configuration owns that state. Never overwrite a state of unknown origin and never assume two states can be merged via a routine migration.

### Pause write processes

During migration, pause or lock pipelines capable of running apply, automated jobs, and manual operations on the same state. Only one party should hold write access during the migration window.

Backend locking protects write operations according to backend capabilities, yet it does not replace pipeline coordination. A job could start after migration completes while still using old backend settings or a plan file generated earlier. Invalidate stale plans and ensure all jobs re-initialize against the right backend.

## 5. Backing up state and protecting backups

Before migrating, export a copy of the source state using a tool-supported workflow. In Terraform, current state can be exported with:

~~~bash
terraform state pull
~~~

Redirect the output into a protected backup file in an operational environment. Treat the backup file as sensitive data:

- Store in a location with restricted access.
- Encrypt at rest and in transit.
- Do not commit to Git.
- Do not attach to public logs or tickets.
- Record timestamp, source backend, workspace, and operator.
- Retain according to the retention period set by the organization.

If the backend provides versioning or snapshots, confirm a recoverable version exists and verify how to restore it. A backup is valuable only when the team knows how to read and restore it.

Do not hand-edit state JSON to "make it match." If state has issues, use supported state management commands or a tested recovery procedure.

## 6. Configuring the target backend

The example below uses the Terraform S3 backend. In the root configuration, declare the backend type:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

A separate backend configuration file can hold state location details:

~~~hcl
bucket       = "org-iac-state"
key          = "prod/network/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

The `use_lockfile` option requires a Terraform version and backend that support it. Check version requirements and locking mechanisms for the backend in use. Other backends use different configurations and locking methods.

Initialize the backend with the configuration file:

~~~bash
terraform init -backend-config="backend-prod.hcl"
~~~

If migrating existing state, use the migration flag in the next step. Backend files should not contain access keys or secrets. Prefer roles, profiles, workload identities, or short-lived credentials from the runtime environment.

Backend configuration is cached in local initialization metadata and may be embedded inside certain artifacts such as plans. Therefore, avoid passing secrets directly via backend configs or CLI flags whenever possible.

## 7. Workflow for migrating state to a new backend

A reference workflow when migrating from a local backend to a remote backend:

~~~mermaid
flowchart TD
    A["Stop pipelines and write operations"] --> B["Inspect source, workspaces, and resources"]
    B --> C["Back up source state"]
    C --> D["Prepare target backend and permissions"]
    D --> E["Update backend configuration"]
    E --> F["terraform init -migrate-state"]
    F --> G["Verify target workspace and state"]
    G --> H["Run refresh-only plan"]
    H --> I["Run normal plan"]
    I --> J{"Are state and plan consistent?"}
    J -- "No" --> K["Halt, investigate, and recover"]
    J -- "Yes" --> L["Reopen pipelines with new backend"]
    L --> M["Monitor subsequent run"]
~~~

Execution steps:

1. **Freeze write operations.** Pause apply pipelines and notify anyone working on the root configuration.
2. **Inspect source.** Confirm the root module, backend, workspace, and resource list.
3. **Back up.** Save the source state to a secure location and confirm the backup file is non-empty.
4. **Prepare target.** Create the bucket or workspace, and configure encryption, versioning, permissions, and locking.
5. **Update backend configuration.** Change only the necessary backend settings while keeping resource configurations untouched.
6. **Initialize migration.** Run `terraform init -migrate-state` with the target backend configuration. Read prompts carefully and confirm the exact source and target before agreeing.
7. **Verify target state.** Confirm workspaces, resource lists, and representative attributes.
8. **Reconcile with infrastructure.** Run a refresh-only plan and inspect differences detected by providers.
9. **Generate a normal plan.** Check whether any unexpected create, replace, or destroy actions appear.
10. **Reopen pipelines.** Permit applies only after backend, state, and plan are verified.

The migration command typically looks like:

~~~bash
terraform init -migrate-state -backend-config="backend-prod.hcl"
~~~

Terraform may prompt for confirmation when it detects existing state and offers to copy it to the new backend. If the target backend already contains state or source/target contents look unexpected, stop and investigate. Do not force an overwrite merely to finish the command.

For remote-to-remote migrations, the same principles apply: stop writes, back up source, verify target state, update the backend, and use Terraform's supported migration workflow. Check guidance specific to your backend and tool version.

## 8. Handling multiple workspaces

Terraform workspaces allow one root configuration to have multiple state instances. When migrating backends, identify every workspace that must be migrated and check both the `default` workspace and named workspaces.

Before migration:

~~~bash
terraform workspace list
terraform workspace show
~~~

After migration, re-run those commands and confirm expected workspaces are present. Select each relevant workspace and verify its resource list:

~~~bash
terraform workspace select prod
terraform state list
~~~

Do not assume checking the current workspace is sufficient if the source backend had multiple workspaces. If certain workspaces were not migrated, document the scope explicitly and handle them separately before allowing those workspaces' pipelines to resume.

Never share the same backend key across independent root configurations. Two different root modules writing to one state will cause ownership conflicts and corrupt resource bindings.

## 9. Verifying consistency after migration

Command-level migration success is not enough to conclude state is ready. Verify storage location, state contents, and alignment with real infrastructure.

### Verify backend and workspaces

Confirm:

- Terraform uses the intended backend type.
- Bucket, container, workspace, or key matches the environment.
- The executing identity has read/write access to the target backend.
- The current workspace and workspace list match the intended migration scope.
- The locking mechanism works.
- The source state is no longer used by pipelines.

Inspect backend metadata in initialization state and test permissions with an appropriate read operation. Do not rely solely on config filenames; verify the actual storage account and resource.

### Verify resource mappings

Run:

~~~bash
terraform state list
~~~

Compare the list of resource addresses before and after migration. Select several representative resources to inspect details:

~~~bash
terraform state show aws_instance.application
terraform state show aws_vpc.main
~~~

Cross-check resource identifiers against the target platform. For example, instance IDs, VPC IDs, or database identifiers must belong to the right account and region. Do not include sensitive attributes in verification reports.

If the resource list differs, do not rush to import or remove bindings. First verify whether the workspace, state key, and root configuration scope are correct.

### Verify state metadata

Terraform state includes metadata such as `lineage` and `serial`. Lineage identifies the history of a state; serial tracks sequential state versions across updates.

During investigation, you can use `terraform state pull` to inspect exported state and verify necessary metadata in a secure environment. Do not manually edit `lineage` or `serial`. A state that is valid JSON yet carries the wrong lineage or belongs to another root configuration will still cause operational confusion.

Do not rely solely on an identical serial number as proof that migration succeeded. Check source, target, workspace, resource mappings, backend identity, and the plan together.

## 10. Using refresh-only plans to check drift

After migration, Terraform should compare state against real resources via providers. The command:

~~~bash
terraform plan -refresh-only
~~~

creates a plan focused solely on updating state to match information read by providers. It reveals discrepancies between state and current infrastructure without proposing configuration-driven changes in the usual manner.

If the refresh-only plan shows changes, examine each attribute:

- Is it a valid change updated automatically by the platform?
- Did manual edits outside IaC introduce drift?
- Is the provider reading the right account and region?
- Were any resources changed or deleted during migration?
- Does state point to the exact resource IDs?

Do not automatically apply a refresh-only plan without understanding the differences. If changes are valid and state should be updated, review and then apply. If discrepancies stem from misconfiguration or the wrong backend, fix the root cause first.

After reviewing refresh-only, run a standard plan:

~~~bash
terraform plan -detailed-exitcode
~~~

Exit codes are typically interpreted as:

- **0:** plan succeeded with no changes needed.
- **1:** an error occurred while generating the plan.
- **2:** plan succeeded and changes are proposed.

Exit code 2 does not automatically mean migration failed. Existing drift or pending configuration changes may be present. Inspect the plan details and confirm whether every proposed create, update, replace, or destroy action is expected.

## 11. Recognizing signs of inconsistent state

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Plan proposes recreating all resources | Backend or key points to an empty state | Verify backend, key, and workspace |
| Resources vanish from `state list` | Wrong workspace selected or source state not migrated | Check workspace and source backup |
| Resource IDs belong to another account | Wrong provider identity or alias | Verify account, role, and region |
| Backend reports a state lock | Another process is writing or a stale lock remains | Check pipelines and lock owner before acting |
| Target state already contains data | Target is non-empty or belongs to another root configuration | Halt migration and determine ownership |
| Refresh-only plan reports widespread diffs | Drift, wrong provider, or outdated state | Cross-check API and change history |
| Two pipelines produce different plans | Different backends, variables, or commits | Compare configuration and run metadata |
| Terraform reports lineage mismatch | Using a different state or improper restore | Identify authoritative source state; do not hand-edit metadata |

If a plan proposes destroying or replacing many resources right after migration, stop. Do not apply merely to "sync" before identifying the root cause.

## 12. Locking and concurrent writes

A state backend needs a mechanism to prevent two processes from writing to the same state at once. While one process is applying, another must wait or be rejected depending on the backend.

Locking prevents state overwrites during concurrent operations. However, locks do not guard against every error:

- An operator may select the wrong backend key.
- A pipeline may select a different workspace.
- An older plan file may be applied after state changed.
- Two different root configurations may declare the same resource.
- An administrator may alter the backend outside standard workflows.

Therefore, combine locking with pipeline orchestration, backend identity checks, access control, and review workflows.

Do not delete locks manually without identifying the owning process. Use `force-unlock` only when you have confirmed the lock belongs to a dead or inactive run and understand the risks. If the prior process is still running, `force-unlock` can allow two applies to write concurrently.

## 13. Recovering when migration fails

If migration fails or verification checks do not pass, prioritize preserving the trusted source state and blocking new writes.

Handling workflow:

1. Stop apply pipelines and notify relevant operators.
2. Record the error, source backend, target backend, and workspace.
3. Verify the source state remains intact and the backup is readable.
4. Check whether the target state was partially created.
5. Determine which backend was the authoritative source at the last point in time.
6. Prevent both backends from receiving independent writes.
7. If needed, revert to the source backend via controlled reconfiguration or restore from backup.
8. Verify state and generate a fresh plan before continuing.

If the target backend holds newer state because writes occurred there, do not blindly overwrite target with source or vice versa. Determine which resources changed, which state reflects those changes, and which platform operations already completed.

`terraform state push` is a high-risk operation because it can write state into an active backend. Use it only under a carefully reviewed recovery plan with a verified backup, lineage/serial checks, and required approvals. Never use it as a routine workaround for migration errors.

## 14. Distinguishing backend migration from resource import and move

During repository reorganization, teams may migrate backends while also moving resources between modules or root configurations. Split these tasks into separately verifiable steps.

**Backend migration** changes where state is stored while preserving resource bindings within the migrated state.

**`moved` blocks or `state mv`** change resource addresses in state when resources relocate in code. Example:

~~~hcl
moved {
  from = aws_instance.application
  to   = module.web.aws_instance.application
}
~~~

**Import** brings an existing resource that lacks a state binding under management. Import does not guarantee declared configuration matches every actual attribute; follow up with plan and configuration adjustments.

**`state rm`** removes a binding from state without deleting the platform resource. Misusing it can cause Terraform to stop recognizing the resource and propose creating a new one on the next run.

When both migrating backends and refactoring resource addresses, perform one change at a time: migrate the backend first and verify state; only then refactor resource addresses and inspect the plan.

## 15. Security and state governance after migration

After migration, clearly document operational ownership of the target backend:

- Grant least-privilege permissions to users and pipelines.
- Separate state read and state write permissions when supported by the backend.
- Use encryption at rest and in transit.
- Enable versioning or snapshots.
- Enable audit logging and monitor access.
- Protect plan files, state pulls, and backups.
- Keep credentials out of backend configuration, command history, and logs.
- Use workload identities or short-lived credentials.
- Define backup retention periods and secure deletion workflows.
- Test recovery on a schedule.

State can hold passwords, tokens, private keys, or sensitive attributes even when variables or outputs are marked `sensitive`. State read permissions must be treated like access to sensitive data.

## 16. Example checklist for a production backend migration

Before starting:

- Confirm the production root configuration and workspace.
- Confirm source and target backends.
- Verify access permissions, encryption, versioning, and locking on the target backend.
- Pause all apply pipelines.
- Back up source state to a protected location.
- Record resource count and addresses.

During migration:

- Change only the necessary backend configuration.
- Run `terraform init -migrate-state`.
- Read migration prompts carefully and halt if the target state already contains data of unknown origin.
- Run no applies or other write operations during migration.

After migration:

- Verify the right backend, key, and workspace.
- Compare `terraform state list` against the pre-migration record.
- Inspect representative resources using `terraform state show`.
- Run `terraform plan -refresh-only` and review differences.
- Run a normal plan and inspect all create/update/replace/destroy actions.
- Verify locking and access permissions.
- Reopen pipelines with the new backend configuration.
- Retain source backups per policy and document results.

## Common errors

| Error | Consequence | Prevention |
|---|---|---|
| Using `-reconfigure` when state needs to move | New backend initializes without old state | Use `-migrate-state` when migrating |
| Failing to back up before migration | Hard to recover if target state is wrong or migration stalls | Create and protect a backup beforehand |
| Not halting apply pipelines | Multiple states may receive writes mid-migration | Freeze write operations and coordinate clearly |
| Writing to a backend key that already has state | May overwrite or mix management scopes | Verify target is empty or belongs to the right root configuration |
| Checking only that `init` succeeded | Misses wrong workspace or broken resource mappings | Check backend, workspace, `state list`, and plan |
| Running apply when plan shows mass destroy/replace | Can cause outages or resource loss | Stop and investigate root cause first |
| Hand-editing state JSON | Corrupts metadata and bindings | Use supported state management commands |
| Running `force-unlock` without checking | Allows concurrent writes | Verify lock owner and process status first |
| Migrating backends while refactoring resources | Hard to tell storage errors from address errors | Separate migration and refactoring into distinct steps |
| Leaving backups and state pulls unprotected | Exposes sensitive data | Encrypt, restrict permissions, and limit retention |

## Post-migration consistency checklist

- [ ] Source and target backends accurately identified.
- [ ] Pipelines and operations capable of writing state halted.
- [ ] Source state backed up and protected.
- [ ] Target backend configured with proper permissions, encryption, versioning, and locking.
- [ ] Backend-supported migration workflow used.
- [ ] No target state of unknown origin overwritten.
- [ ] Required workspaces present and properly selected.
- [ ] Resource address list matches pre-migration scope.
- [ ] Representative resource IDs belong to the right account, project, and region.
- [ ] Refresh-only plan reviewed.
- [ ] Normal plan shows no unexpected create/replace/destroy actions.
- [ ] No pipelines remain pointing to old backends or stale plans.
- [ ] New backend read/write permissions, auditing, and backups verified.
- [ ] Recovery plan and source backup retention period documented.

State migration succeeds when the tool continues recognizing all managed resources accurately, the target backend becomes the authoritative store, and subsequent plans reflect real infrastructure. Backups, locking, workspace checks, resource mapping verification, and plan reviews are essential steps to keep a storage location change from turning into an unintended deployment.
